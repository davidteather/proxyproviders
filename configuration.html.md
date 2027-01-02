<a id="configuration"></a>

# Configuration

Options shared by every provider live in `ProxyConfig`:

| Option                |   Default | Meaning                                                                                                                                                                   |
|-----------------------|-----------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| `refresh_interval`    |       600 | Seconds before the proxy list is fetched again. 0 fetches once and never refreshes.                                                                                       |
| `timeout`             |        30 | Seconds to wait on each call to the provider's API                                                                                                                        |
| `refresh_retry_delay` |        30 | If a refresh fails, the previous list keeps being served and the API is tried again after this many seconds. `float("inf")` waits for `list_proxies(force_refresh=True)`. |
| `failure_cooldown`    |        60 | Seconds `get_proxy()` avoids a proxy after `report_failure()`. `float("inf")` avoids it until `report_success()`.                                                         |
```py
import os
import time
from proxyproviders import ProxyConfig, Webshare

config = ProxyConfig(refresh_interval=3)
ws = Webshare(api_key=os.environ["WEBSHARE_API_KEY"], config=config)

ws.list_proxies()  # calls the API
ws.list_proxies()  # cached

time.sleep(5)
ws.list_proxies()  # calls the API again, since more than 3s have passed
```

`list_proxies()` and `get_proxy()` are safe to call from several threads.

Every provider takes a [`ProxyConfig`](https://davidteather.github.io/proxyproviders/proxyprovider.html.md) as `config=`. To fetch the list again right now, call `provider.list_proxies(force_refresh=True)`. A [`ProxyList`](https://davidteather.github.io/proxyproviders/proxy-list.html.md) keeps the proxies it was created with.

## When a refresh fails

You keep the proxies you have. The error is logged as a warning by the `proxyproviders.proxy_provider` logger, and the vendor is asked again after `refresh_retry_delay` seconds.

The error is raised only when there is no earlier list, or when you passed `force_refresh=True`. See [Errors](https://davidteather.github.io/proxyproviders/exceptions.html.md).

## In async code

`get_proxy()` and `list_proxies()` are normal functions. Most calls return at once, but the first one, and one call each time the list is too old, waits for the vendor's API. Meanwhile nothing else in your event loop runs. To avoid that, call them in a thread:

```python
proxy = await asyncio.to_thread(provider.get_proxy)
```

`AsyncRotatingTransport` already does this.

## Threads

When the list is too old, only one thread fetches it and the others wait for the result.
