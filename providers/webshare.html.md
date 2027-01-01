# Webshare

[Quick start](https://davidteather.github.io/proxyproviders/quickstart.html.md) shows how to send a request with it.

<a id="module-proxyproviders.providers.webshare"></a>

<a id="proxyproviders.providers.webshare.Webshare"></a>

### *class* Webshare(api_key: str, search_params: Dict[str, Any] | None = None, config: [ProxyConfig](https://davidteather.github.io/proxyproviders/proxyprovider.html.md#proxyproviders.proxy_provider.ProxyConfig) | None = None)

Bases: [`ProxyProvider`](https://davidteather.github.io/proxyproviders/proxyprovider.html.md#proxyproviders.proxy_provider.ProxyProvider)

Webshare is a proxy provider that offers residential and datacenter proxies.

Create an account for webshare [here](https://go.dteather.com/webshare?src=proxyproviders&placement=docstring) (affiliate link) to get started with 10 free data center proxies.

You can find your API key in the Webshare dashboard [here](https://dashboard.webshare.io/userapi/keys)

You can find a list of all available parameters in the Webshare API documentation [here](https://apidocs.webshare.io/proxy-list/list#parameters)

A residential plan needs `search_params={"mode": "backbone"}`. Webshare then sends no address, so the proxies use its gateway, `p.webshare.io`. This follows Webshare's documentation and has not been tried with such a plan.

* **Parameters:**
  * **api_key** -- Your Webshare API key
  * **search_params** -- Optional parameters to include in the API requests
  * **config** -- Configuration for the proxy provider. View the ProxyConfig class docs for more information.

Example:

```python
from proxyproviders import Webshare

# Initialize the Webshare API client with an API key and optional parameters
proxy_provider = Webshare(api_key="your-api-key", search_params={"country_code__in": "US"})

# Fetch proxies
proxies = proxy_provider.list_proxies()

# With config
from proxyproviders import ProxyConfig

config = ProxyConfig(refresh_interval=60)
proxy_provider = Webshare(api_key="your-api-key", search_params={"country_code__in": "US"}, config=config)

# Fetch proxies
proxies = proxy_provider.list_proxies()
```
