---
myst:
  html_meta:
    description: ProxyConfig options for caching the proxy list, API timeouts, failed refreshes and cooldowns, and their defaults.
---

(configuration)=

# Configuration

:::{container} options defaults
```{include} ../README.md
:start-after: "## Configuration"
:end-before: "Read more:"
```
:::

Every provider takes a [`ProxyConfig`](proxyprovider.rst) as `config=`. To fetch the list again right now, call `provider.list_proxies(force_refresh=True)`. A [`ProxyList`](proxy-list.md) keeps the proxies it was created with.

## When a refresh fails

You keep the proxies you have. The error is logged as a warning by the `proxyproviders.proxy_provider` logger, and the vendor is asked again after `refresh_retry_delay` seconds.

The error is raised only when there is no earlier list, or when you passed `force_refresh=True`. See [Errors](exceptions.rst).

## In async code

`get_proxy()` and `list_proxies()` are normal functions. Most calls return at once, but the first one, and one call each time the list is too old, waits for the vendor's API. Meanwhile nothing else in your event loop runs. To avoid that, call them in a thread:

```python
proxy = await asyncio.to_thread(provider.get_proxy)
```

`AsyncRotatingTransport` already does this.

## Threads

When the list is too old, only one thread fetches it and the others wait for the result.
