<a id="automatic-rotation-and-retries"></a>

# Rotation and retries

In the examples, `provider` is [any provider](https://davidteather.github.io/proxyproviders/get-a-proxy.html.md).

`RotatingSession` is a `requests.Session` that picks a proxy for every request. If a request cannot get through its proxy, that proxy is set aside for a while and the request is sent again through the next one:

```py
from proxyproviders import RotatingSession

session = RotatingSession(provider, max_retries=3)

response = session.get("https://httpbin.org/ip", timeout=10)
print(response.json(), session.last_proxy)
```

It is opt-in: nothing changes for code that calls `get_proxy()` itself. Ordinary error statuses such as 404 or 500 are returned as usual. Deciding that a response means your proxy is blocked is up to you, for example:

```py
session = RotatingSession(provider, max_retries=3, retry_statuses={403, 429})
```

For httpx 0.26 or newer (before 1.0), sync or async, the same behaviour comes as a transport. Install it with `pip install "proxyproviders[httpx]"`:

```py
import httpx
from proxyproviders.httpx_transport import RotatingTransport

with httpx.Client(transport=RotatingTransport(provider, max_retries=3)) as client:
    response = client.get("https://httpbin.org/ip")
```

```py
import asyncio
import httpx
from proxyproviders.httpx_transport import AsyncRotatingTransport


async def main():
    transport = AsyncRotatingTransport(provider, max_retries=3)
    async with httpx.AsyncClient(transport=transport) as client:
        response = await client.get("https://httpbin.org/ip")
        print(response.json())


asyncio.run(main())
```

Connection options such as `verify=`, `http2=` and `limits=` go to the transport, because httpx ignores them on a client that has one.

## When a request is sent again

Each of these sets the proxy aside, as [`report_failure`](https://davidteather.github.io/proxyproviders/failed-proxies.html.md) does:

| What happened                                                                                                                      | Sent again for                                                                                                                |
|------------------------------------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------|
| Could not connect to the proxy, or the proxy refused to open a tunnel                                                              | Every method, because the request never reached the website                                                                   |
| Any other connection error or timeout, such as a proxy that drops the connection or stops responding, also while it opens a tunnel | `GET`, `HEAD` and `OPTIONS` only. A `POST` may already have been acted on, so the error is raised instead of sending it twice |
| A `407 Proxy Authentication Required` response, or any status you list in `retry_statuses`                                         | Every method, `POST` included                                                                                                 |

If the connection breaks off in the middle of a page, no other proxy is tried, and the proxy is not set aside. You usually get an error, but if the website did not send the length, or `requests` uses a urllib3 older than 2, the page can come back cut off. With the httpx transports, a proxy that stops responding there is not set aside either, and you get the error.

With `RotatingSession`, a SOCKS5 proxy that drops the connection or stops responding before it has connected to the website belongs in the first row, so a `POST` is sent again too.

`max_retries` is how many more proxies to try, 2 by default. When they run out, you get the last error or the last response.

File uploads and streamed bodies are sent once and never retried.

`RotatingSession` raises a TLS error without blaming the proxy, because it usually comes from the website. httpx reports it as a connection error, so the transports do try the next proxy.

The httpx transports pick a new proxy for every redirect, while `RotatingSession` keeps the same one. A website that ties its cookie to your address can therefore redirect httpx until it raises `TooManyRedirects`.

`RotatingSession` gets through that redirect, but its next request can use another proxy. To stay on one address, as some logins need, take one proxy that is not a [rotating gateway](#rotating-gateway) and use it in a normal client: `httpx.Client(proxy=provider.get_proxy().to_url())`, or a `requests.Session` with the same `proxies=` for every request. For a SOCKS proxy that has a login, [read this first](https://davidteather.github.io/proxyproviders/socks.html.md#what-each-client-needs).

<a id="rotating-gateway"></a>

## A new address from a rotating gateway

A gateway, such as Bright Data's super proxy or the one of a proxy.monster service, is one proxy that changes the address for you. For `https` it can only do that on a new connection. `RotatingSession` and the httpx transports reuse an open connection, as most clients do, so the website keeps seeing the same address. With `RotatingSession`, even a retry for `retry_statuses` can come from the blocked address.

To get a new address for every request, do not reuse connections. In requests:

```python
session = RotatingSession(provider)
session.headers["Connection"] = "close"
```

In httpx, with `RotatingTransport` or `AsyncRotatingTransport`:

```python
limits = httpx.Limits(max_connections=100, max_keepalive_connections=0)
transport = RotatingTransport(provider, limits=limits)
```

A plain `requests.Session` takes the same header, and a plain `httpx.Client` the same `limits`. Leave `http2` off for this, because requests over HTTP/2 can share a connection.

Each request then takes longer, because it opens a new connection. With requests, an `https` website also sees the `Connection: close` header.

## When a website blocks you with a cookie

Some websites give a blocked visitor a cookie. `RotatingSession` keeps cookies, like every `requests.Session`, so a retry sends that cookie through the next proxy, which is then blocked too. If you do not need the website's cookies, keep them out of the session. Cookies you set yourself are still sent.

```python
from http.cookiejar import DefaultCookiePolicy

session.cookies.set_policy(DefaultCookiePolicy(allowed_domains=[]))
```

## Which proxy was used

`last_proxy` is the proxy of the most recent request. When several requests run at once, that is often another request's proxy, so do not pass it to `report_failure` then. List the statuses in `retry_statuses` instead, or give each thread its own `RotatingSession` with the same provider.

## When a `POST` is sent twice

With `RotatingSession`, a `POST` can still be sent more than once after the website has answered it. If following its redirect, or a request made by your own response hook, then fails before it could be sent, because it cannot connect or the proxy refuses to open a tunnel, the `POST` is sent again. Pass `allow_redirects=False` to rule out the redirect case.

## Proxies for only `http` or `https`

A proxy whose `protocols` lists `http` but not `https` cannot carry an `https` URL, and the other way round. If `RotatingSession` picks such a proxy, the request or redirect raises `requests.exceptions.InvalidSchema` instead of going out without a proxy. `session.get()` and the other request methods first look for a proxy for that scheme in `session.proxies` and the environment.

## Use another algorithm

Both take the same `algorithm` as [`get_proxy()`](https://davidteather.github.io/proxyproviders/choosing-a-proxy.html.md):

```python
from proxyproviders.algorithms import Random

session = RotatingSession(provider, algorithm=Random())
```

## Very long lists

`RotatingSession` and the httpx transports keep a connection open for every proxy they have used, so a very long list, or a new login for every request, can reach the open file limit of your system.
