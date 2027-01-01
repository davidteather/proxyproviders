---
myst:
  html_meta:
    description: Use a SOCKS5 proxy in Python with requests, httpx, curl or Playwright, and see which clients do not support SOCKS.
---

(socks-proxies)=

# SOCKS proxies

```{include} ../README.md
:start-after: "## SOCKS Proxies"
:end-before: "Read more:"
```

## What each client needs

| Client | SOCKS support |
| --- | --- |
| requests | Install `proxyproviders[socks]` |
| httpx | Install `httpx[socks]`. SOCKS5 only, and `socks5h://` needs httpx 0.28 or newer |
| curl | Built in |
| Playwright | Only for a proxy without a login. It then gets `socks5://` for `socks5h://`, which also leaves the name to the proxy |
| aiohttp, Crawlee, urllib, Scrapy's default downloader | None built in |

If your client has none, use an HTTP proxy. It carries `https://` requests too.

With a SOCKS proxy that has a login, do not let plain `requests` follow redirects. Use `RotatingSession`, httpx or `allow_redirects=False`.

httpx ignores its `timeout` while a SOCKS proxy logs it in and connects to the website, so a proxy that stops answering there can block the request. The httpx transports have the same problem. In async code, put `asyncio.wait_for(client.get(url), 10)` around the request. The proxy is not reported then, and the request keeps its place in httpx's pool, so create a new client after repeated timeouts.
