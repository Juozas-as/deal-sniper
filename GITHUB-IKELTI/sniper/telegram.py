from __future__ import annotations

import json
import os
from datetime import UTC, datetime, timedelta

import httpx

from .db import Database
from .engine import Engine
from .models import Listing, Profile, cents, euro, now

HELP = """🎯 Deal Sniper
/list – paieškų profiliai
/add {JSON profilis} – naujas profilis
/filter ID laukas reikšmė – pvz. /filter iphones max_price_cents 40000
/filter iphones cities ["Vilnius","Kaunas"]
/pause arba /resume – pristabdyti / tęsti
/stats – veikimo statistika
/status – šaltiniai, paskutinės patikros ir vykdymo režimas
/profit [7|30] – faktinis pelnas prieš mokesčius
/info SKELBIMO_ID {JSON} – papildyti pardavėjo atsakymais
/check SKELBIMO_ID – perskaičiuoti vertinimą
/buy ID KAINA_EUR – patvirtinti pirkimą
/sell ID KAINA_EUR – patvirtinti pardavimą
/cost ID BENDROS_ISLAIDOS_EUR – nustatyti visas papildomas išlaidas
Kainų filtrai saugomi centais. null = nėra limito.
Telegram mygtukai nekeičia paskyrų skelbimų portaluose."""


def caption(record: dict, reason: str = "deal") -> str:
    item = Listing.model_validate(record["listing"])
    a = record.get("assessment") or {}
    title = (
        "📉 Kainos kritimas"
        if reason == "price_drop"
        else (
            "🔥 Stiprus kandidatas"
            if a.get("score", 0) >= 85 and a.get("status") == "deal"
            else "🎯 Pasiūlymas patikrai"
        )
    )
    result = (
        f"{title} · #{record['id']}\n{item.title[:160]}\n"
        f"{euro(item.price_cents)} · {item.location or 'vieta nežinoma'}\n"
        f"Balas: {a.get('score', 0)}/100 · Analogų: {a.get('sample_count', 0)}\n"
        f"Perpardavimas: {euro(a.get('resale_low_cents'))}–{euro(a.get('resale_high_cents'))}\n"
        f"Pelnas prieš mokesčius: {euro(a.get('profit_low_cents'))}–{euro(a.get('profit_high_cents'))}\n"
        f"Remontas (detalės + darbas): {euro(a.get('repair_low_cents'))}–{euro(a.get('repair_high_cents'))}\n"
        f"Patikimumas: {a.get('confidence', 'nežinomas')}\n"
    )
    if a.get("risks"):
        result += "⚠️ " + "; ".join(a["risks"])[:150] + "\n"
    if a.get("questions"):
        result += "❓ " + a["questions"][0][:150] + "\n"
    result += "Pardavimas per 1–2 d. negarantuojamas.\n" + item.url
    return result


