import os
import sys
import traceback
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

import pytest
import responses

from proxyproviders.exceptions import (
    ProxyConversionException,
    ProxyFetchException,
    ProxyInvalidResponseException,
)
from proxyproviders.models.proxy import Proxy, ProxyFormat
from proxyproviders.providers.webshare import Webshare


@pytest.fixture
def mock_webshare():
    """Fixture to create a Webshare provider instance for unit tests."""
    api_key = os.getenv("WEBSHARE_API_KEY", "test-api-key")
    return Webshare(api_key=api_key)


@responses.activate
def test_fetch_proxies_success(mock_webshare):
    """
    Unit test: Fetch proxies successfully using a mocked API response.
    """
    responses.add(
        responses.GET,
        "https://proxy.webshare.io/api/v2/proxy/list",
        json={
            "results": [
                {
                    "id": "1",
                    "username": "user1",
                    "password": "pass1",
                    "proxy_address": "192.168.1.1",
                    "port": 8080,
                    "country_code": "US",
                    "city_name": "New York",
                    "created_at": "2023-05-10T12:34:56",
                }
            ],
            "next": None,
        },
        status=200,
    )
    proxies = mock_webshare._fetch_proxies()
    assert isinstance(proxies, list)
    assert len(proxies) == 1
    proxy = proxies[0]
    assert isinstance(proxy, Proxy)
    assert proxy.proxy_address == "192.168.1.1"


@responses.activate
def test_fetch_proxies_pagination(mock_webshare):
    """
    Unit test: Check that proxies are fetched correctly across multiple pages.
    """
    # Page 1
    responses.add(
        responses.GET,
        "https://proxy.webshare.io/api/v2/proxy/list?mode=direct&page=1&page_size=100",
        json={
            "results": [
                {
                    "id": "1",
                    "username": "user1",
                    "password": "pass1",
                    "proxy_address": "192.168.1.1",
                    "port": 8080,
                    "country_code": "US",
                    "city_name": "New York",
                    "created_at": "2023-05-10T12:34:56",
                }
            ],
            "next": "https://proxy.webshare.io/api/v2/proxy/list?mode=direct&page=2&page_size=100",
        },
        status=200,
    )

    # Page 2
    responses.add(
        responses.GET,
        "https://proxy.webshare.io/api/v2/proxy/list?mode=direct&page=2&page_size=100",
        json={
            "results": [
                {
                    "id": "2",
                    "username": "user2",
                    "password": "pass2",
                    "proxy_address": "192.168.1.2",
                    "port": 8080,
                    "country_code": "US",
                    "city_name": "Los Angeles",
                    "created_at": "2023-05-10T12:34:56",
                }
            ],
            "next": None,
        },
        status=200,
    )

    proxies = mock_webshare._fetch_proxies()

    assert isinstance(proxies, list)
    assert len(proxies) == 2

    assert proxies[0].proxy_address == "192.168.1.1"
    assert proxies[1].proxy_address == "192.168.1.2"


@responses.activate
def test_fetch_proxies_invalid_response(mock_webshare):
    """
    Unit test: Check that an invalid API response raises the appropriate exception.
    """
    responses.add(
        responses.GET,
        "https://proxy.webshare.io/api/v2/proxy/list",
        json={"error": "Invalid API Key"},
        status=403,
    )
    with pytest.raises(ProxyFetchException):
        mock_webshare._fetch_proxies()


@responses.activate
def test_sanity_check_webshare_structure(mock_webshare):
    """
    Sanity test: Ensures that the Webshare provider returns a list via list_proxies(),
    even if no proxies have been fetched.
    """
    # Mock an empty response
    responses.add(
        responses.GET,
        "https://proxy.webshare.io/api/v2/proxy/list",
        json={
            "results": [],
            "next": None,
        },
        status=200,
    )

    result = mock_webshare.list_proxies()
    assert isinstance(result, list)
    assert len(result) == 0


