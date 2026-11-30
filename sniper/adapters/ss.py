import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ..models import Listing, Profile, cents, norm
from .base import HTMLAdapter, SearchResult, StructureChanged, enrich, images, source_id


class SSAdapter(HTMLAdapter):
    source = "ss"

    def parse_detail(self, html, url, category, previous=None):
        soup = BeautifulSoup(html, "html.parser")
        # Add an unambiguous title/price for the shared parser; do not reveal hidden VIN/phone.
        car = soup.select_one("#tdo_31")
        price = soup.select_one("span.ads_price")
        if not car or not price:
            raise StructureChanged("ss.com: neaptikti automobilio parametrai")
        h1 = soup.new_tag("h1")
        h1.string = car.get_text(" ", strip=True)
        for existing in soup.select("h1"):
            existing.decompose()
        soup.insert(0, h1)
        price["class"] = ["price"]
        item = super().parse_detail(str(soup), url, category, previous)
        mileage = soup.select_one("#tdo_16")
        if mileage:
            raw = re.sub(r"\D", "", mileage.get_text())
            item.mileage = int(raw) if raw else item.mileage
        return item

    def parse_search(self, html: str, url: str, profile: Profile) -> SearchResult:
        soup = BeautifulSoup(html, "html.parser")
        rows = soup.select('tr[id^="tr_"]')
        if not rows:
            raise StructureChanged("ss.com: neaptiktos skelbimų eilutės")
        items = []
        for row in rows:
            anchor, cells = row.select_one("a.am"), row.select('td[c="1"]')
            if not anchor or len(cells) < 5:
                continue
            description = anchor.get_text(" ", strip=True)
            if "nopirk" in norm(description):  # Buying requests are not sale listings.
                continue
            try:
                link = urljoin(url, anchor["href"])
                car = cells[0].get_text(" ", strip=True)
                year = int(cells[1].get_text(strip=True))
                mileage_text = cells[3].get_text(" ", strip=True)
                mileage_match = re.search(r"[\d ]+", mileage_text)
                mileage = int(mileage_match[0].replace(" ", "")) if mileage_match else None
                if mileage is not None and "tūkst" in mileage_text:
                    mileage *= 1000
                parts = car.split(" ", 1)
                items.append(
                    enrich(
                        Listing(
                            source="ss",
                            source_id=source_id(link),
                            category="cars",
                            title=f"{car} {year}",
                            price_cents=cents(cells[-1].get_text(" ", strip=True)),
                            url=link,
                            images=images(row, url),
                            description=description,
                            year=year,
                            mileage=mileage,
                            brand=parts[0],
                            model=parts[1] if len(parts) > 1 else None,
                        )
                    )
                )
            except (ValueError, KeyError):
                continue
        if not items:
            raise StructureChanged("ss.com: neperskaitytos kainos")
        return SearchResult(items=items)
