from .base import HTMLAdapter


class SkelbiuAdapter(HTMLAdapter):
    source = "skelbiu"
    card_selector = "a.standard-list-item[data-item-id]"
    title_selector = ".extended-info .title, .title"
    price_selector = ".price-line .price, .price-line, .price-item"
    location_selector = ".second-dataline, .second-line"
