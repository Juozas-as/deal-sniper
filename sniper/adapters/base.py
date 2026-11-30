from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup, Tag

from ..models import Listing, Profile, cents, norm


class StructureChanged(RuntimeError):
    pass


@dataclass
class SearchResult:
    items: list[Listing] = field(default_factory=list)
    discovered_urls: list[str] = field(default_factory=list)
    complete: bool = True


def text(node: Tag, selectors: str) -> str:
    # CSS selector unions use DOM order, not preference order. Try explicit fallbacks
    # in order so a collapsed old-price widget cannot override the current price.
    for selector in selectors.split(","):
        child = node.select_one(selector.strip())
        if child:
            value = child.get_text(" ", strip=True)
            if value:
                return value
    return ""


def images(node: Tag, base: str) -> list[str]:
    values = [urljoin(base, str(img.get("data-src") or img.get("src") or "")) for img in node.select("img")]
    return [
        v for v in dict.fromkeys(values) if v.startswith("https://") and not v.endswith((".svg", ".gif"))
    ][:8]


def enrich(item: Listing) -> Listing:
    """Conservative deterministic extraction; absent variant means no market estimate."""
    title = norm(item.title)
    body = norm(item.title + " " + item.description + " " + item.metadata.get("car_specs", ""))
    if any(
        w in body
        for w in ["dalimis", "neisijungia", "icloud uzrak", "icloud lock", "motoro defekt", "variklio defekt"]
    ):
        item.condition = "parts"
    elif any(w in body for w in ["keisti bater", "keisti ekran", "suskiles ekran", "drift", "hdmi defekt"]):
        item.condition = "repairable"
    elif any(
        w in body for w in ["viskas veikia", "pilnai veikia", "veikia puikiai", "tvarkingas", "tvarkinga"]
    ) and not any(w in body for w in ["ne viskas", "neveikia", "ne visai", "netvarking"]):
        item.condition = "working"
    if item.category == "phones":
        match = re.search(r"\biphon(?:e)?\s*(se|\d{1,2})(?:\s*(pro\s*max|pro|plus|mini))?\b", title)
        samsung = re.search(r"\b(?:galaxy\s*)?([saz]\s*\d{1,2})(?:\s*(ultra|plus|fe|\+))?\b", title)
        if match:
            item.brand = "Apple"
            item.model = "iPhone " + match[1] + (" " + match[2] if match[2] else "")
        elif samsung:
            item.brand = "Samsung"
            item.model = (
                "Galaxy " + samsung[1].replace(" ", "").upper() + (" " + samsung[2] if samsung[2] else "")
            )
        storage = re.search(r"\b(32|64|128|256|512|1024)\s*(?:gb|g b)\b", body)
        accessory = any(
            w in title
            for w in ["deklas", "dekliukas", "apsaug", "laidas", "kroviklis", "ekranas", "baterija"]
        )
        ambiguous = len(set(re.findall(r"\b(32|64|128|256|512|1024)\s*gb\b", body))) > 1 or any(
            w in body for w in ["skirtingus variantus", "turime modeliu", "gb-1tb", "gb - 1tb"]
        )
        if storage and item.model and not accessory and not ambiguous:
            item.variant = storage[1] + "GB"
            item.comparison_key = norm(f"phone:{item.brand}:{item.model}:{item.variant}")
    elif item.category == "playstation":
        generation = re.search(r"\b(?:ps\s*|playstation\s*)([345])\b", title)
        if "dualsense" in title or "dualshock" in title:
            item.model = "DualSense" if "dualsense" in title else "DualShock 4"
            if not any(
                w in title for w in ["komplekt", "pulteliai", "limited", "edition", "astro", "bundle"]
            ):
                edition = "edge" if "edge" in title else "standard"
                if item.model == "DualSense":
                    item.variant = edition
                    item.comparison_key = norm(f"controller:{item.model}:{edition}")
        elif (
            generation
            and "zaidimas" in title
            and not any(w in title for w in ["zaidimai", "komplekt", "bundle", "kodas", "paskyra"])
        ):
            game = re.sub(r"\b(?:ps\s*|playstation\s*)[345]\b|\bzaidimas\b", "", title)
            game = " ".join(re.sub(r"[^a-z0-9 ]", " ", game).split())
            if len(game) > 3:
                item.model, item.variant = game, "PS" + generation[1]
                item.comparison_key = f"game:{item.variant}:{game}"
        elif generation:
            item.model = "PS" + generation[1]
            edition = next(
                (e for e in ["pro", "slim", "digital", "disc"] if re.search(rf"\b{e}\b", title)), None
            )
            if edition:
                item.variant = edition
                # Bundles are intentionally not valued as bare consoles.
                if not any(w in title for w in ["komplekt", "zaidim", "pult", "bundle"]):
                    item.comparison_key = norm(f"console:{item.model}:{edition}")
        item.brand = "Sony"
    else:
        year = re.search(r"\b((?:19|20)\d{2})\b", body)
        mileage = re.search(r"\b(\d[\d ]{0,8})\s*km\b", body)
        if year and not item.year:
            item.year = int(year[1])
        if mileage and not item.mileage:
            item.mileage = int(mileage[1].replace(" ", ""))
        if not item.fuel:
            item.fuel = next(
                (
                    f
                    for f in ["benzinas / elektra", "dyzelinas / elektra", "dyzelinas", "benzinas", "elektra"]
                    if f in body
                ),
                None,
            )
        if not item.gearbox:
            item.gearbox = next((g for g in ["automatine", "mechanine"] if g in body), None)
        vin = re.search(r"\b[A-HJ-NPR-Z0-9]{17}\b", item.description.upper())
        if vin:
            item.vin = vin[0]
        engine = re.search(r"\b(\d[.,]\d)\s*l[., /]*(\d{2,3})\s*kw", body)
        body_type = next(
            (v for v in ["universalas", "sedanas", "hecbekas", "visureigis", "vienaturis"] if v in body), None
        )
        if (
            not item.comparison_key
            and engine
            and body_type
            and item.brand
            and item.model
            and item.year
            and item.fuel
            and item.gearbox
            and item.mileage is not None
        ):
            mileage_band = item.mileage // 50000
            item.comparison_key = norm(
                f"car:{item.brand}:{item.model}:{item.year}:{engine[1]}:{engine[2]}:"
                f"{item.fuel}:{item.gearbox}:{body_type}:km{mileage_band}"
            )
    return item


