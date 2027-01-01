"""RotatingSession sends real requests through local proxies, some of them broken."""

import copy
import gc
import pickle
import weakref
from unittest.mock import Mock

import pytest
import requests
import responses
from requests.auth import HTTPDigestAuth

from proxyproviders import Proxy, ProxyList, RotatingSession
from proxyproviders.algorithms import First
from tests.local_servers import BODY, dead_proxy


def session_for(proxies, **kwargs):
    session = RotatingSession(ProxyList(proxies), **kwargs)
    session.trust_env = False
    return session


def test_each_request_uses_the_next_proxy(make_http_proxy, target):
    first, second = make_http_proxy(), make_http_proxy()
    session = session_for([first.proxy(), second.proxy()])

    for _ in range(4):
        assert session.get(target.url, timeout=10).content == BODY

    assert len(first.requests) == len(second.requests) == 2
    assert session.last_proxy.port == second.port


def test_dead_proxy_is_retried_on_a_working_one(http_proxy, target):
    dead = dead_proxy()
    session = session_for([dead, http_proxy.proxy()])

    response = session.get(target.url, timeout=10)

    assert response.content == BODY
    assert http_proxy.requests == [("GET", target.url)]
    assert session.last_proxy.port == http_proxy.port
    # The dead proxy is now cooling down, so later requests skip it entirely
    assert session.provider.available_proxies() == [http_proxy.proxy()]
    assert session.get(target.url, timeout=10).content == BODY


def test_post_is_retried_when_the_proxy_was_never_reached(http_proxy, target):
    session = session_for([dead_proxy(), http_proxy.proxy()])

    response = session.post(target.url, data={"a": "1"}, timeout=10)

    assert response.content == BODY
    assert target.hits == [("POST", "/")]


def test_raises_when_every_proxy_fails(target):
    session = session_for([dead_proxy(), dead_proxy(), dead_proxy()], max_retries=2)

    with pytest.raises(requests.exceptions.ConnectionError):
        session.get(target.url, timeout=10)

    assert target.hits == []
    assert session.provider.available_proxies() == []


def test_max_retries_zero_does_not_retry(http_proxy, target):
    session = session_for([dead_proxy(), http_proxy.proxy()], max_retries=0)

    with pytest.raises(requests.exceptions.ConnectionError):
        session.get(target.url, timeout=10)

    assert http_proxy.requests == []


def test_retry_statuses_moves_on_from_a_blocked_proxy(make_http_proxy, target):
    blocked = make_http_proxy(forced_status=403)
    working = make_http_proxy()
    session = session_for([blocked.proxy(), working.proxy()], retry_statuses={403})

    response = session.get(target.url, timeout=10)

    assert response.status_code == 200
    assert len(blocked.requests) == len(working.requests) == 1
    assert session.provider.available_proxies() == [working.proxy()]


def test_status_is_returned_as_is_without_retry_statuses(make_http_proxy, target):
    blocked = make_http_proxy(forced_status=403)
    working = make_http_proxy()
    session = session_for([blocked.proxy(), working.proxy()])

    assert session.get(target.url, timeout=10).status_code == 403
    assert working.requests == []
    assert len(session.provider.available_proxies()) == 2


def test_last_response_is_returned_when_every_proxy_is_blocked(make_http_proxy, target):
    proxies = [make_http_proxy(forced_status=429).proxy() for _ in range(2)]
    session = session_for(proxies, retry_statuses={429}, max_retries=1)

    assert session.get(target.url, timeout=10).status_code == 429


def test_wrong_credentials_can_be_treated_as_a_failed_proxy(make_http_proxy, target):
    bad = make_http_proxy()
    good = make_http_proxy()
    session = session_for(
        [bad.proxy(password="wrong"), good.proxy()], retry_statuses={407}
    )

    assert session.get(target.url, timeout=10).content == BODY
    assert bad.rejected == [target.url]


def test_explicit_proxies_argument_is_left_alone(make_http_proxy, target):
    rotating, explicit = make_http_proxy(), make_http_proxy()
    session = session_for([rotating.proxy()])

    session.get(target.url, proxies=explicit.proxy().format("requests"), timeout=10)

    assert rotating.requests == []
    assert len(explicit.requests) == 1


def test_streamed_body_is_not_retried(http_proxy, target):
    session = session_for([dead_proxy(), http_proxy.proxy()])

    with pytest.raises(requests.exceptions.ConnectionError):
        session.post(target.url, data=iter([b"chunk"]), timeout=10)

    assert http_proxy.requests == []


def test_algorithm_is_passed_to_the_provider(make_http_proxy, target):
    first, second = make_http_proxy(), make_http_proxy()
    session = session_for([first.proxy(), second.proxy()], algorithm=First())

    for _ in range(3):
        session.get(target.url, timeout=10)

    assert len(first.requests) == 3
    assert second.requests == []


def test_negative_max_retries_is_refused():
    with pytest.raises(ValueError):
        RotatingSession(ProxyList(["203.0.113.1:8080"]), max_retries=-1)


#
# Regression tests: never resend what may have reached the target
#


