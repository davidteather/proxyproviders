import os

import pytest
import requests

from proxyproviders import NodeMaven, ProxyFormat

skip_integration = pytest.mark.skipif(
    not (os.getenv("RUN_INTEGRATION_TESTS") and os.getenv("NODEMAVEN_API_KEY")),
    reason="Integration tests require RUN_INTEGRATION_TESTS and NODEMAVEN_API_KEY",
)

skip_traffic = pytest.mark.skipif(
    not os.getenv("NODEMAVEN_SPEND_TRAFFIC"),
    reason="Sends proxy traffic; set NODEMAVEN_SPEND_TRAFFIC=1 to run it",
)


@skip_integration
def test_nodemaven_api_key_gives_proxy_credentials():
    """
    Integration test: the API key reads the proxy credentials from users/me. No proxy
    traffic is sent, so this runs in CI without a traffic balance.
    """
    provider = NodeMaven(api_key=os.environ["NODEMAVEN_API_KEY"], sessions=2)

    proxies = provider.list_proxies(force_refresh=True)

    assert len(proxies) == 2
    for proxy in proxies:
        assert proxy.proxy_address == "gate.nodemaven.com"
        assert proxy.port == 8080
        assert proxy.username.endswith(f"-sid-{proxy.id}")
        assert proxy.password


@skip_integration
@skip_traffic
def test_nodemaven_sticky_session_keeps_its_exit():
    """
    Integration test: two requests through one sticky session leave from the same exit
    IP. Spends a few kilobytes of proxy traffic, so it only runs when asked.
    """
    provider = NodeMaven(api_key=os.environ["NODEMAVEN_API_KEY"], sessions=1)
    proxies = provider.get_proxy().format(ProxyFormat.REQUESTS)

    first = requests.get("https://api.ipify.org", proxies=proxies, timeout=30).text
    second = requests.get("https://api.ipify.org", proxies=proxies, timeout=30).text

    assert first
    assert first == second
