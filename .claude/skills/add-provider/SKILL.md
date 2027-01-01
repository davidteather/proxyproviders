---
name: add-provider
description: Walk a contributor through adding a new proxy vendor (provider) to proxyproviders, from the first email to the maintainer through code, tests, docs, the affiliate link and the pull request. Use this whenever someone wants to add, contribute, integrate or support a proxy vendor or proxy service in this repo (e.g. "add Oxylabs", "support Smartproxy", "write a provider for my company's proxies", "how do I contribute a provider"), or is editing a file under proxyproviders/providers/, even if they never say the word "provider".
---

# Adding a proxy provider

A provider is one class that fetches proxies from a vendor and returns them as `Proxy`
objects. Everything else (caching, refresh, selection algorithms, output formats,
failure reporting, the rotating session) comes from the `ProxyProvider` base class, so
a good provider is small.

Work through the steps in order and tell the contributor where they are. Steps 1, 6, 7
and 9 each need something from the maintainer (a reply, a repository secret, the
affiliate links, the merge) and cannot be finished by code alone, so say so plainly
instead of working around them.

## 1. Check it is needed, then email the maintainer

Before writing code:

- Look in `proxyproviders/providers/` and at open pull requests (`gh pr list`) for the
  vendor, so two people do not build the same thing.
- If the contributor only needs to use proxies from this vendor in their own project,
  `ProxyList([...])` already does that with no new code. A provider is worth adding when
  the vendor has an API that lists proxies or credentials, or a username scheme
  (sessions, targeting) worth wrapping.

Then have the contributor email David Teather at **contact.davidteather@gmail.com**,
early, with:

- the vendor's name and a link to its API documentation
- whether the vendor has an affiliate or referral program, and a link to it
- whether they can provide a test account or API key for the live API check
- whether they work for the vendor (welcome, and worth saying up front)

Why this comes first: two parts of a provider depend on the maintainer. The vendor links
in the docs go through the maintainer's redirect (step 7), and the live API check
only runs with a secret the maintainer adds to the repository (step 6). Sorting both out
while the code is being written avoids a finished pull request waiting on them. Offer to
draft this email. Credentials go in that email thread, never in an issue, a pull request
or a commit.

## 2. Set up

```bash
uv sync
uv tool install pre-commit && pre-commit install
uv run pytest tests/ --ignore=tests/integration -q   # should pass before you change anything
```

Read `proxyproviders/providers/webshare.py` (a vendor with a list API) and
`proxyproviders/providers/brightdata.py` (a gateway vendor where the username selects
the exit). Pick whichever is closer to the new vendor and follow its shape.

## 3. Write the provider

Create `proxyproviders/providers/<vendor>.py`:

```python
from typing import Any, Dict, List, Optional

import requests

from ..exceptions import (
    ProxyConversionException,
    ProxyFetchException,
    ProxyInvalidResponseException,
)
from ..models.proxy import Proxy
from ..proxy_provider import ProxyConfig, ProxyProvider


class YourVendor(ProxyProvider):
    """One paragraph on the vendor, then how to get an API key.

    :param api_key: Your YourVendor API key
    :param config: Configuration for the proxy provider. View the ProxyConfig class docs for more information.

    Example:

    .. code-block:: python

        from proxyproviders import YourVendor

        provider = YourVendor(api_key="your-api-key")
        proxies = provider.list_proxies()
    """

    _BASE_URL = "https://api.yourvendor.example"

    def __init__(self, api_key: str, config: Optional[ProxyConfig] = None):
        super().__init__(config)
        self.api_key = api_key

    def _fetch_proxies(self) -> List[Proxy]:
        try:
            response = self._send_with_api_key(
                requests.get, f"{self._BASE_URL}/proxies", f"Bearer {self.api_key}"
            )
            response.raise_for_status()
        except requests.exceptions.RequestException as e:
            raise ProxyFetchException(
                f"Failed to fetch proxies: {str(e)}",
                status_code=None if e.response is None else e.response.status_code,
            ) from e

        try:
            results = response.json()["results"]
        except (ValueError, KeyError, TypeError):
            # Not JSON, or JSON without the list we expect
            results = None
        if not isinstance(results, list):
            raise ProxyInvalidResponseException("'results' is not a list")

        return [self._convert_to_proxy(item) for item in results]

    def _convert_to_proxy(self, data: Dict[str, Any]) -> Proxy:
        try:
            return Proxy(
                id=str(data["id"]),
                username=data["username"],
                password=data["password"],
                proxy_address=data["host"],
                port=int(data["port"]),
                country_code=data.get("country_code"),
                protocols=["http", "https"],
            )
        except (KeyError, TypeError, ValueError) as e:
            raise ProxyConversionException(
                f"Failed to convert proxy data: {str(e)}"
            ) from e
```

