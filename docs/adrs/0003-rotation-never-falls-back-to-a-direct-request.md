# 3. Rotation never falls back to a request without a proxy

- **Status:** Accepted
- **Date:** 2027-01-01
- **Decider:** David Teather

## Context

People use a proxy to hide their own IP address. A request that skips it still works, so
nobody notices.

In 0.3.0 `RotatingSession` did this in several cases. `session.send()` in a response hook
was taken for a call that already had a proxy. An `https` URL through a proxy that only lists
`http` in `protocols` went out directly, because `requests` connects directly when its
proxy map has no entry for the scheme.

## Decision

When rotation picks the proxy, the request goes through a proxy or raises an error. This
holds for `RotatingSession` and the httpx transports.

A user can give `RotatingSession` their own proxy settings instead. Its docstring says when
those take over.

## Alternatives considered

- **Log a warning and send it.** The IP address is out before somebody reads the log.
- **Try the next proxy.** It would hide a wrong `protocols` list, which is a setup mistake.
- **Leave it to the docs.** The session promises a proxy for each request.

## Consequences

**Good**

- A missing proxy is an error, not a leak you find later.

**Bad, and known limits**

- Since 0.3.1, code that relied on one of these direct requests is rotated or raises.
- This covers the rotating helpers. With `ProxyFormat.REQUESTS` and plain `requests`, the
  user has to check that the proxy map covers the URL.

## Security and operations

Treat a new way around this as a security bug.

## Verification

`tests/test_session.py`, among others
`test_url_scheme_the_proxy_does_not_list_is_refused`,
`test_redirect_to_a_scheme_the_proxy_does_not_list_is_refused` and
`test_prepared_request_sent_from_a_hook_is_rotated`.

## Related

- Issues [#9](https://github.com/davidteather/proxyproviders/issues/9) and
  [#10](https://github.com/davidteather/proxyproviders/issues/10), fixed in
  [#12](https://github.com/davidteather/proxyproviders/pull/12)