class Telegram:
    def __init__(self, db: Database, engine: Engine):
        self.db, self.engine = db, engine
        self.token = os.getenv("TELEGRAM_BOT_TOKEN", "")
        self.chat_id = os.getenv("TELEGRAM_CHAT_ID", "")
        self.user_id = os.getenv("TELEGRAM_USER_ID", "")
        self.client = httpx.AsyncClient(timeout=35, trust_env=False)

    @property
    def configured(self) -> bool:
        return bool(self.token and self.chat_id and self.user_id)

    async def close(self) -> None:
        await self.client.aclose()

    async def api(self, method: str, payload: dict) -> dict:
        try:
            response = await self.client.post(
                f"https://api.telegram.org/bot{self.token}/{method}", json=payload
            )
        except httpx.HTTPError:
            raise RuntimeError("Telegram tinklo klaida") from None
        try:
            data = response.json()
        except ValueError:
            raise RuntimeError("Telegram grąžino netinkamą atsakymą") from None
        if not data.get("ok"):
            # Do not log request URLs: they contain the bot token.
            error = RuntimeError(f"Telegram {method} klaida ({data.get('error_code', response.status_code)})")
            error.code = data.get("error_code", response.status_code)
            error.retry_after = data.get("parameters", {}).get("retry_after", 60)
            raise error
        return data.get("result", {})

    async def send_text(self, value: str, silent: bool = True) -> None:
        await self.api(
            "sendMessage",
            {
                "chat_id": self.chat_id,
                "text": value[:4000],
                "disable_notification": silent,
                "link_preview_options": {"is_disabled": True},
            },
        )

    async def send_deal(self, record: dict, reason: str) -> None:
        item = Listing.model_validate(record["listing"])
        a = record.get("assessment") or {}
        listing_id = record["id"]
        buttons = {
            "inline_keyboard": [
                [
                    {"text": "⭐ Išsaugoti", "callback_data": f"save:{listing_id}"},
                    {"text": "📉 Sekti kainą", "callback_data": f"watch:{listing_id}"},
                ],
                [{"text": "🚫 Ignoruoti pardavėją", "callback_data": f"ignore:{listing_id}"}],
                [
                    {"text": "✉️ Žinutės šablonas", "callback_data": f"message:{listing_id}"},
                    {"text": "💰 Nupirkau", "callback_data": f"buy:{listing_id}"},
                ],
                [{"text": "Atidaryti skelbimą", "url": item.url}],
            ]
        }
        value = caption(record, reason)
        payload = {
            "chat_id": self.chat_id,
            "reply_markup": buttons,
            "disable_notification": not (a.get("score", 0) >= 85 and a.get("status") == "deal"),
        }
        if item.images and len(value) <= 1000:
            try:
                await self.api("sendPhoto", {**payload, "photo": item.images[0], "caption": value})
                return
            except RuntimeError as exc:
                if getattr(exc, "retry_after", 60) != 60:
                    raise
                # Broken photo URLs must not discard the useful text notification.
        await self.api("sendMessage", {**payload, "text": value[:4000]})

    async def drain(self) -> None:
        if not self.configured:
            return
        with self.db.connect() as c:
            rows = [
                dict(r)
                for r in c.execute(
                    """SELECT * FROM outbox WHERE status='pending'
                AND next_attempt<=? ORDER BY id LIMIT 15""",
                    (now(),),
                )
            ]
        for row in rows:
            payload = json.loads(row["payload"])
            expired = (datetime.now(UTC) - datetime.fromisoformat(row["created_at"])) > timedelta(hours=24)
            if expired:
                with self.db.connect() as c:
                    c.execute("UPDATE outbox SET status='expired' WHERE id=?", (row["id"],))
                continue
            if row["kind"] == "deal" and self.db.get_meta("paused", False):
                continue
            try:
                if row["kind"] == "deal":
                    record = self.db.get(payload["listing_id"])
                    if record and self.deal_still_eligible(record, payload):
                        await self.send_deal(record, payload.get("reason", "deal"))
                else:
                    await self.send_text(payload["text"])
                with self.db.connect() as c:
                    c.execute("UPDATE outbox SET status='sent',sent_at=? WHERE id=?", (now(), row["id"]))
            except RuntimeError as exc:
                attempts = row["attempts"] + 1
                delay = max(min(7200, 30 * 2 ** min(attempts, 8)), getattr(exc, "retry_after", 0))
                next_at = (datetime.now(UTC) + timedelta(seconds=delay)).isoformat()
                with self.db.connect() as c:
                    c.execute(
                        "UPDATE outbox SET attempts=?,next_attempt=? WHERE id=?",
                        (attempts, next_at, row["id"]),
                    )
                break

    def deal_still_eligible(self, record: dict, payload: dict) -> bool:
        item = Listing.model_validate(record["listing"])
        if self.db.blocked(item) or payload.get("price_cents", item.price_cents) != item.price_cents:
            return False
        profiles = [
            p
            for p in self.db.profiles()
            if p.enabled
            and p.matches(item)
            and (not payload.get("profile_id") or p.id == payload["profile_id"])
        ]
        if not profiles:
            return False
        if payload.get("reason") == "price_drop" and record["watched"]:
            return True
        # A queued opportunity may have become unprofitable after new seller information.
        for profile in profiles:
            from .valuation import assess

            result = assess(self.db, item, profile, self.engine.settings)
            if result.status == "deal" or (result.status == "questions" and profile.notify_questions):
                self.db.save_assessment(record["id"], result)
                record["assessment"] = result.model_dump()
                return True
        return False

    def authorized(self, user: dict, chat: dict) -> bool:
        return (
            str(user.get("id")) == self.user_id
            and str(chat.get("id")) == self.chat_id
            and chat.get("type") == "private"
        )

    async def poll(self) -> None:
        if not self.configured:
            return
        offset = self.db.get_meta("telegram_offset", 0)
        updates = await self.api(
            "getUpdates", {"offset": offset, "timeout": 0, "allowed_updates": ["message", "callback_query"]}
        )
        for update in updates:
            try:
                if "callback_query" in update:
                    cb = update["callback_query"]
                    if self.authorized(cb.get("from", {}), cb.get("message", {}).get("chat", {})):
                        result = self.callback(cb.get("data", ""))
                        expired_callback = False
                        try:
                            await self.api(
                                "answerCallbackQuery", {"callback_query_id": cb["id"], "text": result[:180]}
                            )
                        except RuntimeError as exc:
                            if getattr(exc, "code", 0) != 400:
                                raise
                            # Scheduled mode may receive a callback after its answer window.
                            # Still apply the command and advance the update offset.
                            expired_callback = True
                        if len(result) > 180 or expired_callback:
                            await self.send_text(result)
                elif "message" in update:
                    message = update["message"]
                    if self.authorized(message.get("from", {}), message.get("chat", {})):
                        await self.send_text(self.command(message.get("text", "")))
            except (ValueError, KeyError, TypeError) as exc:
                await self.send_text(f"Nepavyko: {str(exc)[:700]}\n/help – pavyzdžiai")
            self.db.set_meta("telegram_offset", update["update_id"] + 1)

    def callback(self, value: str) -> str:
        action, raw_id = value.split(":", 1)
        listing_id = int(raw_id)
        record = self.db.get(listing_id)
        if not record:
            return "Skelbimas nerastas"
        if action in {"save", "watch", "ignore"}:
            return self.db.action(listing_id, action)
        if action == "buy":
            return f"Patvirtinkite tikrą sumokėtą kainą: /buy {listing_id} SUMA_EUR"
        if action == "message":
            a = record.get("assessment") or {}
            return (
                a.get("negotiation_text", "Sveiki! Ar dar turite? Kokia būklė ir komplektacija?")
                + "\n"
                + record["listing"]["url"]
            )
        return "Nežinomas veiksmas"

    def command(self, value: str) -> str:
        cmd, _, rest = value.strip().partition(" ")
        cmd = cmd.split("@")[0].lower()
        if cmd in {"/start", "/help"}:
            return HELP
        if cmd == "/status":
            enabled = self.db.get_meta("enabled_sources", [])
            mode = (
                "GitHub Actions" if os.getenv("GITHUB_ACTIONS") == "true" else "Tavo kompiuteris / serveris"
            )
            lines = [
                "🛰️ Deal Sniper būsena",
                f"Režimas: {mode}",
                "Stebėjimas: " + ("pristabdytas" if self.db.get_meta("paused", False) else "įjungtas"),
                "Paskutinis ciklas (UTC): " + str(self.db.get_meta("heartbeat", "dar nebuvo")),
                "Šaltiniai: " + (", ".join(enabled) or "neįjungti"),
            ]
            for source in enabled:
                health = self.db.get_meta(f"health:{source}", {})
                lines.append(f"• {source}: sėkminga patikra (UTC) {health.get('last_success', 'dar nebuvo')}")
                if health.get("last_error"):
                    lines.append("  ⚠️ " + health["last_error"][:160])
            lines.extend(
                [
                    "Facebook ir Vinted: tik rankinis importas.",
                    "Be pakankamų analogų pelno prognozė ir deal pranešimas neteikiami.",
                ]
            )
            return "\n".join(lines)
        if cmd in {"/pause", "/resume"}:
            self.db.set_meta("paused", cmd == "/pause")
            return "⏸️ Stebėjimas pristabdytas" if cmd == "/pause" else "▶️ Stebėjimas tęsiamas"
        if cmd == "/list":
            return "\n".join(
                f"{p.id}: {p.name} · {euro(p.min_price_cents)}–{euro(p.max_price_cents)} · "
                f"{', '.join(p.cities) or 'visos vietos'}"
                for p in self.db.profiles()
            )
        if cmd == "/add":
            p = Profile.model_validate_json(rest)
            if any(existing.id == p.id for existing in self.db.profiles()):
                raise ValueError("Toks profilio ID jau yra; naudokite /filter")
            self.db.put_profile(p)
            return f"Profilis {p.id} sukurtas. Pirmas rinkimas užpildys bazę be pranešimų."
        if cmd == "/filter":
            profile_id, field, raw = rest.split(" ", 2)
            existing = next((p for p in self.db.profiles() if p.id == profile_id), None)
            if existing is None:
                raise ValueError("Profilis nerastas")
            if field not in Profile.model_fields or field == "id":
                raise ValueError("Neleidžiamas laukas")
            p = Profile.model_validate({**existing.model_dump(), field: json.loads(raw)})
            self.db.put_profile(p)
            return "Filtras atnaujintas. Bus saugiai užpildyta naujo profilio bazė."
        if cmd in {"/buy", "/sell", "/cost"}:
            raw_id, amount = rest.split(" ", 1)
            key = {"/buy": "buy", "/sell": "sell", "/cost": "costs"}[cmd]
            self.db.record_trade(int(raw_id), **{key: cents(amount)})
            return "Faktinė suma įrašyta"
        if cmd == "/info":
            raw_id, raw_json = rest.split(" ", 1)
            return self.update_info(int(raw_id), json.loads(raw_json))
        if cmd == "/check":
            listing_id = int(rest)
            self.engine.reevaluate(listing_id)
            record = self.db.get(listing_id)
            a = record.get("assessment") or {}
            return caption(record) + "\n\n" + "\n".join(a.get("questions", []))
        if cmd in {"/stats", "/profit"}:
            days = int(rest) if rest.strip() else None
            s = self.db.stats(days)
            return (
                f"📊 Skelbimų: {s['listings']}\nNupirkta: {s['bought']} · parduota: {s['sold']}\n"
                f"Realizuotas pelnas prieš mokesčius: {euro(s['profit_cents'])}\n"
                f"ROI: {s['roi_pct'] if s['roi_pct'] is not None else 'nežinomas'} %\n"
                f"Neparduotų atsargų kaštai: {euro(s['inventory_cents'])}\nLaukia pranešimų: {s['pending']}"
            )
        return HELP

    def update_info(self, listing_id: int, answers: dict) -> str:
        allowed = {
            "description",
            "condition",
            "comparison_key",
            "variant",
            "year",
            "mileage",
            "vin",
            "brand",
            "model",
            "fuel",
            "gearbox",
            "details_complete",
            "location",
        }
        if not isinstance(answers, dict) or set(answers) - allowed:
            raise ValueError("Neleidžiami papildymo laukai")
        record = self.db.get(listing_id)
        if not record:
            raise ValueError("Skelbimas nerastas")
        data = {**record["listing"], **answers}
        previous = data.get("metadata", {}).get("manual_answers", {})
        data["metadata"] = {**data.get("metadata", {}), "manual_answers": {**previous, **answers}}
        self.db.store(Listing.model_validate(data))
        self.engine.reevaluate(listing_id)
        return caption(self.db.get(listing_id))
