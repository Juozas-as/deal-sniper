from .base import HTMLAdapter


class FacebookAdapter(HTMLAdapter):
    """No login automation or undocumented Marketplace endpoint usage."""

    source = "facebook"

    def parse_search(self, *args, **kwargs):
        raise PermissionError("Facebook: naudokite rankinį JSON importą arba autorizuotą duomenų tiekimą")
