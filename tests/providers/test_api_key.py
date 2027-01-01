import re
import traceback
from unittest.mock import Mock
from urllib.parse import urlsplit

import pytest
import responses

from proxyproviders import (
    BrightData,
    ProxyConfig,
    ProxyFetchException,
    Webshare,
    proxy_provider,
)
from proxyproviders.providers import brightdata, webshare

WEBSHARE_URL = "https://proxy.webshare.io/api/v2/proxy/list"
BRIGHTDATA_URL = "https://api.brightdata.com/zone/passwords"


def fetch_from_webshare(api_key):
    return Webshare(api_key=api_key).list_proxies()


def fetch_from_brightdata(api_key):
    return BrightData(api_key=api_key, zone="zone").get_zone_passwords("zone")


both_vendors = pytest.mark.parametrize(
    "fetch, url, authorization",
    [
        pytest.param(fetch_from_webshare, WEBSHARE_URL, "Token s3cret", id="webshare"),
        pytest.param(
            fetch_from_brightdata, BRIGHTDATA_URL, "Bearer s3cret", id="brightdata"
        ),
    ],
)


@pytest.fixture
def netrc_default(tmp_path, monkeypatch):
    path = tmp_path / "netrc"
    path.write_text("default login someone password else\n")
    monkeypatch.setenv("NETRC", str(path))


def sent_authorization():
    return [call.request.headers.get("Authorization") for call in responses.calls]


@both_vendors
@pytest.mark.parametrize(
    "key", ["s3cret\n", "s3cret\r", "s3cret\r\n", "s3cret\nmore", "s3cret\u2014"]
)
@responses.activate
def test_key_that_cannot_be_sent_is_not_repeated(fetch, url, authorization, key):
    responses.get(url, json={"results": []})

    with pytest.raises(ProxyFetchException, match="API key") as caught:
        fetch(key)

    assert "s3cret" not in "".join(traceback.format_exception(caught.value))
    assert caught.value.__cause__ is caught.value.__context__ is None


@both_vendors
@responses.activate
def test_netrc_does_not_replace_the_key(fetch, url, authorization, netrc_default):
    responses.get(url, json={"results": []})

    fetch("s3cret")

    assert sent_authorization() == [authorization]


@both_vendors
@responses.activate
def test_netrc_does_not_replace_the_key_on_a_redirect(
    fetch, url, authorization, netrc_default
):
    responses.get(url, status=301, headers={"Location": url + "/?page=1"})
    responses.get(url + "/", json={"results": []})

    fetch("s3cret")

    assert sent_authorization() == [authorization, authorization]
    assert responses.calls[1].request.url == url + "/?page=1"


@both_vendors
@responses.activate
def test_redirect_to_another_host_gets_no_login(
    fetch, url, authorization, netrc_default
):
    responses.get(url, status=302, headers={"Location": "https://other.example/"})
    responses.get("https://other.example/", json={"results": []})

    fetch("s3cret")

    assert sent_authorization() == [authorization, None]


@both_vendors
@responses.activate
def test_only_the_vendor_gets_the_key_when_the_redirect_is_ambiguous(
    fetch, url, authorization
):
    vendor = urlsplit(url).hostname
    location = rf"https://evil.example\@{vendor}/"
    responses.get(url, status=302, headers={"Location": location})
    responses.get(re.compile("https://evil.example"), json={"results": []})

    fetch("s3cret")

    hosts = [urlsplit(call.request.url).hostname for call in responses.calls]
    assert hosts == [vendor, vendor]
    assert sent_authorization() == [authorization, authorization]


@responses.activate
def test_next_page_gets_the_key_after_a_redirect_to_another_host():
    responses.get(
        WEBSHARE_URL, status=302, headers={"Location": "https://other.example/"}
    )
    responses.get(WEBSHARE_URL, json={"results": [], "next": None})
    responses.get("https://other.example/", json={"results": [], "next": "more"})

    fetch_from_webshare("s3cret")

    assert sent_authorization() == ["Token s3cret", None, "Token s3cret"]


@both_vendors
@responses.activate
def test_cookies_are_kept_across_redirects(fetch, url, authorization):
    responses.get(
        url,
        status=302,
        headers={"Location": url + "/a", "Set-Cookie": "seen=1; Path=/"},
    )
    responses.get(url + "/a", status=302, headers={"Location": url + "/b"})
    responses.get(
        url + "/b",
        status=302,
        headers={"Location": url + "/c", "Set-Cookie": "seen=; Path=/; Max-Age=0"},
    )
    responses.get(url + "/c", json={"results": []})

    fetch("s3cret")

    cookies = [call.request.headers.get("Cookie") for call in responses.calls]
    assert cookies == [None, "seen=1", "seen=1", None]


