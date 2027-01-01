---
myst:
  html_meta:
    description: Use proxies from a vendor or your own list with JobSpy (python-jobspy) for LinkedIn, Indeed and other job boards.
---

# Proxies in JobSpy

[JobSpy](https://github.com/speedyapply/JobSpy) rotates proxies and tries again by itself. ProxyProviders only gets the list from your vendor, which is one line of code.

Tested with python-jobspy 1.5.1.

## Install

```sh
pip install proxyproviders
pip install python-jobspy
```

## Search through your proxies

```python
import os
import random

from jobspy import scrape_jobs
from proxyproviders import Webshare

provider = Webshare(api_key=os.environ["WEBSHARE_API_KEY"])

proxies = [proxy.to_url() for proxy in provider.list_proxies()]
if not proxies:
    raise RuntimeError("The provider has no proxies")
random.shuffle(proxies)

jobs = scrape_jobs(
    site_name=["indeed", "linkedin"],
    search_term="python developer",
    location="New York, NY",
    results_wanted=20,
    proxies=proxies,
)
print(jobs[["site", "title", "company"]])
print("Failed boards:", list(jobs.attrs["errors"]))
```

For another vendor or your own list, [change the `provider` line](get-a-proxy.md#create-the-provider).

`proxies=` takes a list of URLs. With an empty list, JobSpy searches without your proxies, so the example stops first. Do not use `ProxyFormat.HOST_PORT_USER_PASS`, because JobSpy cannot read it and its error shows the login.

## What is left for you

- **Shuffle the list before every search.** Each call of `scrape_jobs` starts at the first proxy again. Without `random.shuffle`, many small searches all go through the same one.
- **Read `jobs.attrs["errors"]`.** When a board still fails after all tries, no error is raised. You get fewer rows or none, and the reason is there. The reason, and JobSpy's log, can show the login of a proxy, for example if its port is not valid, so the example prints only the names of the boards.
- **Unset `NO_PROXY` and `no_proxy`.** If one of these environment variables covers Bayt, Glassdoor, HelloWork, Naukri, Seek or ZipRecruiter, JobSpy searches that board from your own address.

## When a proxy fails

After a `403`, a `429` or a failed connection, JobSpy takes the next proxy, up to 4 tries for each request. Some failures get no second try, and that board stops with an error. For example:

- The proxy connects and then stops answering. JobSpy waits 15 seconds.
- A SOCKS proxy is down, on LinkedIn, Indeed and BDJobs.

JobSpy does not say which proxy failed, so there is nothing to pass to `report_failure`. Search again with a shuffled list.

`"localhost"` in the list, as in JobSpy's own example, means your own address without a proxy.

If you need [Bright Data's certificate](#brightdata-certificate), pass it as `ca_cert="brightdata_root_ca_44445.crt"`.
