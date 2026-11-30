from ..models import Profile
from .base import HTMLAdapter, SearchResult, enrich


class AutopliusAdapter(HTMLAdapter):
    source = "autoplius"
    card_selector = "a.announcement-item"
    title_selector = ".announcement-title"
    price_selector = ".announcement-pricing-info > strong"
    location_selector = ".announcement-parameters-block .announcement-parameters span:last-child"

    def parse_search(self, html: str, url: str, profile: Profile) -> SearchResult:
        result = super().parse_search(html, url, profile)
        for item in result.items:
            parts = item.title.split(" ", 1)
            if len(parts) == 2:
                item.brand, item.model = parts
                enrich(item)
        return result