What to get right, and why:

- **Send a key in the `Authorization` header with `_send_with_api_key`.** requests alone
  would replace it with a login from the user's `~/.netrc`, and would quote a key it
  cannot send in its error. The method also passes the timeout.
- **Pass `timeout=self.config.timeout` to every other HTTP call.** Without it a stalled
  connection hangs the user's program forever.
- **Raise the package's exceptions, not raw ones.** Users catch `ProxyProviderException`
  to handle any vendor the same way. Wrap `requests` errors in `ProxyFetchException`,
  unexpected response shapes in `ProxyInvalidResponseException`, and bad fields in
  `ProxyConversionException`. Give `ProxyFetchException` the `status_code` when there is
  one.
- **Set `protocols` honestly, as a new list per proxy.** `["http", "https"]` for an HTTP
  proxy. For a SOCKS endpoint use `["socks5"]` on its own, which makes every output
  format use `socks5://`. Sharing one list object between proxies lets a change to one
  leak into all of them.
- **Take an API key when the vendor has an API.** Existing providers take `api_key` and
  look up what they need, which fails early on a bad key. Fall back to username and
  password only when there is no API.
- **Gateway vendors (username encodes session or location):** build the usernames in the
  provider, but create session ids once, not on every refresh. `list_proxies()`
  refreshes every `refresh_interval` seconds (600 by default), and a "sticky" session
  that changes each time is not sticky. Validate anything that gets concatenated into
  the username, so a stray value cannot inject extra parameters.
- **Never log or print credentials.** `Proxy` already hides its password from `repr()`;
  keep API keys and response bodies out of exception messages too.
- **Type everything.** `uv run mypy` runs in strict mode in CI.

Do not add retries, ban detection or health checks to a provider. Those live in
`ProxyProvider.report_failure`, `RotatingSession` and the httpx transports, and work for
every provider already.

## 4. Export it

In `proxyproviders/__init__.py`, import the class and add its name to `__all__`.

## 5. Unit tests

Create `tests/providers/test_<vendor>.py`, modelled on `tests/providers/test_webshare.py`.
Mock the vendor's API with the `responses` library; unit tests must not touch the network.

Cover at least:

- a successful fetch converts every field correctly
- pagination, if the API paginates
- an HTTP error status raises `ProxyFetchException` with that `status_code`
- a timeout or connection error raises `ProxyFetchException`
- a response missing the expected key raises `ProxyInvalidResponseException`
- an entry missing a required field raises `ProxyConversionException`
- `timeout=` is passed to the HTTP call
- `get_proxy()` returns a proxy and `format(ProxyFormat.REQUESTS)` looks right
- every constructor argument that is validated rejects bad input

```bash
uv run pytest tests/providers/test_<vendor>.py -q
uv run coverage run -m pytest tests/ --ignore=tests/integration && uv run coverage report --fail-under=95
```

CI fails under 95% coverage; aim for 100% of the new file.

## 6. Live API check (runs after merge)

One small test per vendor asks the real API one question: does it still return proxies
that we can read? It runs in `.github/workflows/vendor-apis.yml` after every push to
`main` and once a week, in a job named after the vendor. It does **not** run on pull
requests, because those from forks have no access to repository secrets. So the
contributor has to run it locally first, and the maintainer needs a test key (step 1).

Create `tests/integration/test_<vendor>_integration.py`:

```python
import os

import pytest

from proxyproviders import YourVendor

API_HOST = "api.yourvendor.example"

pytestmark = pytest.mark.skipif(
    not (os.getenv("RUN_INTEGRATION_TESTS") and os.getenv("YOURVENDOR_API_KEY")),
    reason="Needs RUN_INTEGRATION_TESTS and YOURVENDOR_API_KEY",
)


def test_yourvendor(assert_readable):
    provider = YourVendor(api_key=os.environ["YOURVENDOR_API_KEY"])

    assert_readable(provider.list_proxies())
```

`assert_readable` comes from `tests/integration/conftest.py`. It checks that there is at
least one proxy, and the address, port, login and types of each.

Then:

- **Never send a request through the vendor's proxies.** Traffic costs money on every
  push. `conftest.py` fails a live test that connects to anything but its `API_HOST`. To
  prove that a client accepts a format, use `tests/test_client_compat.py`, which runs
  against a local proxy.
- **Only call endpoints that read.** Nothing that orders, rotates, changes or bills. Look
  up the price and the rate limit of each one in the vendor's API docs, and put them in the
  pull request with the number of calls that one run makes.
- If the provider has a filter or a mode and listing is free, add one call for it, as
  `test_webshare_integration.py` does. Check the result so that the test fails if the API
  ignores the filter. Ask for one page if the vendor returns a long list.