def test_post_is_not_resent_when_the_proxy_drops_after_relaying(
    make_http_proxy, target
):
    """requests raises ProxyError here too, so the error type alone must not allow a retry."""
    flaky = make_http_proxy(behaviour="drop_after_relay")
    good = make_http_proxy()
    session = session_for([flaky.proxy(), good.proxy()])

    with pytest.raises(requests.exceptions.ConnectionError):
        session.post(target.url, data={"charge": "100"}, timeout=10)

    assert target.hits == [("POST", "/")]  # exactly once
    assert good.requests == []
    assert session.provider.available_proxies() == [good.proxy()]


def test_get_is_resent_when_the_proxy_drops_after_relaying(make_http_proxy, target):
    flaky = make_http_proxy(behaviour="drop_after_relay")
    good = make_http_proxy()
    session = session_for([flaky.proxy(), good.proxy()])

    assert session.get(target.url, timeout=10).content == BODY
    assert len(good.requests) == 1


def test_hanging_proxy_is_reported_and_get_is_retried(make_http_proxy, target):
    hanging = make_http_proxy(behaviour="hang")
    good = make_http_proxy()
    session = session_for([hanging.proxy(), good.proxy()])

    assert session.get(target.url, timeout=0.5).content == BODY
    assert session.provider.available_proxies() == [good.proxy()]


def test_hanging_proxy_does_not_resend_a_post(make_http_proxy, target):
    hanging = make_http_proxy(behaviour="hang")
    good = make_http_proxy()
    session = session_for([hanging.proxy(), good.proxy()])

    with pytest.raises(requests.exceptions.Timeout):
        session.post(target.url, data={"a": "1"}, timeout=0.5)

    assert good.requests == []
    assert session.provider.available_proxies() == [good.proxy()]


def test_file_upload_is_not_retried(http_proxy, target, tmp_path):
    """A file is read to the end on the first attempt; a retry would upload nothing."""
    upload = tmp_path / "payload.txt"
    upload.write_text("IMPORTANT-PAYLOAD")
    session = session_for([dead_proxy(), http_proxy.proxy()])

    with open(upload, "rb") as handle:
        with pytest.raises(requests.exceptions.ConnectionError):
            session.post(target.url, files={"f": handle}, timeout=10)

    assert target.hits == []
    assert http_proxy.requests == []


def test_json_body_is_retried(http_proxy, target):
    session = session_for([dead_proxy(), http_proxy.proxy()])

    assert session.post(target.url, json={"a": 1}, timeout=10).content == BODY
    assert target.hits == [("POST", "/")]


def test_wrong_credentials_are_a_failed_proxy_by_default(make_http_proxy, target):
    """A 407 for an http URL is taken to be the proxy's, so it needs no opt-in."""
    bad, good = make_http_proxy(), make_http_proxy()
    session = session_for([bad.proxy(password="wrong"), good.proxy()])

    assert session.get(target.url, timeout=10).content == BODY
    assert session.provider.available_proxies() == [good.proxy()]


def test_prepared_request_sent_with_send_is_rotated(http_proxy, target):
    """session.send() must not skip the proxy and go out directly."""
    session = session_for([dead_proxy(), http_proxy.proxy()])
    prepared = session.prepare_request(requests.Request("GET", target.url))

    response = session.send(prepared, timeout=10)

    assert response.content == BODY
    assert http_proxy.requests == [("GET", target.url)]


def test_send_with_explicit_proxies_is_left_alone(make_http_proxy, target):
    rotating, explicit = make_http_proxy(), make_http_proxy()
    session = session_for([rotating.proxy()])
    prepared = session.prepare_request(requests.Request("GET", target.url))

    session.send(prepared, proxies=explicit.proxy().format("requests"), timeout=10)

    assert rotating.requests == []
    assert len(explicit.requests) == 1


def test_each_request_goes_through_exactly_one_proxy_call(http_proxy, target):
    """The nested send() that requests makes must not rotate a second time."""
    session = session_for([http_proxy.proxy()])
    calls = []
    original = session.provider.get_proxy
    session.provider.get_proxy = lambda *a, **k: calls.append(1) or original(*a, **k)

    session.get(target.url, timeout=10)

    assert len(calls) == 1


def test_positional_arguments_are_accepted_like_requests(http_proxy, target):
    session = session_for([http_proxy.proxy()])

    response = session.request("GET", target.url, {"q": "1"}, None, None)

    assert response.content == BODY
    assert http_proxy.requests == [("GET", target.url + "?q=1")]


def test_tls_error_does_not_blame_the_proxy(http_proxy, monkeypatch):
    session = session_for([http_proxy.proxy()])

    def fail(self, request, **kwargs):
        raise requests.exceptions.SSLError("certificate verify failed")

    monkeypatch.setattr(requests.Session, "send", fail)
    with pytest.raises(requests.exceptions.SSLError):
        session.get("https://example.invalid/", timeout=10)

    assert len(session.provider.available_proxies()) == 1


def test_environment_proxies_do_not_replace_rotation(http_proxy, target, monkeypatch):
    """With trust_env on, HTTP_PROXY in the environment must not win over the provider."""
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:9")
    monkeypatch.setenv("http_proxy", "http://127.0.0.1:9")
    monkeypatch.delenv("NO_PROXY", raising=False)
    monkeypatch.delenv("no_proxy", raising=False)
    session = RotatingSession(ProxyList([http_proxy.proxy()]))

    assert session.get(target.url, timeout=10).content == BODY
    assert http_proxy.requests == [("GET", target.url)]


