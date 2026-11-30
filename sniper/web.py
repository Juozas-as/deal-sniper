from __future__ import annotations

import asyncio
import contextlib
import hmac
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError

from .adapters import ADAPTERS
from .config import Costs, Settings
from .db import Database
from .engine import Engine
from .models import Listing, Profile
from .telegram import Telegram
from .valuation import duplicate_candidates


class ImportPayload(BaseModel):
    listings: list[Listing] = Field(max_length=1000)
    notify: bool = False


def create_app(db: Database, settings: Settings, token: str, background: bool = True) -> FastAPI:
    if len(token) < 16:
        raise ValueError("APP_TOKEN turi turėti bent 16 simbolių")
    engine = Engine(db, settings)
    telegram = Telegram(db, engine)

    async def worker():
        while True:
            try:
                try:
                    await telegram.poll()
                except RuntimeError:
                    pass  # Telegram outage must not stop data collection.
                await engine.cycle()
                await telegram.drain()
            except Exception:
                # HTTP libraries can include secret-bearing URLs in exception text.
                import logging

                logging.getLogger(__name__).exception("Darbo ciklo klaida", exc_info=False)
            await asyncio.sleep(10)

    @asynccontextmanager
    async def lifespan(app):
        task = asyncio.create_task(worker()) if background else None
        yield
        if task:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
        await telegram.close()
        await engine.transport.close()

    app = FastAPI(title="Deal Sniper LT", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.engine, app.state.telegram = engine, telegram

    @app.middleware("http")
    async def authenticate(request: Request, call_next):
        if request.url.path.startswith("/api/") or request.url.path == "/health/ready":
            supplied = request.headers.get("authorization", "").removeprefix("Bearer ")
            if not hmac.compare_digest(supplied.encode(), token.encode()):
                return JSONResponse({"detail": "Reikalingas dashboard raktas"}, status_code=401)
        length = request.headers.get("content-length")
        if length and int(length) > 2_000_000:
            return JSONResponse({"detail": "Per didelis prašymas"}, status_code=413)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' https:; style-src 'self'; script-src 'self'; "
            "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        )
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(ValueError)
    async def invalid_value(request, exc):
        return JSONResponse({"detail": str(exc)[:1000]}, status_code=422)

    @app.exception_handler(ValidationError)
    async def invalid_model(request, exc):
        return JSONResponse({"detail": str(exc)[:1000]}, status_code=422)

    @app.get("/health/live")
    def live():
        return {"status": "alive"}

    @app.get("/health/ready")
    def ready():
        stats = db.stats()
        return {
            "status": "ready",
            "telegram_configured": telegram.configured,
            "heartbeat": db.get_meta("heartbeat"),
            "listings": stats["listings"],
            "enabled_sources": db.get_meta("enabled_sources", []),
        }

    @app.get("/api/state")
    def state():
        return {
            "stats": db.stats(),
            "week": db.stats(7),
            "month": db.stats(30),
            "paused": db.get_meta("paused", False),
            "heartbeat": db.get_meta("heartbeat"),
            "telegram_configured": telegram.configured,
            "profiles": [p.model_dump() for p in db.profiles()],
            "sources": [
                {
                    "id": s,
                    "enabled": s in db.get_meta("enabled_sources", []),
                    "import_only": s in {"facebook", "vinted"},
                    "health": db.get_meta(f"health:{s}", {}),
                }
                for s in ADAPTERS
            ],
            "costs": settings.costs.model_dump(),
            "repair_catalog": settings.repair_catalog,
        }

    @app.get("/api/listings")
    def listings(
        category: str = "",
        source: str = "",
        status: str = "",
        q: str = "",
        price_min: int | None = None,
        price_max: int | None = None,
        saved: bool = False,
        limit: int = 200,
    ):
        rows = db.listings(min(max(limit, 1), 2000))
        return [
            r
            for r in rows
            if (not category or r["category"] == category)
            and (not source or r["source"] == source)
            and (not status or (r["assessment"] or {}).get("status") == status)
            and (not q or q.casefold() in r["listing"]["title"].casefold())
            and (price_min is None or r["price"] >= price_min)
            and (price_max is None or r["price"] <= price_max)
            and (not saved or r["saved"])
        ]

    @app.get("/api/listings/{listing_id}")
    def listing(listing_id: int):
        row = db.get(listing_id)
        if not row:
            raise HTTPException(404, "Skelbimas nerastas")
        return {
            **row,
            "history": db.price_history(listing_id),
            "duplicates": duplicate_candidates(db, Listing.model_validate(row["listing"])),
            "seller_history": db.seller_history(Listing.model_validate(row["listing"])),
        }

    @app.put("/api/profiles/{profile_id}")
    def put_profile(profile_id: str, profile: Profile):
        if profile.id != profile_id:
            raise ValueError("Profilio ID nesutampa")
        db.put_profile(profile)
        return {"ok": True}

    @app.delete("/api/profiles/{profile_id}")
    def delete_profile(profile_id: str):
        with db.connect() as c:
            c.execute("DELETE FROM profiles WHERE id=?", (profile_id,))
        return {"ok": True}

    @app.post("/api/import")
    def import_data(payload: ImportPayload):
        ids = [engine.import_listing(item, payload.notify) for item in payload.listings]
        # A second pass sees all comparables in the same imported batch.
        for listing_id in ids:
            with contextlib.suppress(ValueError):
                engine.reevaluate(listing_id)
        return {"ids": ids}

    @app.post("/api/listings/{listing_id}/info")
    def info(listing_id: int, answers: dict):
        telegram.update_info(listing_id, answers)
        return db.get(listing_id)

    @app.post("/api/listings/{listing_id}/action/{action}")
    def action(listing_id: int, action: str):
        if action == "evaluate":
            return engine.reevaluate(listing_id)
        return {"message": db.action(listing_id, action)}

    @app.post("/api/listings/{listing_id}/trade")
    def trade(listing_id: int, payload: dict):
        if set(payload) - {"buy", "sell", "costs"}:
            raise ValueError("Nežinomi laukai")
        if not payload or any(type(v) is not int or v < 0 for v in payload.values()):
            raise ValueError("Sumos turi būti neneigiami sveiki centai")
        db.record_trade(listing_id, **payload)
        return {"ok": True}

    @app.post("/api/pause")
    def pause(payload: dict):
        if type(payload.get("paused")) is not bool:
            raise ValueError("paused turi būti true arba false")
        db.set_meta("paused", payload["paused"])
        return {"ok": True}

    @app.post("/api/sources")
    def sources(payload: dict):
        enabled = payload.get("enabled", [])
        if not isinstance(enabled, list) or set(enabled) - (set(ADAPTERS) - {"vinted", "facebook"}):
            raise ValueError("Nežinomas arba tik importą palaikantis šaltinis")
        if enabled and payload.get("access_reviewed") is not True:
            raise ValueError("Patvirtinkite, kad peržiūrėjote prieigos sąlygas")
        db.set_meta("enabled_sources", enabled)
        return {"ok": True}

    @app.put("/api/costs")
    def costs(payload: Costs):
        settings.costs = payload
        db.set_meta("costs", payload.model_dump())
        return {"ok": True}

    @app.post("/api/telegram-test")
    def test_telegram():
        if not telegram.configured:
            raise ValueError("Pirmiausia nustatykite Telegram reikšmes .env faile ir perkraukite programą")
        db.enqueue(
            "manual-test:" + __import__("secrets").token_hex(8),
            "text",
            {"text": "✅ Deal Sniper testas. Telegram ryšys veikia."},
        )
        return {"ok": True}

    static = Path(__file__).parent / "static"
    app.mount("/static", StaticFiles(directory=static), name="static")

    @app.get("/")
    def index():
        return FileResponse(static / "index.html")

    return app