- In `.github/workflows/vendor-apis.yml`, add `<vendor>` to the `vendor` list, spelled as in
  the file name, and each secret to the `env:` block:
  `YOURVENDOR_API_KEY: ${{ secrets.YOURVENDOR_API_KEY }}`. Without the secret the test is
  skipped and the log says so, so this is safe to merge first.
- Run it locally with a real key and keep the output for the pull request:
  `RUN_INTEGRATION_TESTS=1 YOURVENDOR_API_KEY=... uv run pytest tests/integration/test_<vendor>_integration.py -v -rs`
  A failure on your machine can show proxy logins, so check the output before pasting it.
- Call the API only inside tests and module or function fixtures. The connection check does
  not see code at import, a session fixture or a child process.
- The log on `main` is public, so `conftest.py` cuts a failure there down to the error type,
  the HTTP status if the error has one, and the source lines that led to it. It does not
  cover code that runs at import, a thread or task that outlives its test, or a login used in
  a skip reason or the name of a test or subtest.

**What the maintainer does:** add each secret under Settings > Secrets and variables >
Actions, with the name from the `env:` block. When a test account or key runs out, only
that vendor's job turns red. Then renew it, or delete its secrets so that the test is
skipped.

If the contributor has no key and cannot get one, say so in the pull request instead of
skipping this step silently. An untested provider can still be reviewed, but the
maintainer needs to know.

## 7. Documentation and the affiliate link

Add the provider to each place users look:

- `.sphinx/providers/<vendor>.rst`, copying `.sphinx/providers/webshare.rst` with its
  description and title, plus a bullet and a `toctree` line in `.sphinx/proxyproviders.rst`
- its title for search results in `search_titles` in `.sphinx/conf.py`
- the `Providers` row in `.sphinx/api.rst`, and the example under "Create the provider" in
  `.sphinx/get-a-proxy.md`
- the "Supported Proxy Providers" table and the "Getting credentials" list in `README.md`.
  The docs page "Get a proxy" includes both, with `placement=readme` in the links changed
  to `placement=docs`
- the provider list in `.sphinx/llms.txt`
- the class docstring (how to get credentials, every parameter, a working example)

**Vendor links.** The existing providers link to the vendor through the maintainer's
redirect, labelled as an affiliate link:

```
https://go.dteather.com/<vendor>?src=proxyproviders&placement=readme      (README.md)
https://go.dteather.com/<vendor>?src=proxyproviders&placement=docs        (.sphinx/proxyproviders.rst)
https://go.dteather.com/<vendor>?src=proxyproviders&placement=docstring   (the class docstring)
```

Those redirects are created by the maintainer, so one for a new vendor does not exist
yet. In the pull request, link to the vendor's plain homepage in those three places and
say in the description that the links are placeholders. Do not invent a
`go.dteather.com` URL, and do not use the contributor's own referral link: the
maintainer replaces the three links before merging, once the affiliate arrangement from
step 1 is in place. This is how the project is funded, and it is disclosed next to every
link.

## 8. Check everything

```bash
(cd .sphinx && uv run --group docs make html SPHINXOPTS=-W)
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run coverage run -m pytest tests/ --ignore=tests/integration && uv run coverage report --fail-under=95
pre-commit run --all-files
```

CI runs ruff, mypy and the unit tests with the coverage floor on the pull request, and
builds the docs.
The pre-commit hooks run the same checks locally before each commit.

## 9. Open the pull request

Ask the contributor before pushing a branch or opening the pull request: both are
visible to other people, so they are the contributor's call, not something to do
unprompted. Show them the title and description first.

Title: `feat: add <Vendor> provider`. In the description include:

- what the vendor is and a link to its API docs
- how a user gets an API key
- what the provider supports and what it leaves out
- the coverage figure, the output of the local run of the live API check, and how many
  calls it makes
- a note that the vendor links are placeholders for the maintainer's affiliate links
- whether the contributor works for the vendor
- confirmation that the maintainer was emailed (step 1), or a note that they still need to be

After it is opened, the maintainer reviews the code, sets up the affiliate link and the
repository secret, and merges. The live API check then runs on `main`. If it fails
there, the contributor may be asked to follow up, so it is worth watching the first run.

## Finishing up

Before telling the contributor they are done, confirm each of these, and name any that
are not:

- [ ] maintainer emailed about the affiliate link and a test key
- [ ] provider class, exported from `proxyproviders/__init__.py`
- [ ] unit tests with the API mocked, coverage at or above 95%
- [ ] live API check, skipped without credentials, run locally with real ones
- [ ] vendor and secret names added to `vendor-apis.yml`
- [ ] docs page, README table, `llms.txt` and docstring updated
- [ ] vendor links are plain placeholders, flagged in the pull request
- [ ] ruff, mypy and the tests pass