@responses.activate
def test_fetch_proxies_empty_list(mock_webshare):
    """
    Unit test: Fetch proxies with a bad response.
    """
    responses.add(
        responses.GET,
        "https://proxy.webshare.io/api/v2/proxy/list",
        json={},
        status=200,
    )

    with pytest.raises(ProxyInvalidResponseException):
        mock_webshare._fetch_proxies()


@responses.activate
def test_bad_proxy_format_response(mock_webshare):
    """
    Unit test: Fetch proxies with a bad response.
    """
    responses.add(
        responses.GET,
        "https://proxy.webshare.io/api/v2/proxy/list",
        json={
            "results": [{"error": "could not retrieve"}],
            "next": None,
        },
        status=200,
    )

    with pytest.raises(ProxyConversionException):
        mock_webshare._fetch_proxies()


@responses.activate
def test_fetch_proxies_specific_page_stops_after_one_request():
    """
    Regression test: When 'page' is in search_params, _fetch_proxies() must
    make exactly one API call and return only that page's results, even if the
    response contains a 'next' URL indicating further pages exist.
    """
    provider = Webshare(
        api_key="test-api-key", search_params={"page": 2, "page_size": 25}
    )

    responses.add(
        responses.GET,
        "https://proxy.webshare.io/api/v2/proxy/list",
        json={
            "results": [
                {
                    "id": "1",
                    "username": "user1",
                    "password": "pass1",
                    "proxy_address": "192.168.1.1",
                    "port": 8080,
                    "country_code": "US",
                    "city_name": "New York",
                    "created_at": "2023-05-10T12:34:56",
                }
            ],
            "next": "https://proxy.webshare.io/api/v2/proxy/list?page=3&page_size=25",
        },
        status=200,
    )

    proxies = provider._fetch_proxies()

    assert len(responses.calls) == 1
    assert len(proxies) == 1
    assert proxies[0].proxy_address == "192.168.1.1"


@responses.activate
def test_fetch_proxies_specific_page_sends_correct_params():
    """
    Regression test: Verify the page value from search_params is forwarded
    to the API verbatim (not overridden by the internal loop counter).
    """
    provider = Webshare(
        api_key="test-api-key", search_params={"page": 5, "page_size": 10}
    )

    responses.add(
        responses.GET,
        "https://proxy.webshare.io/api/v2/proxy/list",
        json={
            "results": [],
            "next": "https://proxy.webshare.io/api/v2/proxy/list?page=6&page_size=10",
        },
        status=200,
    )

    provider._fetch_proxies()

    assert len(responses.calls) == 1
    request_url = responses.calls[0].request.url
    assert "page=5" in request_url
    assert "page_size=10" in request_url


@responses.activate
def test_invalid_proxy_timestamp(mock_webshare):
    """
    Unit test: Fetch proxies with a bad response.
    """
    responses.add(
        responses.GET,
        "https://proxy.webshare.io/api/v2/proxy/list",
        json={
            "results": [
                {
                    "id": "1",
                    "username": "user1",
                    "password": "pass1",
                    "proxy_address": "192.168.1.1",
                    "port": 8080,
                    "country_code": "US",
                    "city_name": "New York",
                    "created_at": "this proxy was never created",
                },
                {
                    "id": "2",
                    "username": "user1",
                    "password": "pass1",
                    "proxy_address": "192.168.1.1",
                    "port": 8080,
                    "country_code": "US",
                    "city_name": "New York",
                },
            ],
            "next": None,
        },
        status=200,
    )

    proxies = mock_webshare._fetch_proxies()

    assert isinstance(proxies, list)
    assert len(proxies) == 2

    proxy_invalid_created_at = proxies[0]
    assert isinstance(proxy_invalid_created_at, Proxy)
    assert proxy_invalid_created_at.created_at is None

    proxy_absent_created_at = proxies[1]
    assert isinstance(proxy_absent_created_at, Proxy)
    assert proxy_absent_created_at.created_at is None