def test_post_is_retried_when_the_tunnel_cannot_be_opened(make_http_proxy):
    """For an https target a refused CONNECT means nothing reached the target."""
    first, second = make_http_proxy(), make_http_proxy()  # neither supports CONNECT
    session = session_for([first.proxy(), second.proxy()], max_retries=1)

    with pytest.raises(
        requests.exceptions.ProxyError, match="Tunnel connection failed"
    ):
        session.post("https://example.invalid/", data={"a": "1"}, timeout=10)

    # Both proxies were tried, which only happens if the failure counts as never sent
    assert session.provider.available_proxies() == []


def test_never_sent_recognises_a_connect_timeout_but_not_a_bare_proxy_error():
    from proxyproviders.session import _never_sent

    assert _never_sent(requests.exceptions.ConnectTimeout("timed out"))
    assert not _never_sent(requests.exceptions.ProxyError("connection dropped"))
    assert not _never_sent(requests.exceptions.ReadTimeout("slow"))


def test_post_is_not_resent_when_made_while_handling_another_error(
    make_http_proxy, target
):
    """Python links an error raised inside ``except`` to the one being handled. That
    earlier error says nothing about this request, so it must not make it look unsent."""
    flaky = make_http_proxy(behaviour="drop_after_relay")
    good = make_http_proxy()

    try:
        session_for([dead_proxy()], max_retries=0).get(target.url, timeout=10)
    except requests.exceptions.ConnectionError:
        session = session_for([flaky.proxy(), good.proxy()])
        with pytest.raises(requests.exceptions.ConnectionError):
            session.post(target.url, data={"charge": "100"}, timeout=10)

    assert target.hits == [("POST", "/")]  # exactly once
    assert good.requests == []


def test_prepared_request_sent_from_a_hook_is_rotated(make_http_proxy, target):
    first, second = make_http_proxy(), make_http_proxy()
    session = session_for([first.proxy(), second.proxy()])
    follow_up_url = target.url + "second"

    def follow_up(response, **kwargs):
        session.send(requests.Request("GET", follow_up_url).prepare(), timeout=10)

    session.get(target.url, hooks={"response": follow_up}, timeout=10)

    assert first.requests == [("GET", target.url)]
    assert second.requests == [("GET", follow_up_url)]


def send_with_request(session, url):
    return session.get(url, timeout=10)


def send_with_send(session, url):
    return session.send(requests.Request("GET", url).prepare(), timeout=10)


def send_with_merged_settings(session, url, proxies=None):
    prepared = session.prepare_request(requests.Request("GET", url))
    settings = session.merge_environment_settings(
        prepared.url, {} if proxies is None else proxies, None, None, None
    )
    return session.send(prepared, timeout=10, **settings)


@pytest.mark.parametrize("send", [send_with_request, send_with_send])
@pytest.mark.parametrize("listed, missing", [("https", "http"), ("http", "https")])
def test_url_scheme_the_proxy_does_not_list_is_refused(
    http_proxy, target, send, listed, missing
):
    proxy = http_proxy.proxy(protocols=[listed], password="hunter2")
    session = session_for([proxy, http_proxy.proxy()])

    with pytest.raises(requests.exceptions.InvalidSchema) as refused:
        send(session, target.url.replace("http", missing))

    assert f"'{listed}'" in str(refused.value)
    assert f"add '{missing}' to its protocols" in str(refused.value)
    assert "hunter2" not in str(refused.value)
    assert proxy.proxy_address not in str(refused.value)
    assert target.hits == http_proxy.requests == http_proxy.rejected == []
    assert session.last_proxy == proxy
    assert len(session.provider.available_proxies()) == 2


@responses.activate
@pytest.mark.parametrize("send", [send_with_request, send_with_send])
def test_redirect_to_a_scheme_the_proxy_does_not_list_is_refused(http_proxy, send):
    responses.get(
        "http://example.com/", status=302, headers={"Location": "https://example.com/"}
    )
    responses.get("https://example.com/")
    session = session_for([http_proxy.proxy(protocols=["http"])])

    with pytest.raises(requests.exceptions.InvalidSchema) as refused:
        send(session, "http://example.com/")

    assert refused.value.request.url == "https://example.com/"
    assert "redirected had already been sent" in str(refused.value)

    assert [call.request.url for call in responses.calls] == ["http://example.com/"]
    assert len(session.provider.available_proxies()) == 1


@responses.activate
def test_hook_that_forwards_its_proxies_does_not_send_directly(http_proxy):
    responses.get("http://example.com/")
    responses.get("https://example.com/")
    session = session_for([http_proxy.proxy(protocols=["http"])])

    def follow_up(response, **kwargs):
        session.send(
            requests.Request("GET", "https://example.com/").prepare(), **kwargs
        )

    with pytest.raises(requests.exceptions.InvalidSchema):
        session.get("http://example.com/", hooks={"response": follow_up})

    assert [call.request.url for call in responses.calls] == ["http://example.com/"]


