# 3. Rotation never falls back to a request without a proxy

- **Status:** Accepted
- **Date:** 2027-01-01
- **Decider:** David Teather

## Context

People use a proxy so that the target does not see their own IP address. A request that
skips the proxy still works, so nobody notices.

In 0.3.0 `RotatingSession` did this in several cases. `session.send()` in a response hook
was taken for a call that already had a proxy. An `https` URL through a proxy that only lists
`http` in `protocols` went out directly, because `requests` connects directly when its
proxy map has no entry for the scheme.

## Decision

`RotatingSession` and the httpx transports send a request through a proxy or raise. They
skip the proxy only when the user asks for that.

- The picked proxy does not list the scheme of the URL, also after a redirect:
  `RotatingSession` raises `requests.exceptions.InvalidSchema`. The httpx transports use
  the proxy anyway.
- The provider has no proxies: `ValueError`.
- Every proxy is cooling down after a failure: one of them is used anyway.

Asking for it means passing `proxies={"http": "", "https": ""}`. Any map with a value that
is not `None` is used as given. In `session.get()` and the other request methods,
`session.proxies` and the proxy variables of the environment can cover a scheme that the
picked proxy does not list.

## Alternatives considered

- **Log a warning and send it.** The IP address is already out when somebody reads the log.
- **Try the next proxy.** A wrong `protocols` list is a setup mistake, and this hides it.
- **Leave it to the docs.** They were right about the format, but the session promises a
  proxy for each request.

## Consequences

**Good**

- A missing proxy is an error you see, not a leak you find later.

**Bad, and known limits**

- Since 0.3.1, code that relied on a direct request goes through a proxy or raises.
- This covers the rotating helpers. With `proxy.format(ProxyFormat.REQUESTS)` and plain
  `requests`, a scheme that is not listed still goes out directly.
- A `Proxy` subclass whose `format()` returns an empty map is still sent directly.

## Security and operations

This protects the user's IP address. Treat a new way around it as a security bug.

## Verification

`tests/test_session.py`, among others
`test_url_scheme_the_proxy_does_not_list_is_refused`,
`test_redirect_to_a_scheme_the_proxy_does_not_list_is_refused` and
`test_prepared_request_sent_from_a_hook_is_rotated`.

## Related

- Issues [#9](https://github.com/davidteather/proxyproviders/issues/9) and
  [#10](https://github.com/davidteather/proxyproviders/issues/10), fixed in
  [#12](https://github.com/davidteather/proxyproviders/pull/12)
