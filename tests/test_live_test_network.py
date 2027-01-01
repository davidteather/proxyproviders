from pathlib import Path

import pytest

pytest_plugins = ["pytester"]

LIVE_CONFTEST = Path(__file__).parent / "integration" / "conftest.py"


@pytest.fixture
def run_live_test(pytester, monkeypatch, target, http_proxy):
    for name in ("http_proxy", "all_proxy"):
        monkeypatch.delenv(name, raising=False)
        monkeypatch.delenv(name.upper(), raising=False)

    def run(line, api_host):
        pytester.makeconftest(LIVE_CONFTEST.read_text())
        pytester.makepyfile(
            f"""
            import asyncio

            import aiohttp
            import httpx
            import requests

            from proxyproviders import ProxyList, RotatingSession

            API_HOST = {api_host!r}
            API = "http://localhost:{target.port}/"
            NOT_THE_API = "{target.url}"
            PROXY = "{http_proxy.proxy().to_url()}"
            SOCKS_PROXY = "socks5h://127.0.0.1:{http_proxy.port}"

            def ignore_errors(send, *args, **kwargs):
                try:
                    send(*args, **kwargs)
                except Exception:
                    pass

            async def aiohttp_get(url, proxy=None):
                async with aiohttp.ClientSession() as session:
                    async with session.get(url, proxy=proxy):
                        pass

            def test_live():
                {line}
            """
        )
        return pytester.runpytest()

    return run


def test_live_test_reaches_the_api(run_live_test, target):
    run_live_test("requests.get(API)", "localhost").assert_outcomes(passed=1)
    assert len(target.hits) == 1


@pytest.mark.parametrize(
    "line",
    [
        "requests.get(NOT_THE_API)",
        "ignore_errors(requests.get, NOT_THE_API)",
        "requests.get(API, proxies={'http': PROXY})",
        "requests.get(API, proxies={'http': SOCKS_PROXY})",
        "RotatingSession(ProxyList([PROXY])).get(API)",
        "httpx.get(API, proxy=PROXY)",
        "asyncio.run(aiohttp_get(NOT_THE_API))",
        "asyncio.run(aiohttp_get(API, proxy=PROXY))",
    ],
)
def test_live_test_reaches_nothing_else(line, run_live_test, target, http_proxy):
    run_live_test(line, "localhost").assert_outcomes(failed=1)
    assert target.hits == http_proxy.requests == http_proxy.rejected == []


def test_live_test_without_an_api_host_reaches_nothing(run_live_test, target):
    run_live_test("requests.get(API)", None).assert_outcomes(failed=1)
    assert target.hits == []