def source_id(url: str) -> str:
    path = urlparse(url).path
    match = re.search(r"-(\d{6,})\.html$", path)
    return match[1] if match else path.strip("/").split("/")[-1].removesuffix(".html")


class HTMLAdapter:
    source: str = ""
    card_selector: str = ""
    title_selector: str = ""
    price_selector: str = ""
    location_selector: str = ""
    empty_markers: tuple[str, ...] = ("skelbimu nerasta", "nieko nerasta", "nav sludinajumu")

    def parse_search(self, html: str, url: str, profile: Profile) -> SearchResult:
        soup = BeautifulSoup(html, "html.parser")
        cards = soup.select(self.card_selector)
        if not cards:
            if any(m in norm(soup.get_text(" ", strip=True)) for m in self.empty_markers):
                return SearchResult()
            raise StructureChanged(f"{self.source}: neaptikta skelbimų struktūra")
        items = []
        for node in cards:
            try:
                anchor = node if node.name == "a" else node.select_one("a[href]")
                if not anchor:
                    continue
                link = urljoin(url, anchor["href"])
                title = text(node, self.title_selector) or anchor.get("title", "")
                price = cents(text(node, self.price_selector))
                location = text(node, self.location_selector).split(",")[0].strip()
                item = Listing(
                    source=self.source,
                    source_id=source_id(link),
                    category=profile.category,
                    title=title,
                    price_cents=price,
                    url=link,
                    location=location,
                    description=(
                        text(node, ".announcement-title-parameters")
                        + " "
                        + text(node, ".first-dataline, .parameters, .announcement-parameters-block")
                    ).strip(),
                    images=images(node, url),
                )
                if profile.category == "cars":
                    item.metadata["car_specs"] = item.description
                items.append(enrich(item))
            except (ValueError, KeyError, TypeError):
                continue  # Non-price ads, monthly finance, buying ads are not offers.
        if not items:
            raise StructureChanged(
                f"{self.source}: kortelės rastos, bet nė vienos kainos nepavyko perskaityti"
            )
        return SearchResult(items=list({i.source_id: i for i in items}.values()))

    def parse_detail(self, html: str, url: str, category: str, previous: Listing | None = None) -> Listing:
        soup = BeautifulSoup(html, "html.parser")
        data = (
            previous.model_dump()
            if previous
            else {
                "source": self.source,
                "source_id": source_id(url),
                "category": category,
                "url": url,
            }
        )
        for script in soup.select('script[type="application/ld+json"]'):
            try:
                raw = json.loads(script.get_text())
            except (ValueError, TypeError):
                continue
            for entry in walk_json(raw):
                if entry.get("@type") not in {"Product", "Car", "Vehicle"}:
                    continue
                data["title"] = entry.get("name") or data.get("title")
                offers = entry.get("offers", {})
                if isinstance(offers, list):
                    offers = offers[0] if offers else {}
                if (
                    isinstance(offers, dict)
                    and offers.get("priceCurrency", "EUR") == "EUR"
                    and offers.get("price")
                ):
                    data["price_cents"] = cents(offers["price"])
                data["description"] = BeautifulSoup(entry.get("description", ""), "html.parser").get_text(
                    " ", strip=True
                )
                photo = entry.get("image", [])
                if isinstance(photo, str):
                    photo = [photo]
                if isinstance(photo, list):
                    data["images"] = [p for p in photo if isinstance(p, str)]
        description = text(
            soup,
            ".description, #description, .announcement-description, .item-description, .view-description, #msg_div_msg",
        )
        if description:
            data["description"] = description[:30000]
        if not data.get("title"):
            data["title"] = text(soup, "h1, .announcement-title")
            if not data["title"]:
                meta = soup.select_one('meta[property="og:title"]')
                data["title"] = meta.get("content", "") if meta else ""
        if not data.get("price_cents"):
            data["price_cents"] = cents(text(soup, ".price, .price-block, .item-price, .announcement-price"))
        if not data.get("description"):
            raise StructureChanged(f"{self.source}: aprašymas neaptiktas")
        seller_link = soup.select_one('a.all-sellers-items[href^="/pasiulymai/"]')
        if seller_link:
            data["seller"] = {"id": seller_link["href"].strip("/")}
        data["details_complete"] = True
        return enrich(Listing.model_validate(data))


def walk_json(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk_json(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk_json(child)
