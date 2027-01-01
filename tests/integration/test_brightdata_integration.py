import os

import pytest

from proxyproviders import BrightData

API_HOST = "api.brightdata.com"

pytestmark = pytest.mark.skipif(
    not (os.getenv("RUN_INTEGRATION_TESTS") and os.getenv("BRIGHTDATA_API_KEY")),
    reason="Needs RUN_INTEGRATION_TESTS and BRIGHTDATA_API_KEY",
)


@pytest.fixture(scope="module")
def zones():
    provider = BrightData(api_key=os.environ["BRIGHTDATA_API_KEY"], zone="")
    return provider.get_active_zones()


def first_zone(zones, *types):
    names = [zone["name"] for zone in zones if zone["type"] in types]
    return names[0] if names else pytest.skip(f"No active zone of type {types}")


def test_brightdata_super_proxy(zones, assert_readable):
    provider = BrightData(
        api_key=os.environ["BRIGHTDATA_API_KEY"],
        zone=first_zone(zones, "dc", "isp", "res_rotating", "res_static", "mobile"),
    )

    assert_readable(provider.list_proxies())


def test_brightdata_ips(zones, assert_readable):
    provider = BrightData(
        api_key=os.environ["BRIGHTDATA_API_KEY"],
        zone=first_zone(zones, "dc", "isp"),
        use_super_proxy=False,
    )

    proxies = provider.list_proxies()

    assert_readable(proxies)
    assert all(proxy.country_code for proxy in proxies)
