# 9. A release is compared with the last one before it can be approved

- **Status:** Accepted
- **Date:** 2027-01-01
- **Decider:** David Teather

## Context

[0002](0002-working-code-keeps-working.md) promises that working code keeps working, and
[0007](0007-ci-builds-a-release-and-a-person-approves-it.md) lets a person approve each
upload. But nothing showed that person whether the promise held. Our own tests change with
the code, so they pass either way. The 465 unit tests of 0.3.1 also passed on `main` when
it had the eight differences that the first list names.

## Decision

- `scripts/verify_release.py` runs the last release on PyPI and the new files side by side
  and compares them. Anything that is gone, differs or fails only with the new files is
  broken.
- It runs on every pull request to `main`. In `publish.yml` it runs on the files that get
  uploaded, and the approval does not appear until it passes.
- A change on purpose goes into `scripts/changed-on-purpose.toml`, with its exact new value
  and a reason that the release notes can use. An entry that matches nothing fails.
- The list counts only for the release it names. Once `main` is compared with a newer
  release, the old list stops counting. So the changes that went out do not fail `main`
  after the upload, and the next change on purpose starts a new list. A listed change that
  was merged after the release commit fails until it is moved to the new list.
- A test that fails with both releases shows as "cannot tell", not as fine.

## Alternatives considered

- **Only the unit tests of the last release.** They missed Bright Data's new port, because
  they compare it with our own constant.
- **Only compare names and signatures.** It sees none of those eight either. Seven are in
  what a call returns and one is in the dependencies.
- **An entry without its new value.** It would also hide a later mistake in the same place.
- **The newest clients as their own check.** The unit tests already run with them.

## Consequences

**Good**

- The first line of the job summary says whether the checks found anything that works with
  the last release and breaks with the new files.

**Bad, and known limits**

- It sees what `scripts/public_api_program.py`, the old tests and TikTokApi's tests use.
  Timing, memory and real vendors are not covered.
- A pull request can fail because PyPI or GitHub is down, or because of TikTokApi. So the
  checks are not required for merging, only for an upload.
- TikTokApi 7.6.0 allows only versions below 1.0.0. Its check cannot run for 1.0.0, and stops
  the upload, until a TikTokApi that allows it is on PyPI.
- Changed type annotations show only where the program uses them.

## Security and operations

The checks run packages of other people in the same workflow run as the upload. They get no
secrets, cannot request a PyPI token and cannot write to the Actions cache, which workflows
with secrets restore. `publish` compares the SHA-256 of the files with what `build` made, as
the last step before the upload. HTTPS requests of the checks go to a closed port on the same
machine, so that a test that lost its mock does not reach a vendor.

## Verification

The pull request lists mistakes that were made on purpose, and the check that caught each
one.

## Related

- The [release skill](../../.claude/skills/release/SKILL.md) says how to read the table
- [0005](0005-requests-is-the-only-runtime-dependency.md), which the install check holds
