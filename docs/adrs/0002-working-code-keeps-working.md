# 2. Working code keeps working, and new behavior is opt-in

- **Status:** Accepted
- **Date:** 2027-01-01
- **Decider:** David Teather

## Context

Other packages depend on this one with a version range, so their users get a new release
without choosing it or reading its notes.

## Decision

What a public call returns does not change for code that works today. New behavior is a new
method, format, class or setting that is off until somebody asks for it. It may be on by
default only if nobody with working code can notice.

Three things may change without a setting:

- A request that leaves without a proxy, or a login or key that shows.
- A result that was already wrong, such as text that was read as the wrong proxy, or text
  with two meanings that now raises instead of picking one.
- A raw error from another library that becomes one of ours.

Any other fix that has to break working code waits for the next major version.

The pull request lists what users can notice, and the release notes repeat it under
"Changes you may need to act on". The wording of an error is not part of the promise.

## Alternatives considered

- **Break things in a minor version while we are below 1.0.** Version rules allow it, but a
  range such as `<1.0.0` still installs it.
- **Warn first, then change it.** Python hides deprecation warnings outside the main script,
  so somebody who gets this library through another package would not see them.

## Consequences

**Good**

- A package can accept new versions with little risk.

**Bad, and known limits**

- Some defaults stay as they are although we would choose differently now.
- Each opt-in is one more setting to explain.
- Some bugs are documented and not fixed, because every fix we tried broke code. See
  [0006](0006-fixes-do-not-guess-what-other-libraries-did.md).

## Security and operations

A leak is fixed for everybody at once, also when that makes a call raise that used to
work. [0003](0003-rotation-never-falls-back-to-a-direct-request.md) is the example.

## Verification

CI compares every pull request with the last release, see
[0009](0009-a-release-is-compared-with-the-last-one-before-it-can-be-approved.md). A pull
request that has to change an existing test says which and why, as #11 did.

## Related

- [AGENTS.md](../../AGENTS.md), "Rules that are easy to break"
- PRs [#11](https://github.com/davidteather/proxyproviders/pull/11),
  [#12](https://github.com/davidteather/proxyproviders/pull/12),
  [#15](https://github.com/davidteather/proxyproviders/pull/15) and
  [#16](https://github.com/davidteather/proxyproviders/pull/16)
- [Release notes of 0.3.1](https://github.com/davidteather/proxyproviders/releases/tag/v0.3.1)