@pytest.mark.parametrize("send_name", ["request", "send"])
def test_explicit_map_without_the_url_scheme_is_sent_as_given_from_a_hook(
    http_proxy, target, send_name
):
    session = session_for([http_proxy.proxy()])
    explicit = {"https": "http://127.0.0.1:9"}

    def follow_up(response, **kwargs):
        if send_name == "request":
            session.get(target.url + "second", proxies=explicit, timeout=10)
        else:
            prepared = requests.Request("GET", target.url + "second").prepare()
            session.send(prepared, proxies=explicit, timeout=10)

    session.get(target.url, hooks={"response": follow_up}, timeout=10)

    assert http_proxy.requests == [("GET", target.url)]
    assert target.hits == [("GET", "/"), ("GET", "/second")]


def test_map_with_only_none_values_is_rotated_from_a_hook_too(make_http_proxy, target):
    first, second = make_http_proxy(), make_http_proxy()
    session = session_for([first.proxy(), second.proxy()])
    nones = {"http": None, "https": None}
    follow_up_url = target.url + "second"

    def follow_up(response, **kwargs):
        if response.url == target.url:
            session.get(follow_up_url, proxies=nones, timeout=10)

    session.get(target.url, proxies=nones, hooks={"response": follow_up}, timeout=10)

    assert first.requests == [("GET", target.url)]
    assert second.requests == [("GET", follow_up_url)]


def test_map_with_empty_strings_is_sent_without_a_proxy(http_proxy, target):
    session = session_for([http_proxy.proxy()])

    session.get(target.url, proxies={"http": "", "https": ""}, timeout=10)

    assert target.hits == [("GET", "/")]
    assert http_proxy.requests == []


def test_url_with_its_own_mounted_adapter_needs_no_proxy(http_proxy):
    class LocalAdapter(requests.adapters.BaseAdapter):
        def send(self, request, **kwargs):
            response = requests.Response()
            response.status_code = 200
            response.raw = None
            response._content = BODY
            return response

    session = session_for([http_proxy.proxy()])
    session.mount("local://", LocalAdapter())

    assert session.get("local://example").content == BODY


@pytest.mark.parametrize("key", ["http", "all"])
def test_session_proxies_can_cover_a_scheme_the_proxy_does_not_list(
    make_http_proxy, target, key
):
    rotating, fallback = make_http_proxy(), make_http_proxy()
    session = session_for([rotating.proxy(protocols=["https"])])
    session.proxies = {key: fallback.proxy().to_url()}

    assert session.get(target.url, timeout=10).content == BODY
    assert fallback.requests == [("GET", target.url)]


@pytest.fixture
def clean_environment(monkeypatch):
    for name in ("http_proxy", "https_proxy", "all_proxy", "no_proxy"):
        monkeypatch.delenv(name, raising=False)
        monkeypatch.delenv(name.upper(), raising=False)
    return monkeypatch


@pytest.mark.parametrize("proxies", [None, {"http": None, "https": None}])
def test_environment_can_cover_a_scheme_the_proxy_does_not_list(
    make_http_proxy, target, clean_environment, proxies
):
    rotating, fallback = make_http_proxy(), make_http_proxy()
    clean_environment.setenv("http_proxy", fallback.proxy().to_url())
    session = RotatingSession(ProxyList([rotating.proxy(protocols=["https"])]))

    assert session.get(target.url, proxies=proxies, timeout=10).content == BODY
    assert fallback.requests == [("GET", target.url)]


@pytest.mark.parametrize("name", ["no_proxy", "http_proxy", "https_proxy"])
@pytest.mark.parametrize("proxies", [{}, {"http": None, "https": None}])
def test_environment_settings_merged_for_send_do_not_replace_rotation(
    http_proxy, target, clean_environment, name, proxies
):
    clean_environment.setenv(name, "http://127.0.0.1:9")
    session = RotatingSession(ProxyList([http_proxy.proxy()]))
    reused = dict(proxies)

    for _ in range(2):
        assert send_with_merged_settings(session, target.url, reused).content == BODY
        assert session.get(target.url, proxies=reused, timeout=10).content == BODY

    assert http_proxy.requests == [("GET", target.url)] * 4


def test_none_values_turn_off_session_proxies_in_merged_settings(
    http_proxy, target, clean_environment
):
    clean_environment.setenv("no_proxy", "internal.example")
    session = RotatingSession(ProxyList([http_proxy.proxy()]))
    session.proxies = {"http": "http://127.0.0.1:9"}

    send_with_merged_settings(session, target.url, {"http": None})

    assert http_proxy.requests == [("GET", target.url)]


def test_session_proxies_for_the_other_scheme_do_not_replace_rotation(
    http_proxy, target
):
    session = session_for([http_proxy.proxy()])
    session.proxies = {"https": "http://127.0.0.1:9"}

    send_with_merged_settings(session, target.url)

    assert http_proxy.requests == [("GET", target.url)]


def test_merging_without_a_map_gives_requests_none_rather_than_an_empty_map(
    monkeypatch,
):
    received = []

    def merge(self, url, proxies, *rest):
        received.append(proxies)
        return {"proxies": {}}

    monkeypatch.setattr(requests.Session, "merge_environment_settings", merge)
    session = RotatingSession(ProxyList(["203.0.113.1:8080"]))

    session.merge_environment_settings("http://example.com/", None, None, None, None)

    assert received == [None]


