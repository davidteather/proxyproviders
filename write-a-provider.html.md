<a id="making-your-own-proxy-provider"></a>

# Write a provider

If you only want to use proxies you already have, [your own list](https://davidteather.github.io/proxyproviders/proxy-list.html.md) needs no new class.

Subclass `ProxyProvider` and return a list of `Proxy` objects from `_fetch_proxies`. Caching, refreshing, selection, formatting and failure reporting then work without any more code:

```py
from typing import List, Optional
from proxyproviders import Proxy, ProxyConfig, ProxyProvider


class MyProxyProvider(ProxyProvider):
    def __init__(self, config: Optional[ProxyConfig] = None):
        super().__init__(config=config)

    def _fetch_proxies(self) -> List[Proxy]:
        # Call your vendor's API here and convert each entry
        return [
            Proxy(
                id="1",
                username="username",
                password="password",
                proxy_address="192.168.1.1",
                port=80,
            )
        ]


provider = MyProxyProvider()
proxy = provider.get_proxy()
```

Do not call `list_proxies()` inside `_fetch_proxies`. It waits for the fetch that is running, so neither would ever finish.

## Call a vendor's API

```python
import requests
from proxyproviders import (
    Proxy,
    ProxyFetchException,
    ProxyInvalidResponseException,
    ProxyProvider,
)


class MyVendor(ProxyProvider):
    def __init__(self, api_key, config=None):
        super().__init__(config=config)
        self.api_key = api_key

    def _fetch_proxies(self):
        try:
            response = requests.get(
                "https://api.example.com/proxies",
                headers={"Authorization": f"Bearer {self.api_key}"},
                timeout=self.config.timeout,
            )
            response.raise_for_status()
        except requests.exceptions.HTTPError as error:
            raise ProxyFetchException(
                "The vendor refused the request",
                status_code=error.response.status_code,
            ) from None
        except (requests.exceptions.RequestException, ValueError):
            raise ProxyFetchException("Could not ask the vendor") from None

        try:
            return [
                Proxy(
                    id=str(item["id"]),
                    username=item["username"],
                    password=item["password"],
                    proxy_address=item["host"],
                    port=int(item["port"]),
                    protocols=["http", "https"],
                )
                for item in response.json()["results"]
            ]
        except (ValueError, KeyError, TypeError):
            raise ProxyInvalidResponseException("Could not read the answer") from None
```

- Pass `timeout=self.config.timeout`, or a vendor that does not answer blocks the program.
- Raise the [package's own errors](https://davidteather.github.io/proxyproviders/exceptions.html.md), so that users can catch the same ones for every vendor.
- Use `["http", "https"]` as `protocols` for an HTTP proxy, and `["socks5"]` alone for a SOCKS proxy. With only `["http"]`, requests and urllib open `https://` addresses without the proxy, and your user's own IP shows.
- Keep keys, passwords and the vendor's answer out of error messages. The error of a failed request can contain the key, and `from None` keeps it out of the traceback. A key with a line break or an unusual character can raise a `ValueError` instead of an error from requests.

## Contribute it back

If other people use the vendor too, please add it to the library. You are also welcome to if you work for the vendor.

1. [Email me](https://github.com/davidteather/proxyproviders/blob/main/CONTRIBUTING.md#1-email-the-maintainer-first), because I review and merge every provider. Say whether the vendor has an affiliate program, whether you can lend a test account, and whether you work there.
2. Write the provider, its tests and its docs page. [CONTRIBUTING.md](https://github.com/davidteather/proxyproviders/blob/main/CONTRIBUTING.md#adding-a-new-proxy-provider) lists what each needs, and the [`add-provider` skill](https://github.com/davidteather/proxyproviders/blob/main/.claude/skills/add-provider/SKILL.md) walks you or a coding agent through it.
3. Open a pull request.
