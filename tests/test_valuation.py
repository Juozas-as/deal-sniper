from conftest import phone, seed_market

from sniper.models import Seller
from sniper.valuation import assess


def test_no_market_no_fabricated_profit(db, profile, settings):
    result = assess(db, phone(), profile, settings)
    assert result.status == "insufficient"
    assert result.profit_low_cents is None
    assert result.market_cents is None


def test_all_costs_and_conservative_resale_are_accounted_for(db, profile, settings):
    seed_market(db)
    settings.costs.buy_fee_pct = 10
    settings.costs.sell_fee_pct = 5
    settings.repair_catalog = {"phones": {"screen": [1000, 2000, 1000, 2000]}}
    result = assess(db, phone(description="Reikia keisti ekraną", condition="repairable"), profile, settings)
    assert result.market_cents == 30000
    assert result.resale_low_cents == 25500
    assert result.repair_high_cents == 4000
    assert result.profit_low_cents == 5225  # 25500 - 10000 - 4000 base - 1000 fee - 1275 fee - 4000 repair
    assert result.status == "questions"


def test_cross_portal_duplicates_do_not_inflate_market_sample(db, profile, settings):
    seed_market(db, images=["https://example.com/same-photo.jpg"])
    result = assess(db, phone(), profile, settings)
    assert result.sample_count == 1
    assert result.status == "insufficient"


def test_hidden_defects_and_payment_risk_downgrade_deal(db, profile, settings):
    seed_market(db)
    result = assess(
        db, phone(description="Tik pavedimu, avansas", seller=Seller(account_age_days=2)), profile, settings
    )
    assert result.risks
    assert result.status != "deal"


def test_parts_never_become_deal(db, profile, settings):
    seed_market(db)
    assert assess(db, phone(condition="parts"), profile, settings).status == "rejected"
