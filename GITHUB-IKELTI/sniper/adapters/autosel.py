import json

from bs4 import BeautifulSoup

from ..models import Profile, valid_source_url
from .base import HTMLAdapter, SearchResult, StructureChanged, walk_json


class AutoselAdapter(HTMLAdapter):
    source = "autosel"

    def parse_search(self, html: str, url: str, profile: Profile) -> SearchResult:
        # The server-rendered ItemList contains URLs, but no prices.
        # Discover detail pages rather than interpreting unrelated page numbers as prices.
        soup = BeautifulSoup(html, "html.parser")
        links = []
        for script in soup.select('script[type="application/ld+json"]'):
            try:
                entries = json.loads(script.get_text())
            except ValueError:
                continue
            for item in walk_json(entries):
                link = item.get("url", "")
                if (
                    item.get("@type") == "ListItem"
                    and isinstance(link, str)
                    and valid_source_url(self.source, link)
                ):
                    links.append(link)
        if not links:
            raise StructureChanged("autosel: ItemList nuorodos neaptiktos")
        return SearchResult(discovered_urls=list(dict.fromkeys(links)))
