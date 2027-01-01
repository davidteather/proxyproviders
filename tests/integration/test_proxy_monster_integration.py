import os

import pytest

from proxyproviders import ProxyMonster

skip_integration = pytest.mark.skipif(
    not (
        os.getenv("RUN_INTEGRATION_TESTS")
        and os.getenv("PROXY_MONSTER_API_KEY")
        and os.getenv("PROXY_MONSTER_SERVICE_ID")
    ),
    reason="Integration tests require RUN_INTEGRATION_TESTS, PROXY_MONSTER_API_KEY and PROXY_MONSTER_SERVICE_ID",
)


@skip_integration
def test_proxy_monster_integration():
    """Calls the proxy.monster API. No traffic goes through the proxies."""
    provider = ProxyMonster(
        api_key=os.environ["PROXY_MONSTER_API_KEY"],
        service_id=os.environ["PROXY_MONSTER_SERVICE_ID"],
    )

    proxies = provider.list_proxies(force_refresh=True)

    assert proxies
    for proxy in proxies:
        assert proxy.proxy_address
        assert isinstance(proxy.port, int)
        assert proxy.username and proxy.password
