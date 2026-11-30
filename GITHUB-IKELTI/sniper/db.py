from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from pathlib import Path

from .models import Assessment, Listing, Profile, now

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS profiles(id TEXT PRIMARY KEY, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS listings(
 id INTEGER PRIMARY KEY, source TEXT NOT NULL, source_id TEXT NOT NULL,
 category TEXT NOT NULL, comparison_key TEXT, vin TEXT, seller_id TEXT,
 price INTEGER NOT NULL, body TEXT NOT NULL, assessment TEXT,
 first_seen TEXT NOT NULL, last_seen TEXT NOT NULL, saved INTEGER NOT NULL DEFAULT 0,
 watched INTEGER NOT NULL DEFAULT 0, UNIQUE(source,source_id)
);
CREATE INDEX IF NOT EXISTS listings_compare ON listings(category,comparison_key,last_seen);
CREATE TABLE IF NOT EXISTS observations(
 id INTEGER PRIMARY KEY, listing_id INTEGER NOT NULL REFERENCES listings(id),
 observed_at TEXT NOT NULL, price INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS observations_listing ON observations(listing_id,observed_at);
CREATE TABLE IF NOT EXISTS blocked_sellers(source TEXT, seller_id TEXT, PRIMARY KEY(source,seller_id));
CREATE TABLE IF NOT EXISTS outbox(
 id INTEGER PRIMARY KEY, event_key TEXT NOT NULL UNIQUE, kind TEXT NOT NULL,
 payload TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending', attempts INTEGER NOT NULL DEFAULT 0,
 next_attempt TEXT NOT NULL, created_at TEXT NOT NULL, sent_at TEXT
);
CREATE TABLE IF NOT EXISTS runs(
 id INTEGER PRIMARY KEY, profile_id TEXT, source TEXT, status TEXT, count INTEGER,
 message TEXT, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trades(
 id INTEGER PRIMARY KEY, listing_id INTEGER NOT NULL UNIQUE REFERENCES listings(id),
 buy_cents INTEGER NOT NULL, costs_cents INTEGER NOT NULL DEFAULT 0,
 sell_cents INTEGER, bought_at TEXT NOT NULL, sold_at TEXT
);
CREATE TABLE IF NOT EXISTS cache(url TEXT PRIMARY KEY, body TEXT, etag TEXT, modified TEXT, fetched_at TEXT);
CREATE TABLE IF NOT EXISTS processing(
 id INTEGER PRIMARY KEY, listing_id INTEGER NOT NULL REFERENCES listings(id),
 context TEXT NOT NULL, created_at TEXT NOT NULL
);
"""


class Database:
    def __init__(self, path: str):
        self.path = path
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.executescript(SCHEMA)
            conn.execute("INSERT OR IGNORE INTO meta VALUES('schema_version','1')")

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path, timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def get_meta(self, key: str, default=None):
        with self.connect() as c:
            row = c.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def set_meta(self, key: str, value) -> None:
        with self.connect() as c:
            c.execute("INSERT OR REPLACE INTO meta VALUES(?,?)", (key, json.dumps(value, ensure_ascii=False)))

    def profiles(self) -> list[Profile]:
        with self.connect() as c:
            return [
                Profile.model_validate_json(r[0]) for r in c.execute("SELECT body FROM profiles ORDER BY id")
            ]

    def put_profile(self, p: Profile) -> None:
        with self.connect() as c:
            c.execute("INSERT OR REPLACE INTO profiles VALUES(?,?)", (p.id, p.model_dump_json()))

    def enqueue(self, key: str, kind: str, payload: dict, conn=None) -> None:
        args = (key, kind, json.dumps(payload, ensure_ascii=False), now(), now())
        sql = "INSERT OR IGNORE INTO outbox(event_key,kind,payload,next_attempt,created_at) VALUES(?,?,?,?,?)"
        if conn is not None:
            conn.execute(sql, args)
        else:
            with self.connect() as c:
                c.execute(sql, args)

    def store(self, item: Listing, context: dict | None = None) -> tuple[int, bool, int | None]:
        """Store current state and price history atomically; preserve manual answers."""
        with self.connect() as c:
            old = c.execute(
                "SELECT * FROM listings WHERE source=? AND source_id=?", (item.source, item.source_id)
            ).fetchone()
            old_price = old["price"] if old else None
            if old:
                previous = Listing.model_validate_json(old["body"])
                if previous.details_complete and not item.details_complete:
                    # A search snippet must never erase a previously fetched full description.
                    update = {k: getattr(item, k) for k in ("price_cents", "title", "url", "observed_at")}
                    for field in (
                        "images",
                        "location",
                        "brand",
                        "model",
                        "year",
                        "mileage",
                        "fuel",
                        "gearbox",
                    ):
                        if getattr(item, field):
                            update[field] = getattr(item, field)
                    update["metadata"] = {**previous.metadata, **item.metadata}
                    item = Listing.model_validate({**previous.model_dump(), **update})
                answers = previous.metadata.get("manual_answers", {})
                if answers:
                    item = item.model_copy(update=answers)
                    item.metadata = {**item.metadata, "manual_answers": answers}
                c.execute(
                    "UPDATE listings SET price=?,body=?,comparison_key=?,vin=?,seller_id=?,last_seen=? WHERE id=?",
                    (
                        item.price_cents,
                        item.model_dump_json(),
                        item.comparison_key,
                        item.vin,
                        item.seller.id,
                        now(),
                        old["id"],
                    ),
                )
                listing_id = old["id"]
            else:
                cursor = c.execute(
                    """INSERT INTO listings(source,source_id,category,comparison_key,vin,
                    seller_id,price,body,first_seen,last_seen) VALUES(?,?,?,?,?,?,?,?,?,?)""",
                    (
                        item.source,
                        item.source_id,
                        item.category,
                        item.comparison_key,
                        item.vin,
                        item.seller.id,
                        item.price_cents,
                        item.model_dump_json(),
                        now(),
                        now(),
                    ),
                )
                listing_id = cursor.lastrowid
            if old_price != item.price_cents:
                c.execute(
                    "INSERT INTO observations(listing_id,observed_at,price) VALUES(?,?,?)",
                    (listing_id, now(), item.price_cents),
                )
            if context is not None:
                context = {**context, "new": old is None, "old_price": old_price}
                c.execute(
                    "INSERT INTO processing(listing_id,context,created_at) VALUES(?,?,?)",
                    (listing_id, json.dumps(context), now()),
                )
        return listing_id, old is None, old_price

    def get(self, listing_id: int) -> dict | None:
        with self.connect() as c:
            row = c.execute("SELECT * FROM listings WHERE id=?", (listing_id,)).fetchone()
        return self.decode(row) if row else None

    @staticmethod
    def decode(row) -> dict:
        result = dict(row)
        result["listing"] = json.loads(result.pop("body"))
        result["assessment"] = json.loads(result["assessment"]) if result["assessment"] else None
        return result

    def listings(self, limit: int = 200) -> list[dict]:
        with self.connect() as c:
            return [
                self.decode(r)
                for r in c.execute("SELECT * FROM listings ORDER BY last_seen DESC LIMIT ?", (limit,))
            ]

    def price_history(self, listing_id: int) -> list[dict]:
        with self.connect() as c:
            return [
                dict(r)
                for r in c.execute(
                    "SELECT observed_at,price FROM observations WHERE listing_id=? ORDER BY id", (listing_id,)
                )
            ]

    def comparables(self, item: Listing, days: int) -> list[dict]:
        if not item.comparison_key:
            return []
        since = (datetime.now(UTC) - timedelta(days=days)).isoformat()
        with self.connect() as c:
            rows = c.execute(
                """SELECT * FROM listings WHERE category=? AND comparison_key=? AND last_seen>=?
                AND NOT(source=? AND source_id=?) ORDER BY last_seen DESC LIMIT 1000""",
                (item.category, item.comparison_key, since, item.source, item.source_id),
            ).fetchall()
        return [self.decode(r) for r in rows]

    def blocked(self, item: Listing) -> bool:
        if not item.seller.id:
            return False
        with self.connect() as c:
            return (
                c.execute(
                    "SELECT 1 FROM blocked_sellers WHERE source=? AND seller_id=?",
                    (item.source, item.seller.id),
                ).fetchone()
                is not None
            )

    def save_assessment(self, listing_id: int, assessment: Assessment) -> None:
        with self.connect() as c:
            c.execute(
                "UPDATE listings SET assessment=? WHERE id=?", (assessment.model_dump_json(), listing_id)
            )

    def seller_history(self, item: Listing) -> dict | None:
        if not item.seller.id:
            return None
        with self.connect() as c:
            listings = c.execute(
                """SELECT id,first_seen,last_seen FROM listings
                WHERE source=? AND seller_id=?""",
                (item.source, item.seller.id),
            ).fetchall()
            reductions = 0
            for listing in listings:
                prices = [
                    r[0]
                    for r in c.execute(
                        "SELECT price FROM observations WHERE listing_id=? ORDER BY id", (listing["id"],)
                    )
                ]
                reductions += sum(b < a for a, b in pairwise(prices))
        return {
            "observed_listings": len(listings),
            "price_reductions": reductions,
            "first_seen": min((r["first_seen"] for r in listings), default=None),
            "note": "Tik mūsų stebėta istorija; ne visa pardavėjo veikla ir ne prekybininko statuso įrodymas",
        }

    def action(self, listing_id: int, action: str) -> str:
        record = self.get(listing_id)
        if not record:
            raise ValueError("Skelbimas nerastas")
        with self.connect() as c:
            if action in {"save", "watch"}:
                field = "saved" if action == "save" else "watched"
                c.execute(f"UPDATE listings SET {field}=1 WHERE id=?", (listing_id,))
                return "Išsaugota" if action == "save" else "Kaina stebima"
            if action == "ignore":
                seller = record["listing"]["seller"]["id"]
                if not seller:
                    return "Pardavėjo ID nežinomas – ignoruoti jo patikimai negalima"
                c.execute("INSERT OR IGNORE INTO blocked_sellers VALUES(?,?)", (record["source"], seller))
                return "Pardavėjas ignoruojamas"
        raise ValueError("Nežinomas veiksmas")

    def record_trade(
        self, listing_id: int, buy: int | None = None, sell: int | None = None, costs: int | None = None
    ) -> None:
        if not self.get(listing_id):
            raise ValueError("Skelbimas nerastas")
        if any(v is not None and v < 0 for v in (buy, sell, costs)):
            raise ValueError("Suma negali būti neigiama")
        with self.connect() as c:
            if buy is not None:
                c.execute(
                    "INSERT OR IGNORE INTO trades(listing_id,buy_cents,bought_at) VALUES(?,?,?)",
                    (listing_id, buy, now()),
                )
            if (sell is not None or costs is not None) and not c.execute(
                "SELECT 1 FROM trades WHERE listing_id=?", (listing_id,)
            ).fetchone():
                raise ValueError("Pirmiausia įrašykite pirkimą")
            if sell is not None:
                c.execute(
                    "UPDATE trades SET sell_cents=?,sold_at=? WHERE listing_id=?", (sell, now(), listing_id)
                )
            if costs is not None:
                c.execute("UPDATE trades SET costs_cents=? WHERE listing_id=?", (costs, listing_id))

    def stats(self, days: int | None = None) -> dict:
        with self.connect() as c:
            total = c.execute("SELECT count(*) FROM listings").fetchone()[0]
            trades = [dict(r) for r in c.execute("SELECT * FROM trades")]
            runs = [dict(r) for r in c.execute("SELECT * FROM runs ORDER BY id DESC LIMIT 30")]
            pending = c.execute("SELECT count(*) FROM outbox WHERE status='pending'").fetchone()[0]
        cutoff = (datetime.now(UTC) - timedelta(days=days)).isoformat() if days else ""
        sold = [t for t in trades if t["sold_at"] and t["sold_at"] >= cutoff]
        profit = sum(t["sell_cents"] - t["buy_cents"] - t["costs_cents"] for t in sold)
        invested = sum(t["buy_cents"] + t["costs_cents"] for t in sold)
        return {
            "listings": total,
            "bought": len(trades),
            "sold": len(sold),
            "profit_cents": profit,
            "roi_pct": round(profit / invested * 100, 1) if invested else None,
            "pending": pending,
            "runs": runs,
            "inventory_cents": sum(t["buy_cents"] + t["costs_cents"] for t in trades if not t["sold_at"]),
        }

    def run_log(self, profile: str, source: str, status: str, count: int, message: str = "") -> None:
        with self.connect() as c:
            c.execute(
                "INSERT INTO runs(profile_id,source,status,count,message,created_at) VALUES(?,?,?,?,?,?)",
                (profile, source, status, count, message[:500], now()),
            )
            c.execute("DELETE FROM runs WHERE id < (SELECT coalesce(max(id),0)-1000 FROM runs)")

    def backup(self, destination: str) -> None:
        Path(destination).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as source, closing(sqlite3.connect(destination)) as target:
            source.backup(target)
