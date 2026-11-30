from conftest import phone, seed_market
from fastapi.testclient import TestClient

from sniper.web import create_app

TOKEN = "test-access-token-at-least-16-chars"


def test_dashboard_requires_auth_and_rejects_bad_profile(db, settings):
    with TestClient(create_app(db, settings, TOKEN, background=False)) as client:
        assert client.get("/").status_code == 200
        assert client.get("/health/live").status_code == 200
        assert client.get("/api/state").status_code == 401
        headers = {"Authorization": f"Bearer {TOKEN}"}
        assert client.get("/api/state", headers=headers).status_code == 200
        assert (
            client.post(
                "/api/sources", headers=headers, json={"enabled": ["facebook"], "access_reviewed": True}
            ).status_code
            == 422
        )
        assert client.post("/api/sources", headers=headers, json={"enabled": ["skelbiu"]}).status_code == 422
        response = client.post("/api/import", headers=headers, json={"listings": [phone().model_dump()]})
        assert response.status_code == 200
        listing_id = response.json()["ids"][0]
        result = client.post(
            f"/api/listings/{listing_id}/info",
            headers=headers,
            json={"condition": "working", "details_complete": True},
        )
        assert result.status_code == 200
        assert (
            client.post(f"/api/listings/{listing_id}/trade", headers=headers, json={"buy": -1}).status_code
            == 422
        )


def test_bot_owner_and_chat_are_both_required(db, settings, monkeypatch):
    monkeypatch.setenv("TELEGRAM_USER_ID", "42")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "42")
    app = create_app(db, settings, TOKEN, background=False)
    bot = app.state.telegram
    assert bot.authorized({"id": 42}, {"id": 42, "type": "private"})
    assert not bot.authorized({"id": 99}, {"id": 42, "type": "private"})
    assert not bot.authorized({"id": 42}, {"id": 42, "type": "group"})
    assert not bot.authorized({"id": 42}, {"id": 99, "type": "private"})


def test_bot_filters_and_explicit_purchase_amount(db, settings):
    with TestClient(create_app(db, settings, TOKEN, background=False)) as client:
        bot = client.app.state.telegram
        bot.command('/filter phones cities ["Vilnius","Kaunas","Kretingos rajonas"]')
        bot.command("/filter phones max_price_cents null")
        assert len(db.profiles()[0].cities) == 3
        assert db.profiles()[0].max_price_cents is None
        listing_id = db.store(phone())[0]
        assert "/buy" in bot.callback(f"buy:{listing_id}")
        assert db.stats()["bought"] == 0
        bot.command(f"/buy {listing_id} 100")
        assert db.stats()["bought"] == 1


def test_status_distinguishes_cloud_and_disabled_sources(db, settings, monkeypatch):
    with TestClient(create_app(db, settings, TOKEN, background=False)) as client:
        bot = client.app.state.telegram
        assert "neįjungti" in bot.command("/status")
        db.set_meta("enabled_sources", ["ss"])
        db.set_meta("health:ss", {"last_success": "2026-12-01T10:00:00+00:00"})
        monkeypatch.setenv("GITHUB_ACTIONS", "true")
        status = bot.command("/status")
        assert "GitHub Actions" in status
        assert "2026-12-01T10:00:00+00:00" in status
        assert "TELEGRAM_BOT_TOKEN" not in status


async def test_queued_deal_rechecks_current_filters(db, settings):
    seed_market(db)
    app = create_app(db, settings, TOKEN, background=False)
    bot = app.state.telegram
    listing_id = db.store(phone())[0]
    payload = {"profile_id": "phones", "price_cents": 10000, "reason": "deal"}
    assert bot.deal_still_eligible(db.get(listing_id), payload)
    bot.command("/filter phones max_price_cents 9000")
    assert not bot.deal_still_eligible(db.get(listing_id), payload)
    await bot.close()
    await app.state.engine.transport.close()


async def test_expired_callback_does_not_block_future_commands(db, settings, monkeypatch):
    monkeypatch.setenv("TELEGRAM_USER_ID", "42")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "42")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test")
    app = create_app(db, settings, TOKEN, background=False)
    bot = app.state.telegram
    listing_id = db.store(phone())[0]

    async def api(method, payload):
        if method == "getUpdates":
            return [
                {
                    "update_id": 17,
                    "callback_query": {
                        "id": "old",
                        "from": {"id": 42},
                        "message": {"chat": {"id": 42, "type": "private"}},
                        "data": f"save:{listing_id}",
                    },
                }
            ]
        if method == "answerCallbackQuery":
            error = RuntimeError("Expired callback")
            error.code = 400
            raise error
        return {}

    bot.api = api
    await bot.poll()
    assert db.get(listing_id)["saved"]
    assert db.get_meta("telegram_offset") == 18
    await bot.close()
    await app.state.engine.transport.close()
