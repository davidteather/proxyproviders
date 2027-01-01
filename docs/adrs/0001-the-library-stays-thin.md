# 1. The library stays thin

- **Status:** Accepted
- **Date:** 2027-01-01
- **Decider:** David Teather

## Context

Every vendor has its own API, and every HTTP client wants its proxy in another shape. Two
neighbors of that problem are always close: crawling, and noticing that a site has blocked
you. Frameworks such as Scrapy and Crawlee are built for that.

Scrapoxy, a proxy manager, shows what growing past a small tool can cost. Its author ended
it in February 2026 after more than eleven years and 387,000 lines of code. The farewell
page names feature requests, user support, operations and hosting bills that the author
paid alone for years.

## Decision

The library gets proxies from a vendor or your own list, and formats them for a client.

Rotation and retries are helpers you choose: `RotatingSession` and the httpx transports.
`get_proxy()` never sends a request to your target.

Crawling, ban detection, captcha handling and browser fingerprinting are not added here,
and there is no server to run. You tell the helpers which status codes mean "blocked", with
`retry_statuses` or `report_failure`.

## Alternatives considered

- **Detect bans for the user.** Every site blocks in its own way and changes it without
  notice, so the rules would never be finished.
- **A proxy server that rotates.** It works from any language, but somebody has to run it,
  pay for it and support it.
- **No rotation at all.** Then every user writes the same retry loop, and the subtle part,
  when a `POST` may be sent again, goes wrong.

## Consequences

**Good**

- It fits inside other packages and frameworks without competing with them.
- One person can maintain it.

**Bad, and known limits**

- Users put a few pieces together themselves.
- Good feature requests get a no. Look at this again if the same request comes from
  several packages that already use the library.

## Security and operations

There is no service to run, so no user's traffic or login passes through us.

## Verification

Nothing checks this. Review does, against the first section of `AGENTS.md`.

## Related

- [AGENTS.md](../../AGENTS.md), "What this project is"
- [Scrapoxy, End of Life](https://scrapoxy.io/)
- [0005](0005-requests-is-the-only-runtime-dependency.md)