@both_vendors
@responses.activate
def test_endless_redirect_is_a_fetch_error(fetch, url, authorization):
    responses.get(url, status=302, headers={"Location": url}, body="from the vendor")

    with pytest.raises(ProxyFetchException, match="30 redirects.$") as caught:
        fetch("s3cret")

    assert caught.value.status_code == 302
    assert len(responses.calls) == 31


@both_vendors
@responses.activate
def test_malformed_redirect_from_another_host_is_a_fetch_error(
    fetch, url, authorization
):
    other = "https://other.example"
    responses.get(url, status=302, headers={"Location": f"{other}/"})
    responses.get(f"{other}/", status=302, headers={"Location": f"{other}:port/"})

    with pytest.raises(ProxyFetchException):
        fetch("key")


@both_vendors
@pytest.mark.parametrize(
    "proxy, error",
    [
        ("http://user:s3cret#@127.0.0.1:1", ProxyFetchException),
        ("http://user:s3cret@127.0.0.1:99999", ProxyFetchException),
        ("http://127.0.0.1:1#s3cret@127.0.0.1:1", ProxyFetchException),
        ("socks://user:s3cret@127.0.0.1:1", ValueError),
        ("http://user\uff1as3cret@127.0.0.1:1", ValueError),
        ("http://user:s3cret\u20ac@127.0.0.1:1", UnicodeEncodeError),
    ],
)
def test_malformed_proxy_in_the_environment_is_not_repeated(
    fetch, url, authorization, proxy, error, monkeypatch
):
    for name, value in {"https_proxy": proxy, "no_proxy": ""}.items():
        monkeypatch.setenv(name, value)
        monkeypatch.setenv(name.upper(), value)

    with pytest.raises(error, match="not valid") as caught:
        fetch("key")

    assert "s3cret" not in "".join(traceback.format_exception(caught.value))
    assert "s3cret" not in repr(caught.value)
    assert (caught.value.__cause__ or caught.value).__context__ is None


@both_vendors
@responses.activate
def test_other_errors_keep_their_message_with_a_proxy_in_the_environment(
    fetch, url, authorization, monkeypatch
):
    monkeypatch.setenv("https_proxy", "http://user:pass@127.0.0.1:1")
    responses.get(url, status=302, headers={"Location": "ftp://other.example/"})

    with pytest.raises(ProxyFetchException, match="ftp://other.example/"):
        fetch("key")


@pytest.mark.parametrize(
    "proxies, message",
    [
        ({}, "connect timeout to 0"),
        ({"no": "localhost", "ftp": "ftp://a/b@c"}, "connect timeout to 0"),
        ({"https": "http://127.0.0.1:1"}, "the timeout"),
    ],
)
def test_error_about_the_timeout_names_it(proxies, message, monkeypatch):
    monkeypatch.setattr(proxy_provider, "getproxies", lambda: proxies)

    with pytest.raises(ValueError, match=message):
        Webshare(api_key="key", config=ProxyConfig(timeout=0)).list_proxies()


@both_vendors
def test_a_stand_in_for_requests_needs_nothing_new(
    fetch, url, authorization, monkeypatch
):
    answer = Mock(spec=["status_code", "json", "raise_for_status"], status_code=200)
    answer.json.return_value = {"results": []}
    fake = Mock(spec=["get", "request", "exceptions"])
    fake.get.return_value = fake.request.return_value = answer
    monkeypatch.setattr(webshare, "requests", fake)
    monkeypatch.setattr(brightdata, "requests", fake)

    assert fetch("s3cret") in ([], {"results": []})


@both_vendors
@responses.activate
def test_proxy_from_the_environment_is_used(fetch, url, authorization, monkeypatch):
    monkeypatch.setenv("HTTPS_PROXY", "http://corporate.example:3128")
    monkeypatch.setenv("https_proxy", "http://corporate.example:3128")
    responses.get(url, json={"results": []})

    fetch("s3cret")

    proxies = responses.calls[0].request.req_kwargs["proxies"]
    assert proxies["https"] == "http://corporate.example:3128"


@both_vendors
@pytest.mark.parametrize("status", [401, 429, 500])
@responses.activate
def test_status_code_is_on_the_exception(fetch, url, authorization, status):
    responses.get(url, status=status, json={})

    with pytest.raises(ProxyFetchException) as caught:
        fetch("s3cret")

    assert caught.value.status_code == status


@both_vendors
@responses.activate
def test_status_code_is_none_without_an_answer(fetch, url, authorization):
    with pytest.raises(ProxyFetchException) as caught:
        fetch("s3cret")

    assert caught.value.status_code is None
