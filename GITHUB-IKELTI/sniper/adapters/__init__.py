from .autogidas import AutogidasAdapter
from .autoplius import AutopliusAdapter
from .autosel import AutoselAdapter
from .facebook import FacebookAdapter
from .skelbiu import SkelbiuAdapter
from .ss import SSAdapter
from .vinted import VintedAdapter

ADAPTERS = {
    adapter.source: adapter()
    for adapter in (
        SkelbiuAdapter,
        AutopliusAdapter,
        AutogidasAdapter,
        AutoselAdapter,
        SSAdapter,
        VintedAdapter,
        FacebookAdapter,
    )
}
