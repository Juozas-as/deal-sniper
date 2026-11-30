import pytest
from conftest import phone
from pydantic import ValidationError

from sniper.models import Profile, cents, location_matches, valid_source_url


@pytest.mark.parametrize(
    "value,expected",
    [
        ("1 440 €", 144000),
        ("1,440 €", 144000),
        ("1.440,50 EUR", 144050),
        ("149,99 €", 14999),
        ("1,440.50", 144050),
        ("100", 10000),
    ],
)
def test_euro_price_parsing(value, expected):
    assert cents(value) == expected


@pytest.mark.parametrize("value", ["20 €/mėn.", "nuo 100 €", "NaN", "-1", "$100", "inf"])
def test_unsafe_prices_never_become_purchase_prices(value):
    with pytest.raises(ValueError):
        cents(value)


def test_unlimited_filters_and_many_cities(profile):
    profile.cities = [f"Miestas {i}" for i in range(150)] + ["Mažeikių rajonas"]
    assert profile.matches(phone(location="Mažeikių r."))
    profile.max_price_cents = 9999
    assert not profile.matches(phone(location="Mažeikių r."))
    profile.cities, profile.max_price_cents = [], None
    assert profile.matches(phone(price=100000000))
    assert not location_matches("Vilnius", "Vilniaus r.")


def test_invalid_ranges_and_source_urls():
    with pytest.raises(ValidationError):
        Profile(id="x", name="x", category="cars", min_price_cents=500, max_price_cents=100)
    assert not valid_source_url("skelbiu", "https://skelbiu.lt.attacker.com/foo")
    assert not valid_source_url("skelbiu", "https://user@skelbiu.lt/foo")
    assert not valid_source_url("skelbiu", "http://skelbiu.lt/foo")
    assert not valid_source_url("skelbiu", "https://127.0.0.1/foo")