@responses.activate
def test_send_with_only_none_values_is_sent_as_given(http_proxy):
    responses.get("http://example.com/")
    session = session_for([http_proxy.proxy()])
    nones = {"http": None, "https": None}

    session.send(
        requests.Request("GET", "http://example.com/").prepare(), proxies=nones
    )

    assert responses.calls[0].request.req_kwargs["proxies"] == nones
    assert session.last_proxy is None


def test_proxy_that_formats_to_an_empty_map_does_not_recurse(target):
    class Unproxied(Proxy):
        def format(self, *args, **kwargs):
            return {}

    session = session_for([Unproxied.from_string("203.0.113.1:8080")])

    assert send_with_send(session, target.url).content == BODY


def test_merged_settings_keep_everything_but_the_proxies(clean_environment):
    clean_environment.setenv("http_proxy", "http://127.0.0.1:9")
    session = RotatingSession(ProxyList(["203.0.113.1:8080"]))

    settings = session.merge_environment_settings(
        "http://example.com/", {}, True, False, "client.pem"
    )

    assert settings == {
        "proxies": {},
        "stream": True,
        "verify": False,
        "cert": "client.pem",
    }


@pytest.mark.parametrize("send", [send_with_request, send_with_merged_settings])
@pytest.mark.parametrize("key", ["http", "http://127.0.0.1"])
def test_session_proxies_can_exempt_a_url_the_proxy_does_not_list(
    http_proxy, target, send, key
):
    session = session_for([http_proxy.proxy(protocols=["https"])])
    session.proxies = {key: ""}

    assert send(session, target.url).content == BODY
    assert http_proxy.requests == []


@responses.activate
@pytest.mark.parametrize("send", [send_with_request, send_with_send])
def test_environment_can_cover_a_redirect_to_a_scheme_the_proxy_does_not_list(
    http_proxy, clean_environment, send
):
    clean_environment.setenv("https_proxy", "http://203.0.113.1:8080")
    responses.get(
        "http://example.com/", status=302, headers={"Location": "https://example.com/"}
    )
    responses.get("https://example.com/")
    session = RotatingSession(ProxyList([http_proxy.proxy(protocols=["http"])]))

    send(session, "http://example.com/")

    redirected = responses.calls[1].request
    assert redirected.url == "https://example.com/"
    assert redirected.req_kwargs["proxies"]["https"] == "http://203.0.113.1:8080"


def test_proxy_login_is_not_kept_on_a_redirected_request(http_proxy, target):
    session = session_for([http_proxy.proxy()])

    response = session.get(target.url + "redirect", timeout=10)

    assert response.content == BODY
    assert "Proxy-Authorization" not in response.request.headers
    assert http_proxy.requests == [
        ("GET", target.url + "redirect"),
        ("GET", target.url),
    ]
    assert http_proxy.rejected == []


@responses.activate
def test_socks_login_is_not_sent_to_the_target_after_a_redirect(http_proxy):
    responses.get("http://example.com/", status=302, headers={"Location": "/next"})
    responses.get("http://example.com/next")
    session = session_for([http_proxy.proxy(protocols=["socks5"])])

    session.get("http://example.com/")

    assert len(responses.calls) == 2
    assert "Proxy-Authorization" not in responses.calls[1].request.headers


@pytest.mark.parametrize("method, sent", [("POST", 1), ("GET", 2)])
def test_only_a_get_is_resent_when_its_redirect_cannot_be_followed(
    make_http_proxy, target, method, sent
):
    target.routes["/pay"] = (303, "https://example.invalid/")
    first, second = make_http_proxy(), make_http_proxy()
    session = session_for([first.proxy(), second.proxy()], max_retries=1)

    with pytest.raises(requests.exceptions.ProxyError):
        session.request(method, target.url + "pay", timeout=10)

    assert target.hits == [(method, "/pay")] * sent
    assert len(session.provider.available_proxies()) == 2 - sent


def send_from_hook_directly(session):
    requests.get(f"http://127.0.0.1:{dead_proxy().port}/", timeout=10)


def send_from_hook_with_send(session):
    prepared = requests.Request("GET", "http://example.invalid/").prepare()
    session.send(prepared, proxies=dead_proxy().format("requests"), timeout=10)


def send_from_hook_with_rotation(session):
    session_for([dead_proxy()]).get("http://example.invalid/", timeout=10)


@pytest.mark.parametrize("method, sent", [("POST", 1), ("GET", 2)])
@pytest.mark.parametrize(
    "send_from_hook",
    [send_from_hook_directly, send_from_hook_with_send, send_from_hook_with_rotation],
)
def test_failed_request_of_a_hook_neither_resends_a_post_nor_blames_the_proxy(
    make_http_proxy, target, clean_environment, send_from_hook, method, sent
):
    proxies = [make_http_proxy().proxy(), make_http_proxy().proxy()]
    session = session_for(proxies, max_retries=1)

    with pytest.raises(requests.exceptions.ConnectionError):
        session.request(
            method,
            target.url,
            hooks={"response": lambda response, **kwargs: send_from_hook(session)},
            timeout=10,
        )

    assert target.hits == [(method, "/")] * sent
    assert session.provider.available_proxies() == proxies


