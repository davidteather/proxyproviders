import os

import pytest

from proxyproviders import Webshare

API_HOST = "proxy.webshare.io"

pytestmark = pytest.mark.skipif(
    not (os.getenv("RUN_INTEGRATION_TESTS") and os.getenv("WEBSHARE_API_KEY")),
    reason="Needs RUN_INTEGRATION_TESTS and WEBSHARE_API_KEY",
)


def list_one_page(**search_params):
    return Webshare(
        api_key=os.environ["WEBSHARE_API_KEY"],
        search_params={"page": 1, **search_params},
    ).list_proxies()


def test_webshare(assert_readable):
    proxies = list_one_page()

    assert_readable(proxies)
    assert all(proxy.created_at for proxy in proxies)
    assert any(proxy.city_name for proxy in proxies)
    countries = [proxy.country_code for proxy in proxies]
    assert all(countries)

    rarest = min(countries, key=countries.count)
    filtered = list_one_page(country_code__in=rarest)

    assert {proxy.country_code for proxy in filtered} == {rarest}
