---
myst:
  html_meta:
    description: Use a proxy in Python with requests, httpx, aiohttp, Playwright, Scrapy, Crawlee, urllib and curl, with a working example for each.
---

(using-proxies-with-your-http-client)=

# Use with your HTTP client

Every client wants its proxy in a different shape. `proxy.format(...)` gives you the right one.

`get_proxy()` is a normal function, not a coroutine. In a busy async program, [call it in a thread](configuration.md#in-async-code).

(works-with)=

## Formats

:::{container} options
```{include} ../README.md
:start-after: "## Works With"
:end-before: "## Supported Proxy Providers"
```
:::

(python-requests-with-rotating-proxies)=

## requests

`provider` is [any provider](get-a-proxy.md).

```{include} ../README.md
:start-after: "### Python requests With Rotating Proxies"
:end-before: "### httpx Proxy"
```

(httpx-proxy)=

## httpx

`provider` is [any provider](get-a-proxy.md). If you have proxies already, import `ProxyList` from `proxyproviders` and use `ProxyList(["http://user:pass@host:port"])`.

```{include} ../README.md
:start-after: "### httpx Proxy"
:end-before: "### aiohttp Proxy"
```

To change the proxy for every request instead of every client, use the [rotating transports](rotation.md).

(aiohttp-proxy)=

## aiohttp

`provider` is [any provider](get-a-proxy.md).

```{include} ../README.md
:start-after: "### aiohttp Proxy"
:end-before: "### Playwright Proxy in Python"
```

(playwright-proxy-in-python)=

## Playwright

`provider` is [any provider](get-a-proxy.md).

```{include} ../README.md
:start-after: "### Playwright Proxy in Python"
:end-before: "### Scrapy Proxy"
```

(scrapy-proxy)=

## Scrapy

`provider` is [any provider](get-a-proxy.md).

```{include} ../README.md
:start-after: "### Scrapy Proxy"
:end-before: "### Crawlee for Python Proxy"
```

(crawlee-for-python-proxy)=

## Crawlee

`provider` is [any provider](get-a-proxy.md).

```{include} ../README.md
:start-after: "### Crawlee for Python Proxy"
:end-before: "### curl and Subprocesses"
```

## urllib

`provider` is [any provider](get-a-proxy.md).

```python
import urllib.request

from proxyproviders import ProxyFormat

proxy = provider.get_proxy()
opener = urllib.request.build_opener(
    urllib.request.ProxyHandler(proxy.format(ProxyFormat.URLLIB))
)
print(opener.open("https://httpbin.org/ip", timeout=10).read())
```

(curl-and-subprocesses)=

## curl and subprocesses

`provider` is [any provider](get-a-proxy.md).

```{include} ../README.md
:start-after: "### curl and Subprocesses"
:end-before: "## Use Your Own Proxy List"
```

## Any other tool

```python
proxy.to_url()  # 'http://user:pass@203.0.113.7:8080'
proxy.format(ProxyFormat.HOST_PORT_USER_PASS)  # '203.0.113.7:8080:user:pass'
```

Both contain the password, so keep them out of logs. Printing the `Proxy` itself leaves it out.
