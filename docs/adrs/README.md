# Decision records

A decision record keeps one choice that would be expensive to undo: what we chose, why,
and what we tried or turned down. Read the index before you propose a larger change.

## When to write one

Write a record when a change does one of these:

- Moves the line between what this library does and what it leaves to others.
- Adds a runtime dependency.
- Changes what we promise to code that already uses the library.
- Changes how proxy logins, API keys or requests without a proxy are handled.
- Changes how a release is built, approved or uploaded.
- Rules out a design that looks right at first and that somebody would try again.

Do not write one for a bug fix, a new vendor, a new format or a new setting that fits the
records below. How something works belongs in the docs. Steps belong in a skill under
`.claude/skills/`. What the library wants to be is in [goals](../goals.md).

## Statuses

- **Proposed:** written down, but the maintainer has not decided yet.
- **Accepted:** decided. Code that does not follow it is a bug.
- **Superseded by NNNN:** a later record replaced it. It stays here as history.

When a decision changes, write a new record instead of rewriting the old one. Mark the
old one as superseded and link the two. Fixing a typo or a link is fine.

## How to write one

Copy [template.md](template.md) to `NNNN-what-was-decided.md` with the next number, and
add a row below. The title is the decision, not the topic. Aim for under 400 words.

State the rule that contributors should keep, the reasons and what was tried. For details
that can change, point to the docstring or the test. Check each fact in the code or on
GitHub first. This repository is public, so leave out private conversations and business
details.

## Index

| # | Decision | Status | Date |
|---|---|---|---|
| [0001](0001-the-library-stays-thin.md) | The library stays thin | Accepted | 2027-01-01 |
| [0002](0002-working-code-keeps-working.md) | Working code keeps working, and new behavior is opt-in | Accepted | 2027-01-01 |
| [0003](0003-rotation-never-falls-back-to-a-direct-request.md) | Rotation never falls back to a request without a proxy | Accepted | 2027-01-01 |
| [0004](0004-logins-and-keys-never-show.md) | Logins and API keys never show in errors or logs | Accepted | 2027-01-01 |
| [0005](0005-requests-is-the-only-runtime-dependency.md) | `requests` is the only runtime dependency | Accepted | 2027-01-01 |
| [0006](0006-fixes-do-not-guess-what-other-libraries-did.md) | Fixes do not guess what other libraries did | Accepted | 2027-01-01 |
| [0007](0007-ci-builds-a-release-and-a-person-approves-it.md) | CI builds a release and a person approves the upload | Accepted | 2027-01-01 |
| [0008](0008-guides-include-the-readme-and-a-script-forwards-old-links.md) | Guides include the README, and a script forwards old links | Accepted | 2027-01-01 |
| [0009](0009-a-release-is-compared-with-the-last-one-before-it-can-be-approved.md) | A release is compared with the last one before it can be approved | Accepted | 2027-01-01 |
