from __future__ import annotations

import hashlib
from statistics import median

from .config import Settings
from .db import Database
from .models import Assessment, Listing, Profile, euro, norm


def identity(item: Listing) -> str:
    """Deterministic cross-source identity, with conservative image/VIN evidence."""
    if item.vin:
        return "vin:" + item.vin.upper()
    # Exact shared photo URL is evidence only; pHash can be added without changing schema.
    if item.images:
        return "photo:" + hashlib.sha256(item.images[0].encode()).hexdigest()
    return f"source:{item.source}:{item.source_id}"


def duplicate_candidates(db: Database, item: Listing) -> list[dict]:
    found = []
    for row in db.listings(1000):
        other = Listing.model_validate(row["listing"])
        if (other.source, other.source_id) == (item.source, item.source_id):
            continue
        if item.vin and other.vin == item.vin:
            found.append({"id": row["id"], "confidence": "high", "reason": "tas pats VIN"})
        elif set(item.images) & set(other.images):
            found.append({"id": row["id"], "confidence": "medium", "reason": "ta pati nuotraukos nuoroda"})
        elif (
            item.category == "cars"
            and item.brand
            and item.model
            and (item.brand, item.model, item.year, item.mileage, item.price_cents)
            == (other.brand, other.model, other.year, other.mileage, other.price_cents)
            and item.mileage
        ):
            found.append(
                {"id": row["id"], "confidence": "low", "reason": "sutampa parametrai; reikia patvirtinti"}
            )
    return found


def repair_estimate(item: Listing, catalog: dict) -> tuple[int, int, list[str]]:
    text = norm(item.title + " " + item.description)
    rules = {
        "battery": ["keisti bater", "baterijos defekt", "silpna bater", "akumuliatoriaus defekt"],
        "screen": ["keisti ekran", "suskiles ekran", "suduzes ekran", "ekrano defekt"],
        "controller_drift": ["drift", "pultelio defekt"],
        "hdmi": ["hdmi defekt", "hdmi lizdo defekt"],
    }
    low, high, names = 0, 0, []
    for name, phrases in rules.items():
        if any(phrase in text for phrase in phrases):
            bounds = catalog.get(item.category, {}).get(name)
            if bounds and len(bounds) == 4:
                low += bounds[0] + bounds[2]
                high += bounds[1] + bounds[3]
                names.append(name)
    return low, high, names


