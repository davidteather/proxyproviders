<a id="proxyproviders-quick-start-documentation"></a>

# ProxyProviders

Python proxy management library: one interface for proxy vendors, many clients.

Get proxies from Webshare, Bright Data, proxy.monster or your own list, and use them with requests, httpx, aiohttp, Playwright, Scrapy, Crawlee or curl without writing vendor-specific code. Swap providers by changing one line.

[![codecov](https://codecov.io/gh/davidteather/proxyproviders/graph/badge.svg?token=MZF0KP7YMA)](https://codecov.io/gh/davidteather/proxyproviders) [![Sponsor Me](https://img.shields.io/static/v1?label=Sponsor&message=%E2%9D%A4&logo=GitHub)](https://go.dteather.com/github-sponsors?src=proxyproviders&placement=badge) [![GitHub release (latest by date)](https://img.shields.io/github/v/release/davidteather/proxyproviders)](https://github.com/davidteather/proxyproviders/releases) [![GitHub](https://img.shields.io/github/license/davidteather/proxyproviders)](https://github.com/davidteather/proxyproviders/blob/main/LICENSE) [![Downloads](https://pepy.tech/badge/proxyproviders)](https://pypi.org/project/proxyproviders/) ![](https://visitor-badge.laobi.icu/badge?page_id=davidteather.proxyproviders) [![Support Server](https://img.shields.io/discord/783108952111579166.svg?color=7289da&logo=discord&style=flat-square)](https://go.dteather.com/discord?src=proxyproviders&placement=badge) [![LinkedIn](https://img.shields.io/badge/LinkedIn-0077B5?style=for-the-badge&logo=linkedin&logoColor=white&style=flat-square)](https://www.linkedin.com/in/davidteather/)

It is free and [MIT licensed](https://github.com/davidteather/proxyproviders/blob/main/LICENSE).

## Get started

```sh
pip install proxyproviders
```

**No proxy yet?** The [Quick start](https://davidteather.github.io/proxyproviders/quickstart.html.md) takes you from nothing to a working request with a free one.

```python
import requests
from proxyproviders import ProxyFormat, Webshare

provider = Webshare(api_key="your-api-key")
proxy = provider.get_proxy()

response = requests.get(
    "https://httpbin.org/ip",
    proxies=proxy.format(ProxyFormat.REQUESTS),
    timeout=10,
)
print(response.json())
```

<a id="what-it-does"></a>

## What it does

Every proxy vendor has its own API, and every HTTP client wants its proxy in a different shape. ProxyProviders sits between the two:

![Webshare, Bright Data, proxy.monster or your own list go into a ProxyProvider. It gives you a Proxy, which you format for requests, httpx, aiohttp, Playwright, Scrapy, Crawlee or curl.](https://davidteather.github.io/proxyproviders/_static/how-it-works.svg)

- **Provider API handled for you.** Proxies are fetched from the vendor, cached, and refreshed on an interval.
- **One `Proxy` model.** Host, port, credentials, country and protocols look the same whichever vendor they came from.
- **One line to hand it to your client.** `proxy.format(...)` produces what each client expects, with credentials percent-encoded correctly.
- **Vendor-neutral code.** Anything written against `ProxyProvider` works with every provider, so switching vendor does not touch the rest of your application.

Rotation and retries are available if you want them ([`RotatingSession`](https://davidteather.github.io/proxyproviders/rotation.html.md#automatic-rotation-and-retries)), and stay out of the way if your framework already does that.

## Where to go next

* **New here?** [Quick start](https://davidteather.github.io/proxyproviders/quickstart.html.md), then [Use with your HTTP client](https://davidteather.github.io/proxyproviders/clients.html.md).
* **Adding proxies to another library?** There are guides for [curl_cffi](https://davidteather.github.io/proxyproviders/curl-cffi.html.md), [youtube-transcript-api](https://davidteather.github.io/proxyproviders/youtube-transcript-api.html.md) and [JobSpy](https://davidteather.github.io/proxyproviders/jobspy.html.md).
* **Already have proxies?** Load them as [your own list](https://davidteather.github.io/proxyproviders/proxy-list.html.md).
* **Want retries done for you?** [Rotation and retries](https://davidteather.github.io/proxyproviders/rotation.html.md).
* **Something broke?** [Troubleshooting](https://davidteather.github.io/proxyproviders/troubleshooting.html.md).
* **Using TikTokApi?** Its [proxies guide](https://davidteather.github.io/TikTok-Api/proxies.html) shows where a provider goes.
* **Writing a package?** [Let your users bring any vendor](https://davidteather.github.io/proxyproviders/in-your-package.html.md).
* **Looking for a class or an option?** The [API reference](https://davidteather.github.io/proxyproviders/api.html.md).
* **New to web scraping?** I made a [free and open-source course](https://go.dteather.com/everything-web-scraping?src=proxyproviders&placement=docs).
* **Using a coding agent?** Give it [llms.txt](llms.txt). Every page also has a Markdown version, from the **Copy page** button or by changing `.html` to `.md` in its URL.

<a id="how-to-support-the-project"></a>

## Support the project

* Star the [GitHub repository](https://github.com/davidteather/proxyproviders) or [sponsor me](https://go.dteather.com/github-sponsors?src=proxyproviders&placement=docs).
* Ask questions on [Discord](https://go.dteather.com/discord?src=proxyproviders&placement=docs) and report bugs on [GitHub](https://github.com/davidteather/proxyproviders/issues). Pull requests are welcome.
* Tell me what you're doing with it on [LinkedIn](https://www.linkedin.com/in/davidteather/).
