# 4. Logins and API keys never show in errors or logs

- **Status:** Accepted
- **Date:** 2027-01-01
- **Decider:** David Teather

## Context

A proxy URL can hold a login, and a vendor's API key can open the account. People paste
errors into public issues. Before 0.3.1 an error could repeat a proxy that could not be
parsed, or an API key with a line break in it.

The live tests run in a public log. GitHub hides the API key there, but it does not know
the proxy logins that the vendor returns.

## Decision

- `repr(Proxy)` leaves out the password. It may show the username.
- Our own error about a proxy or a key that cannot be used says what is wrong, at most
  with a position, a port or the `protocols`. It does not repeat the login or the key.
- If an error from `requests` would show the login of a picked proxy, we replace its
  message and drop the error attached to it.
- In GitHub Actions a failing live test shows its name, the error type, the HTTP status if
  the error has one, and the source lines. Every other value is dropped.

Code that still shows a password or a key is a bug, also if the error comes from another
library.

## Alternatives considered

- **Spot a malformed proxy setting and replace the error.** Tried in PR #15 and removed. It
  needed a pattern to find the login, and one version also matched valid settings, so a
  timeout read as an invalid proxy.
- **`::add-mask::` in CI.** It needs an exact match, and pytest shortens long values, so part
  of a login stayed visible.
- **`--tb=short` in CI.** Asserts, error messages and printed output still show values.

## Consequences

**Good**

- People can share an error or a CI log when they ask for help.

**Bad, and known limits**

- An error says less, so finding the cause takes longer.
- In the CI log different failures look alike. A timeout and a refused connection both show
  only as `ProxyFetchException`.
- `to_url()` and `format()` return the login, as they must. Printing that is up to the user.
- The `repr()` of a proxy address that `RotatingSession` picked hides the password. But a
  tool that prints the values inside other libraries, as pytest does for a failed test,
  can still show the login: in base64 after a read timeout on an `http` address, and in
  plain text when PySocks is missing.

## Security and operations

A fix for a login that shows does not wait for an opt-in. See
[0002](0002-working-code-keeps-working.md).

## Verification

`test_repr_hides_password`, `test_key_that_cannot_be_sent_is_not_repeated`,
`test_a_proxy_that_cannot_be_parsed_keeps_its_login_out_of_the_error`,
`test_repr_of_a_picked_proxy_hides_the_password`,
`test_a_file_that_is_not_utf8_is_not_in_the_error` and `tests/test_live_test_log.py`.

## Related

- PRs [#11](https://github.com/davidteather/proxyproviders/pull/11),
  [#15](https://github.com/davidteather/proxyproviders/pull/15),
  [#16](https://github.com/davidteather/proxyproviders/pull/16) and
  [#18](https://github.com/davidteather/proxyproviders/pull/18)
