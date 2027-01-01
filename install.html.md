# Install

You need Python 3.10 or later.

```sh
pip install proxyproviders
```

If `pip` is not found, or Python cannot import the package afterwards, write `python -m pip` instead of `pip`. That installs into the Python you run.

This also installs [requests](https://requests.readthedocs.io). Install any other client, such as httpx or Playwright, yourself.

Next, follow the [quick start](https://davidteather.github.io/proxyproviders/quickstart.html.md), or run one of the [examples in the repository](https://github.com/davidteather/proxyproviders/tree/main/examples).

## Extras

| You want                                                                       | Install                               |
|--------------------------------------------------------------------------------|---------------------------------------|
| SOCKS proxies with requests                                                    | `pip install "proxyproviders[socks]"` |
| [Rotation and retries](https://davidteather.github.io/proxyproviders/rotation.html.md) with httpx | `pip install "proxyproviders[httpx]"` |

## Upgrade

```sh
pip install -U proxyproviders
```

`pip show proxyproviders` prints the version you have, and the [releases page](https://github.com/davidteather/proxyproviders/releases) lists what changed. These docs follow the newest code, so they can describe a change shortly before it is released.

## Video walkthrough

[This video](https://youtu.be/h-JouO_orYo) shows how to get started with ProxyProviders.
