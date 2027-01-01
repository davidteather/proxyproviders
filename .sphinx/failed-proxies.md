---
myst:
  html_meta:
    description: Report a proxy that failed, so that get_proxy() avoids it for a while, and put it back early.
---

(reporting-failed-proxies)=

# Failed proxies

In the examples, `provider` is [any provider](get-a-proxy.md).

```{include} ../README.md
:start-after: "## Reporting Failed Proxies"
:end-before: "Read more:"
```

[`RotatingSession` and the httpx transports](rotation.md) do all of this for you. With any other client, you report a failure yourself.

## Report a blocked proxy

The library does not guess whether a website has blocked you. Decide it yourself and report it. In the example above, this goes into an `else:` after the `except`:

```python
if response.status_code in (403, 407, 429):
    provider.report_failure(proxy)
```

A `407` comes from the proxy, which did not accept the login. You get it as a response for `http://` addresses only. For `https://` ones, requests raises an error.

## In Scrapy

Scrapy tries a failed request again with the same proxy. This downloader middleware gives every try the next proxy and reports the ones that failed:

```python
import scrapy
from proxyproviders import ProxyFormat
from scrapy.exceptions import IgnoreRequest


class ProxyMiddleware:
    def process_request(self, request, spider=None):
        proxy = provider.get_proxy()
        request.meta["picked_proxy"] = proxy
        request.meta["proxy"] = proxy.format(ProxyFormat.SCRAPY)

    def process_response(self, request, response, spider=None):
        if response.status == 407:
            provider.report_failure(request.meta["picked_proxy"])
        return response

    def process_exception(self, request, exception, spider=None):
        proxy = request.meta.get("picked_proxy")
        if proxy and not isinstance(exception, IgnoreRequest):
            provider.report_failure(proxy)


class RetryingSpider(scrapy.Spider):
    name = "retrying"
    start_urls = ["https://httpbin.org/ip"]
    custom_settings = {"DOWNLOADER_MIDDLEWARES": {ProxyMiddleware: 740}}

    def parse(self, response):
        print(response.text)
```

`740` puts it just before Scrapy's own `HttpProxyMiddleware`, which reads `meta["proxy"]`. Scrapy raises `IgnoreRequest` for a page it leaves out itself, such as one that `robots.txt` forbids, so that says nothing about the proxy. A `407` page, which you can get for `http://` addresses, is reported but not tried again.

## In Playwright

A browser context keeps the proxy it was created with. When `page.goto` fails because of the proxy, report the proxy, close the context and create a new one with the next proxy.

## Set it aside for longer

`cooldown` is in seconds and replaces `failure_cooldown` for this one report. `float("inf")` lasts until `report_success` is called.

```python
provider.report_failure(proxy, cooldown=600)
```

`RotatingSession` and the httpx transports call `report_success` after every request that works. A request that was already running through the proxy can therefore bring it back, so report it again when it is blocked again.

## Good to know

- `list_proxies()` still returns every proxy, also the ones set aside.
- A proxy is recognized by its address, port and login. A failure of one login does not affect another one at the same address.
- With a single proxy, such as Bright Data's super proxy, there is no other one to give you, so `get_proxy()` keeps returning it.
