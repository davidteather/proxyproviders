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
called with it. Importing `urllib3` is fine, because it comes with `requests`.

Code that needs another library lives in its own module behind an optional extra, and
nothing else imports that module. `httpx_transport.py` with the `httpx` extra is the
example.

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

- `requests` is synchronous, so async code has to fetch proxies in a thread.
- Users of the httpx transports have to install an extra.

## Security and operations

Fewer packages to trust and to update.

## Verification

`scripts/verify_release.py` imports the built wheel and sdist with only their declared
dependencies. It fails if those change, unless the change is on its list. An import inside a function is not caught, so review looks for that.

## Related

- [AGENTS.md](../../AGENTS.md), "Rules that are easy to break"
- [0001](0001-the-library-stays-thin.md)
