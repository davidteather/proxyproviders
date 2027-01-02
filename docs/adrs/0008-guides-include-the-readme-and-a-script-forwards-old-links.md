# 8. Guides include the README, and a script forwards old links

- **Status:** Proposed
- **Date:** 2027-01-01
- **Decider:** David Teather

## Context

Until PR #22 the documentation was one page: the README with the API reference below it.
Now it is one page for each task. The README stays complete, because GitHub and PyPI show
it and many people read nothing else. So the same text is needed in two places.

Links in other projects, answers and bookmarks point at headings of the old page, such as
`index.html#httpx-proxy`. The site is on GitHub Pages.

## Decision

- Text that the README and a guide both need is written in the README. The guide includes
  that section, up to its "Read more:" line. Details are written only in the guide.
- When a heading moves, its old address goes into `.sphinx/_static/legacy-anchors.js`,
  which forwards to the new one.
- Titles for search engines are a table in `.sphinx/conf.py`, which two template overrides
  read.

## Alternatives considered

- **Separate text in each guide.** It would read a little better. But two copies drift
  apart, and nothing notices.
- **A README that only links to the guides.** No text twice, but PyPI and GitHub would no
  longer show how to use the library.
- **Redirects by the server.** GitHub Pages has no setting for them. No server could do it
  for a heading either, because the browser does not send the part after `#`.
- **A page with a redirect at each old address.** It works for a page that moved, but the
  old headings were all on `index.html`, which still exists.
- **The `title` directive of Sphinx in each page, for the search titles.** Sphinx and the
  theme also use that value for the breadcrumb and the site's own search, so visible text
  would change.

## Consequences

**Good**

- A correction in the README corrects the guide.
- Old links still lead to the same content.

**Bad, and known limits**

- README headings and "Read more:" lines are now markers. Renaming a heading breaks the
  docs build until the guide is changed too. Without its "Read more:" line, a guide also
  shows the next README section, and nothing fails.
- A README section has to make sense in both places, and its links have to work in both.
- Without JavaScript, an old link opens the home page.
- A guide that the README has no section for, such as the one for curl_cffi, holds its own
  text.

## Security and operations

None.

## Verification

CI builds the docs with `-W`, so a missing heading fails. No test opens the old links. For
PR #22 all 441 were opened in a browser once.

## Related

- PR [#22](https://github.com/davidteather/proxyproviders/pull/22)
- The docs rule in [AGENTS.md](../../AGENTS.md)
