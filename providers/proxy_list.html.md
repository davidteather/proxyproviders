# ProxyList

<a id="proxyproviders.providers.proxy_list.ProxyList"></a>

### *class* ProxyList(proxies: Iterable[str | [Proxy](https://davidteather.github.io/proxyproviders/models.html.md#proxyproviders.models.proxy.Proxy)], config: [ProxyConfig](https://davidteather.github.io/proxyproviders/proxyprovider.html.md#proxyproviders.proxy_provider.ProxyConfig) | None = None)

Bases: [`ProxyProvider`](https://davidteather.github.io/proxyproviders/proxyprovider.html.md#proxyproviders.proxy_provider.ProxyProvider)

A provider for proxies you already have, from any vendor.

Use it when your vendor has no provider here yet, or when you manage the list
yourself. You get the same interface as every other provider: selection algorithms,
output formats, failure reporting and [`RotatingSession`](https://davidteather.github.io/proxyproviders/session.html.md#proxyproviders.session.RotatingSession).

* **Parameters:**
  * **proxies** -- The proxies, each either a [`Proxy`](https://davidteather.github.io/proxyproviders/models.html.md#proxyproviders.models.proxy.Proxy)
    or text in any form `Proxy.from_string()` accepts: a URL such as
    `http://user:pass@host:port` or `socks5://host:port`, or `host:port:user:pass`
  * **config** -- Configuration for the proxy provider. View the ProxyConfig class docs for more information.
* **Raises:**
  **ValueError** -- If an entry cannot be parsed, or the list is empty. The message
  gives the position of the entry, not its text, which can hold a password.

Example:

```python
from proxyproviders import ProxyList

provider = ProxyList(
    [
        "http://user:pass@203.0.113.7:8080",
        "203.0.113.8:8080:user:pass",
        "socks5://user:pass@203.0.113.9:1080",
    ]
)

proxy = provider.get_proxy()

# Or one proxy per line from a file. Blank lines and lines that start with #
# are skipped
provider = ProxyList.from_file("proxies.txt")
```

<a id="proxyproviders.providers.proxy_list.ProxyList.from_file"></a>

#### *classmethod* from_file(path: str | Path, config: [ProxyConfig](https://davidteather.github.io/proxyproviders/proxyprovider.html.md#proxyproviders.proxy_provider.ProxyConfig) | None = None) → [ProxyList](#proxyproviders.providers.proxy_list.ProxyList)

Load proxies from a text file with one proxy per line.

Blank lines and lines starting with `#` are skipped, and not counted in the
position that an error gives.

The file is read once. `refresh_interval` and `force_refresh=True` do not read
it again.

* **Parameters:**
  * **path** -- Path to the file
  * **config** -- Configuration for the proxy provider
* **Raises:**
  **UnicodeDecodeError** -- If the file is not UTF-8. The error holds the bytes that
  cannot be read, not the rest of the file.
