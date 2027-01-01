# Use it in your package

If your package sends requests, accept a `ProxyProvider`. Your users then choose the vendor, and you write no vendor's code.

```python
import requests
from proxyproviders import ProxyFormat, ProxyProvider


def fetch(url: str, proxy_provider: ProxyProvider | None = None) -> str:
    if proxy_provider is None:
        return requests.get(url, timeout=10).text

    proxy = proxy_provider.get_proxy()
    try:
        response = requests.get(
            url, proxies=proxy.format(ProxyFormat.REQUESTS), timeout=10
        )
    except (requests.exceptions.ConnectionError, requests.exceptions.Timeout):
        proxy_provider.report_failure(proxy)
        raise
    return response.text
```

For an `http://` address, a proxy that refuses the login answers with a `407` page, so you may want to [report that too](https://davidteather.github.io/proxyproviders/failed-proxies.html.md#report-a-blocked-proxy). Other clients take [another format](https://davidteather.github.io/proxyproviders/clients.html.md). If you would rather not handle failures yourself, give the provider to a [`RotatingSession` or an httpx transport](https://davidteather.github.io/proxyproviders/rotation.html.md).

[TikTokApi](https://davidteather.github.io/TikTok-Api/proxies.html) does this with its `proxy_provider` argument.

## Depend on it

The library needs Python 3.10 or later, brings only `requests`, and is typed. Depend on a range up to the next major version, such as `proxyproviders>=0.3.1,<1`.

Within that range, what a call returns does not change for code that works today. The exceptions are fixes, such as for a wrong result, a login that shows or a request that skips the proxy. An error of another library can also become one of ours. The [release notes](https://github.com/davidteather/proxyproviders/releases) say what you may need to act on.

## Test it without a network

`ProxyList` is a provider that calls no vendor, so your tests need no account. Nothing listens on port 1 or 2 here, so the proxy counts as dead:

```python
import pytest
import requests
from proxyproviders import ProxyList

from your_package import fetch


def test_dead_proxy_is_reported():
    provider = ProxyList(["127.0.0.1:1:user:pass", "127.0.0.1:2:user:pass"])

    with pytest.raises(requests.exceptions.ConnectionError):
        fetch("http://example.com", provider)

    assert len(provider.available_proxies()) == 1
```

## Tell your users

Link to [Get a proxy](https://davidteather.github.io/proxyproviders/get-a-proxy.html.md), where they choose a vendor and create its provider.
