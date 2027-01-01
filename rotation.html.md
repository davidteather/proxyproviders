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

## When a request is sent again

Each of these sets the proxy aside, as [`report_failure`](https://davidteather.github.io/proxyproviders/failed-proxies.html.md) does:

| What happened                                                                                        | Sent again for                                                                                                                |
|------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------|
| Could not connect to the proxy, or open a tunnel through it                                          | Every method, because the request never reached the website                                                                   |
| Any other connection error or timeout, such as a proxy that drops the connection or stops responding | `GET`, `HEAD` and `OPTIONS` only. A `POST` may already have been acted on, so the error is raised instead of sending it twice |
| A `407 Proxy Authentication Required` response, or any status you list in `retry_statuses`           | Every method, `POST` included                                                                                                 |

`max_retries` is how many more proxies to try, 2 by default. When they run out, you get the last error or the last response.

File uploads and streamed bodies are sent once and never retried.

`RotatingSession` raises a TLS error without blaming the proxy, because it usually comes from the website. httpx reports it as a connection error, so the transports do try the next proxy.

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
