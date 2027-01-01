# 5. `requests` is the only runtime dependency

- **Status:** Accepted
- **Date:** 2027-01-01
- **Decider:** David Teather

## Context

This library is meant to be installed by other packages. Each dependency it brings becomes
theirs, with its version conflicts and security updates. It formats proxies for many
clients, and importing all of them would make everybody install all of them.

## Decision

`dependencies` in `pyproject.toml` holds `requests` and nothing else. The vendor APIs are
called with it.

Code that needs another library lives in its own module behind an optional extra, and
nothing else imports that module. `httpx_transport.py` with the `httpx` extra is the
example. A format returns plain strings, lists and dictionaries, so it needs no extra.

## Alternatives considered

- **Depend on httpx too.** It brings several more packages to everybody, for a transport
  that only some use.
- **No dependency, with `urllib` from the standard library.** `RotatingSession` is a
  `requests.Session`, and moving the vendor calls would change the errors and proxy
  settings that users see.
- **One package per client.** Several releases to keep in step for one maintainer.

## Consequences

**Good**

- A package can add this one without a second thought.
- Supporting one more client usually costs one function.

**Bad, and known limits**

- `list_proxies()` and `get_proxy()` block. Async code has to call them in a thread, as
  `AsyncRotatingTransport` does.
- `session.py` also imports `urllib3`. It comes with `requests`, so it is not listed.
- Users of the httpx transports need `pip install "proxyproviders[httpx]"`. The import
  error says so.

## Security and operations

Fewer packages to trust and to update.

## Verification

`publish.yml` imports the built wheel and sdist with only their declared dependencies
installed, so an import that needs more stops the release. Pull requests do not run this.

## Related

- [AGENTS.md](../../AGENTS.md), "Rules that are easy to break"
- [0001](0001-the-library-stays-thin.md)