def assess(db: Database, item: Listing, profile: Profile, settings: Settings) -> Assessment:
    result = Assessment(status="insufficient")
    text = norm(item.title + " " + item.description)
    if item.condition == "parts":
        result.status = "rejected"
        result.risks.append("Dalims, neveikiantis arba galimas kritinis defektas")
        return result
    if item.seller.account_age_days is not None and item.seller.account_age_days < 30:
        result.risks.append("Pardavėjo paskyra jaunesnė nei 30 dienų")
    if any(w in text for w in ["avansas", "depozitas", "tik pavedimu", "tik siuntimas", "whatsapp only"]):
        result.risks.append("Patikrinkite prašomą apmokėjimą ir galimybę apžiūrėti")
    if any(w in text for w in ["skubiai", "isvykstu", "greitai parduodu"]):
        result.reasons.append("Pardavėjas mini skubą; tai savaime nepatvirtina vertės")
    if item.condition == "unknown":
        result.questions.append("Ar visos funkcijos veikia? Kokie žinomi defektai ir remonto istorija?")
    if not item.details_complete:
        result.questions.append("Reikia viso aprašymo ir komplektacijos patvirtinimo")
    if not item.comparison_key:
        result.questions.append("Patikslinkite tikslų modelį ir variantą rinkos palyginimui")
    if item.category == "phones":
        result.questions.append("Patikrinkite paskyros užraktą, IMEI, bateriją, ekraną ir biometriką")
    if item.category == "cars":
        if not item.vin:
            result.questions.append("Paprašykite VIN, techninės apžiūros ir aptarnavimo istorijos")
        if item.mileage is None:
            result.questions.append("Kokia tikra deklaruojama rida?")
        if item.year and item.mileage is not None:
            from datetime import date

            age = max(1, date.today().year - item.year)
            if item.mileage / age < 3000 or item.mileage / age > 70000:
                result.risks.append("Neįprasta vidutinė metinė rida; patikrinkite istoriją")
        result.questions.append("Prieš pirkimą reikalinga nepriklausoma diagnostika ir dokumentų patikra")
    low_repair, high_repair, repairs = repair_estimate(item, settings.repair_catalog)
    result.repair_low_cents, result.repair_high_cents = low_repair, high_repair
    if repairs:
        result.reasons.append("Remonto intervalas yra konfigūracijos prielaida: " + ", ".join(repairs))
        result.questions.append("Patvirtinkite detalių ir darbo kainą konkrečiam modeliui su meistru")
    elif item.condition == "repairable":
        result.risks.append("Defekto remonto sąmata nežinoma")
    rows = db.comparables(item, settings.history_days)
    unique = {}
    own_identity = identity(item)
    for row in rows:
        comp = Listing.model_validate(row["listing"])
        if comp.condition not in {"working", "cosmetic"} or not comp.details_complete:
            continue
        key = identity(comp)
        if key == own_identity:
            continue
        unique.setdefault(key, row)
    rows = list(unique.values())
    result.sample_count = len(rows)
    result.comparable_ids = [r["id"] for r in rows]
    if len(rows) < settings.min_comparables:
        result.reasons.append(f"Patikimų analogų {len(rows)}; reikia bent {settings.min_comparables}")
        result.negotiation_text = (
            "Sveiki! Ar dar turite? Gal galite patikslinti būklę, defektus ir komplektaciją?"
        )
        return result
    prices = [r["price"] for r in rows]
    center = int(median(prices))
    deviation = median([abs(p - center) for p in prices])
    # MAD=0: retain a bounded band, preventing an extreme cheap ad from changing the baseline.
    filtered = [r for r in rows if abs(r["price"] - center) <= max(3 * deviation, center * 0.15)]
    if len(filtered) < settings.min_comparables:
        result.reasons.append("Po išskirčių filtravimo nepakanka analogų")
        return result
    center = int(median([r["price"] for r in filtered]))
    result.sample_count = len(filtered)
    result.comparable_ids = [r["id"] for r in filtered]
    result.market_cents = center
    result.resale_low_cents = int(center * settings.quick_sale_factor)
    result.resale_high_cents = int(center * settings.normal_sale_factor)
    result.discount_pct = round((center - item.price_cents) / center * 100, 1)
    costs = settings.costs
    base = costs.travel_cents + costs.shipping_cents + costs.time_cents + costs.risk_reserve_cents
    if item.category == "cars":
        base += costs.cars_inspection_cents + costs.cars_reserve_cents
    buy_fee = round(item.price_cents * costs.buy_fee_pct / 100)
    low_fee = round(result.resale_low_cents * costs.sell_fee_pct / 100)
    high_fee = round(result.resale_high_cents * costs.sell_fee_pct / 100)
    result.other_costs_cents = base + buy_fee + low_fee
    result.profit_low_cents = (
        result.resale_low_cents - item.price_cents - base - buy_fee - low_fee - high_repair
    )
    result.profit_high_cents = (
        result.resale_high_cents - item.price_cents - base - buy_fee - high_fee - low_repair
    )
    result.max_buy_cents = max(
        0,
        int(
            (result.resale_low_cents - base - low_fee - high_repair - profile.min_profit_cents)
            / (1 + costs.buy_fee_pct / 100)
        ),
    )
    spread = (max(r["price"] for r in filtered) - min(r["price"] for r in filtered)) / center
    result.confidence = (
        "vidutinis – prašomos, ne sandorių kainos" if spread < 0.35 else "žemas – plati kainų sklaida"
    )
    result.reasons.append(
        "Pardavimo per 1–2 dienas tikimybė dar neišmatuota; greito pardavimo kaina yra prielaida"
    )
    if result.discount_pct > 60:
        result.risks.append("Kaina neįprastai žema – papildoma būklės ir autentiškumo patikra")
    result.score = max(
        0,
        min(
            100,
            round(
                result.discount_pct * 0.8
                + min(30, result.profit_low_cents / 1000)
                + min(20, len(filtered))
                - len(result.risks) * 12
            ),
        ),
    )
    critical_missing = (
        not item.details_complete
        or item.condition == "unknown"
        or item.condition == "repairable"
        or (item.category == "cars" and not item.vin)
    )
    if result.profit_low_cents >= profile.min_profit_cents and result.score >= profile.min_score:
        result.status = "questions" if critical_missing or result.risks else "deal"
    else:
        result.status = "rejected"
    opening = min(item.price_cents, result.max_buy_cents, int(item.price_cents * 0.9))
    result.negotiation_text = (
        f"Sveiki! Ar skelbimas dar aktualus? Jei būklė atitinka aprašymą ir patikrinus "
        f"viskas gerai, ar svarstytumėte {euro(opening)} pasiūlymą? Kada būtų galima apžiūrėti?"
    )
    return result
