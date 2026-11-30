import pytest

from sniper.config import Settings
from sniper.db import Database
from sniper.models import Listing, Profile


@pytest.fixture
def db(tmp_path):
    return Database(str(tmp_path / "test.db"))


@pytest.fixture
def profile():
    return Profile(
        id="phones", name="Telefonai", category="phones", sources=["manual", "skelbiu"], min_score=0
    )


@pytest.fixture
def settings(profile):
    return Settings(profiles=[profile])


def phone(source_id="candidate", price=10000, **kwargs):
    data = {
        "source": "manual",
        "source_id": source_id,
        "category": "phones",
        "title": "iPhone 13 128GB",
        "price_cents": price,
        "url": f"https://example.com/{source_id}",
        "comparison_key": "phone:13:128",
        "description": "Viskas veikia",
        "condition": "working",
        "details_complete": True,
    }
    return Listing(**{**data, **kwargs})


def seed_market(db, count=8, **kwargs):
    return [db.store(phone(f"market-{i}", 30000, **kwargs))[0] for i in range(count)]
