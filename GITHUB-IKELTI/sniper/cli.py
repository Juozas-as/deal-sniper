from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import logging
import os
import secrets
from pathlib import Path

from cryptography.fernet import Fernet
from dotenv import set_key

from .config import Costs, load_settings
from .db import Database
from .engine import Engine
from .models import Listing
from .state import restore, seal
from .telegram import Telegram


def setup():
    settings = load_settings()
    db = Database(os.getenv("DATABASE_PATH", "data/sniper.db"))
    overrides = db.get_meta("costs")
    if overrides:
        settings.costs = Costs.model_validate(overrides)
    return db, settings


async def once(db, settings):
    engine = Engine(db, settings)
    telegram = Telegram(db, engine)
    try:
        try:
            await telegram.poll()
        except RuntimeError:
            logging.getLogger(__name__).warning("Telegram komandos nepasiekiamos; rinkimas tęsiamas")
        await engine.cycle()
        await telegram.drain()
        print(
            json.dumps(
                {
                    "listings": db.stats()["listings"],
                    "telegram_configured": telegram.configured,
                    "sources": db.get_meta("enabled_sources", []),
                },
                ensure_ascii=False,
            )
        )
    finally:
        await engine.transport.close()
        await telegram.close()


async def pair(db: Database, settings) -> None:
    engine = Engine(db, settings)
    bot = Telegram(db, engine)
    if not bot.token:
        print("Pirmiausia .env faile nustatykite TELEGRAM_BOT_TOKEN, gautą iš @BotFather.")
        await bot.close()
        return
    code = db.get_meta("pair_code")
    if not code:
        code = secrets.token_hex(5)
        db.set_meta("pair_code", code)
        print(f"Parašykite savo botui: /pair {code}\nTada dar kartą paleiskite: python -m sniper.cli pair")
        await bot.close()
        return
    try:
        updates = await bot.api("getUpdates", {"timeout": 0, "allowed_updates": ["message"]})
        for update in updates:
            message = update.get("message", {})
            if (
                message.get("text", "").strip() == f"/pair {code}"
                and message.get("chat", {}).get("type") == "private"
            ):
                set_key(".env", "TELEGRAM_CHAT_ID", str(message["chat"]["id"]))
                set_key(".env", "TELEGRAM_USER_ID", str(message["from"]["id"]))
                db.set_meta("pair_code", None)
                db.set_meta("telegram_offset", update["update_id"] + 1)
                print(
                    "Telegram savininkas susietas. Perkraukite programą. Debesijai ID iš .env įrašykite į Secrets."
                )
                return
        print(f"Dar nerasta žinutė /pair {code}. Parašykite ją savo botui ir pakartokite komandą.")
    finally:
        await bot.close()
        await engine.transport.close()


def main():
    parser = argparse.ArgumentParser(description="Deal Sniper LT")
    parser.add_argument(
        "command",
        choices=[
            "serve",
            "once",
            "demo",
            "import",
            "key",
            "state-key",
            "seal",
            "restore",
            "backup",
            "check",
            "pair",
            "sync-config",
        ],
    )
    parser.add_argument("file", nargs="?")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    if args.command == "key":
        print(secrets.token_urlsafe(32))
        return
    if args.command == "state-key":
        print(Fernet.generate_key().decode())
        return
    db, settings = setup()
    if args.command == "sync-config":
        settings = load_settings()  # YAML is the explicit source of truth for this command.
        config_path = Path(os.getenv("CONFIG_PATH", "config.yaml"))
        signature = hashlib.sha256(config_path.read_bytes()).hexdigest()
        if db.get_meta("config_signature") != signature:
            with db.connect() as c:
                c.execute("DELETE FROM profiles")
            for profile in settings.profiles:
                db.put_profile(profile)
            db.set_meta("profiles_initialized", True)
            db.set_meta("enabled_sources", settings.enabled_sources)
            db.set_meta("costs", settings.costs.model_dump())
            db.set_meta("config_signature", signature)
            print("Pritaikyta pasikeitusi YAML konfigūracija")
    elif args.command == "pair":
        asyncio.run(pair(db, settings))
    elif args.command == "serve":
        import uvicorn

        from .web import create_app

        token = os.getenv("APP_TOKEN", "")
        if not token:
            token_file = Path("data/dashboard-token.txt")
            token_file.parent.mkdir(exist_ok=True)
            token = token_file.read_text().strip() if token_file.exists() else secrets.token_urlsafe(32)
            token_file.write_text(token, encoding="utf-8")
            print("Dashboard prisijungimo raktas išsaugotas data/dashboard-token.txt")
        uvicorn.run(
            create_app(db, settings, token),
            host=os.getenv("HOST", "127.0.0.1"),
            port=int(os.getenv("PORT", "8787")),
            access_log=False,
        )
    elif args.command == "once":
        asyncio.run(once(db, settings))
    elif args.command in {"import", "demo"}:
        if args.command == "demo":
            from .demo import demo_items

            items = demo_items()
        else:
            if not args.file:
                parser.error("Reikalingas JSON failas")
            items = [
                Listing.model_validate(v) for v in json.loads(Path(args.file).read_text(encoding="utf-8"))
            ]
        engine = Engine(db, settings)
        for item in items:
            engine.import_listing(item)
        for row in db.listings(2000):
            try:
                engine.reevaluate(row["id"])
            except ValueError:
                pass
        print(f"Importuota {len(items)} įrašų be pranešimų")
    elif args.command == "backup":
        db.backup(args.file or "data/backup.db")
    elif args.command == "seal":
        seal(db, args.file or "state.enc", os.environ["STATE_KEY"].encode())
    elif args.command == "restore":
        restore(db, args.file or "state.enc", os.environ["STATE_KEY"].encode())
        print("Šifruota būsena atkurta")
    elif args.command == "check":
        print(
            json.dumps(
                {
                    "profiles": len(Engine(db, settings).db.profiles()),
                    "state": db.stats(),
                    "sources": db.get_meta("enabled_sources", []),
                },
                ensure_ascii=False,
            )
        )


if __name__ == "__main__":
    main()
