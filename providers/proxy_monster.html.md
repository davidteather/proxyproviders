# proxy.monster

[Create the provider](https://davidteather.github.io/proxyproviders/get-a-proxy.html.md#create-provider) with your API key and service ID, then [use it with your HTTP client](https://davidteather.github.io/proxyproviders/clients.html.md).

<a id="module-proxyproviders.providers.proxy_monster"></a>

<a id="proxyproviders.providers.proxy_monster.ProxyMonster"></a>

### *class* ProxyMonster(api_key: str, service_id: str, country: str | None = None, protocol: str = 'http', config: [ProxyConfig](https://davidteather.github.io/proxyproviders/proxyprovider.html.md#proxyproviders.proxy_provider.ProxyConfig) | None = None)

Bases: [`ProxyProvider`](https://davidteather.github.io/proxyproviders/proxyprovider.html.md#proxyproviders.proxy_provider.ProxyProvider)

proxy.monster is a proxy provider that offers residential, static ISP, datacenter and IPv6 proxies.

Create an account [here](https://go.dteather.com/proxy-monster?src=proxyproviders&placement=docstring) (affiliate link).

Create an API key with the read permission in the dashboard, under Developers. The service ID is the `id` that [GET /services](https://github.com/proxy-monster/docs/blob/main/docs/api-reference/services.md#list-services) returns for one of your services.

The API documentation is [here](https://github.com/proxy-monster/docs)

A service with fixed IPs (static ISP or dedicated datacenter) gives one proxy per IP. A gateway service (residential, unlimited, rotating datacenter or IPv6) gives a single proxy, and the gateway changes the exit IP. For `https`, a client that reuses its connection keeps the same one, see [A new address from a rotating gateway](https://davidteather.github.io/proxyproviders/rotation.html.md#rotating-gateway). The list does not say where a proxy is, so `country_code` is always None.

If the list cannot be fetched, look at the `status_code` of the [`ProxyFetchException`](https://davidteather.github.io/proxyproviders/exceptions.html.md#proxyproviders.exceptions.ProxyFetchException). 403 means that the API key lacks the read permission or is not allowed from your IP address, 404 that the service ID is wrong, and 409 that the service is still being set up or not active.

* **Parameters:**
  * **api_key** -- Your proxy.monster API key
  * **service_id** -- The ID of the service to fetch proxies for
  * **country** -- Optional 2-letter country code to exit from, for residential services
  * **protocol** -- The protocol used to connect to the proxies, `"http"` (default) or `"socks5"`. With `"socks5"`, requests looks up the website's name on your machine and not through the proxy
  * **config** -- Configuration for the proxy provider. View the ProxyConfig class docs for more information.

Example:

```python
from proxyproviders import ProxyMonster

# One proxy per IP for a static ISP or datacenter service
proxy_provider = ProxyMonster(api_key="your-api-key", service_id="your-service-id")
proxies = proxy_provider.list_proxies()

# The rotating gateway of a residential service, exiting from Germany
proxy_provider = ProxyMonster(api_key="your-api-key", service_id="your-service-id", country="DE")
proxy = proxy_provider.get_proxy()
```