@pytest.mark.parametrize("method, sent", [("POST", 1), ("GET", 2)])
def test_failed_request_of_an_auth_handler_counts_against_the_proxy(
    make_http_proxy, target, method, sent
):
    session = session_for(
        [make_http_proxy().proxy(), make_http_proxy().proxy()], max_retries=1
    )

    def authenticate(response, **kwargs):
        prepared = requests.Request("GET", "https://example.invalid/").prepare()
        return response.connection.send(prepared, **kwargs)

    with pytest.raises(requests.exceptions.ProxyError):
        session.request(
            method, target.url, hooks={"response": authenticate}, timeout=10
        )

    assert target.hits == [(method, "/")] * sent
    assert len(session.provider.available_proxies()) == 2 - sent


@pytest.mark.parametrize("method, sent", [("POST", 1), ("GET", 2)])
def test_failed_request_that_a_hook_sent_through_the_proxy_counts_against_it(
    make_http_proxy, target, method, sent
):
    session = session_for(
        [make_http_proxy().proxy(), make_http_proxy().proxy()], max_retries=1
    )

    def follow_up(response, **kwargs):
        prepared = requests.Request("GET", "https://example.invalid/").prepare()
        session.send(prepared, **kwargs)

    with pytest.raises(requests.exceptions.ProxyError):
        session.request(method, target.url, hooks={"response": follow_up}, timeout=10)

    assert target.hits == [(method, "/")] * sent
    assert len(session.provider.available_proxies()) == 2 - sent


@pytest.mark.parametrize("through_session", [False, True])
def test_post_is_resent_when_a_hook_could_not_send_the_same_post_again(
    make_http_proxy, target, through_session
):
    closing, working = make_http_proxy(), make_http_proxy()
    session = session_for([closing.proxy(), working.proxy()])

    def authenticate(response, **kwargs):
        closing.close()
        again = response.request.copy()
        again.hooks = {}
        sender = session if through_session else response.connection
        return sender.send(again, **kwargs)

    session.post(target.url, hooks={"response": authenticate}, timeout=10)

    assert target.hits == [("POST", "/")] * 3
    assert session.provider.available_proxies() == [working.proxy()]


@pytest.mark.parametrize("method, sent", [("POST", 1), ("GET", 2)])
def test_only_a_get_is_resent_for_the_status_of_a_redirected_page(
    make_http_proxy, target, method, sent
):
    target.routes["/order"] = (302, "/limited")
    target.routes["/limited"] = (429, None)
    first, second = make_http_proxy(), make_http_proxy()
    session = session_for(
        [first.proxy(), second.proxy()], retry_statuses={429}, max_retries=1
    )

    response = session.request(method, target.url + "order", timeout=10)

    assert response.status_code == 429
    assert target.hits == [(method, "/order"), ("GET", "/limited")] * sent
    assert len(session.provider.available_proxies()) == 2 - sent


@pytest.mark.parametrize("hook_method", ["GET", "POST"])
@pytest.mark.parametrize("method, sent", [("POST", 1), ("GET", 2)])
def test_status_of_a_page_the_hook_returned_neither_resends_a_post_nor_blames_the_proxy(
    make_http_proxy, target, clean_environment, method, sent, hook_method
):
    target.routes["/job"] = (429, None)
    proxies = [make_http_proxy().proxy(), make_http_proxy().proxy()]
    session = session_for(proxies, retry_statuses={429}, max_retries=1)

    def poll(response, **kwargs):
        return requests.request(hook_method, target.url + "job", timeout=10)

    response = session.request(method, target.url, hooks={"response": poll}, timeout=10)

    assert response.status_code == 429
    assert target.hits == [(method, "/"), (hook_method, "/job")] * sent
    assert session.provider.available_proxies() == proxies


@responses.activate
def test_post_is_not_resent_for_another_post_of_its_hook_to_the_same_url(
    make_http_proxy,
):
    url = "http://example.com/graphql"
    responses.post(url)
    responses.post(url, status=429)
    proxies = [make_http_proxy().proxy(), make_http_proxy().proxy()]
    session = session_for(proxies, retry_statuses={429})

    def poll(response, **kwargs):
        return requests.post(url, data="status")

    assert session.post(url, data="order", hooks={"response": poll}).status_code == 429
    assert [call.request.body for call in responses.calls] == ["order", "status"]
    assert session.provider.available_proxies() == proxies


def test_post_resent_by_an_auth_handler_is_retried_for_a_retry_status(
    make_http_proxy, target
):
    target.routes["/limited"] = (429, None)
    session = session_for(
        [make_http_proxy().proxy(), make_http_proxy().proxy()],
        retry_statuses={429},
        max_retries=1,
    )

    def authenticate(response, **kwargs):
        authenticated = response.connection.send(response.request.copy(), **kwargs)
        authenticated.history.append(response)
        return authenticated

    session.post(target.url + "limited", hooks={"response": authenticate}, timeout=10)

    assert target.hits == [("POST", "/limited")] * 4
    assert session.provider.available_proxies() == []


