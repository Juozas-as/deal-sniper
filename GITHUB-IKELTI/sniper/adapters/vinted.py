from .base import HTMLAdapter


class VintedAdapter(HTMLAdapter):
    """Import-only until an authorized data collection interface is available."""

    source = "vinted"

    def parse_search(self, *args, **kwargs):
        raise PermissionError("Vinted: naudokite rankinį JSON importą arba autorizuotą duomenų tiekimą")
