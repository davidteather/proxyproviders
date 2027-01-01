---
myst:
  html_meta:
    description: Write a ProxyProviders provider for a proxy vendor that is not supported yet, and contribute it back.
---

(making-your-own-proxy-provider)=

# Write a provider

If you only want to use proxies you already have, [your own list](proxy-list.md) needs no new class.

```{include} ../README.md
:start-after: "## Making Your Own Proxy Provider"
:end-before: "If you write one for a vendor"
```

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
- Raise the [package's own errors](exceptions.rst), so that users can catch the same ones for every vendor.
- Use `["http", "https"]` as `protocols` for an HTTP proxy, and `["socks5"]` alone for a SOCKS proxy. With only `["http"]`, requests and urllib open `https://` addresses without the proxy, and your user's own IP shows.
- Keep keys, passwords and the vendor's answer out of error messages. The error of a failed request can contain the key, and `from None` keeps it out of the traceback. A key with a line break or an unusual character can raise a `ValueError` instead of an error from requests.

## Contribute it back

If other people use the vendor too, please add it to the library. You are also welcome to if you work for the vendor.

1. [Email me](https://github.com/davidteather/proxyproviders/blob/main/CONTRIBUTING.md#1-email-the-maintainer-first), because I review and merge every provider. Say whether the vendor has an affiliate program, whether you can lend a test account, and whether you work there.
2. Write the provider, its tests and its docs page. [CONTRIBUTING.md](https://github.com/davidteather/proxyproviders/blob/main/CONTRIBUTING.md#adding-a-new-proxy-provider) lists what each needs, and the [`add-provider` skill](https://github.com/davidteather/proxyproviders/blob/main/.claude/skills/add-provider/SKILL.md) walks you or a coding agent through it.
3. Open a pull request.
