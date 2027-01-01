<a id="supported-proxy-providers"></a>

# Get a proxy

This library does not come with proxies. You bring them from a vendor or from your own list.

**No proxy yet?** Webshare has 10 free ones. The [quick start](https://davidteather.github.io/proxyproviders/quickstart.html.md) uses them.

## Vendors

| Provider         | Class                                       | Notes                                                                                                                                              |
|------------------|---------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------|
| Webshare         | `Webshare(api_key=...)`                     | 10 free datacenter proxies to try it out                                                                                                           |
| Bright Data      | `BrightData(api_key=..., zone=...)`         | Super proxy or one proxy per IP in the zone                                                                                                        |
| proxy.monster    | `ProxyMonster(api_key=..., service_id=...)` | One proxy per IP, or the rotating gateway. Takes `country="DE"` for a residential service and `protocol="socks5"`. `country_code` is always `None` |
| Any other vendor | `ProxyList([...])`                          | [Your own list](https://davidteather.github.io/proxyproviders/proxy-list.html.md#use-your-own-proxy-list) of proxy URLs or `host:port:user:pass` lines                  |

The library is free. Each vendor is a separate account with its own prices, so look at them before you sign up. Links marked as affiliate links may earn me a commission. The library works the same with every vendor.

## Get credentials

- **Webshare:** create an account [here](https://go.dteather.com/webshare?src=proxyproviders&placement=docs) (affiliate link), then generate a token in the [API tab](https://dashboard.webshare.io/userapi/keys).
- **Bright Data:** create an account [here](https://go.dteather.com/brightdata?src=proxyproviders&placement=docs) (affiliate link), then create an API token in the [account settings](https://brightdata.com/cp/setting/users).
- **proxy.monster:** create an account [here](https://go.dteather.com/proxy-monster?src=proxyproviders&placement=docs) (affiliate link), then create an API key with the read permission in the [dashboard](https://dashboard.proxy.monster) under Developers. The service ID is the `id` that [`GET /services`](https://github.com/proxy-monster/docs/blob/main/docs/api-reference/services.md#list-services) returns.

Keep API tokens out of your code and repository. The examples here read them from environment variables.

<a id="create-provider"></a>

## Create the provider

Use one of these. A vendor's key comes from an environment variable, which you set [as in the quick start](https://davidteather.github.io/proxyproviders/quickstart.html.md#get-a-free-proxy). Everything after it is the same for every provider.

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

The [provider reference](https://davidteather.github.io/proxyproviders/proxyproviders.html.md) lists the options of each.

`BrightData` gives you one proxy by default, its super proxy, which changes the address for you. Pass `use_super_proxy=False` to get one proxy for each IP in your zone.

`ProxyMonster` gives you one proxy for each IP of a static ISP or dedicated datacenter service. Any other service is one proxy, a gateway that changes the address for you.

With either gateway, a client that reuses its connection [keeps the same address](https://davidteather.github.io/proxyproviders/rotation.html.md#a-new-address-from-a-rotating-gateway) for `https`.

## Your vendor is not here

Load its proxies as [your own list](https://davidteather.github.io/proxyproviders/proxy-list.html.md). If the vendor has an API, you can [write a provider](https://davidteather.github.io/proxyproviders/write-a-provider.html.md) or [open an issue](https://github.com/davidteather/proxyproviders/issues).
