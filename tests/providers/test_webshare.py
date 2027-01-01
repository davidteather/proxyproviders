import json
import os
from unittest.mock import Mock

import pytest
import responses

from proxyproviders.exceptions import (
    ProxyConversionException,
    ProxyFetchException,
    ProxyInvalidResponseException,
)
from proxyproviders.models.proxy import Proxy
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

    provider = Webshare(api_key="key", search_params={"country_code_in": "US"})
    assert provider.search_params == {"country_code_in": "US"}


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

    assert "s3cret" not in str(caught.value)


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


@pytest.mark.parametrize("port", ["Infinity", "1e999"])
@responses.activate
def test_infinite_port_is_a_conversion_error(mock_webshare, port):
    body = json.dumps({"results": [{**WEBSHARE_PROXY, "port": "PORT"}]})
    responses.get(
        "https://proxy.webshare.io/api/v2/proxy/list",
        body=body.replace('"PORT"', port),
    )

    with pytest.raises(ProxyConversionException):
        mock_webshare.list_proxies()


@pytest.mark.parametrize(
    "stuck",
    [
        [{"results": [], "next": f"page={page}"} for page in (3, 4, 5)],
        [{"results": [WEBSHARE_PROXY], "next": "page=2"}] * 3,
    ],
    ids=["empty pages", "same page"],
)
@responses.activate
def test_paging_ends_when_the_vendor_keeps_sending_next(mock_webshare, stuck):
    url = "https://proxy.webshare.io/api/v2/proxy/list"
    first = {"results": [WEBSHARE_PROXY], "next": "page=2"}
    for answer in [first, *stuck, {"results": [], "next": None}]:
        responses.get(url, json=answer)

    assert len(mock_webshare.list_proxies()) == 1
    assert len(responses.calls) < 5


@responses.activate
def test_paging_goes_on_when_the_list_moved_or_one_page_is_empty(mock_webshare):
    for results, following in [
        ([WEBSHARE_PROXY], "page=2"),
        ([WEBSHARE_PROXY], "page=3"),
        ([], "page=4"),
        ([{**WEBSHARE_PROXY, "id": "2"}], None),
    ]:
        responses.get(
            "https://proxy.webshare.io/api/v2/proxy/list",
            json={"results": results, "next": following},
        )

    assert [proxy.id for proxy in mock_webshare.list_proxies()] == ["1", "1", "2"]


def test_paging_reads_a_fake_that_changes_one_answer(mock_webshare, monkeypatch):
    answer = {"results": [dict(WEBSHARE_PROXY)]}

    def get(url, params, **kwargs):
        answer["results"][0]["id"] = params["page"]
        answer["next"] = None if params["page"] == 3 else "more"
        return Mock(json=lambda: answer)

    monkeypatch.setattr("proxyproviders.providers.webshare.requests.get", get)

    assert [proxy.id for proxy in mock_webshare.list_proxies()] == [1, 2, 3]
