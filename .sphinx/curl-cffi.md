---
myst:
  html_meta:
    description: Use rotating proxies in Python with curl_cffi and browser impersonation, and go to the next proxy when one fails.
---

# Proxies in curl_cffi

[curl_cffi](https://curl-cffi.readthedocs.io) takes one proxy for each request and does not choose it for you. ProxyProviders gets your proxies from a vendor or a list, hands you the next one and [skips the ones you report](failed-proxies.md) as long as others are left. The retry loop is yours to write, and there is one to copy below.

Tested with curl_cffi 0.18.0.

## Install

```sh
pip install proxyproviders
pip install curl_cffi
```

## Send a request

```python
import os

import curl_cffi
from proxyproviders import Webshare

provider = Webshare(api_key=os.environ["WEBSHARE_API_KEY"])
proxy = provider.get_proxy()

response = curl_cffi.get(
    "https://httpbin.org/ip",
    impersonate="chrome",
    proxy=proxy.to_url(),
    timeout=10,
)
print(response.json())
```

It prints the address of the proxy. For another vendor or your own list, [change the `provider` line](get-a-proxy.md#create-the-provider).

`proxy=` takes the proxy as a URL, for `http` and `https` addresses alike. It works the same way in `Session`, in `AsyncSession` and in each of their requests. In async code, [call `get_proxy()` in a thread](configuration.md#in-async-code). `ProxyFormat.CURL` is for the `curl` command, not for curl_cffi.

## Use the next proxy when one fails

With the `provider` from above:

```python
from curl_cffi.requests import exceptions


def get(url, tries=3):
    for attempt in range(1, tries + 1):
        proxy = provider.get_proxy()
        try:
            response = curl_cffi.get(
                url, impersonate="chrome", proxy=proxy.to_url(), timeout=10
            )
        except (
            exceptions.ConnectionError,
            exceptions.ProxyError,
            exceptions.Timeout,
        ):
            provider.report_failure(proxy)
            if attempt == tries:
                raise
        else:
            if response.status_code not in (403, 407, 429):
                return response
            provider.report_failure(proxy)
    return response


print(get("https://httpbin.org/ip").json())
```

`403` and `429` are what many websites answer when they block you. Change the list to what yours does. When the tries run out, you get the last response or the last error.

## Good to know

- **The errors are curl_cffi's own.** `except requests.exceptions.ConnectionError` does not catch them. A `ProxyError` is not a `ConnectionError` here, so name both.
- **[`RotatingSession`](rotation.md) does not work with curl_cffi.** It is a session of requests, so a website would see Python and not Chrome.
- **`NO_PROXY` wins over `proxy=`.** If this environment variable covers the website, curl_cffi connects without the proxy and shows your own address. Use `curl_cffi.Session(trust_env=False)` to ignore it. That also ignores `REQUESTS_CA_BUNDLE` and `CURL_CA_BUNDLE`, so pass a certificate of your own as `verify=`.
- **[Bright Data's certificate](#brightdata-certificate)** goes into `verify="brightdata_root_ca_44445.crt"`, if you need it.
