# Contributing to ProxyProviders

This guide shows you how to add new proxy providers and test them properly.

## Quick Start

1. **Fork and clone**: `git clone https://github.com/your-username/proxyproviders.git`
2. **Install**: `uv sync && uv tool install pre-commit && pre-commit install` ([install uv](https://docs.astral.sh/uv/getting-started/installation/) first)
3. **Test**: `uv run pytest tests/ --ignore=tests/integration -v`

## Development Setup

### Prerequisites

- Python 3.10 or higher
- [uv](https://docs.astral.sh/uv/), which manages the virtual environment and dependencies
- Git

## Linting and Type Checking

These run in CI and in the pre-commit hooks, and are configured in `pyproject.toml`.

```bash
uv run ruff check .          # lint, add --fix to apply safe fixes
uv run ruff format .         # format
uv run mypy                  # strict type checking of the package
```

## Running Tests

```bash
# Unit tests (fast)
uv run pytest tests/ --ignore=tests/integration -v

# Live API checks (call the vendors' APIs, skipped for a vendor without a key)
export RUN_INTEGRATION_TESTS=1 WEBSHARE_API_KEY="your-key" BRIGHTDATA_API_KEY="your-key" PROXY_MONSTER_API_KEY="your-key" PROXY_MONSTER_SERVICE_ID="your-service-id"
uv run pytest tests/integration/ -v

# Check coverage (should be >95%)
uv run coverage run -m pytest tests/ --ignore=tests/integration
uv run coverage report --show-missing
```

## Comparing with the Last Release

Code that works with the last release on PyPI has to keep working. The `Package` run of every
pull request checks that and has a table in its summary. To make the table yourself, in about
a minute and without keys:

```bash
git fetch https://github.com/davidteather/proxyproviders.git --tags
uv run scripts/verify_release.py
```

- `broken`, and your change is the reason: keep what existing calls return, and add the new
  behaviour as something people opt into. If it is a fix that others will notice, say so in
  the pull request. The maintainer decides whether it goes into
  `scripts/changed-on-purpose.toml`.
- `did not run`, or `broken` for something you did not touch: say so in the pull request. It
  is not yours to fix, and this check is not required for merging.

## Adding a New Proxy Provider

New providers are very welcome. If you use Claude Code or another coding agent, the
`add-provider` skill in [.claude/skills/add-provider/SKILL.md](.claude/skills/add-provider/SKILL.md)
walks through the whole process step by step; in Claude Code, ask it to "add a provider
for <vendor>". The same file is a readable checklist if you are doing it by hand, and
[AGENTS.md](AGENTS.md) describes the codebase.

If you only want to use a vendor's proxies in your own project, you may not need a
provider at all: `ProxyList([...])` takes any list of proxies.

### 1. Email the maintainer first

Email David at **contact.davidteather@gmail.com** before or while you open the pull
request, with:

- the vendor's name and a link to its API documentation
- whether the vendor has an affiliate or referral program
- whether you can provide a test account or API key for the live API check
- whether you work for the vendor (welcome, just say so)

Two things depend on this. Links to the vendor in the docs go through the maintainer's
affiliate redirect, which is how the project is funded and is disclosed next to each
link. And the live API check only runs with a repository secret the maintainer adds. Send
credentials by email only, never in an issue, pull request or commit.

### 2. Write the provider

Add `proxyproviders/providers/<vendor>.py` with a class that subclasses `ProxyProvider`
and returns `Proxy` objects from `_fetch_proxies`. Use `webshare.py` (a vendor with a
list API) or `brightdata.py` (a gateway vendor) as the model. The essentials:

- pass `timeout=self.config.timeout` to every HTTP call
- raise `ProxyFetchException`, `ProxyInvalidResponseException` or
  `ProxyConversionException`, not raw `requests` errors
- set `protocols` on each proxy (`["http", "https"]`, or `["socks5"]` for a SOCKS endpoint)
- type everything; `uv run mypy` is strict

Then export the class from `proxyproviders/__init__.py` and add it to `__all__`.

### 3. Unit tests

Create `tests/providers/test_<vendor>.py`, modelled on `test_webshare.py`. Mock the
vendor's API with `responses`; unit tests must not use the network. Cover success,
HTTP errors, timeouts, malformed responses and `get_proxy()`. Coverage must stay at or
above 95%.

### 4. Live API check

Create `tests/integration/test_<vendor>_integration.py`, modelled on
`test_webshare_integration.py`. It lists proxies through the vendor's API and passes them to
`assert_readable`, which checks that we can read them. The other checks in that file are
about Webshare. The test never sends a request through a proxy, because that costs money on every
push, and a connection to anything but its `API_HOST` fails the test. Only call endpoints
that read, and look up their price and rate limit in the vendor's docs.

Add the vendor to the `vendor` list in `.github/workflows/vendor-apis.yml`, and its secrets
to the `env:` block there. The workflow runs after every push to `main` and once a week,
with one job per vendor. It does not run on pull requests, because forks cannot read
repository secrets. So run yours locally with a real key and paste the output into the pull
request:

```bash
RUN_INTEGRATION_TESTS=1 YOURVENDOR_API_KEY=... uv run pytest tests/integration/test_<vendor>_integration.py -v -rs
```

A failure on your machine can show proxy logins, so check the output before you paste it.
On `main` the log is public, so a failure there shows only the error type, the HTTP status
and the source lines that led to it.

The maintainer adds the secrets to the repository. Until then the test is skipped. When a
test account runs out, only that vendor's job turns red, and the maintainer renews it or
deletes its secrets.

### 5. Documentation

- `.sphinx/providers/<vendor>.rst`, a copy of `webshare.rst` with its own description and title
- its title for search results in `search_titles` in `.sphinx/conf.py`
- a bullet and a `toctree` line for it in `.sphinx/proxyproviders.rst`, and the class in `.sphinx/api.rst`
- a line under "Create the provider" in `.sphinx/get-a-proxy.md`
- the providers table and the "Getting credentials" list in `README.md`, which the docs page "Get a proxy" shows too
- the provider list in `.sphinx/llms.txt`
- the class docstring: how to get credentials, every parameter, a working example

Link to the vendor's plain homepage and note in the pull request that the links are
placeholders. The maintainer swaps them for the affiliate links before merging. Please
do not use your own referral link.

## Submitting Changes

1. **Run tests**: `uv run pytest tests/ -v`
2. **Check coverage**: `uv run coverage run -m pytest tests/ --ignore=tests/integration && uv run coverage report`
3. **Pre-commit passes**: `pre-commit run --all-files`
4. **Create PR** with:
   - What provider you're adding
   - How to get API keys
   - Test coverage proof, and the output of your local run of the live API check
   - Whether you have emailed the maintainer about the affiliate link and a test key

**Requirements for PR approval:**
- Follows existing code patterns
- \>95% test coverage
- Unit tests and a live API check
- Clear documentation