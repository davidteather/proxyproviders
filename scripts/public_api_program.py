import json
import random
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import httpx
import responses

from proxyproviders import (
    BrightData,
    Proxy,
    ProxyConfig,
    ProxyFormat,
    ProxyList,
    ProxyProvider,
    RotatingSession,
    Webshare,
)
from proxyproviders.algorithms import Algorithm, First, Random, RoundRobin
from proxyproviders.exceptions import ProxyFetchException, ProxyProviderException
from proxyproviders.httpx_transport import AsyncRotatingTransport, RotatingTransport


class MyProvider(ProxyProvider):
    def __init__(self, config: Optional[ProxyConfig] = None) -> None:
        super().__init__(config)
        self.calls = 0

    def _fetch_proxies(self) -> List[Proxy]:
        self.calls += 1
        return [make_proxy(id=str(n), port=n) for n in (1, 2, 3)]

    def get_proxy(self, algorithm: Optional[Algorithm] = None) -> Proxy:
        return super().get_proxy(algorithm)

    def should_refresh(self) -> bool:
        last: Optional[datetime] = self._last_refresh
        return last is None or super().should_refresh()


class MyProxy(Proxy):
    def to_url(self, protocol: Optional[str] = "http") -> str:
        return f"{protocol}://from-a-subclass"


class LastPort(Algorithm):
    def select(self, proxies: List[Proxy]) -> Proxy:
        return max(proxies, key=lambda proxy: proxy.port)


def make_proxy(**changes: Any) -> Proxy:
    fields: Dict[str, Any] = {
        "id": "a",
        "username": "user",
        "password": "p@ss/w#rd",
        "proxy_address": "203.0.113.7",
        "port": 8080,
        "protocols": ["http", "https"],
    }
    return Proxy(**{**fields, **changes})


RESULTS: Dict[str, str] = {}


def record(name: str, call: Callable[..., object], *arguments: object) -> None:
    try:
        RESULTS[name] = repr(call(*arguments))
    except Exception as error:
        facts = {k: v for k, v in vars(error).items() if k != "message"}
        RESULTS[name] = f"{type(error).__name__} {facts}"


def details(proxy: Proxy) -> List[object]:
    place = [proxy.country_code, proxy.city_name, proxy.created_at, proxy.protocols]
    return [proxy.id, proxy.username, proxy.password, proxy.to_url(), *place]


def parse(line: str) -> List[object]:
    return details(Proxy.from_string(line))


def from_list(line: str) -> str:
    return ProxyList([line]).get_proxy().to_url()


def rotate(algorithm: Algorithm) -> List[int]:
    provider = MyProvider(ProxyConfig(refresh_interval=5))
    ports = [provider.get_proxy(algorithm).port for _ in range(3)]
    provider.report_failure(provider.list_proxies()[1], cooldown=60)
    ports += [provider.get_proxy(algorithm).port for _ in range(3)]
    provider.report_success(provider.list_proxies()[1])
    return [*ports, provider.get_proxy(algorithm).port, provider.calls]


def fetch(provider: ProxyProvider) -> List[List[object]]:
    return [details(proxy) for proxy in provider.list_proxies(force_refresh=True)]


def from_file(text: str) -> List[List[object]]:
    Path("proxies.txt").write_text(text)
    return fetch(ProxyList.from_file("proxies.txt"))


def send(session: RotatingSession) -> List[object]:
    with responses.RequestsMock(assert_all_requests_are_fired=False) as target:
        target.get("http://target.invalid/", body="ok")
        text = session.get("http://target.invalid/").text
        sent = vars(target.calls[0].request)["req_kwargs"]
        proxies = {scheme: str(url) for scheme, url in sent["proxies"].items()}
        return [text, {**sent, "proxies": proxies}]


def record_attributes(name: str, thing: object) -> None:
    for key, value in vars(thing).items():
        if key[0] != "_" and key != "config":
            record(f"{name}.{key}", repr, value)


