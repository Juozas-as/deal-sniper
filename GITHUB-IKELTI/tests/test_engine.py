import json

from conftest import phone, seed_market

from sniper.engine import Engine
from sniper.transport import Deferred


def test_baseline_silent_then_new_deal_deduplicated(db, profile, settings):
    seed_market(db)
    engine = Engine(db, settings)
    db.store(phone("initial"), {"profile": profile.id, "baseline": True})
    engine.process_pending()
    assert db.stats()["pending"] == 0
    db.store(phone("new"), {"profile": profile.id, "baseline": False})
    engine.process_pending()
    db.store(phone("new"), {"profile": profile.id, "baseline": False})
    engine.process_pending()
    assert db.stats()["pending"] == 1


def test_processing_survives_restart_and_manual_answers_survive_refresh(db, profile, settings):
    seed_market(db)
    listing_id = db.store(phone("pending"), {"profile": profile.id, "baseline": False})[0]
    Engine(db, settings).process_pending()
    assert db.stats()["pending"] == 1
    item = phone(
        "pending", metadata={"manual_answers": {"location": "Kretingos r."}}, location="Kretingos r."
    )
    db.store(item)
    db.store(phone("pending", location="Vilnius"))
    assert db.get(listing_id)["listing"]["location"] == "Kretingos r."


def test_price_watch_sends_drop_even_without_market_data(db, profile, settings):
    engine = Engine(db, settings)
    listing_id = db.store(phone())[0]
    db.action(listing_id, "watch")
    db.store(phone(price=9000), {"profile": profile.id, "baseline": False})
    engine.process_pending()
    with db.connect() as c:
        row = c.execute("SELECT payload FROM outbox").fetchone()
    assert json.loads(row[0])["reason"] == "price_drop"


async def test_failed_or_rate_limited_run_does_not_finish_baseline(db, profile, settings):
    profile.sources = ["skelbiu"]
    profile.search_urls = {"skelbiu": ["https://www.skelbiu.lt/paieska/iphone/"]}
    settings.profiles = [profile]
    engine = Engine(db, settings)

    async def get(*args):
        raise Deferred("not due")

    engine.transport.get = get
    await engine.scan_source("skelbiu", [profile])
    assert db.get_meta(engine.baseline_key(profile, "skelbiu")) is None
    assert not db.get_meta("health:skelbiu")
    await engine.transport.close()


def test_trade_accounting_and_roi(db):
    listing_id = db.store(phone())[0]
    db.record_trade(listing_id, buy=10000)
    db.record_trade(listing_id, costs=5000)
    db.record_trade(listing_id, sell=20000)
    s = db.stats(7)
    assert s["profit_cents"] == 5000
    assert s["roi_pct"] == 33.3
    assert s["inventory_cents"] == 0


def test_search_snippet_never_erases_fetched_detail(db):
    listing_id = db.store(phone(description="Full description", details_complete=True))[0]
    db.store(phone(description="Truncated...", details_complete=False, price=9000))
    row = db.get(listing_id)
    assert row["listing"]["description"] == "Full description"
    assert row["listing"]["details_complete"]
    assert row["price"] == 9000


def test_seller_history_counts_observed_reductions(db):
    from sniper.models import Seller

    item = phone(seller=Seller(id="seller-1"))
    db.store(item)
    db.store(item.model_copy(update={"price_cents": 9000}))
    db.store(phone("second", seller=Seller(id="seller-1")))
    result = db.seller_history(item)
    assert result["observed_listings"] == 2
    assert result["price_reductions"] == 1


def test_detail_success_cannot_mask_repeated_broken_search(db, profile, settings):
    engine = Engine(db, settings)
    for _ in range(3):
        engine.failure(profile.id, "skelbiu", RuntimeError("layout"), "search")
        engine.success(profile.id, "skelbiu", 1, "detail")
    assert db.get_meta("health:skelbiu:search")["alerted"]
    assert db.stats()["pending"] == 1
    engine.success(profile.id, "skelbiu", 10, "search")
    assert db.stats()["pending"] == 2  # one failure notice, one recovery
