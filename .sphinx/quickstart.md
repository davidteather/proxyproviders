---
myst:
  html_meta:
    description: Go from no proxy to a working Python request through one, with free Webshare proxies.
---

# Quick start

From no proxy to a request that goes through one, in three steps.

## 1. Install the library

```sh
pip install proxyproviders
```

If `pip` is not found, [use `python -m pip`](install.md).

## 2. Get a free proxy

Create a [Webshare account](https://go.dteather.com/webshare?src=proxyproviders&placement=docs) (affiliate link). It comes with 10 free datacenter proxies, and I may earn a commission. Then generate an API key, which Webshare calls a token, in the [API tab](https://dashboard.webshare.io/userapi/keys). Put it in an environment variable to keep it out of your code:

```sh
export WEBSHARE_API_KEY="your-api-key"
```

In PowerShell on Windows, write `$env:WEBSHARE_API_KEY = "your-api-key"` instead.

You have proxies already, or want another vendor? See [Get a proxy](get-a-proxy.md). Only the import and the `provider = ...` line below change.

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

It prints the address the website saw, such as `{'origin': '203.0.113.7'}`. That is the proxy's address, not yours. If you get an error or your own address, see [Troubleshooting](troubleshooting.md).

## What each part does

`Webshare(...)`
: The provider. It fetches your proxies from the vendor and keeps the list for 10 minutes. Create it once and reuse it.

`provider.get_proxy()`
: Gives you one proxy. The next call gives you the next one.

`proxy.format(ProxyFormat.REQUESTS)`
: Turns the proxy into what requests expects. There is [a format for each client](clients.md).

`timeout=10`
: Stops waiting after 10 seconds without an answer. requests has no limit of its own, so a dead proxy could block your script.

## More with a provider

```{include} ../README.md
:start-after: "## Quick Start Guide"
:end-before: "## Using Proxies With Your HTTP Client"
```

## Next steps

- Use the proxy in [httpx, aiohttp, Playwright, Scrapy and others](clients.md)
- Let a session [rotate and retry](rotation.md) for you
- [Choose which proxy](choosing-a-proxy.md) you get