PROXIES: Dict[str, Proxy] = {
    "http": make_proxy(),
    "no login": make_proxy(username="", password=""),
    "only a username": make_proxy(password=""),
    "a line break in the login": make_proxy(password="pass\n"),
    "IPv6": make_proxy(proxy_address="2001:db8::1"),
    "no protocols": make_proxy(protocols=None),
    "socks5": make_proxy(protocols=["socks5"]),
    "socks5h": make_proxy(protocols=["socks5h"]),
    "socks5h without a login": make_proxy(
        protocols=["socks5h"], username="", password=""
    ),
    "subclass": MyProxy("a", "user", "pass", "203.0.113.7", 8080),
}
for kind, proxy in PROXIES.items():
    record(f"{kind}: password in repr()", repr(proxy).__contains__, "ss")
    record(f"{kind}: to_url()", proxy.to_url)
    record(f"{kind}: to_url('https')", proxy.to_url, "https")
    for client in ProxyFormat:
        record(f"{kind}: {client.value}", proxy.format, client)

for line in (
    "203.0.113.7:8080",
    "203.0.113.7:8080:user:pass",
    "user:pass@203.0.113.7:8080",
    "user:pass:203.0.113.7:8080",
    "socks5://user:p%40ss@proxy.example.com:1080",
    "http://[2001:db8::1]:8080",
    "proxy.example.com",
):
    record(f"from_string {line}", parse, line)
    record(f"ProxyList {line}", from_list, line)

record("ProxyList from a file", from_file, "# mine\n\n203.0.113.7:8080:user:pa#ss\n")

random.seed(1)
ALGORITHMS: List[Algorithm] = [First(), RoundRobin(), LastPort(), Random()]
for algorithm in ALGORITHMS:
    record(f"rotation {type(algorithm).__name__}", rotate, algorithm)

WEBSHARE_PROXY = {
    "id": "d-1",
    "username": "user",
    "password": "pass",
    "proxy_address": "203.0.113.7",
    "port": 8080,
    "country_code": "US",
    "city_name": "New York",
    "created_at": "2025-02-27T15:50:39.1Z",
}
ANSWERS: Dict[str, object] = {
    "https://proxy.webshare.io/api/v2/proxy/list": {"results": [WEBSHARE_PROXY]},
    "https://api.brightdata.com/status": {"customer": "c_1"},
    "https://api.brightdata.com/zone/passwords": {"passwords": ["pass"]},
    "https://api.brightdata.com/zone/route_ips": [
        {"ip": "203.0.113.7", "country": "US"}
    ],
}
PROVIDERS: Dict[str, ProxyProvider] = {
    "Webshare": Webshare(api_key="key", search_params={"mode": "direct"}),
    "BrightData": BrightData(api_key="key", zone="zone"),
    "BrightData IPs": BrightData(api_key="key", zone="zone", use_super_proxy=False),
}
for name, provider in PROVIDERS.items():
    record_attributes(name, provider)
    for case, status in {"good answer": 200, "empty answer": 200, "401": 401}.items():
        with responses.RequestsMock(assert_all_requests_are_fired=False) as vendor:
            for url, answer in ANSWERS.items():
                body = answer if case == "good answer" else {}
                vendor.get(url, json=body, status=status)
            record(f"{name}: list_proxies, {case}", fetch, provider)
            sent = [(c.request.url, c.request.headers) for c in vendor.calls]
            RESULTS[f"{name}: requests, {case}"] = repr(
                [(url, headers["Authorization"]) for url, headers in sent]
            )

record_attributes("ProxyConfig", ProxyConfig())
session: RotatingSession = RotatingSession(MyProvider(), Random(), max_retries=1)
record("RotatingSession: retries", lambda: session.max_retries)
record("RotatingSession: request", send, RotatingSession(MyProvider()))
client_sync = httpx.Client(transport=RotatingTransport(MyProvider()))
client_async = httpx.AsyncClient(transport=AsyncRotatingTransport(MyProvider()))
record("ProxyFetchException", issubclass, ProxyFetchException, ProxyProviderException)

print(json.dumps(RESULTS))
