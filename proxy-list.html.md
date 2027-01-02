<a id="use-your-own-proxy-list"></a>

# Your own proxy list

If your vendor has no provider here, or you simply have a list of proxies, `ProxyList` gives them the same interface as everything else:

```py
from proxyproviders import ProxyList

provider = ProxyList(
    [
        "http://user:pass@203.0.113.7:8080",
        "203.0.113.8:8080:user:pass",
        "socks5://user:pass@203.0.113.9:1080",
    ]
)

# Or one proxy per line from a file (blank lines and lines that start with # are skipped)
provider = ProxyList.from_file("proxies.txt")
```

A single proxy can be parsed with `Proxy.from_string(...)`, which accepts a URL, `user:pass@host:port`, `host:port` or `host:port:user:pass`.

`from_file` reads the file once. `refresh_interval` and `force_refresh=True` do not read it again, so create a new provider after you change the file.

## Accepted forms

| Form                     | Example                               |
|--------------------------|---------------------------------------|
| URL                      | `http://user:pass@203.0.113.7:8080`   |
| SOCKS URL                | `socks5://user:pass@203.0.113.9:1080` |
| Login first              | `user:pass@203.0.113.7:8080`          |
| Address first            | `203.0.113.7:8080:user:pass`          |
| No login                 | `203.0.113.7:8080`                    |
| IPv6, in square brackets | `[2001:db8::1]:8080`                  |

A line without `http://` or `socks5://` in front is an HTTP proxy. An HTTP proxy carries `https://` requests too. `https://` in front is not accepted, because it means something else.

## Passwords with special characters

In a URL, percent-encode `/`, `?` and `#` in a username or password. In `host:port:user:pass`, the password is everything after the third colon, so it can contain `:` and `@` as they are.

A line such as `user:123:abc@gw.example.com:8080` fits two forms and is read as `host:port:user:pass`. If you mean the other one, write it as a URL: `http://user:123:abc@gw.example.com:8080`. With an IP address after the `@`, it is read as `user:pass@host:port`.

## Add a country or other fields

```python
from proxyproviders import Proxy, ProxyList

provider = ProxyList(
    [
        Proxy.from_string("203.0.113.7:8080:user:pass", country_code="US"),
        Proxy.from_string("203.0.113.8:8080:user:pass", country_code="FR"),
    ]
)
```

[Choosing a proxy](https://davidteather.github.io/proxyproviders/choosing-a-proxy.html.md) can then use them.

If you set `protocols` of an HTTP proxy, list both `http` and `https`. With only `["http"]`, [requests and urllib open `https://` addresses without the proxy](https://davidteather.github.io/proxyproviders/troubleshooting.html.md#the-website-sees-my-own-address).

## When a line is wrong

You get a `ValueError` such as `Proxy 3 in the list: Invalid port in proxy: it must be from 1 to 65535`. It gives the position and not the text, because the text can hold a password. Blank lines and comments in a file are not counted.

Put a comment on its own line. After `host:port:user:pass` it becomes part of the password, and the proxy usually answers 407.
