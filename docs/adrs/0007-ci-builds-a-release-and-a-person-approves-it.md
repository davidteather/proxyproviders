# 7. CI builds a release and a person approves the upload

- **Status:** Accepted
- **Date:** 2027-01-01
- **Decider:** David Teather

## Context

A version on PyPI cannot be replaced, and it reaches every user who upgrades. Up to 0.3.0,
creating a GitHub release uploaded to PyPI at once. Anybody, or any tool, that could create
a release could publish.

## Decision

Creating a GitHub release starts `publish.yml`, which has two jobs.

- `build` makes the wheel and sdist, and fails if the tag does not match the version or if
  one of them does not import.
- `publish` needs an approval in the `pypi` environment, where the maintainer is the only
  reviewer. It is the only job that can get a PyPI token, and the environment accepts only
  tags that start with `v`.

PyPI trusts this workflow in this environment, so no PyPI token is stored in GitHub.

An agent may prepare a release. It does not start one without being asked, and it never
approves the environment.

## Alternatives considered

- **Upload on release without approval.** What we had. One wrong click or one tool with
  access is enough.
- **Build and upload from a laptop.** It needs a long-lived token, and nobody can check what
  the files were built from.
- **Release on every merge to `main`.** Fixes would arrive sooner, but each user would get
  more upgrades to look at.

## Consequences

**Good**

- The files come from a commit everybody can see. PyPI shows an attestation that says so.
- A mistake can be stopped after the release page exists and before the upload.

**Bad, and known limits**

- A normal release waits for the maintainer.
- The same person may start and approve a release, so this is a pause, not a second pair of
  eyes. GitHub also lets an administrator skip the approval, unless the environment forbids
  it.
- The environment and its tag rule live in the GitHub settings, not in this repository.

## Security and operations

Actions stay pinned to commits. The steps are in the
[release skill](../../.claude/skills/release/SKILL.md).

## Verification

0.3.1 was the first release made this way, and both files have attestations. Show the
reviewer with `gh api repos/davidteather/proxyproviders/environments/pypi`, and the tag rule
with the same path followed by `/deployment-branch-policies`.

## Related

- [PR #14](https://github.com/davidteather/proxyproviders/pull/14) and
  [publish.yml](../../.github/workflows/publish.yml)
- [Release v0.3.1](https://github.com/davidteather/proxyproviders/releases/tag/v0.3.1)
