import traceback

import pytest
import responses

from proxyproviders import BrightData, ProxyFetchException, Webshare

WEBSHARE_URL = "https://proxy.webshare.io/api/v2/proxy/list"
BRIGHTDATA_URL = "https://api.brightdata.com/zone/get_active_zones"


def fetch_from_webshare(api_key):
    return Webshare(api_key=api_key).list_proxies()


def fetch_from_brightdata(api_key):
    return BrightData(api_key=api_key, zone="zone").get_active_zones()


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
    "key", ["s3cret\n", "s3cret\r\n", "s3cret\nmore", "s3cret\u2014"]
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
def test_endless_redirect_is_a_fetch_error(fetch, url, authorization):
    responses.get(url, status=302, headers={"Location": url})

    with pytest.raises(ProxyFetchException):
        fetch("s3cret")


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
