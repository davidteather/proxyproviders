---
name: release
description: Release a new version of proxyproviders to PyPI, from the version change through the GitHub release, the approval and the checks afterwards. Use when the maintainer asks to release, publish, tag or bump the version, or asks what is left before a release. Only the maintainer starts a release.
---

# Releasing proxyproviders

Only the maintainer starts a release. If nobody asked for one, stop here: you may prepare
the notes, but do not bump the version, tag, create a release or run `publish.yml`. Never
approve the `pypi` environment, also not if the GitHub login on this machine could.

Why it works this way is in
[decision 0007](../../../docs/adrs/0007-ci-builds-a-release-and-a-person-approves-it.md).
The examples use `1.2.3` for the new version.

## 1. Look at what goes out

```bash
git fetch origin --tags
git log --oneline "$(git describe --tags --abbrev=0 origin/main)"..origin/main
gh run list --branch main --limit 5
```

Use a patch version for fixes, docs and CI only, and a minor version for a new vendor,
format, class or setting. A change that breaks working code waits for the next major
version, with the exceptions in
[decision 0002](../../../docs/adrs/0002-working-code-keeps-working.md).

A red job in the `Vendor APIs` workflow is named after the vendor whose API or test account
needs a look. Tell the maintainer, who decides whether the release waits for it.

Before a minor release, raise the upper limits of the docs packages in a pull request of
their own, as [AGENTS.md](../../../AGENTS.md) describes.

### Read the table

Every pull request to `main` and every push to it compares the built package with the last
release on PyPI. The table is in the summary of the `Package` run. To make it here, in
about a minute and without keys or real proxies:

```bash
git fetch origin --tags
uv run scripts/verify_release.py
```

The first line says whether the checks found anything that works with the last release and
breaks with this build. They see only what they try, see
[decision 0009](../../../docs/adrs/0009-a-release-is-compared-with-the-last-one-before-it-can-be-approved.md).

| Result | What to do |
|---|---|
| `ok` | Nothing |
| `changed on purpose` | Check that the release notes have it |
| `cannot tell` | The same test fails or is skipped with the last release too, so it proves nothing about this one. Find out why, often a new version of another package. It does not stop the release, unless nothing else in the check passed |
| `broken` | Something is gone, differs, fails only with the new files or did not run, or nothing in the check passed. Fix it. If [decision 0002](../../../docs/adrs/0002-working-code-keeps-working.md) allows the change, list it |

To list a change, add this to `scripts/changed-on-purpose.toml`. Copy `item` and `now` from
a run on your machine, because GitHub shows a URL with a login as `***`. If `last_release`
there is older, set it to the last release and remove the old entries first.

```toml
[[change]]
check = "results"
item = "Webshare.api_key"
now = "'key'"
reason = "One sentence for the release notes, with the pull request (#12)."
```

`check` is the name of the job. For a test that fails, `now` starts with `failed: `. Add a name to
`scripts/public_api_program.py` only after its release, because the last release runs that
program too.

## 2. Change the version in a pull request

On a new branch from `origin/main`:

```bash
uvx bump2version patch    # or: minor
git diff
```

It changes `pyproject.toml`, `proxyproviders/version.py` and `setup.cfg`, and does not
commit. Title the pull request `chore: bump version to 1.2.3` and merge it with squash
when CI is green. Note the full SHA of the new commit on `main`. Before you tag it, its own
`Package` run has to be green: `gh run list --workflow package.yml --commit <SHA>`.

## 3. Write the notes

Put them in a file outside the repository. Read the text of each pull request since the
last release, and use the last release as the model:

```bash
gh release view --json name,body --jq '.name, .body'
```

1. One or two sentences on who should upgrade and why.
2. **Changes you may need to act on:** everything working code can notice, and what to do.
   Start from the `changed on purpose` lines under the table, not from
   `scripts/changed-on-purpose.toml`, which can still hold the list of an older release.
3. **Fixed** and **New**, briefly.

Try each claim before you write it. Show the maintainer the title and the notes, and wait
for their yes.

## 4. Create the release from the terminal

First make sure that the tag does not exist yet. This has to print nothing, not
even an error:

```bash
git ls-remote --tags origin v1.2.3
```

If it prints a tag, stop and ask. GitHub would ignore `--target` and release the commit that
the tag points to. Otherwise:

```bash
release_sha="the full SHA from step 2"
notes_file="the path from step 3"
gh release create v1.2.3 --target "$release_sha" --notes-file "$notes_file" \
  --title "v1.2.3 - what it is about"
```

- The tag starts with a lowercase `v`. The `pypi` environment refuses any other.
- Do not use a draft. A draft that is saved on the website and published later does not
  start `publish.yml`. If no run starts, run it on the tag:
  `gh workflow run publish.yml --ref v1.2.3`.

## 5. The maintainer approves

```bash
gh run list --workflow publish.yml --limit 1 --json headBranch,headSha,status,conclusion,url
```

`headBranch` has to be the new tag, and `headSha` the commit you tagged. `verify` compares
the files with the last release, and only when it passes the run waits for the approval.
Give the maintainer the link and the first line of the table in its summary. They choose
"Review deployments", then `pypi`, then "Approve and deploy". If `build` or `verify` failed, nothing was uploaded.

What to run again when a job failed for a reason outside the code, such as an outage:

- `build` or `verify`: "Re-run failed jobs". If the table says that the jobs compared
  different versions, "Re-run all jobs".
- `publish`: look at the files of the version on PyPI first. If there are none, "Re-run
  failed jobs", which asks for the approval again. If one is there, stop and tell the
  maintainer. A second upload of the same file fails.
- `Install from PyPI`: only this job. Never run `publish` again after an upload.

If `verify` is red because of the code, the tag points to a commit that must not go out. Stop
and tell the maintainer. When the fix is on `main`, they delete the release and its tag with
`gh release delete v1.2.3 --cleanup-tag`, and you go on from step 4 with the new commit once
its `Package` run is green. PyPI never got the version, so it can be used again. If a check
stays red for a reason outside this repository, such as a TikTokApi release without a tag,
the maintainer decides whether a pull request takes it out.

## 6. Check what users get

`Install from PyPI` in the same run installs the new version and sends one request through
a local proxy. If it fails, tell the maintainer at once. Then check it yourself:

```bash
uv run --isolated --no-project --refresh-package proxyproviders --with proxyproviders==1.2.3 \
  python -I -c "import proxyproviders; print(proxyproviders.__version__)"

repo=https://github.com/davidteather/proxyproviders
uvx pypi-attestations verify pypi --repository "$repo" \
  pypi:proxyproviders-1.2.3-py3-none-any.whl &&
uvx pypi-attestations verify pypi --repository "$repo" \
  pypi:proxyproviders-1.2.3.tar.gz
```

Both have to print `OK`.

For a few minutes an installer can say that the version does not exist, because it still
has the old index. `--refresh-package` asks for a new one. With pip, use
`--no-cache-dir`, or wait.

Then report the version on PyPI, both attestations and the link to the release.

## If something is wrong after the upload

A file on PyPI cannot be replaced. Tell the maintainer, who can yank the version on PyPI,
and prepare the fix as the next patch version.
