# 4. Logins and API keys never show in errors, reprs or logs

- **Status:** Accepted
- **Date:** 2027-01-01
- **Decider:** David Teather

## Context

A proxy URL holds a login, and a vendor's API key opens the whole account. People paste
errors into public issues. Before 0.3.1 an error could repeat a proxy that could not be
parsed, or an API key with a line break in it.

The live tests run in a public log. GitHub hides the API key there, but it does not know
the proxy logins that the vendor returns.

## Decision

- `repr(Proxy)` leaves out the password.
- Our own error about a proxy or a key that cannot be used says what is wrong, at most
  with a position or a port. It does not repeat the proxy or the key.
- If an error from `requests` would show the login of a picked proxy, we replace its
  message and drop the error attached to it.
- In GitHub Actions a failing live test shows its name, the error type and the source
  lines. Every value is dropped.

## Alternatives considered

- **Spot a malformed proxy setting and replace the error.** Tried in PR #15 and removed. One
  version also matched valid settings, so a timeout read as an invalid proxy. The next one
  had to find the login with a pattern.
- **`::add-mask::` in CI.** It needs an exact match, and pytest shortens long values, so part
  of a login stayed visible.
- **`--tb=short` in CI.** Asserts, error messages and printed output still show values.

## Consequences

**Good**

- The CI log is safe to read for anybody, and most errors are safe to paste.

**Bad, and known limits**

- Gap: a malformed proxy in the environment can still show its login, also in our own
  `ProxyFetchException`. So can `repr()` of the error for a login outside latin-1.
- Gap: some vendor errors quote the vendor's answer, which could hold a login or key.
- In the CI log a refused key and a timeout are both just `ProxyFetchException`.
- `to_url()` and `format()` return the login, as they must. `repr(Proxy)` has the username.

## Security and operations

A login that shows is a security bug, and its fix does not wait for an opt-in. The live
tests need their own pytest call in `ci-main.yml`, or some failures are shown in full.

## Verification

`test_repr_hides_password`, `test_key_that_cannot_be_sent_is_not_repeated`,
`test_a_proxy_that_cannot_be_parsed_keeps_its_login_out_of_the_error` and
`tests/test_live_test_log.py`.

## Related

- PRs [#11](https://github.com/davidteather/proxyproviders/pull/11),
  [#15](https://github.com/davidteather/proxyproviders/pull/15),
  [#16](https://github.com/davidteather/proxyproviders/pull/16) and
  [#18](https://github.com/davidteather/proxyproviders/pull/18)
