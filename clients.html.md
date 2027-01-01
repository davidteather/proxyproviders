<a id="using-proxies-with-your-http-client"></a>

# Use with your HTTP client

Every client wants its proxy in a different shape. `proxy.format(...)` gives you the right one.

`get_proxy()` is a normal function, not a coroutine. In a busy async program, [call it in a thread](https://davidteather.github.io/proxyproviders/configuration.html.md#in-async-code).

<a id="works-with"></a>

## Formats

| Client                                                                                              | How to pass the proxy                  | Format                            |
|-----------------------------------------------------------------------------------------------------|----------------------------------------|-----------------------------------|
| [requests](#python-requests-with-rotating-proxies)                                             | `requests.get(url, proxies=...)`       | `ProxyFormat.REQUESTS`            |
| [httpx](#httpx-proxy)                                                | `httpx.Client(proxy=...)`              | `ProxyFormat.HTTPX`               |
| [aiohttp](#aiohttp-proxy)                                              | `session.get(url, proxy=...)`          | `ProxyFormat.AIOHTTP`             |
| [Playwright](#playwright-proxy-in-python)                                           | `browser.new_context(proxy=...)`       | `ProxyFormat.PLAYWRIGHT`          |
| [Scrapy](#scrapy-proxy)                                               | `Request(meta={"proxy": ...})`         | `ProxyFormat.SCRAPY`              |
| [Crawlee](#crawlee-for-python-proxy)                                              | `ProxyConfiguration(proxy_urls=[...])` | `proxy.to_url()`                  |
| [curl_cffi](https://davidteather.github.io/proxyproviders/curl-cffi.html)                           | `curl_cffi.get(url, proxy=...)`        | `proxy.to_url()`                  |
| [youtube-transcript-api](https://davidteather.github.io/proxyproviders/youtube-transcript-api.html) | `GenericProxyConfig(http_url=...)`     | `proxy.to_url()`                  |
| [JobSpy](https://davidteather.github.io/proxyproviders/jobspy.html)                                 | `scrape_jobs(proxies=[...])`           | `proxy.to_url()`                  |
| urllib                                                                                              | `urllib.request.ProxyHandler(...)`     | `ProxyFormat.URLLIB`              |
| [curl](#curl-and-subprocesses)                                                 | `curl -x ...`                          | `ProxyFormat.CURL`                |
| [Any subprocess](#curl-and-subprocesses)                                       | `HTTP_PROXY` / `HTTPS_PROXY` variables | `ProxyFormat.ENV`                 |
| Other tools                                                                                         | `host:port:username:password`          | `ProxyFormat.HOST_PORT_USER_PASS` |
| Anything else                                                                                       | `scheme://username:password@host:port` | `ProxyFormat.URL`                 |

requests, httpx, aiohttp, urllib and curl are tested in CI by sending a real request through a local proxy with each client's current release.

<a id="python-requests-with-rotating-proxies"></a>

## requests

`provider` is [any provider](https://davidteather.github.io/proxyproviders/get-a-proxy.html.md).

```py
import requests
from proxyproviders import ProxyFormat

proxy = provider.get_proxy()
response = requests.get(
    "https://httpbin.org/ip",
    proxies=proxy.format(ProxyFormat.REQUESTS),
    timeout=10,
)
print(response.json())
```

Each `get_proxy()` call returns the next proxy, so calling it per request rotates through your proxies. To have rotation and retries done for you, use [`RotatingSession`](https://davidteather.github.io/proxyproviders/rotation.html.md#automatic-rotation-and-retries).

If you make a `Proxy` for an HTTP proxy yourself, set `protocols` to both `http` and `https`, or leave it out. With only one of them, requests and urllib open addresses of the other kind without the proxy, so the website sees your own IP.

<a id="httpx-proxy"></a>

## httpx

`provider` is [any provider](https://davidteather.github.io/proxyproviders/get-a-proxy.html.md). If you have proxies already, import `ProxyList` from `proxyproviders` and use `ProxyList(["http://user:pass@host:port"])`.

httpx (0.26 or newer) takes one proxy URL in its `proxy=` argument, for both the sync and async clients:

```py
import httpx
from proxyproviders import ProxyFormat

proxy = provider.get_proxy()
with httpx.Client(proxy=proxy.format(ProxyFormat.HTTPX)) as client:
    print(client.get("https://httpbin.org/ip").json())
```

```py
import asyncio
import httpx
from proxyproviders import ProxyFormat


async def main():
    proxy = provider.get_proxy()
    async with httpx.AsyncClient(proxy=proxy.format(ProxyFormat.HTTPX)) as client:
        response = await client.get("https://httpbin.org/ip")
        print(response.json())


asyncio.run(main())
```

To change the proxy for every request instead of every client, use the [rotating transports](https://davidteather.github.io/proxyproviders/rotation.html.md).

<a id="aiohttp-proxy"></a>

## aiohttp

`provider` is [any provider](https://davidteather.github.io/proxyproviders/get-a-proxy.html.md).

```py
import asyncio
import aiohttp
from proxyproviders import ProxyFormat


async def main():
    proxy = provider.get_proxy()
    async with aiohttp.ClientSession() as session:
        async with session.get(
            "https://httpbin.org/ip", proxy=proxy.format(ProxyFormat.AIOHTTP)
        ) as response:
            print(await response.json())


asyncio.run(main())
```

<a id="playwright-proxy-in-python"></a>

## Playwright

`provider` is [any provider](https://davidteather.github.io/proxyproviders/get-a-proxy.html.md).

```py
from playwright.sync_api import sync_playwright
from proxyproviders import ProxyFormat

with sync_playwright() as p:
    browser = p.chromium.launch()
    context = browser.new_context(
        proxy=provider.get_proxy().format(ProxyFormat.PLAYWRIGHT)
    )
    page = context.new_page()
    page.goto("https://httpbin.org/ip")
```

Give each browser context its own `get_proxy()` call to spread contexts across proxies. The same dictionary works for `p.chromium.launch(proxy=...)`.

<a id="scrapy-proxy"></a>

## Scrapy

`provider` is [any provider](https://davidteather.github.io/proxyproviders/get-a-proxy.html.md).

Scrapy's built-in `HttpProxyMiddleware` reads the proxy from `request.meta` and takes the credentials out of the URL:

```py
import scrapy
from proxyproviders import ProxyFormat


class IpSpider(scrapy.Spider):
    name = "ip"

    async def start(self):
        yield scrapy.Request(
            "https://httpbin.org/ip",
            meta={"proxy": provider.get_proxy().format(ProxyFormat.SCRAPY)},
        )

    def parse(self, response):
        print(response.text)
```

`start` needs Scrapy 2.13 or newer. In older versions, write `def start_requests(self):` instead.

<a id="crawlee-for-python-proxy"></a>

## Crawlee

`provider` is [any provider](https://davidteather.github.io/proxyproviders/get-a-proxy.html.md).

Crawlee rotates proxies and manages sessions itself, so hand it the whole list:

```py
from crawlee.proxy_configuration import ProxyConfiguration

proxy_configuration = ProxyConfiguration(
    proxy_urls=[proxy.to_url() for proxy in provider.list_proxies()]
)
```

## urllib

`provider` is [any provider](https://davidteather.github.io/proxyproviders/get-a-proxy.html.md).

```python
import urllib.request

from proxyproviders import ProxyFormat

proxy = provider.get_proxy()
opener = urllib.request.build_opener(
    urllib.request.ProxyHandler(proxy.format(ProxyFormat.URLLIB))
)
print(opener.open("https://httpbin.org/ip", timeout=10).read())
```

<a id="curl-and-subprocesses"></a>

## curl and subprocesses

`provider` is [any provider](https://davidteather.github.io/proxyproviders/get-a-proxy.html.md).

```py
import os
import subprocess
from proxyproviders import ProxyFormat

proxy = provider.get_proxy()

# As curl arguments: ["-x", "http://user:pass@host:port"]
subprocess.run(["curl", *proxy.format(ProxyFormat.CURL), "https://httpbin.org/ip"])

# Or as HTTP_PROXY / HTTPS_PROXY for any program that reads them
subprocess.run(
    ["curl", "https://httpbin.org/ip"],
    env={**os.environ, **proxy.format(ProxyFormat.ENV)},
)
```

## Any other tool

```python
proxy.to_url()  # 'http://user:pass@203.0.113.7:8080'
proxy.format(ProxyFormat.HOST_PORT_USER_PASS)  # '203.0.113.7:8080:user:pass'
```

Both contain the password, so keep them out of logs. Printing the `Proxy` itself leaves it out.
