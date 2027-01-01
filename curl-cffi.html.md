# Proxies in curl_cffi

[curl_cffi](https://curl-cffi.readthedocs.io) takes one proxy for each request and does not choose it for you. ProxyProviders gets your proxies from a vendor or a list, hands you the next one and [skips the ones you report](https://davidteather.github.io/proxyproviders/failed-proxies.html.md) as long as others are left. The retry loop is yours to write, and there is one to copy below.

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

with curl_cffi.Session(impersonate="chrome", trust_env=False) as session:
    response = session.get("https://httpbin.org/ip", proxy=proxy.to_url(), timeout=10)
print(response.json())
```

It prints the address of the proxy. For another vendor or your own list, [change the `provider` line](https://davidteather.github.io/proxyproviders/get-a-proxy.html.md#create-the-provider).

`proxy=` takes the proxy as a URL, for `http` and `https` addresses alike. It works the same way in `curl_cffi.get`, in `AsyncSession`, and when you give it to the session instead of the request. In async code, [call `get_proxy()` in a thread](https://davidteather.github.io/proxyproviders/configuration.html.md#in-async-code). `ProxyFormat.CURL` is for the `curl` command, not for curl_cffi.

## Use the next proxy when one fails

With the `provider` from above:

```python
from curl_cffi.requests import exceptions


def get(url, tries=3):
    for attempt in range(1, tries + 1):
        proxy = provider.get_proxy()
        try:
            with curl_cffi.Session(impersonate="chrome", trust_env=False) as session:
                response = session.get(url, proxy=proxy.to_url(), timeout=10)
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


print(get("https://httpbin.org/ip").text)
```

`403` and `429` are what many websites answer when they block you. Change the list to what yours does. When the tries run out, you get the last response or the last error. Each try takes a new session, so that no cookie from a blocked try goes along.

## Good to know

- **The errors are curl_cffi's own.** `except requests.exceptions.ConnectionError` does not catch them. A `ProxyError` is not a `ConnectionError` here, so name both.
- **[`RotatingSession`](https://davidteather.github.io/proxyproviders/rotation.html.md) does not work with curl_cffi.** It is a session of requests, so a website would see Python and not Chrome.
- **`trust_env=False` keeps your proxy in use.** Without it, curl_cffi connects from your own address if the environment variable `NO_PROXY` or `no_proxy` covers the website. `curl_cffi.get` does not take this setting. `trust_env=False` also ignores `REQUESTS_CA_BUNDLE` and `CURL_CA_BUNDLE`, so pass a certificate of your own as `verify=`.
- **[Bright Data's certificate](https://davidteather.github.io/proxyproviders/providers/brightdata.html.md#brightdata-certificate)** goes into `verify="brightdata_root_ca_44445.crt"`, if you need it.
