from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from .adapters import ADAPTERS
from .adapters.base import enrich
from .config import Settings
from .db import Database
from .models import Listing, Profile, now
from .transport import Deferred, Transport
from .valuation import assess, identity

log = logging.getLogger(__name__)


class Engine:
    def __init__(self, db: Database, settings: Settings):
        self.db, self.settings = db, settings
        self.transport = Transport(db, settings)
        self.lock = asyncio.Lock()
        if not db.get_meta("profiles_initialized", False):
            for profile in settings.profiles:
                db.put_profile(profile)
            db.set_meta("profiles_initialized", True)
        if db.get_meta("enabled_sources") is None:
            db.set_meta("enabled_sources", settings.enabled_sources)

    @staticmethod
    def baseline_key(profile: Profile, source: str) -> str:
        fingerprint = hashlib.sha256(profile.model_dump_json().encode()).hexdigest()[:16]
        return f"baseline:{profile.id}:{source}:{fingerprint}"

    async def cycle(self) -> None:
        if self.lock.locked():
            return
        async with self.lock:
            self.db.set_meta("heartbeat", now())
            if self.db.get_meta("paused", False):
                return
            profiles = [p for p in self.db.profiles() if p.enabled]
            sources = self.db.get_meta("enabled_sources", [])
            # Independent domains run concurrently, each retains its own rate limit.
            results = await asyncio.gather(
                *(self.scan_source(s, profiles) for s in sources), return_exceptions=True
            )
            for result in results:
                if isinstance(result, Exception):
                    log.error("Ciklo klaida: %s", type(result).__name__)
            self.process_pending()
            self.daily_summary()

    async def scan_source(self, source: str, profiles: list[Profile]) -> None:
        if source not in ADAPTERS or source in {"vinted", "facebook"}:
            return
        adapter = ADAPTERS[source]
        jobs = [(p, url) for p in profiles if source in p.sources for url in p.search_urls.get(source, [])]
        details = self.db.get_meta(f"details:{source}", [])
        phase = self.db.get_meta(f"phase:{source}", "search")
        if details and (phase == "detail" or not jobs):
            job = details[0]
            profile = next((p for p in profiles if p.id == job["profile"]), None)
            if not profile:
                self.db.set_meta(f"details:{source}", details[1:])
                return
            try:
                previous = self.db.get(job["id"]) if job.get("id") else None
                html = await self.transport.get(source, job["url"])
                item = adapter.parse_detail(
                    html,
                    job["url"],
                    profile.category,
                    Listing.model_validate(previous["listing"]) if previous else None,
                )
                self.db.store(item, {"profile": profile.id, "baseline": job["baseline"]})
                self.db.set_meta(f"details:{source}", details[1:])
                self.db.set_meta(f"phase:{source}", "search")
                self.success(profile.id, source, 1, "detail")
            except Deferred:
                return
            except Exception as exc:  # noqa: BLE001 -- isolate third-party adapter failures
                job["attempts"] = job.get("attempts", 0) + 1
                self.db.set_meta(f"details:{source}", details[1:] + ([job] if job["attempts"] < 3 else []))
                self.db.set_meta(f"phase:{source}", "search")
                self.failure(profile.id, source, exc, "detail")
            return
        if not jobs:
            return
        cursor = self.db.get_meta(f"cursor:{source}", 0) % len(jobs)
        profile, url = jobs[cursor]
        due_key = f"due:{profile.id}:{source}:{hashlib.sha256(url.encode()).hexdigest()[:12]}"
        if time.time() < self.db.get_meta(due_key, 0):
            # Rotate past an idle profile to avoid starving other searches.
            self.db.set_meta(f"cursor:{source}", cursor + 1)
            return
        base_key = self.baseline_key(profile, source)
        state = self.db.get_meta(base_key, {"urls": [], "complete": False})
        baseline = not state["complete"]
        try:
            html = await self.transport.get(source, url)
            result = adapter.parse_search(html, url, profile)
            if not result.complete:
                raise RuntimeError("Neužbaigtas adapterio atsakymas")
            for item in result.items:
                listing_id, is_new, _ = self.db.store(item, {"profile": profile.id, "baseline": baseline})
                stored = self.db.get(listing_id)
                if not stored["listing"]["details_complete"]:
                    job = {"url": item.url, "id": listing_id, "profile": profile.id, "baseline": baseline}
                    if is_new and not baseline:
                        details.insert(0, job)
                    else:
                        details.append(job)
            for link in result.discovered_urls:
                details.append({"url": link, "profile": profile.id, "baseline": baseline})
            # Keep oldest pending detail first; never grow the queue without a bound.
            distinct = {}
            for detail in details:
                distinct.setdefault(detail["url"], detail)
            self.db.set_meta(f"details:{source}", list(distinct.values())[:500])
            self.db.set_meta(f"phase:{source}", "detail")
            state["urls"] = list(set(state["urls"]) | {url})
            state["complete"] = set(profile.search_urls.get(source, [])) <= set(state["urls"])
            self.db.set_meta(base_key, state)
            self.db.set_meta(due_key, time.time() + profile.interval_seconds)
            self.db.set_meta(f"cursor:{source}", cursor + 1)
            self.success(profile.id, source, len(result.items), "search")
        except Deferred:
            return
        except Exception as exc:  # noqa: BLE001 -- one portal must not stop other sources
            self.db.set_meta(due_key, time.time() + profile.interval_seconds)
            self.db.set_meta(f"cursor:{source}", cursor + 1)
            self.failure(profile.id, source, exc)

    def success(self, profile: str, source: str, count: int, kind: str) -> None:
        health = self.db.get_meta(f"health:{source}:{kind}", {})
        if health.get("alerted"):
            self.db.enqueue(
                f"recovered:{source}:{kind}:{now()}", "text", {"text": f"✅ {source}/{kind} vėl veikia"}
            )
        self.db.set_meta(f"health:{source}:{kind}", {"failures": 0, "last_success": now(), "alerted": False})
        aggregate = self.db.get_meta(f"health:{source}", {})
        aggregate["last_success"] = now()
        aggregate["failures"] = max(
            self.db.get_meta(f"health:{source}:{k}", {}).get("failures", 0) for k in ("search", "detail")
        )
        if not aggregate["failures"]:
            aggregate.pop("last_error", None)
        self.db.set_meta(f"health:{source}", aggregate)
        self.db.run_log(profile, source, "ok", count, kind)

    def failure(self, profile: str, source: str, exc: Exception, kind: str = "search") -> None:
        health = self.db.get_meta(f"health:{source}:{kind}", {})
        failures = health.get("failures", 0) + 1
        message = str(exc)[:300]
        if failures >= 3 and not health.get("alerted"):
            self.db.enqueue(
                f"failure:{source}:{kind}:{now()}",
                "text",
                {"text": f"⚠️ {source}/{kind}: 3 nesėkmingos patikros. {message}"},
            )
            health["alerted"] = True
        health.update({"failures": failures, "last_error": message, "last_failure": now()})
        self.db.set_meta(f"health:{source}:{kind}", health)
        self.db.set_meta(f"health:{source}", {**self.db.get_meta(f"health:{source}", {}), **health})
        self.db.run_log(profile, source, "error", 0, message)
        log.warning("Adapteris %s: %s", source, type(exc).__name__)

    def process_pending(self) -> None:
        profiles = {p.id: p for p in self.db.profiles()}
        with self.db.connect() as c:
            pending = [dict(r) for r in c.execute("SELECT * FROM processing ORDER BY id LIMIT 2000")]
        for event in pending:
            context = json.loads(event["context"])
            profile = profiles.get(context["profile"])
            record = self.db.get(event["listing_id"])
            if not record or not profile:
                with self.db.connect() as c:
                    c.execute("DELETE FROM processing WHERE id=?", (event["id"],))
                continue
            item = Listing.model_validate(record["listing"])
            result = assess(self.db, item, profile, self.settings)
            eligible = profile.enabled and profile.matches(item) and not self.db.blocked(item)
            old_price = context.get("old_price")
            dropped = old_price is not None and item.price_cents < old_price
            with self.db.connect() as c:
                c.execute(
                    "UPDATE listings SET assessment=? WHERE id=?", (result.model_dump_json(), record["id"])
                )
                if eligible and not context.get("baseline"):
                    profitable = result.status == "deal" or (
                        result.status == "questions" and profile.notify_questions
                    )
                    if profitable or (dropped and record["watched"]):
                        reason = "price_drop" if dropped else result.status
                        key = f"{reason}:{identity(item)}:{item.price_cents}"
                        self.db.enqueue(
                            key,
                            "deal",
                            {
                                "listing_id": record["id"],
                                "reason": reason,
                                "old_price": old_price,
                                "profile": profile.name,
                                "profile_id": profile.id,
                                "price_cents": item.price_cents,
                            },
                            conn=c,
                        )
                c.execute("DELETE FROM processing WHERE id=?", (event["id"],))

    def import_listing(self, item: Listing, notify: bool = False) -> int:
        if not item.comparison_key:
            item = enrich(item)
        matches = [p for p in self.db.profiles() if p.matches(item)]
        listing_id = self.db.store(item)[0]
        for profile in matches:
            self.db.store(item, {"profile": profile.id, "baseline": not notify})
        self.process_pending()
        return listing_id

    def reevaluate(self, listing_id: int) -> dict:
        record = self.db.get(listing_id)
        if not record:
            raise ValueError("Skelbimas nerastas")
        item = Listing.model_validate(record["listing"])
        matches = [p for p in self.db.profiles() if p.matches(item)]
        if not matches:
            raise ValueError("Skelbimas neatitinka nė vieno profilio")
        results = [assess(self.db, item, p, self.settings) for p in matches]
        result = max(
            results, key=lambda a: a.profit_low_cents if a.profit_low_cents is not None else -(10**12)
        )
        self.db.save_assessment(listing_id, result)
        return result.model_dump()

    def daily_summary(self) -> None:
        local = datetime.now(ZoneInfo("Europe/Vilnius"))
        date_key = local.date().isoformat()
        if local.hour >= self.settings.summary_hour and self.db.get_meta("summary_date") != date_key:
            stats = self.db.stats(1)
            self.db.enqueue(
                f"summary:{date_key}",
                "text",
                {
                    "text": f"📊 Dienos suvestinė {date_key}\nBazėje: {stats['listings']} skelbimų. "
                    f"Per 24 h realizuotas pelnas prieš mokesčius: {stats['profit_cents'] / 100:.2f} €.\n"
                    "Prognozės remiasi prašomomis kainomis. /stats /profit"
                },
            )
            self.db.set_meta("summary_date", date_key)