def test_requests_are_sent_with_the_configured_timeout():
    from unittest.mock import MagicMock, patch

    from proxyproviders import ProxyConfig, Webshare

    response = MagicMock()
    response.json.return_value = {"results": [], "next": None}

    with patch(
        "proxyproviders.providers.webshare.requests.get", return_value=response
    ) as get:
        Webshare(api_key="key", config=ProxyConfig(timeout=7)).list_proxies()

    assert get.call_args.kwargs["timeout"] == 7


def test_documented_search_params_example_works():
    """The README and docstring example: the keyword is search_params, not params."""
    from proxyproviders import Webshare

    provider = Webshare(api_key="key", search_params={"country_code__in": "US"})
    assert provider.search_params == {"country_code__in": "US"}


WEBSHARE_PROXY = {
    "id": "1",
    "username": "user1",
    "password": "s3cret",
    "proxy_address": "192.168.1.1",
    "port": 8080,
    "created_at": "2023-05-10T12:34:56",
}


@pytest.mark.parametrize(
    "body",
    [
        "<html>s3cret</html>",
        '["s3cret"]',
        '"s3cret"',
        "null",
        '{"results": 5}',
        '{"results": {"password": "s3cret"}}',
    ],
)
@responses.activate
def test_unexpected_body_raises_without_repeating_it(mock_webshare, body):
    responses.get("https://proxy.webshare.io/api/v2/proxy/list", body=body)

    with pytest.raises(ProxyInvalidResponseException) as caught:
        mock_webshare.list_proxies()

    assert "s3cret" not in str(caught.value)
    assert caught.value.__context__ is None


@pytest.mark.parametrize(
    "entry",
    [
        {**WEBSHARE_PROXY, "port": None},
        {**WEBSHARE_PROXY, "port": "8080:s3cret"},
        {**WEBSHARE_PROXY, "port": float("inf")},
        {**WEBSHARE_PROXY, "created_at": 1683722096},
        "s3cret",
        None,
    ],
)
@responses.activate
def test_unexpected_entry_raises_without_repeating_it(mock_webshare, entry):
    responses.get(
        "https://proxy.webshare.io/api/v2/proxy/list",
        json={"results": [entry], "next": None},
    )

    with pytest.raises(ProxyConversionException) as caught:
        mock_webshare.list_proxies()

    shown = "".join(traceback.format_exception(None, caught.value, caught.tb))
    assert "s3cret" not in shown + str(caught.value) + repr(caught.value)


@pytest.mark.parametrize("extra", [{}, {"results": None}])
@responses.activate
def test_missing_results_names_the_fields_without_their_values(mock_webshare, extra):
    responses.get(
        "https://proxy.webshare.io/api/v2/proxy/list",
        json={"count": 1, "proxies": [WEBSHARE_PROXY], **extra},
    )

    with pytest.raises(ProxyInvalidResponseException, match="'proxies'") as caught:
        mock_webshare.list_proxies()

    shown = "".join(traceback.format_exception(None, caught.value, caught.tb))
    assert "s3cret" not in shown + str(caught.value) + repr(caught.value)


@responses.activate
def test_proxies_do_not_share_a_protocols_list(mock_webshare):
    responses.get(
        "https://proxy.webshare.io/api/v2/proxy/list",
        json={"results": [WEBSHARE_PROXY, WEBSHARE_PROXY], "next": None},
    )

    first, second = mock_webshare.list_proxies()
    first.protocols.remove("https")

    assert second.protocols == ["http", "https"]
    assert mock_webshare.list_proxies(force_refresh=True)[0].protocols == [
        "http",
        "https",
    ]


