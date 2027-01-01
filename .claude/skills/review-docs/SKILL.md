---
name: review-docs
description: Review the documentation of proxyproviders before a larger change to it is merged, with a panel of simulated readers who use the built site in a browser and with coding agents who write code from the published docs alone. Use when a guide, the home page, the README examples, llms.txt or the look of the site changes a lot, or when someone asks how the docs read to a newcomer or to a coding agent.
---

# Review the docs

Two checks that reading the diff does not replace. Readers find what is unclear, missing
or cut off. Coding agents find what the docs leave them to guess. A typo or a new row in a
table needs neither.

Everything here is simulated. Say so whenever you pass the results on, and never present
a score as feedback from users.

## Prepare

1. Build the site as `AGENTS.md` says, copy `.sphinx/docs/html` to a folder outside the
   repository, and serve that copy on localhost under `/proxyproviders/`. The sources can
   then change while the readers read. "Copy page" fails on a local copy, because it
   fetches the published address. Tell the readers. The page links in the local `llms.txt`
   go to the published site too, so tell the coding agents to open the same path on the
   local copy.
2. To compare with the version before, serve that one too, under another neutral name. Do
   not say which is older, let half of the readers start with each, and use the same model
   for both sides.
3. Put this in every brief: change nothing, never send a request to a vendor, never use or
   print a key from the environment, and do not open the affiliate links.

Run as many agents and browsers at once as the machine takes easily, often two.

## Readers

Give each one a sentence about who they are, a device and a question they want answered.
Half of them read on a phone. Pick the ones your change is about:

- Someone blocked by a website who has never bought a proxy.
- Someone who searched for "httpx proxy python" and landed in the middle of a page.
- A Scrapy or Playwright user with a file of proxies from a vendor we do not name.
- A maintainer who wants to accept a proxy provider in their own package.
- An engineer who decides whether this may run in production.
- Someone at a proxy vendor who wants to be added.
- A skeptic who thinks the page is an advertisement for the affiliate links.
- A keyboard user with text at 150% and reduced motion.

They use the real menus, search and copy buttons, in light and dark. Each reports a score
with one sentence, whether they reached their goal and in how many presses, what confused
them with the sentence quoted, layout problems, and three changes in order.

## Coding agents

Each starts fresh and gets only the address of `llms.txt` on the local copy, not the
source. They list what they knew before, what they guessed and what they missed. Tasks
that cover most of the API:

1. Rotate your own list with httpx in async code.
2. Open a page in Playwright through a SOCKS proxy that has a login. This does not work
   directly, and the docs should say so.
3. Write a class that accepts any provider, with tests that use no network.
4. Write a provider for an invented vendor with pages and a wrong-key answer.

Save the code without changing it and run it against `tests/local_servers.py`. Count what
ran on the first try and which names were invented.

## Use the results

Fix what two readers hit or what you can confirm yourself, such as an example that fails
when pasted. Leave matters of taste alone. Look in the code before you change a fact,
because a reader can be wrong. Do not add a promise, a number or a feature because a
reader asked for it. Report it instead.