def test_failed_request_for_a_token_does_not_blame_the_proxy(
    http_proxy, target, clean_environment
):
    session = session_for([http_proxy.proxy()])

    with pytest.raises(requests.exceptions.ConnectionError):
        session.post(target.url, auth=lambda _: send_from_hook_directly(session))

    assert target.hits == []
    assert len(session.provider.available_proxies()) == 1


def test_sent_request_is_not_kept_in_memory(http_proxy, target):
    session = session_for([http_proxy.proxy()])
    request = session.prepare_request(requests.Request("POST", target.url, data=b"a"))
    reference = weakref.ref(request)

    session.send(request, timeout=10)
    del request
    gc.collect()

    assert reference() is None


def test_requests_sent_with_kept_proxies_are_not_kept_in_memory(http_proxy, target):
    session = session_for([http_proxy.proxy()])
    kept, references = {}, []
    session.get(
        target.url,
        hooks={"response": lambda response, **kwargs: kept.update(kwargs["proxies"])},
        timeout=10,
    )

    for _ in range(3):
        response = session.post(target.url, proxies=kept, timeout=10)
        references.append(weakref.ref(response.request))
    del response
    gc.collect()

    assert [reference() for reference in references] == [None] * 3


@pytest.mark.parametrize(
    "duplicate",
    [copy.copy, copy.deepcopy, lambda value: pickle.loads(pickle.dumps(value))],
)
def test_proxies_given_to_a_hook_can_be_copied(http_proxy, target, duplicate):
    session = session_for([http_proxy.proxy()])
    copies = []

    def keep(response, **kwargs):
        copies.append((kwargs["proxies"], duplicate(kwargs["proxies"])))

    session.get(
        target.url,
        auth=HTTPDigestAuth("user", "secret"),
        hooks={"response": keep},
        timeout=10,
    )

    [(given, copied)] = copies
    assert copied == given
    assert list(map(type, copied.values())) == list(map(type, given.values()))


@responses.activate
@pytest.mark.parametrize("hooks", [None, {"response": lambda response, **kwargs: None}])
@pytest.mark.parametrize("first_method", ["GET", "POST"])
def test_post_is_resent_when_a_subclass_first_sends_another_request(
    make_http_proxy, first_method, hooks
):
    class LoggingIn(RotatingSession):
        def send(self, request, **kwargs):
            login = requests.Request(first_method, "http://example.com/login")
            super().send(login.prepare(), **kwargs)
            return super().send(request, **kwargs)

    responses.add(first_method, "http://example.com/login")
    responses.post("http://example.com/order", status=403)
    responses.post("http://example.com/order")
    blocked, working = make_http_proxy().proxy(), make_http_proxy().proxy()
    session = LoggingIn(ProxyList([blocked, working]), retry_statuses={403})

    assert session.post("http://example.com/order", hooks=hooks).status_code == 200
    assert session.provider.available_proxies() == [working]


@responses.activate
def test_redirected_post_is_not_resent_when_a_subclass_replaces_the_response(
    make_http_proxy,
):
    class Replacing(RotatingSession):
        def send(self, request, **kwargs):
            return copy.copy(super().send(request, **kwargs))

    responses.post(
        "http://example.com/order", status=302, headers={"Location": "/home"}
    )
    responses.get("http://example.com/home", status=429)
    session = Replacing(
        ProxyList([make_http_proxy().proxy(), make_http_proxy().proxy()]),
        retry_statuses={429},
    )

    assert session.post("http://example.com/order").status_code == 429
    assert [call.request.method for call in responses.calls] == ["POST", "GET"]


@responses.activate
def test_post_redirected_to_its_own_url_is_not_resent(make_http_proxy):
    url = "http://example.com/order"
    responses.post(url, status=307, headers={"Location": url})
    responses.post(url, status=429)
    session = session_for(
        [make_http_proxy().proxy(), make_http_proxy().proxy()], retry_statuses={429}
    )

    assert session.post(url).status_code == 429
    assert len(responses.calls) == 2
    assert len(session.provider.available_proxies()) == 1


@pytest.mark.parametrize("patched", ["request", "send"])
def test_mocked_response_with_a_retry_status_is_retried(monkeypatch, patched):
    answers = []

    def answer(self, *args, **kwargs):
        request = {"request": args[0]} if patched == "send" else {}
        answers.append(Mock(spec=requests.Response, status_code=429, **request))
        return answers[-1]

    monkeypatch.setattr(requests.Session, patched, answer)
    session = session_for([dead_proxy(), dead_proxy()], retry_statuses={429})

    assert session.post("http://example.invalid/") is answers[-1]
    assert len(answers) == 3
    assert session.provider.available_proxies() == []


@pytest.mark.parametrize("changes_a_copy", [False, True])
def test_post_is_resent_for_a_retry_status_when_its_adapter_changes_the_url(
    make_http_proxy, target, changes_a_copy
):
    class KeyAdapter(requests.adapters.HTTPAdapter):
        def send(self, request, **kwargs):
            if changes_a_copy:
                request = request.copy()
            request.url += "?key=1"
            return super().send(request, **kwargs)

    blocked, working = make_http_proxy(forced_status=429), make_http_proxy()
    session = session_for([blocked.proxy(), working.proxy()], retry_statuses={429})
    session.mount("http://", KeyAdapter())

    assert session.post(target.url, timeout=10).content == BODY
    assert session.provider.available_proxies() == [working.proxy()]


