from ..models import Profile
from .base import HTMLAdapter, SearchResult, enrich


class AutogidasAdapter(HTMLAdapter):
    source = "autogidas"
    card_selector = ".article-item"
    title_selector = ".item-title"
    price_selector = ".item-price"
    location_selector = ".parameters .parameter-value:nth-child(6)"

    def parse_search(self, html: str, url: str, profile: Profile) -> SearchResult:
        result = super().parse_search(html, url, profile)
        for item in result.items:
            parts = item.title.split(" ", 1)
            if len(parts) == 2:
                item.brand, item.model = parts
                enrich(item)
        return result
