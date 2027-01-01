# 4. Logins and API keys never show in errors, reprs or logs

- **Status:** Accepted
- **Date:** 2027-01-01
- **Decider:** David Teather

## Context

A proxy URL holds a login, and a vendor's API key opens the whole account. People paste
errors into public issues. Before 0.3.1 an error could repeat a proxy that could not be
parsed, or an API key with a line break in it.

The live tests run in a public log. GitHub hides the API key there because it is a
repository secret. It does not know the proxy logins that the vendor returns.

## Decision

- `repr(Proxy)` leaves out the password.
- An error we write names a position, a port or a status, never the key or the text of a
  proxy.
- If an error from another library would show the login of a picked proxy, we replace its
  message and drop the error attached to it.
- In GitHub Actions a failing live test shows its name, the error type and the source
  lines. Every value is dropped.

## Alternatives considered

- **Find logins in the text and mask them.** A login can be encoded, quoted or cut short, so
  a pattern misses some.
- **`::add-mask::` in CI.** It needs an exact match, and pytest shortens long values, so part
  of a login stayed visible.
- **`--tb=short` in CI.** Asserts, error messages and printed output still show values.

## Consequences

**Good**

- Apart from the limits below, an error or a CI log is safe to paste into an issue.

**Bad, and known limits**

- In the CI log a refused key and a timeout are both just `ProxyFetchException`. Run the
  live test locally to see more.
- `to_url()` and `format()` return the login, because that is their job. The username is in
  `repr(Proxy)`.
- Errors that we do not catch come from other libraries. One about a malformed proxy
  setting can still hold a login.

## Security and operations

A login that shows is a security bug, and its fix does not wait for an opt-in. The live
tests need their own pytest call in `ci-main.yml`, or some failures are shown in full.

## Verification

`test_repr_hides_password`, `test_key_that_cannot_be_sent_is_not_repeated`,
`test_a_proxy_that_cannot_be_parsed_keeps_its_login_out_of_the_error` and
`tests/test_live_test_log.py`.

## Related

- PRs [#11](https://github.com/davidteather/proxyproviders/pull/11),
  [#16](https://github.com/davidteather/proxyproviders/pull/16) and
  [#18](https://github.com/davidteather/proxyproviders/pull/18)
