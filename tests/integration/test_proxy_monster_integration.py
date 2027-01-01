import os

import pytest

from proxyproviders import ProxyMonster

API_HOST = "dashboard.proxy.monster"

pytestmark = pytest.mark.skipif(
    not (
        os.getenv("RUN_INTEGRATION_TESTS")
        and os.getenv("PROXY_MONSTER_API_KEY")
        and os.getenv("PROXY_MONSTER_SERVICE_ID")
    ),
    reason="Needs RUN_INTEGRATION_TESTS, PROXY_MONSTER_API_KEY and PROXY_MONSTER_SERVICE_ID",
)


def list_proxies(country=None):
    return ProxyMonster(
        api_key=os.environ["PROXY_MONSTER_API_KEY"],
        service_id=os.environ["PROXY_MONSTER_SERVICE_ID"],
        country=country,
    ).list_proxies()


def test_proxy_monster(assert_readable):
    assert_readable(list_proxies())


def test_proxy_monster_country(assert_readable):
    proxies = list_proxies("DE")

    assert_readable(proxies)
    assert all("_country-DE" in proxy.password for proxy in proxies)
