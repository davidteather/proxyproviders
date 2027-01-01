<a id="choosing-which-proxy-you-get"></a>

# Choosing a proxy

In the examples, `provider` is [any provider](https://davidteather.github.io/proxyproviders/get-a-proxy.html.md).

`get_proxy()` takes a selection algorithm. The default is round robin.

```py
from proxyproviders.algorithms import First, Random, RoundRobin

proxy = provider.get_proxy()  # RoundRobin: next proxy in order
proxy = provider.get_proxy(Random())  # a random proxy
proxy = provider.get_proxy(First())  # always the first proxy

# A RoundRobin you create keeps its own position, separate from the provider's default
round_robin = RoundRobin()
proxy1 = provider.get_proxy(round_robin)
proxy2 = provider.get_proxy(round_robin)  # next in sequence
```

Write your own by subclassing `Algorithm`:

```py
from typing import List
from proxyproviders import Proxy
from proxyproviders.algorithms import Algorithm


class USProxyAlgorithm(Algorithm):
    """Prefers US proxies, falls back to the first available."""

    def select(self, proxies: List[Proxy]) -> Proxy:
        for proxy in proxies:
            if proxy.country_code == "US":
                return proxy
        return proxies[0]


proxy = provider.get_proxy(USProxyAlgorithm())
```

`select` gets only the proxies that are not [set aside after a failure](https://davidteather.github.io/proxyproviders/failed-proxies.html.md). If all of them are, it gets the whole list.

## Pick one yourself

`list_proxies()` is a normal list, so you can also filter it:

```python
us_proxies = [p for p in provider.list_proxies() if p.country_code == "US"]
```

`country_code` and `city_name` are `None` when the vendor does not say. Some vendors can filter for you, such as [Webshare with `search_params`](https://davidteather.github.io/proxyproviders/quickstart.html.md#more-with-a-provider).
