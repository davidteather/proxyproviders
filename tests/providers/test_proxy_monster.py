import traceback

import pytest
import requests
import responses
from responses import matchers

from proxyproviders import ProxyConfig, ProxyFormat, ProxyMonster
from proxyproviders.exceptions import (
    ProxyConversionException,
    ProxyFetchException,
    ProxyInvalidResponseException,
)

URL = "https://dashboard.proxy.monster/api/v1/services/svc_1/proxy-list"


def provider(**kwargs):
    return ProxyMonster(api_key="test-api-key", service_id="svc_1", **kwargs)


def add_lines(lines, **kwargs):
    responses.add(responses.GET, URL, json={"lines": lines}, **kwargs)


@responses.activate
def test_fetches_one_proxy_per_line():
    add_lines(
        ["203.0.113.1:8080:user1:pass1", "203.0.113.2:8081:user2:pass:2"],
        match=[
            matchers.header_matcher({"Authorization": "Bearer test-api-key"}),
            matchers.query_param_matcher(
                {"format": "host_port_user_pass", "protocol": "http"}
            ),
        ],
    )

    first, second = provider().list_proxies()

    assert first.id == "203.0.113.1:8080"
    assert first.proxy_address == "203.0.113.1"
    assert first.port == 8080
    assert first.username == "user1"
    assert first.password == "pass1"
    assert first.country_code is None
    assert first.protocols == ["http", "https"]
    assert second.password == "pass:2"
    assert first.protocols is not second.protocols


@responses.activate
def test_country_and_socks5():
    add_lines(
        ["gw.example.com:1081:user:pass_country-DE"],
        match=[
            matchers.query_param_matcher(
                {
                    "format": "host_port_user_pass",
                    "protocol": "socks5",
                    "country": "DE",
                }
            )
        ],
    )

    proxy = provider(country="de", protocol="socks5").get_proxy()

    assert proxy.country_code is None
    assert proxy.to_url() == "socks5://user:pass_country-DE@gw.example.com:1081"


@responses.activate
def test_get_proxy_formats_for_requests():
    add_lines(["203.0.113.1:8080:user:pass"])

    url = "http://user:pass@203.0.113.1:8080"
    assert provider().get_proxy().format(ProxyFormat.REQUESTS) == {
        "http": url,
        "https": url,
    }


@responses.activate
def test_service_id_is_escaped_in_the_path():
    responses.add(
        responses.GET,
        "https://dashboard.proxy.monster/api/v1/services/a%2Fb/proxy-list",
        json={"lines": []},
    )

    assert ProxyMonster(api_key="k", service_id="a/b").list_proxies() == []


@responses.activate
@pytest.mark.parametrize("status", [401, 404, 409, 429, 500])
def test_http_error(status):
    responses.add(responses.GET, URL, json={"error": {}}, status=status)

    with pytest.raises(ProxyFetchException) as error:
        provider().list_proxies()
    assert error.value.status_code == status
    assert "test-api-key" not in str(error.value)


@responses.activate
@pytest.mark.parametrize("key", ["s3cret\n", "s3cret\r\n"])
def test_key_with_a_line_break_is_not_repeated(key):
    add_lines([])

    with pytest.raises(ProxyFetchException, match="API key") as error:
        ProxyMonster(api_key=key, service_id="svc_1").list_proxies()
    assert "s3cret" not in "".join(traceback.format_exception(error.value))


@responses.activate
@pytest.mark.parametrize(
    "exception", [requests.exceptions.Timeout, requests.exceptions.ConnectionError]
)
def test_network_error(exception):
    responses.add(responses.GET, URL, body=exception("network down"))

    with pytest.raises(ProxyFetchException) as error:
        provider().list_proxies()
    assert error.value.status_code is None


@responses.activate
@pytest.mark.parametrize("body", ["not json", "{}", "[]", '{"lines": "a:1:secret:b"}'])
def test_invalid_response(body):
    responses.add(responses.GET, URL, body=body)

    with pytest.raises(ProxyInvalidResponseException) as error:
        provider().list_proxies()
    assert "secret" not in str(error.value)
    assert error.value.__context__ is None


@responses.activate
@pytest.mark.parametrize(
    "line",
    [
        "203.0.113.1",
        "host:port:user:secret",
        "host:0:user:secret",
        "host:65536:user:secret",
        "2001:0:5::1:8080:user:secret",
        {"password": "secret"},
        None,
    ],
)
def test_malformed_line(line):
    add_lines([line])

    with pytest.raises(ProxyConversionException) as error:
        provider().list_proxies()
    assert "secret" not in "".join(traceback.format_exception(error.value))


@responses.activate
def test_ipv6_line():
    add_lines(["[2001:db8::1]:8080:user:pass"])

    assert provider().get_proxy().to_url() == "http://user:pass@[2001:db8::1]:8080"


@responses.activate
def test_passes_the_configured_timeout():
    add_lines([], match=[matchers.request_kwargs_matcher({"timeout": 3})])

    assert provider(config=ProxyConfig(timeout=3)).list_proxies() == []


@pytest.mark.parametrize(
    "kwargs",
    [
        {"country": "USA"},
        {"country": "1A"},
        {"country": ""},
        {"country": "US\n"},
        {"country": 49},
        {"protocol": "https"},
    ],
)
def test_rejects_bad_arguments(kwargs):
    with pytest.raises(ValueError):
        provider(**kwargs)


@pytest.mark.parametrize("service_id", ["", ".", "..", 5, None])
def test_rejects_a_service_id_that_is_not_one(service_id):
    with pytest.raises(ValueError, match="service_id"):
        ProxyMonster(api_key="k", service_id=service_id)
