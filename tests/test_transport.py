import time

import httpx
import pytest

from sniper.transport import AccessRestricted, Deferred, Transport


async def test_budget_is_persistent_and_shared_by_profiles(db, settings):
    transport = Transport(db, settings)
    transport.clients["skelbiu"] = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, headers={"content-type": "text/html"}, text="OK")
        )
    )
    await transport._request("skelbiu", "https://www.skelbiu.lt/a")
    await transport.close()
    second = Transport(db, settings)
    with pytest.raises(Deferred):
        await second._request("skelbiu", "https://www.skelbiu.lt/b")
    await second.close()


async def test_robot_deny_never_fetches_listing(db, settings):
    db.set_meta("robots:https://www.skelbiu.lt", {"time": time.time(), "text": "User-agent: *\nDisallow: /"})
    transport = Transport(db, settings)
    with pytest.raises(AccessRestricted, match="robots"):
        await transport.get("skelbiu", "https://www.skelbiu.lt/paieska/iphone/")
    assert transport.clients == {}


async def test_public_session_cookies_survive_ephemeral_runner(db, settings):
    transport = Transport(db, settings)
    transport.clients["skelbiu"] = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200, headers={"Set-Cookie": "session=public-test; Path=/; Secure"}, text="OK"
            )
        )
    )
    await transport._request("skelbiu", "https://www.skelbiu.lt/a")
    await transport.close()
    resumed = Transport(db, settings)
    assert resumed.client("skelbiu").cookies.get("session") == "public-test"
    await resumed.close()


async def test_retry_after_and_block_do_not_trigger_ip_rotation(db, settings):
    transport = Transport(db, settings)
    transport.clients["skelbiu"] = httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(429, headers={"Retry-After": "900"}, text="Slow down")
        )
    )
    with pytest.raises(AccessRestricted):
        await transport._request("skelbiu", "https://www.skelbiu.lt/a")
    assert db.get_meta("budget:skelbiu")["next"] > time.time() + 890
    with pytest.raises(Deferred):
        await transport._request("skelbiu", "https://www.skelbiu.lt/b")
    await transport.close()
