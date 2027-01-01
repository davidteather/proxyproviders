# Quick start

From no proxy to a request that goes through one, in three steps.

## 1. Install the library

```sh
pip install proxyproviders
```

If `pip` is not found, [use `python -m pip`](https://davidteather.github.io/proxyproviders/install.html.md).

## 2. Get a free proxy

Create a [Webshare account](https://go.dteather.com/webshare?src=proxyproviders&placement=docs) (affiliate link). It comes with 10 free datacenter proxies, and I may earn a commission. Then generate an API key, which Webshare calls a token, in the [API tab](https://dashboard.webshare.io/userapi/keys). Put it in an environment variable to keep it out of your code:

```sh
export WEBSHARE_API_KEY="your-api-key"
```

In PowerShell on Windows, write `$env:WEBSHARE_API_KEY = "your-api-key"` instead.

You have proxies already, or want another vendor? See [Get a proxy](https://davidteather.github.io/proxyproviders/get-a-proxy.html.md). Only the import and the `provider = ...` line below change.

## 3. Send a request

Save this as `first_request.py` and run `python first_request.py` in the same terminal.

```python
import os

import requests
from proxyproviders import ProxyFormat, Webshare

provider = Webshare(api_key=os.environ["WEBSHARE_API_KEY"])
proxy = provider.get_proxy()

response = requests.get(
    "https://httpbin.org/ip",
    proxies=proxy.format(ProxyFormat.REQUESTS),
    timeout=10,
)
print(response.json())
```

It prints the address the website saw, such as `{'origin': '203.0.113.7'}`. That is the proxy's address, not yours. If you get an error or your own address, see [Troubleshooting](https://davidteather.github.io/proxyproviders/troubleshooting.html.md).

## What each part does

`Webshare(...)`
: The provider. It fetches your proxies from the vendor and keeps the list for 10 minutes. Create it once and reuse it.

`provider.get_proxy()`
: Gives you one proxy. The next call gives you the next one.

`proxy.format(ProxyFormat.REQUESTS)`
: Turns the proxy into what requests expects. There is [a format for each client](https://davidteather.github.io/proxyproviders/clients.html.md).

`timeout=10`
: Stops waiting after 10 seconds without an answer. requests has no limit of its own, so a dead proxy could block your script.

## More with a provider

List the proxies from a provider:

```py
import os
from proxyproviders import Webshare

provider = Webshare(api_key=os.environ["WEBSHARE_API_KEY"])

proxies = provider.list_proxies()
print(proxies)  # passwords are left out of the printed output
```

Or take one at a time. `get_proxy()` cycles through the list in order by default:

```py
proxy = provider.get_proxy()
print(proxy.proxy_address, proxy.port, proxy.country_code)
```

Providers take their own options. `Webshare` passes `search_params` to the [Webshare API](https://apidocs.webshare.io/proxy-list/list#parameters), so this returns only proxies based in the US:

```py
provider = Webshare(
    api_key=os.environ["WEBSHARE_API_KEY"], search_params={"country_code__in": "US"}
)
```

Because every provider has the same interface, code written against `ProxyProvider` does not care which vendor is behind it:

```py
import os
import requests
from proxyproviders import BrightData, ProxyFormat, ProxyProvider, Webshare


def fetch_ip(provider: ProxyProvider) -> str:
    proxy = provider.get_proxy()
    response = requests.get(
        "https://httpbin.org/ip",
        proxies=proxy.format(ProxyFormat.REQUESTS),
        timeout=10,
    )
    return response.json()["origin"]


fetch_ip(Webshare(api_key=os.environ["WEBSHARE_API_KEY"]))
fetch_ip(BrightData(api_key=os.environ["BRIGHTDATA_API_KEY"], zone="my_zone"))
```

That is how other libraries, such as my [TikTokAPI](https://go.dteather.com/tiktokapi?src=proxyproviders&placement=docs) package, accept any proxy vendor without knowing about it.

## Next steps

- Use the proxy in [httpx, aiohttp, Playwright, Scrapy and others](https://davidteather.github.io/proxyproviders/clients.html.md)
- Let a session [rotate and retry](https://davidteather.github.io/proxyproviders/rotation.html.md) for you
- [Choose which proxy](https://davidteather.github.io/proxyproviders/choosing-a-proxy.html.md) you get
