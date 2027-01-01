"""report_failure / report_success: opt-in feedback that get_proxy() acts on."""

import math
import sys
import time
from datetime import datetime, timedelta, timezone

import pytest

from proxyproviders import Proxy, ProxyConfig, ProxyList, ProxyProvider, proxy_provider
from proxyproviders.algorithms import First, Random


@pytest.fixture
def provider():
    return ProxyList(
        ["203.0.113.1:8080:u:p", "203.0.113.2:8080:u:p", "203.0.113.3:8080:u:p"]
    )


def addresses(proxies):
    return [p.proxy_address for p in proxies]


def expire_cooldowns(provider):
    provider._cooldowns = {
        key: until - timedelta(seconds=provider.config.failure_cooldown + 1)
        for key, until in provider._cooldowns.items()
    }


def test_nothing_changes_until_a_failure_is_reported(provider):
    assert provider.available_proxies() == provider.list_proxies()
    assert addresses(provider.get_proxy() for _ in range(4)) == [
        "203.0.113.1",
        "203.0.113.2",
        "203.0.113.3",
        "203.0.113.1",
    ]


def test_failed_proxy_is_skipped_by_every_algorithm(provider):
    first, second, third = provider.list_proxies()
    provider.report_failure(first)

    assert provider.available_proxies() == [second, third]
    assert provider.get_proxy(First()) is second
    assert {provider.get_proxy(Random()).proxy_address for _ in range(30)} == {
        "203.0.113.2",
        "203.0.113.3",
    }
    picked = {provider.get_proxy().proxy_address for _ in range(6)}
    assert picked == {"203.0.113.2", "203.0.113.3"}


def test_failed_proxy_stays_in_list_proxies(provider):
    provider.report_failure(provider.list_proxies()[0])
    assert len(provider.list_proxies()) == 3


def test_proxy_returns_after_the_cooldown(provider):
    first = provider.list_proxies()[0]
    provider.report_failure(first)
    assert first not in provider.available_proxies()

    expire_cooldowns(provider)
    assert first in provider.available_proxies()
    assert provider._cooldowns == {}


def test_report_success_brings_a_proxy_back_immediately(provider):
    first = provider.list_proxies()[0]
    provider.report_failure(first)
    provider.report_success(first)
    assert provider.get_proxy(First()) is first

    provider.report_success(first)  # reporting success with no failure is harmless


def test_all_failed_still_returns_a_proxy(provider):
    for proxy in provider.list_proxies():
        provider.report_failure(proxy)

    assert provider.available_proxies() == []
    assert provider.get_proxy() in provider.list_proxies()


def test_cooldown_comes_from_config_or_the_call():
    provider = ProxyList(
        ["203.0.113.1:8080", "203.0.113.2:8080"],
        config=ProxyConfig(failure_cooldown=1000),
    )
    first, second = provider.list_proxies()

    provider.report_failure(first)
    provider.report_failure(second, cooldown=0)

    assert provider.available_proxies() == [second]
    assert ProxyConfig().failure_cooldown == 60


@pytest.mark.parametrize("forever", [math.inf, sys.maxsize, 1e12])
def test_cooldown_can_be_forever(forever):
    provider = ProxyList(
        ["203.0.113.1:8080", "203.0.113.2:8080", "203.0.113.3:8080"],
        config=ProxyConfig(failure_cooldown=forever),
    )
    first, second, third = provider.list_proxies()

    provider.report_failure(first)
    provider.report_failure(second, cooldown=forever)
    assert provider.available_proxies() == [third]

    provider.report_success(first)
    assert provider.available_proxies() == [first, third]


@pytest.fixture
def new_york(monkeypatch):
    with monkeypatch.context() as patch:
        patch.setenv("TZ", "America/New_York")
        time.tzset()
        yield
    time.tzset()


@pytest.mark.skipif(not hasattr(time, "tzset"), reason="cannot set the time zone")
def test_cooldown_and_refresh_are_on_time_when_the_clocks_go_back(
    new_york, monkeypatch
):
    now = datetime(2027, 11, 7, 5, 59, tzinfo=timezone.utc).timestamp()

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime.fromtimestamp(now, tz)

    monkeypatch.setattr(proxy_provider, "datetime", Clock)
    provider = ProxyList(
        ["203.0.113.1:8080", "203.0.113.2:8080"],
        config=ProxyConfig(refresh_interval=600),
    )
    first, second = provider.list_proxies()
    provider.report_failure(first)
    assert provider.available_proxies() == [second]

    now += 61
    assert provider.available_proxies() == [first, second]
    assert not provider.should_refresh()

    now += 540
    assert provider.should_refresh()


@pytest.mark.parametrize("dead", range(3))
def test_dead_proxy_does_not_keep_round_robin_off_a_good_one(provider, dead):
    proxies = provider.list_proxies()
    answered = []

    while len(answered) < 8:
        proxy = provider.get_proxy()
        if proxy is proxies[dead]:
            provider.report_failure(proxy)
            proxy = provider.get_proxy()
        answered.append(proxy)
        expire_cooldowns(provider)

    alive = [proxy for proxy in proxies if proxy is not proxies[dead]]
    assert [answered.count(proxy) for proxy in alive] == [4, 4]


def test_failure_survives_a_refresh():
    """Refreshing builds new Proxy objects, so health is not tied to object identity."""

    class Rebuilding(ProxyProvider):
        def _fetch_proxies(self):
            return [Proxy.from_string(f"203.0.113.{n}:8080:u:p") for n in range(1, 4)]

    provider = Rebuilding()
    before = provider.list_proxies()
    provider.report_failure(before[0])

    refreshed = provider.list_proxies(force_refresh=True)

    assert refreshed[0] is not before[0]
    assert addresses(provider.available_proxies()) == ["203.0.113.2", "203.0.113.3"]


def test_same_gateway_with_different_usernames_is_tracked_separately():
    provider = ProxyList(
        [
            "http://user-session-a:p@gate.example.com:8080",
            "http://user-session-b:p@gate.example.com:8080",
        ]
    )
    session_a, session_b = provider.list_proxies()
    provider.report_failure(session_a)
    assert provider.available_proxies() == [session_b]


def test_same_login_with_different_passwords_is_tracked_separately():
    provider = ProxyList(
        [
            f"http://user:pass_session-{session}@gate.example.com:8080"
            for session in ("a", "b", "c")
        ]
    )
    session_a, session_b, session_c = provider.list_proxies()
    provider.report_failure(session_a)
    assert provider.available_proxies() == [session_b, session_c]
    assert session_a not in [provider.get_proxy() for _ in range(4)]

    provider.report_success(session_a)
    assert provider.available_proxies() == [session_a, session_b, session_c]
