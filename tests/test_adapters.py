from pathlib import Path

import pytest
from conftest import phone

from sniper.adapters import ADAPTERS
from sniper.adapters.base import StructureChanged, enrich
from sniper.models import Profile

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.mark.parametrize(
    "source,expected", [("skelbiu", 35000), ("autoplius", 499900), ("autogidas", 199900), ("ss", 144000)]
)
def test_real_sanitized_search_cards(source, expected):
    profile = Profile(
        id="p", name="p", category="phones" if source == "skelbiu" else "cars", sources=[source]
    )
    host = {"ss": "ss.com"}.get(source, source + ".lt")
    result = ADAPTERS[source].parse_search(
        (FIXTURES / f"{source}.html").read_text(encoding="utf-8"), f"https://{host}/", profile
    )
    assert result.complete
    assert result.items[0].price_cents == expected
    assert result.items[0].source_id
    if source == "autoplius":
        assert result.items[0].year == 2014
        assert result.items[0].mileage == 210000
    if source == "ss":
        assert result.items[0].mileage == 252000


def test_autosel_discovers_real_urls_without_inventing_prices(profile):
    result = ADAPTERS["autosel"].parse_search(
        (FIXTURES / "autosel.html").read_text(encoding="utf-8"), "https://autosel.lt/lt/automobiliai", profile
    )
    assert result.items == []
    assert len(result.discovered_urls) == 24
    assert all("/lt/listings/" in u for u in result.discovered_urls)


@pytest.mark.parametrize("source", ["skelbiu", "autoplius", "autogidas", "autosel", "ss"])
def test_structure_change_not_silently_reported_as_empty(source, profile):
    with pytest.raises(StructureChanged):
        ADAPTERS[source].parse_search("<html>New layout</html>", "https://example.com", profile)


@pytest.mark.parametrize("source", ["vinted", "facebook"])
def test_restricted_sources_import_only(source, profile):
    with pytest.raises(PermissionError):
        ADAPTERS[source].parse_search("", "", profile)


def test_phone_variants_do_not_mix():
    a = enrich(phone(title="iPhone 13 Pro 128GB", comparison_key=None))
    b = enrich(phone(title="iPhone 13 Pro Max 128GB", comparison_key=None))
    assert a.comparison_key != b.comparison_key
    assert enrich(phone(title="iPhone 13 Pro 128GB-1TB", comparison_key=None)).comparison_key is None


def test_negated_working_claim_does_not_confirm_condition():
    item = phone(description="Ne viskas veikia", condition="unknown")
    assert enrich(item).condition == "unknown"


def test_controller_models_and_console_bundles_do_not_mix():
    a = enrich(phone(category="playstation", title="Sony DualSense pultelis", comparison_key=None))
    b = enrich(phone(category="playstation", title="Sony DualSense Edge pultelis", comparison_key=None))
    assert a.comparison_key and a.comparison_key != b.comparison_key
    assert (
        enrich(phone(category="playstation", title="PS5 Slim komplektas", comparison_key=None)).comparison_key
        is None
    )
