# Troubleshooting

Find your error below. To see whether a request uses the proxy at all, open `https://httpbin.org/ip` with it. It answers with the address it saw.

## The website sees my own address

- Check that you passed the proxy to the client. `get_proxy()` only gives it to you. See [Use with your HTTP client](https://davidteather.github.io/proxyproviders/clients.html.md).
- A `Proxy` with `protocols=["http"]` is used for `http://` addresses only, and requests and urllib open `https://` ones without a proxy. For an HTTP proxy, use `["http", "https"]` or leave `protocols` out.

## I always get the same proxy

Create the provider once and call `get_proxy()` for every request. A new provider starts at the first proxy again, and asks the vendor for the list again.

Bright Data's super proxy and the gateway of a proxy.monster service are one proxy that changes the address itself. Bright Data can also give you [one for each IP](https://davidteather.github.io/proxyproviders/get-a-proxy.html.md#create-the-provider). If the website keeps seeing the same address, [do not reuse the connection](https://davidteather.github.io/proxyproviders/rotation.html.md#a-new-address-from-a-rotating-gateway).

## My script hangs

requests waits forever by default. Pass `timeout=10` to every request, so that a dead proxy raises an error.

## KeyError: 'WEBSHARE_API_KEY'

The environment variable is not set in this terminal. [Set it](https://davidteather.github.io/proxyproviders/quickstart.html.md#get-a-free-proxy) and run the script from the same window.

## ProxyFetchException

The vendor's API refused the request or did not answer. `error.status_code` is the HTTP status, or `None` if there was no answer.

- `401` or `403` usually means the API key is wrong. For proxy.monster, see [what each status means](https://davidteather.github.io/proxyproviders/providers/proxy_monster.html.md).
- `The API key has a line break or a non-ASCII character in it` means something was copied along with the key.

```python
from proxyproviders import ProxyFetchException

try:
    proxies = provider.list_proxies()
except ProxyFetchException as error:
    print(error.status_code)
```

The other errors are in the [error reference](https://davidteather.github.io/proxyproviders/exceptions.html.md).

## No proxies available from provider

The vendor answered with an empty list. Check in its dashboard that your account has proxies, and that a filter such as `search_params` does not rule out all of them.

## 407 Proxy Authentication Required

The proxy did not accept the login. In requests it can also look like `Tunnel connection failed: 407`. Check the username and password. In your own list, a password with special characters may need [another form](https://davidteather.github.io/proxyproviders/proxy-list.html.md#passwords-with-special-characters).

## Unable to connect to proxy

If it also says `407`, see above. Otherwise the proxy is down, or its address or port is wrong. [Report it](https://davidteather.github.io/proxyproviders/failed-proxies.html.md) to get another one next time, or let [`RotatingSession`](https://davidteather.github.io/proxyproviders/rotation.html.md) do that.

## CERTIFICATE_VERIFY_FAILED

With Bright Data, you may need [its certificate](https://davidteather.github.io/proxyproviders/providers/brightdata.html.md#brightdata-certificate).

## Proxy 3 in the list: ...

The third entry of your `ProxyList` cannot be read. See the [accepted forms](https://davidteather.github.io/proxyproviders/proxy-list.html.md#accepted-forms). Blank lines and comments in a file are not counted.

## Wrong argument or missing package

| Message                                                                                 | Fix                                                                                                          |
|-----------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------|
| `Webshare.__init__() got an unexpected keyword argument 'params'`                       | It is called `search_params`                                                                                 |
| `Client.__init__() got an unexpected keyword argument 'proxies'`                        | httpx removed it. Use [`proxy=` with `ProxyFormat.HTTPX`](https://davidteather.github.io/proxyproviders/clients.html.md#httpx) |
| `object Proxy can't be used in 'await' expression` or `'Proxy' object can't be awaited` | `get_proxy()` is not async. Remove `await`, also before `list_proxies()`                                     |
| `Missing dependencies for SOCKS support`                                                | `pip install "proxyproviders[socks]"`                                                                        |
| `Using SOCKS proxy, but the 'socksio' package is not installed`                         | `pip install "httpx[socks]"`                                                                                 |
| `proxyproviders.httpx_transport needs httpx`                                            | `pip install "proxyproviders[httpx]"`                                                                        |

## InvalidSchema: The proxy picked for this request lists ...

`RotatingSession` picked a proxy that carries only `http` or only `https`. See [Proxies for only `http` or `https`](https://davidteather.github.io/proxyproviders/rotation.html.md#proxies-for-only-http-or-https).

## Still stuck?

Search the [open and closed issues](https://github.com/davidteather/proxyproviders/issues?q=is%3Aissue), then [open a new one](https://github.com/davidteather/proxyproviders/issues/new) with your version, the full error and a short script. Leave out API keys and proxy passwords. You can also ask on [Discord](https://go.dteather.com/discord?src=proxyproviders&placement=docs).
