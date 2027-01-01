# API reference

A provider gives you [`Proxy`](https://davidteather.github.io/proxyproviders/models.html.md#proxyproviders.models.proxy.Proxy) objects, and each proxy formats itself for your client.

| Page                                                                         | What is in it                                                                              |
|------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------|
| [Providers](https://davidteather.github.io/proxyproviders/proxyproviders.html.md)                     | `Webshare`, `BrightData`, `ProxyMonster` and `ProxyList`, with the options of each         |
| [ProxyProvider and ProxyConfig](https://davidteather.github.io/proxyproviders/proxyprovider.html.md) | What every provider can do: `list_proxies()`, `get_proxy()`, `report_failure()`            |
| [Proxy and formats](https://davidteather.github.io/proxyproviders/models.html.md)             | `Proxy`, `ProxyFormat`, `Proxy.from_string()`, `proxy.to_url()`                            |
| [Sessions and transports](https://davidteather.github.io/proxyproviders/session.html.md)       | `RotatingSession` for requests, `RotatingTransport` and `AsyncRotatingTransport` for httpx |
| [Algorithms](https://davidteather.github.io/proxyproviders/algorithms.html.md)                    | `RoundRobin`, `Random`, `First` and the `Algorithm` base class                             |
| [Errors](https://davidteather.github.io/proxyproviders/exceptions.html.md)                        | `ProxyProviderException` and its subclasses                                                |

Import everything from `proxyproviders`, except the algorithms, which are in `proxyproviders.algorithms`, and the httpx transports, which are in `proxyproviders.httpx_transport`:

```python
from proxyproviders import ProxyConfig, ProxyFormat, RotatingSession, Webshare
from proxyproviders.algorithms import Random
from proxyproviders.httpx_transport import RotatingTransport
```

Nothing here is a coroutine except what you do with `AsyncRotatingTransport`. The package is typed.
