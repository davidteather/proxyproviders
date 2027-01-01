---
myst:
  html_meta:
    description: Where to get proxies for ProxyProviders, which vendors it supports and how to create an API key for each.
---

(supported-proxy-providers)=

# Get a proxy

This library does not come with proxies. You bring them from a vendor or from your own list.

**No proxy yet?** Webshare has 10 free ones. The [quick start](quickstart.md) uses them.

## Vendors

:::{container} options
```{include} ../README.md
:start-after: "## Supported Proxy Providers"
:end-before: "Getting credentials:"
```
:::

The library is free. Each vendor is a separate account with its own prices, so look at them before you sign up. Links marked as affiliate links may earn me a commission. The library works the same with every vendor.

## Get credentials

```{include} ../README.md
:start-after: "Getting credentials:"
:end-before: "Keep API tokens out of your code"
```

Keep API tokens out of your code and repository. The examples here read them from environment variables.

(create-the-provider)=

## Create the provider

Use one of these. A vendor's key comes from an environment variable, which you set [as in the quick start](quickstart.md#2-get-a-free-proxy). Everything after it is the same for every provider.

```python
import os

from proxyproviders import BrightData, ProxyList, ProxyMonster, Webshare

provider = Webshare(api_key=os.environ["WEBSHARE_API_KEY"])
provider = BrightData(api_key=os.environ["BRIGHTDATA_API_KEY"], zone="my_zone")
provider = ProxyMonster(
    api_key=os.environ["PROXY_MONSTER_API_KEY"], service_id="my_service_id"
)
provider = ProxyList.from_file("proxies.txt")
```

The [provider reference](proxyproviders.rst) lists the options of each.

`BrightData` gives you one proxy by default, its super proxy, which changes the address for you. Pass `use_super_proxy=False` to get one proxy for each IP in your zone.

`ProxyMonster` gives you one proxy for each IP of a static ISP or dedicated datacenter service. Any other service is one proxy, a gateway that changes the address for you.

With either gateway, a client that reuses its connection [keeps the same address](rotation.md#a-new-address-from-a-rotating-gateway) for `https`.

## Your vendor is not here

Load its proxies as [your own list](proxy-list.md). If the vendor has an API, you can [write a provider](write-a-provider.md) or [open an issue](https://github.com/davidteather/proxyproviders/issues).
