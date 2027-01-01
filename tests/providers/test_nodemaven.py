import pytest
import requests
import responses

from proxyproviders import NodeMaven, ProxyConfig, ProxyFormat
from proxyproviders.exceptions import ProxyFetchException, ProxyInvalidResponseException

USERS_ME = "https://dashboard.nodemaven.com/api/v2/base/users/me"
ACCOUNT = {
    "proxy_username": "apiuser",
    "proxy_password": "apipass",
    "email": "user@example.com",
    "data": 1073741824,
    "subscription_status": "active",
    "is_traffic_frozen": "false",
}


def provider(**kwargs):
    if "api_key" not in kwargs:
        kwargs.setdefault("username", "user")
        kwargs.setdefault("password", "pass")
    return NodeMaven(**kwargs)


def test_default_is_one_sticky_session():
    proxies = provider().list_proxies()
    assert len(proxies) == 1
    proxy = proxies[0]
    assert proxy.proxy_address == "gate.nodemaven.com"
    assert proxy.port == 8080
    assert proxy.protocols == ["http", "https"]
    assert proxy.username == f"user-sid-{proxy.id}"
    assert proxy.password == "pass"


def test_sessions_get_distinct_hex_ids():
    proxies = provider(sessions=5).list_proxies()
    ids = [p.id for p in proxies]
    assert len(set(ids)) == 5
    for p in proxies:
        int(p.id, 16)  # hex, so no '-' inside the session id
        assert len(p.id) == 12


def test_proxies_do_not_share_a_protocols_list():
    first, second = provider(sessions=2).list_proxies()
    assert first.protocols is not second.protocols


def test_targeting_and_ttl_go_into_the_username():
    proxy = provider(
        username_suffix="-country-us-region-california", ttl="30m"
    ).list_proxies()[0]
    assert proxy.username == f"user-country-us-region-california-sid-{proxy.id}-ttl-30m"


def test_zero_sessions_returns_one_rotating_proxy():
    proxies = provider(sessions=0, username_suffix="-country-de").list_proxies()
    assert len(proxies) == 1
    assert proxies[0].id == "rotating"
    assert proxies[0].username == "user-country-de"


def test_refresh_keeps_the_same_sessions():
    nm = provider(sessions=2, config=ProxyConfig(refresh_interval=0))
    first = [p.username for p in nm.list_proxies()]
    assert [p.username for p in nm.list_proxies(force_refresh=True)] == first


def test_requests_format_is_an_http_proxy():
    proxy = provider().get_proxy()
    url = proxy.format(ProxyFormat.REQUESTS)["https"]
    assert url.startswith("http://")
    assert url.endswith("@gate.nodemaven.com:8080")


@pytest.mark.parametrize(
    "kwargs",
    [
        {"username": ""},
        {"password": ""},
        {"username": None, "password": None},
        {"api_key": "key", "username": "user"},
        {"api_key": "key", "password": "pass"},
        {"sessions": -1},
        {"sessions": None},
        {"sessions": "3"},
        {"sessions": 2.0},
        {"sessions": True},
        {"username": "user-sid-abc"},
        {"username": "user-country-us-sid-abc"},
        {"username": "user-ttl-30m"},
        {"username_suffix": "-country-us-sid-abc"},
        {"username_suffix": "-country-us-ttl-1h"},
        {"username_suffix": "country-us"},
        {"username_suffix": "-country-us-"},
        {"username_suffix": "-country"},
        {"username_suffix": "-city-new york"},
        {"ttl": "1h-country-ru"},
        {"ttl": "30"},
        {"ttl": 30},
        {"ttl": "30s"},
        {"ttl": "1d"},
        {"ttl": "10M"},
        {"ttl": "0m"},
        {"ttl": "25h"},
        {"ttl": "1441m"},
        {"ttl": "30m", "sessions": 0},
    ],
)
def test_invalid_arguments_are_refused(kwargs):
    with pytest.raises(ValueError):
        provider(**kwargs)


@pytest.mark.parametrize("ttl", ["1m", "59m", "1h", "24h", "1440m"])
def test_ttl_bounds_are_accepted(ttl):
    proxy = provider(ttl=ttl).list_proxies()[0]
    assert proxy.username.endswith(f"-ttl-{ttl}")


@responses.activate
def test_api_key_reads_credentials_from_users_me():
    responses.add(responses.GET, USERS_ME, json=ACCOUNT, status=200)
    proxies = NodeMaven(
        api_key="key", sessions=2, username_suffix="-country-us"
    ).list_proxies()
    assert len(proxies) == 2
    for proxy in proxies:
        assert proxy.username == f"apiuser-country-us-sid-{proxy.id}"
        assert proxy.password == "apipass"
    call = responses.calls[0]
    assert call.request.headers["Authorization"] == "x-api-key key"


def test_api_call_passes_the_timeout(monkeypatch):
    seen = {}

    class Answer:
        status_code = 200

        @staticmethod
        def json():
            return ACCOUNT

    def fake_get(url, **kwargs):
        seen.update(kwargs)
        return Answer()

    monkeypatch.setattr(requests, "get", fake_get)
    NodeMaven(api_key="key", config=ProxyConfig(timeout=7)).list_proxies()
    assert seen["timeout"] == 7
    assert seen["allow_redirects"] is False


@responses.activate
@pytest.mark.parametrize("status", [302, 401, 403, 500])
def test_api_error_status_raises_fetch_exception(status):
    responses.add(responses.GET, USERS_ME, json={"error": {"code": "x"}}, status=status)
    with pytest.raises(ProxyFetchException) as raised:
        NodeMaven(api_key="key").list_proxies()
    assert raised.value.status_code == status


@responses.activate
def test_api_connection_error_raises_fetch_exception():
    responses.add(responses.GET, USERS_ME, body=requests.exceptions.ConnectTimeout())
    with pytest.raises(ProxyFetchException):
        NodeMaven(api_key="key").list_proxies()


@responses.activate
def test_non_json_answer_raises_invalid_response():
    responses.add(responses.GET, USERS_ME, body="<html>", status=200)
    with pytest.raises(ProxyInvalidResponseException):
        NodeMaven(api_key="key").list_proxies()


@responses.activate
@pytest.mark.parametrize(
    "body",
    [
        {"email": "user@example.com"},
        ["not", "an", "object"],
        {"proxy_username": "apiuser", "proxy_password": None},
    ],
)
def test_answer_without_credentials_raises_invalid_response(body):
    responses.add(responses.GET, USERS_ME, json=body, status=200)
    with pytest.raises(ProxyInvalidResponseException):
        NodeMaven(api_key="key").list_proxies()


@responses.activate
def test_error_messages_never_carry_the_password():
    body = dict(ACCOUNT, proxy_username=None)
    responses.add(responses.GET, USERS_ME, json=body, status=200)
    with pytest.raises(ProxyInvalidResponseException) as raised:
        NodeMaven(api_key="key").list_proxies()
    assert "apipass" not in str(raised.value)
