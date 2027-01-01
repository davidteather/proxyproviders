---
myst:
  html_meta:
    description: Rotate proxies in Python with requests or httpx and retry on the next proxy when one fails.
---

(automatic-rotation-and-retries)=

# Rotation and retries

In the examples, `provider` is [any provider](get-a-proxy.md).

```{include} ../README.md
:start-after: "## Automatic Rotation and Retries"
:end-before: "Read more:"
```

## When a request is sent again

Each of these sets the proxy aside, as [`report_failure`](failed-proxies.md) does:

:::{container} options retries
| What happened | Sent again for |
| --- | --- |
| Could not connect to the proxy, or open a tunnel through it | Every method, because the request never reached the website |
| Any other connection error or timeout, such as a proxy that drops the connection or stops responding | `GET`, `HEAD` and `OPTIONS` only. A `POST` may already have been acted on, so the error is raised instead of sending it twice |
| A `407 Proxy Authentication Required` response, or any status you list in `retry_statuses` | Every method, `POST` included |
:::

`max_retries` is how many more proxies to try, 2 by default. When they run out, you get the last error or the last response.

File uploads and streamed bodies are sent once and never retried.

`RotatingSession` raises a TLS error without blaming the proxy, because it usually comes from the website. httpx reports it as a connection error, so the transports do try the next proxy.

## When a `POST` is sent twice

With `RotatingSession`, a `POST` can still be sent more than once after the website has answered it. If following its redirect, or a request made by your own response hook, then fails before it could be sent, because it cannot connect or the proxy refuses to open a tunnel, the `POST` is sent again. Pass `allow_redirects=False` to rule out the redirect case.

## Proxies for only `http` or `https`

A proxy whose `protocols` lists `http` but not `https` cannot carry an `https` URL, and the other way round. If `RotatingSession` picks such a proxy, the request or redirect raises `requests.exceptions.InvalidSchema` instead of going out without a proxy. `session.get()` and the other request methods first look for a proxy for that scheme in `session.proxies` and the environment.

## Use another algorithm

Both take the same `algorithm` as [`get_proxy()`](choosing-a-proxy.md):

```python
from proxyproviders.algorithms import Random

session = RotatingSession(provider, algorithm=Random())
```

## Very long lists

`RotatingSession` and the httpx transports keep a connection open for every proxy they have used, so a very long list, or a new login for every request, can reach the open file limit of your system.
