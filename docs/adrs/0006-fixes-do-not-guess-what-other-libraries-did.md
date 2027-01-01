# 6. Fixes do not guess what other libraries did

- **Status:** Proposed
- **Date:** 2027-01-01
- **Decider:** David Teather

## Context

`RotatingSession` has two known problems. Both start inside `requests` or `urllib3`, which
do not report what we would need to know.

- A `POST` can be sent twice. If following its redirect fails because the proxy cannot be
  reached, the error looks the same as when the `POST` never left.
- Each proxy keeps a connection open, so a long list can reach the open file limit.

## Decision

A fix uses what another library documents: exceptions, methods and settings. It does not
work out what happened from a traceback, the text of an error or internal state. If the
documented parts cannot tell, we describe the behavior in the docs or offer a setting.

## Alternatives considered

Tried for the repeated `POST`, in PR #13, closed:

- **Read the traceback** to see if `requests` was following a redirect. It broke subclasses
  and adapters that send requests of their own.
- **Record each request and compare it with the one that failed.** Retries that worked
  stopped when a subclass or hook sent another request first.
- **Mark the error while a redirect is followed.** No guessing, but a subclass that logs in
  through a second session lost its `POST`.

Tried for the open connections, in the first versions of PR #16:

- **Close the pools of older proxies.** It could break a request of another session that
  shares the adapter.
- **Take only idle connections out of the `urllib3` queue.** It could fail a request that
  another thread was finishing.
- **Turn off keep-alive in httpx.** A documented setting, but requests failed when threads
  or HTTP/2 shared a proxy.

## Consequences

**Good**

- An update of `requests` or `urllib3` is less likely to break us.

**Bad, and known limits**

- Both problems stay. The README describes them, and `allow_redirects=False` avoids the
  redirect case.
- One older exception: `_never_sent` in `session.py` looks for the text
  `Tunnel connection failed`. Removing it would stop retries that work.

## Security and operations

A repeated `POST` can repeat an order or a payment.

## Verification

Nothing checks this. Look for `__traceback__`, `str(error)` and names with a leading
underscore in review.

## Related

- PRs [#13](https://github.com/davidteather/proxyproviders/pull/13) and
  [#16](https://github.com/davidteather/proxyproviders/pull/16)
- [0002](0002-working-code-keeps-working.md)
