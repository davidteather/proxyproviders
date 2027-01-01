# Proxies in youtube-transcript-api

[youtube-transcript-api](https://github.com/jdepoix/youtube-transcript-api) takes one proxy and keeps it. ProxyProviders gets your proxies from a vendor or a list, hands you the next one and [skips the ones you report](https://davidteather.github.io/proxyproviders/failed-proxies.html.md) as long as others are left. The loop that tries again is yours to write, and there is one to copy below.

Tested with youtube-transcript-api 1.2.6.

## Choose the right proxies

YouTube blocks many proxies that come from a datacenter. That includes the free ones from Webshare, as the library says [in its own error message](https://github.com/jdepoix/youtube-transcript-api/blob/v1.2.6/youtube_transcript_api/_errors.py#L167-L171). Its README recommends [rotating residential proxies](https://github.com/jdepoix/youtube-transcript-api#working-around-ip-bans-requestblocked-or-ipblocked-exception). For a residential plan from Webshare, `Webshare` needs [one more option](https://davidteather.github.io/proxyproviders/providers/webshare.html.md).

## Install

```sh
pip install proxyproviders
pip install youtube-transcript-api
```

## Fetch a transcript

```python
import os
from functools import partial

import requests
from proxyproviders import Webshare
from youtube_transcript_api import RequestBlocked, YouTubeTranscriptApi
from youtube_transcript_api.proxies import GenericProxyConfig

provider = Webshare(api_key=os.environ["WEBSHARE_API_KEY"])


def fetch_transcript(video_id, tries=5):
    for attempt in range(1, tries + 1):
        proxy = provider.get_proxy()
        session = requests.Session()
        session.trust_env = False
        session.request = partial(session.request, timeout=10)
        api = YouTubeTranscriptApi(
            proxy_config=GenericProxyConfig(http_url=proxy.to_url()),
            http_client=session,
        )
        try:
            return api.fetch(video_id)
        except (
            RequestBlocked,
            requests.exceptions.ConnectionError,
            requests.exceptions.Timeout,
        ):
            provider.report_failure(proxy)
            if attempt == tries:
                raise


for snippet in fetch_transcript("dQw4w9WgXcQ"):
    print(snippet.text)
```

For another vendor or your own list, [change the `provider` line](https://davidteather.github.io/proxyproviders/get-a-proxy.html.md#create-the-provider).

`http_url` is the proxy as a URL. The library uses it for `https` addresses too. Each try takes the next proxy and a new session, so that no cookie from a blocked try goes along. With a [rotating gateway](https://davidteather.github.io/proxyproviders/rotation.html.md#a-new-address-from-a-rotating-gateway), such as Bright Data's super proxy, the new session also gets you a new address. Other errors, such as a video without a transcript, are raised at once.

## Good to know

- **The library sets no timeout.** Without the `partial(...)` line, a proxy that stops answering blocks your script for good.
- **`trust_env = False` keeps your proxy in use.** Without it, requests prefers a proxy from `HTTPS_PROXY` or from your system settings. It also ignores `REQUESTS_CA_BUNDLE`, so put a certificate of your own into `session.verify`.
- **A block has two names.** `except RequestBlocked` catches `IpBlocked` too. A dead proxy or a wrong login raises an error of requests instead.
- **Use one `YouTubeTranscriptApi` per thread.** It is not thread-safe. The `provider` is, so share that one.

## Without a loop

The library also accepts a [`RotatingSession`](https://davidteather.github.io/proxyproviders/rotation.html.md), which picks a proxy for every request and goes to the next one by itself:

```python
from proxyproviders.session import RotatingSession

session = RotatingSession(provider, retry_statuses={429})
session.request = partial(session.request, timeout=10)

api = YouTubeTranscriptApi(http_client=session)
transcript = api.fetch("dQw4w9WgXcQ")
```

This is enough when your proxies only die now and then. It does not replace the loop when YouTube blocks you:

- YouTube can say "Sign in to confirm you're not a bot" in a normal `200` answer. The session cannot see that, so you still get `RequestBlocked`.
- One transcript usually takes three requests, and one of them is a `POST`. If a proxy stops answering there, [you get the error](https://davidteather.github.io/proxyproviders/rotation.html.md#when-a-request-is-sent-again) and no second try.
