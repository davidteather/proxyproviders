# Sessions and transports

[Rotation and retries](https://davidteather.github.io/proxyproviders/rotation.html.md) explains how these behave and when they send a request again.

<a id="rotating-session"></a>

## RotatingSession

An opt-in `requests.Session` that picks a proxy for every request.

Nothing else in the package uses this module. Import it when you want rotation and
retries handled for you instead of calling `provider.get_proxy()` yourself.

<a id="proxyproviders.session.RotatingSession"></a>

### *class* RotatingSession(provider: [ProxyProvider](https://davidteather.github.io/proxyproviders/proxyprovider.html.md#proxyproviders.proxy_provider.ProxyProvider), algorithm: [Algorithm](https://davidteather.github.io/proxyproviders/algorithms.html.md#proxyproviders.algorithms.Algorithm) | None = None, max_retries: int = 2, retry_statuses: Collection[int] = ())

Bases: `Session`

A `requests.Session` that routes each request through a proxy from a provider.

Every request asks the provider for a proxy. If the request fails to get through the
proxy, the proxy is reported with
[`report_failure()`](https://davidteather.github.io/proxyproviders/proxyprovider.html.md#proxyproviders.proxy_provider.ProxyProvider.report_failure) and the request
is tried again on the next one, up to `max_retries` more times. It works with any
provider, including [`ProxyList`](https://davidteather.github.io/proxyproviders/providers/proxy_list.html.md#proxyproviders.providers.proxy_list.ProxyList).

Connections are reused, so a gateway that changes the address itself keeps the same
one for `https`. See [A new address from a rotating gateway](https://davidteather.github.io/proxyproviders/rotation.html.md#rotating-gateway).

What counts as a failed proxy, and when the request is sent again:

* Failing to connect to the proxy, or a proxy that refuses to open a tunnel: retried
  for any HTTP method, because the request never reached the target.
* Any other connection error or timeout, such as a proxy that drops the connection
  or stops responding, also while it opens a tunnel: retried for `GET`, `HEAD`
  and `OPTIONS` only. Other methods may already have been acted on, so the error
  is raised instead. If the connection breaks off in the middle of the answer, no
  other proxy is tried and the proxy is not reported.
* A `407 Proxy Authentication Required` response, or any status you list in
  `retry_statuses`: retried for any method.

A `POST` can still be sent more than once after the target has answered it. If
following its redirect, or a request made by a response hook, then fails before it
could be sent, because it cannot connect or the proxy refuses to open a tunnel, the
`POST` is sent again.

Anything else, including ordinary error statuses such as 404 or 500, is returned or
raised exactly as `requests` would. A TLS error is raised without blaming the
proxy, since it usually comes from the target. A slow target cannot be told apart
from a slow proxy, so a read timeout counts against the proxy. Deciding that a
response means "banned" is left to you: list statuses in `retry_statuses` or call
`report_failure` yourself.

A proxy whose `protocols` lists `http` but not `https` cannot carry an
`https` URL, and the other way round. When such a proxy is picked, the request or
redirect raises `requests.exceptions.InvalidSchema` instead of going out without a
proxy. The proxy is not reported and no other one is tried. [`request()`](#proxyproviders.session.RotatingSession.request) uses a
proxy for that scheme from `session.proxies` or the environment instead, if there is
one. [`send()`](#proxyproviders.session.RotatingSession.send) uses only one from the environment, and only after a redirect.

A request made with an explicit `proxies=` argument is sent as given, with no
rotation. In [`request()`](#proxyproviders.session.RotatingSession.request), a map that is empty or has only `None` values counts
as not given, so the request is rotated. Use `{"http": "", "https": ""}` to send one
without a proxy. Settings from [`merge_environment_settings()`](#proxyproviders.session.RotatingSession.merge_environment_settings) hold proxies only if
you pass some or `session.proxies` covers the URL, so a prepared request sent with
them is otherwise rotated. Requests that upload files or stream their body are sent
once and never retried, since the body cannot be read twice.

* **Parameters:**
  * **provider** -- Where proxies come from
  * **algorithm** -- Selection algorithm, as for `provider.get_proxy()`. Defaults to the
    provider's round robin.
  * **max_retries** -- How many more proxies to try after the first one fails
  * **retry_statuses** -- Extra response status codes treated as a failed proxy, e.g.
    `{403, 429}` for a target that blocks proxies. 407 is always included.

Example:

```python
from proxyproviders import Webshare
from proxyproviders.session import RotatingSession

session = RotatingSession(Webshare(api_key="your-api-key"), max_retries=3)

response = session.get("https://httpbin.org/ip", timeout=10)
print(response.json(), session.last_proxy)
```

<a id="proxyproviders.session.RotatingSession.last_proxy"></a>

#### last_proxy *: [Proxy](https://davidteather.github.io/proxyproviders/models.html.md#proxyproviders.models.proxy.Proxy) | None*

The proxy used for the most recent request, whether it succeeded or not.

<a id="proxyproviders.session.RotatingSession.request"></a>

#### request(method: str | bytes, url: str | bytes, \*args: Any, \*\*kwargs: Any) → Response

Send a request through a proxy from the provider, retrying on the next proxy
if this one fails. Takes the same arguments as `requests.Session.request`.

<a id="proxyproviders.session.RotatingSession.send"></a>

#### send(request: PreparedRequest, \*\*kwargs: Any) → Response

Send a prepared request. Rotates like [`request()`](#proxyproviders.session.RotatingSession.request) unless `proxies` is given.

<a id="proxyproviders.session.RotatingSession.merge_environment_settings"></a>

#### merge_environment_settings(url: Any, proxies: Any, stream: Any, verify: Any, cert: Any) → Any

Check the environment and merge it with some settings.

* **Return type:**
  dict

<a id="proxyproviders.session.RotatingSession.rebuild_proxies"></a>

#### rebuild_proxies(prepared_request: PreparedRequest, proxies: Any) → Any

This method re-evaluates the proxy configuration by considering the
environment variables. If we are redirected to a URL covered by
NO_PROXY, we strip the proxy configuration. Otherwise, we set missing
proxy keys for this URL (in case they were stripped by a previous
redirect).

This method also replaces the Proxy-Authorization header where
necessary.

* **Return type:**
  dict

<a id="rotating-httpx-transports"></a>

## httpx transports

Opt-in httpx transports that pick a proxy for every request, sync and async.

Nothing else in the package uses this module, and it is the only one that needs httpx:
`pip install "proxyproviders[httpx]"`.

<a id="proxyproviders.httpx_transport.RotatingTransport"></a>

### *class* RotatingTransport(\*args: Any, \*\*kwargs: Any)

Bases: `_Rotation`, `BaseTransport`

An httpx transport that routes each request through a proxy from a provider.

Every request asks the provider for a proxy. If the request fails to get through,
the proxy is reported with
[`report_failure()`](https://davidteather.github.io/proxyproviders/proxyprovider.html.md#proxyproviders.proxy_provider.ProxyProvider.report_failure) and the request
is sent again through the next one, up to `max_retries` more times.

What counts as a failed proxy:

* a connect error, connect timeout or proxy error: retried for any HTTP method,
  because the request never reached the target
* a read or write error or timeout, or a broken response: retried for `GET`,
  `HEAD` and `OPTIONS` only
* a `407 Proxy Authentication Required` response, or any status you list in
  `retry_statuses`: retried for any method

Only errors before the response headers count. An error while the body is read is
raised: no other proxy is tried and the proxy is not reported.

Anything else is returned or raised exactly as httpx would. httpx reports a failed
TLS handshake with the target as a connect error, so that also counts against the
proxy. Requests with a streamed or multipart body are sent once and not retried. One connection pool is kept per proxy used, so connections are
reused when a proxy comes round again. A gateway that changes the address itself
then keeps the same one for `https`, see [A new address from a rotating gateway](https://davidteather.github.io/proxyproviders/rotation.html.md#rotating-gateway).

* **Parameters:**
  * **provider** -- Where proxies come from
  * **algorithm** -- Selection algorithm, as for `provider.get_proxy()`
  * **max_retries** -- How many more proxies to try after the first one fails
  * **retry_statuses** -- Extra response status codes treated as a failed proxy, e.g.
    `{403, 429}`. 407 is always included.
  * **transport_options** -- Passed to each underlying `httpx.HTTPTransport`, e.g.
    `verify=` or `http2=True`

Example:

```python
import httpx
from proxyproviders import Webshare
from proxyproviders.httpx_transport import RotatingTransport

transport = RotatingTransport(Webshare(api_key="your-api-key"), max_retries=3)

with httpx.Client(transport=transport) as client:
    response = client.get("https://httpbin.org/ip")
```

<a id="proxyproviders.httpx_transport.RotatingTransport.handle_request"></a>

#### handle_request(request: Request) → Response

Send the request through a proxy, moving to the next proxy if it fails.

<a id="proxyproviders.httpx_transport.AsyncRotatingTransport"></a>

### *class* AsyncRotatingTransport(\*args: Any, \*\*kwargs: Any)

Bases: `_Rotation`, `AsyncBaseTransport`

The async version of [`RotatingTransport`](#proxyproviders.httpx_transport.RotatingTransport), for `httpx.AsyncClient`.

It behaves the same way and takes the same arguments. Asking the provider for a
proxy runs in a worker thread, so a provider refreshing its list from the vendor's
API does not block the event loop.

Example:

```python
import httpx
from proxyproviders import Webshare
from proxyproviders.httpx_transport import AsyncRotatingTransport

transport = AsyncRotatingTransport(Webshare(api_key="your-api-key"))

async with httpx.AsyncClient(transport=transport) as client:
    response = await client.get("https://httpbin.org/ip")
```

<a id="proxyproviders.httpx_transport.AsyncRotatingTransport.handle_async_request"></a>

#### *async* handle_async_request(request: Request) → Response

Send the request through a proxy, moving to the next proxy if it fails.
