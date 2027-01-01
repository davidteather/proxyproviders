# Goals

What this library wants to be. Judge a change against these before you judge its code.
How we get there is in the [decision records](adrs/README.md).

1. **Other packages can adopt it easily.** It is small, typed and brings one dependency,
   so a library can accept a `ProxyProvider` from its users without taking on more.
2. **Switching vendor is one line.** Code written against `ProxyProvider` and `Proxy`
   does not know which vendor is behind it. What only one vendor has stays in that
   vendor's constructor.
3. **Someone who sets nothing gets sensible behavior.** Every setting has a default that
   is safe for a first script and for a long-running job. If a default can surprise
   people, the docs say so.
4. **Working code keeps working.** An upgrade is not a project. New behavior is something
   you ask for.
5. **No login or key ever shows.** Not in an error, a log or a printed object, and not in
   our own CI log.

When two goals pull in different directions, keeping logins and keys hidden comes first,
then working code, then the rest.

## Not goals

- Supporting every feature of every vendor.
- Being a scraping framework. Crawlers, browsers and ban detection are the tools this
  library feeds.