@pytest.mark.parametrize(
    "pages, ids",
    [
        pytest.param([("1", 2), ("", 3), ("", 4)], "1", id="empty pages"),
        pytest.param([("1", 2), ("1", 2)], "1", id="same answer"),
        pytest.param([("1", 2), ("", 3), ("2", None)], "12", id="one empty page"),
        pytest.param([("1", 2), ("1", 3), ("2", None)], "112", id="list moved"),
    ],
)
def test_paging_ends_only_when_the_vendor_is_stuck(
    mock_webshare, monkeypatch, pages, ids
):
    answer = {}
    pages = iter(pages)

    def get(url, **kwargs):
        results, answer["next"] = next(pages)
        answer["results"] = [{**WEBSHARE_PROXY, "id": i} for i in results]
        return Mock(json=lambda: answer)

    monkeypatch.setattr("proxyproviders.providers.webshare.requests.get", get)

    assert "".join(proxy.id for proxy in mock_webshare.list_proxies()) == ids


@responses.activate
def test_picked_proxy_has_the_shape_a_client_expects(mock_webshare):
    answer = {
        "id": "d-10513",
        "username": "user1",
        "password": "pass1",
        "proxy_address": "192.168.1.1",
        "port": 8168,
    }
    responses.get(
        "https://proxy.webshare.io/api/v2/proxy/list",
        json={"next": None, "results": [answer]},
    )

    proxy = mock_webshare.get_proxy()

    url = "http://user1:pass1@192.168.1.1:8168"
    assert proxy.format(ProxyFormat.REQUESTS) == {"http": url, "https": url}
    assert proxy.format(ProxyFormat.PLAYWRIGHT) == {
        "server": "http://192.168.1.1:8168",
        "username": "user1",
        "password": "pass1",
    }


@pytest.mark.parametrize(
    "sent, microsecond, hours",
    [
        ("2025-02-27T15:50:39.575672-08:00", 575672, -8),
        ("2025-02-27T15:50:39-08:00", 0, -8),
        ("2025-02-27T15:50:39Z", 0, 0),
        ("2025-02-27T15:50:39.575672Z", 575672, 0),
        ("2025-02-27T15:50:39.57-08:00", 570000, -8),
        ("2025-02-27T15:50:39.575672123Z", 575672, 0),
        ("2025-02-27.15:50:39-08:00", 0, -8),
    ],
)
@responses.activate
def test_created_at_is_read_on_every_python_version(
    mock_webshare, sent, microsecond, hours
):
    answer = {
        "id": "d-10513",
        "username": "user1",
        "password": "pass1",
        "proxy_address": "192.168.1.1",
        "port": 8168,
        "created_at": sent,
    }
    responses.get(
        "https://proxy.webshare.io/api/v2/proxy/list",
        json={"next": None, "results": [answer]},
    )

    created_at = mock_webshare.list_proxies()[0].created_at

    zone = timezone(timedelta(hours=hours))
    assert created_at == datetime(2025, 2, 27, 15, 50, 39, microsecond, zone)


@pytest.mark.skipif(
    sys.version_info >= (3, 11), reason="Python itself reads or refuses this form"
)
@pytest.mark.parametrize("separator", ["T", "t", " "])
def test_fraction_after_the_hour_is_read_on_python_3_10(mock_webshare, separator):
    created_at = mock_webshare._parse_timestamp(f"2025-02-27{separator}15.5Z")

    assert created_at == datetime(2025, 2, 27, 15, 0, 0, 500000, timezone.utc)


@pytest.mark.parametrize(
    "search_params, address, expected",
    [
        ({"mode": "backbone"}, None, "p.webshare.io"),
        ({"mode": "backbone"}, "203.0.113.7", "203.0.113.7"),
        (None, None, None),
    ],
)
@responses.activate
def test_backbone_mode_without_an_address_uses_the_backbone_host(
    search_params, address, expected
):
    responses.add(
        responses.GET,
        "https://proxy.webshare.io/api/v2/proxy/list",
        json={
            "results": [
                {
                    "id": "b-1",
                    "username": "user-us-1",
                    "password": "pass",
                    "proxy_address": address,
                    "port": 10000,
                }
            ],
            "next": None,
        },
    )

    [proxy] = Webshare(api_key="test", search_params=search_params).list_proxies()

    assert (proxy.proxy_address, proxy.port) == (expected, 10000)
