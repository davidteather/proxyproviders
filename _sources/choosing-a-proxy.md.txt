---
myst:
  html_meta:
    description: Choose which proxy you get next, with round robin, random, first or your own algorithm.
---

(choosing-which-proxy-you-get)=

# Choosing a proxy

In the examples, `provider` is [any provider](get-a-proxy.md).

```{include} ../README.md
:start-after: "## Choosing Which Proxy You Get"
:end-before: "Read more:"
```

`select` gets only the proxies that are not [set aside after a failure](failed-proxies.md). If all of them are, it gets the whole list.

## Pick one yourself

`list_proxies()` is a normal list, so you can also filter it:

```python
us_proxies = [
    p for p in provider.list_proxies() if (p.country_code or "").upper() == "US"
]
```

`country_code` and `city_name` are `None` when the vendor does not say. Otherwise they are written as the vendor writes them, and Bright Data uses lower case for countries. Some vendors can filter for you, such as [Webshare with `search_params`](quickstart.md#more-with-a-provider).

The `Proxy` objects in the list are the provider's own. To change one, change a copy: `dataclasses.replace(proxy, protocols=["socks5"])`.