def test_error_from_an_adapter_for_another_scheme_is_a_failed_proxy():
    session = session_for([dead_proxy(), dead_proxy()], max_retries=1)
    session.mount("mock://", Mock(send=Mock(side_effect=requests.ConnectionError)))

    with pytest.raises(requests.exceptions.ConnectionError):
        session.get("mock://example/")

    assert session.provider.available_proxies() == []


def test_post_answered_directly_with_a_retry_status_is_resent(make_http_proxy, target):
    blocked, working = make_http_proxy(forced_status=429), make_http_proxy()
    session = session_for([blocked.proxy(), working.proxy()], retry_statuses={429})

    assert session.post(target.url, data={"a": "1"}, timeout=10).content == BODY
    assert len(blocked.requests) == len(working.requests) == 1


@responses.activate
@pytest.mark.parametrize(
    "method, retry_statuses, sent, blamed",
    [("POST", (), 1, 0), ("GET", (), 2, 0), ("POST", {407}, 2, 2)],
)
def test_407_from_an_https_target_is_not_the_proxys_unless_listed(
    make_http_proxy, method, retry_statuses, sent, blamed
):
    responses.add(method, "https://example.com/", status=407)
    session = session_for(
        [make_http_proxy().proxy(), make_http_proxy().proxy()],
        retry_statuses=retry_statuses,
        max_retries=1,
    )

    assert session.request(method, "https://example.com/").status_code == 407
    assert len(responses.calls) == sent
    assert len(session.provider.available_proxies()) == 2 - blamed


@responses.activate
def test_copy_of_a_subclass_that_lists_its_attributes_handles_a_407(http_proxy):
    class Copyable(RotatingSession):
        __attrs__ = [
            *requests.Session.__attrs__,
            *("provider", "algorithm", "max_retries", "retry_statuses"),
        ]

    responses.post("https://example.com/", status=407)
    session = copy.copy(Copyable(ProxyList([http_proxy.proxy()])))

    assert session.post("https://example.com/").status_code == 407
    assert len(responses.calls) == 1


def read_body(response, **kwargs):
    assert response.content


@pytest.mark.parametrize("hooks", [None, {"response": read_body}])
def test_body_cut_short_is_a_failed_proxy(make_http_proxy, target, hooks):
    cutting, good = make_http_proxy(behaviour="cut_body"), make_http_proxy()
    session = session_for([cutting.proxy(), good.proxy()])

    assert session.get(target.url, hooks=hooks, timeout=10).content == BODY
    assert session.provider.available_proxies() == [good.proxy()]


def test_body_cut_short_does_not_resend_a_post(make_http_proxy, target):
    cutting, good = make_http_proxy(behaviour="cut_body"), make_http_proxy()
    session = session_for([cutting.proxy(), good.proxy()])

    with pytest.raises(requests.exceptions.ChunkedEncodingError):
        session.post(target.url, timeout=10)

    assert target.hits == [("POST", "/")]
    assert session.provider.available_proxies() == [good.proxy()]


def test_body_cut_short_for_a_hook_is_raised_as_it_is(make_http_proxy, target):
    cutting = make_http_proxy(behaviour="cut_body").proxy().format("requests")
    proxies = [make_http_proxy().proxy(), make_http_proxy().proxy()]
    session = session_for(proxies)

    def follow_up(response, **kwargs):
        requests.get(target.url + "second", proxies=cutting, timeout=10)

    with pytest.raises(requests.exceptions.ChunkedEncodingError):
        session.get(target.url, hooks={"response": follow_up}, timeout=10)

    assert target.hits == [("GET", "/"), ("GET", "/second")]
    assert session.provider.available_proxies() == proxies


@pytest.mark.parametrize("method, tried", [("POST", 1), ("GET", 2)])
def test_tunnel_closed_after_it_opened_is_a_failed_proxy(
    make_http_proxy, method, tried
):
    proxies = [make_http_proxy(behaviour="close_tunnel") for _ in range(2)]
    session = session_for([p.proxy() for p in proxies], max_retries=1)

    with pytest.raises(requests.exceptions.SSLError):
        session.request(method, "https://example.invalid/", timeout=10)

    assert sum(len(p.requests) for p in proxies) == tried
    assert len(session.provider.available_proxies()) == 2 - tried


def test_proxy_is_not_blamed_for_a_request_that_used_session_proxies(http_proxy):
    session = session_for([http_proxy.proxy(protocols=["https"])])
    session.proxies = {"http": dead_proxy().to_url()}

    with pytest.raises(requests.exceptions.ProxyError):
        session.get("http://example.invalid/", timeout=10)

    assert len(session.provider.available_proxies()) == 1


def test_proxy_is_not_blamed_for_a_status_that_came_through_session_proxies(
    make_http_proxy, target
):
    target.routes["/limited"] = (429, None)
    session = session_for(
        [make_http_proxy().proxy(protocols=["https"])], retry_statuses={429}
    )
    session.proxies = {"http": make_http_proxy().proxy().to_url()}

    assert session.get(target.url + "limited", timeout=10).status_code == 429
    assert len(session.provider.available_proxies()) == 1
