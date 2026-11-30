from __future__ import annotations

import re
import unicodedata
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, Field, model_validator

Category = Literal["phones", "playstation", "cars"]
SOURCES = {"skelbiu", "autoplius", "autogidas", "autosel", "ss", "vinted", "facebook", "manual"}
DOMAINS = {
    "skelbiu": "skelbiu.lt",
    "autoplius": "autoplius.lt",
    "autogidas": "autogidas.lt",
    "autosel": "autosel.lt",
    "ss": "ss.com",
    "vinted": "vinted.lt",
    "facebook": "facebook.com",
}


def now() -> str:
    return datetime.now(UTC).isoformat()


def norm(value: str) -> str:
    text = unicodedata.normalize("NFKD", value.casefold())
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).split())


def cents(value: str | float | Decimal) -> int:
    """Parse an EUR amount; never guess a monthly payment or unknown currency."""
    raw = str(value).replace("\xa0", " ").replace("\u202f", " ").strip()
    if re.search(r"(?i)(/m[eė]n|/mo|m[eė]nes|per month|USD|GBP|£|\$|nuo|from)", raw):
        raise ValueError("Ne vienkartinė EUR kaina")
    raw = re.sub(r"(?i)EUR|€", "", raw).replace(" ", "")
    if "," in raw and "." in raw:
        raw = (
            raw.replace(".", "").replace(",", ".")
            if raw.rfind(",") > raw.rfind(".")
            else raw.replace(",", "")
        )
    elif re.fullmatch(r"\d{1,3}([.,]\d{3})+", raw):
        raw = raw.replace(",", "").replace(".", "")
    else:
        raw = raw.replace(",", ".")
    try:
        result = Decimal(raw)
    except InvalidOperation as exc:
        raise ValueError("Neatpažinta kaina") from exc
    if not result.is_finite() or result < 0:
        raise ValueError("Netinkama kaina")
    return int((result * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def euro(amount: int | None) -> str:
    return "nežinoma" if amount is None else f"{amount / 100:.2f} €"


def valid_source_url(source: str, url: str) -> bool:
    parsed = urlparse(url)
    domain = DOMAINS.get(source)
    host = (parsed.hostname or "").lower()
    return bool(
        domain
        and parsed.scheme == "https"
        and not parsed.username
        and parsed.port in (None, 443)
        and (host == domain or host.endswith("." + domain))
    )


class Seller(BaseModel):
    id: str | None = None
    name: str | None = None
    account_age_days: int | None = Field(default=None, ge=0)
    declared_type: str | None = None


class Listing(BaseModel):
    source: str
    source_id: str = Field(min_length=1, max_length=180)
    category: Category
    title: str = Field(min_length=2, max_length=1000)
    price_cents: int = Field(gt=0, le=100_000_000_00)
    currency: Literal["EUR"] = "EUR"
    url: str
    images: list[str] = Field(default_factory=list)
    location: str = ""
    description: str = ""
    posted_at: str | None = None
    seller: Seller = Field(default_factory=Seller)
    brand: str | None = None
    model: str | None = None
    variant: str | None = None
    year: int | None = Field(default=None, ge=1950, le=2100)
    mileage: int | None = Field(default=None, ge=0)
    fuel: str | None = None
    gearbox: str | None = None
    vin: str | None = None
    # Market matching requires explicitly comparable specifications.
    comparison_key: str | None = None
    condition: Literal["working", "cosmetic", "repairable", "unknown", "parts"] = "unknown"
    details_complete: bool = False
    observed_at: str = Field(default_factory=now)
    metadata: dict = Field(default_factory=dict)

    @model_validator(mode="after")
    def check_url(self) -> Listing:
        if self.source not in SOURCES:
            raise ValueError("Nežinomas šaltinis")
        if self.source != "manual" and not valid_source_url(self.source, self.url):
            raise ValueError("Nuoroda neatitinka šaltinio")
        if self.source == "manual" and not self.url.startswith("https://"):
            raise ValueError("Reikalinga HTTPS nuoroda")
        self.images = [u for u in self.images[:8] if u.startswith("https://")]
        return self


class Profile(BaseModel):
    id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,48}$")
    name: str = Field(min_length=1, max_length=100)
    category: Category
    enabled: bool = True
    sources: list[str] = Field(default_factory=lambda: ["skelbiu"])
    keywords: list[str] = Field(default_factory=list)
    exclude_keywords: list[str] = Field(default_factory=list)
    cities: list[str] = Field(default_factory=list)  # Empty means all locations.
    min_price_cents: int | None = Field(default=None, ge=0)
    max_price_cents: int | None = Field(default=None, ge=0)
    brands: list[str] = Field(default_factory=list)
    models: list[str] = Field(default_factory=list)
    year_min: int | None = Field(default=None, ge=1950, le=2100)
    year_max: int | None = Field(default=None, ge=1950, le=2100)
    max_mileage: int | None = Field(default=None, ge=0)
    fuels: list[str] = Field(default_factory=list)
    gearboxes: list[str] = Field(default_factory=list)
    min_profit_cents: int = Field(default=5000, ge=0)
    min_score: int = Field(default=0, ge=0, le=100)
    notify_questions: bool = True
    allowed_conditions: list[str] = Field(
        default_factory=lambda: ["working", "cosmetic", "repairable", "unknown"]
    )
    interval_seconds: int = Field(default=300, ge=120, le=86400)
    search_urls: dict[str, list[str]] = Field(default_factory=dict)

    @model_validator(mode="after")
    def check_limits(self) -> Profile:
        if (
            self.min_price_cents is not None
            and self.max_price_cents is not None
            and self.min_price_cents > self.max_price_cents
        ):
            raise ValueError("Kaina nuo negali viršyti kainos iki")
        if self.year_min and self.year_max and self.year_min > self.year_max:
            raise ValueError("Netinkamas metų intervalas")
        if set(self.sources) - SOURCES:
            raise ValueError("Nežinomas šaltinis")
        for source, urls in self.search_urls.items():
            if any(not valid_source_url(source, u) for u in urls):
                raise ValueError("Paieškos URL turi priklausyti pasirinktam portalui")
        return self

    def matches(self, item: Listing) -> bool:
        if item.category != self.category or item.source not in self.sources:
            return False
        if self.min_price_cents is not None and item.price_cents < self.min_price_cents:
            return False
        if self.max_price_cents is not None and item.price_cents > self.max_price_cents:
            return False
        title, text = norm(item.title), norm(item.title + " " + item.description)
        if self.keywords and not any(norm(k) in title for k in self.keywords):
            return False
        if any(norm(k) in text for k in self.exclude_keywords):
            return False
        if self.cities and not any(location_matches(c, item.location) for c in self.cities):
            return False
        for allowed, value in [
            (self.brands, item.brand),
            (self.models, item.model),
            (self.fuels, item.fuel),
            (self.gearboxes, item.gearbox),
        ]:
            if allowed and norm(value or "") not in {norm(v) for v in allowed}:
                return False
        if self.year_min is not None and (item.year is None or item.year < self.year_min):
            return False
        if self.year_max is not None and (item.year is None or item.year > self.year_max):
            return False
        if self.max_mileage is not None and (item.mileage is None or item.mileage > self.max_mileage):
            return False
        return item.condition in self.allowed_conditions


def location_matches(selected: str, actual: str) -> bool:
    def clean(s: str) -> str:
        s = re.sub(r"\brajonas\b|\braj\.?", "r", norm(s))
        return re.sub(r"[^a-z0-9 ]", "", s).strip()

    return clean(selected) == clean(actual)


class Assessment(BaseModel):
    status: Literal["deal", "questions", "insufficient", "rejected"]
    score: int = 0
    market_cents: int | None = None
    resale_low_cents: int | None = None
    resale_high_cents: int | None = None
    profit_low_cents: int | None = None
    profit_high_cents: int | None = None
    repair_low_cents: int = 0
    repair_high_cents: int = 0
    other_costs_cents: int = 0
    max_buy_cents: int | None = None
    discount_pct: float | None = None
    sample_count: int = 0
    confidence: str = "nepakanka duomenų"
    risks: list[str] = Field(default_factory=list)
    questions: list[str] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)
    comparable_ids: list[int] = Field(default_factory=list)
    negotiation_text: str = ""
    version: str = "median-v1"
