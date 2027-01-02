<a id="proxyproviders-models"></a>

# Proxy and formats

[Use with your HTTP client](https://davidteather.github.io/proxyproviders/clients.html.md) shows each format with its client.

<a id="module-proxyproviders.models.proxy"></a>

<a id="proxyproviders.models.proxy.Proxy"></a>

### *class* Proxy(id: str, username: str, password: str, proxy_address: str, port: int, country_code: str | None = None, city_name: str | None = None, created_at: datetime | None = None, protocols: List[str] | None = None)

Bases: `object`

Our shared data model for a proxy object across all providers.

<a id="proxyproviders.models.proxy.Proxy.id"></a>

#### id *: str*

A unique identifier for the proxy

<a id="proxyproviders.models.proxy.Proxy.username"></a>

#### username *: str*

The username required for authenticating with the proxy

<a id="proxyproviders.models.proxy.Proxy.password"></a>

#### password *: str*

The password required for authenticating with the proxy. Left out of `repr()` so
printing or logging a proxy does not expose it.

<a id="proxyproviders.models.proxy.Proxy.proxy_address"></a>

#### proxy_address *: str*

The IP address or domain name of the proxy

<a id="proxyproviders.models.proxy.Proxy.port"></a>

#### port *: int*

The port number through which the proxy connection is established

<a id="proxyproviders.models.proxy.Proxy.country_code"></a>

#### country_code *: str | None* *= None*

The country code where the proxy is located, e.g., 'US', 'FR'. Optional

<a id="proxyproviders.models.proxy.Proxy.city_name"></a>

#### city_name *: str | None* *= None*

The city name where the proxy is located, e.g., 'New York', 'Paris'. Optional

<a id="proxyproviders.models.proxy.Proxy.created_at"></a>

#### created_at *: datetime | None* *= None*

The timestamp when the proxy was created. Optional

<a id="proxyproviders.models.proxy.Proxy.protocols"></a>

#### protocols *: List[str] | None* *= None*

A list of connection protocols supported by the proxy, e.g., ['http', 'https']

<a id="proxyproviders.models.proxy.Proxy.from_string"></a>

#### *classmethod* from_string(text: str, id: str | None = None, \*\*fields: Any) → [Proxy](#proxyproviders.models.proxy.Proxy)

Build a proxy from text, for proxies you already have as a list or a file.

Accepted forms:

* a URL: `http://user:pass@host:port`, `socks5://host:port`
* `user:pass@host:port` and `host:port` (treated as http)
* `host:port:user:pass`, the line format many providers export

An IPv6 host needs square brackets, e.g. `[2001:db8::1]:8080`. A line that fits
both forms with a login is read as `host:port:user:pass`, unless an IP address
follows the `@`.

* **Parameters:**
  * **text** -- The proxy to parse
  * **id** -- Identifier for the proxy. Defaults to `host:port`.
  * **fields** -- Any other [`Proxy`](#proxyproviders.models.proxy.Proxy) fields to set, e.g. `country_code="US"`
* **Raises:**
  **ValueError** -- If the text is not one of the accepted forms

### Example

```pycon
>>> Proxy.from_string("203.0.113.7:8080:user:pass").to_url()
'http://user:pass@203.0.113.7:8080'
```

<a id="proxyproviders.models.proxy.Proxy.from_url"></a>

#### *classmethod* from_url(url: str, id: str | None = None, \*\*fields: Any) → [Proxy](#proxyproviders.models.proxy.Proxy)

Build a proxy from a URL such as `http://user:pass@host:port`.

The reverse of [`to_url()`](#proxyproviders.models.proxy.Proxy.to_url): percent-encoded credentials are decoded. See
[`from_string()`](#proxyproviders.models.proxy.Proxy.from_string), which this is an alias of, for every accepted form.

<a id="proxyproviders.models.proxy.Proxy.scheme"></a>

#### *property* scheme *: str*

The URL scheme used to connect to this proxy.

`protocols` lists what the proxy supports. A proxy that supports `http` or
`https` (or does not say) is reached over `http`. A SOCKS-only proxy, e.g.
`protocols=["socks5"]`, is reached over that SOCKS scheme.

<a id="proxyproviders.models.proxy.Proxy.to_url"></a>

#### to_url(protocol: str | None = None) → str

Convert proxy to URL format for use with HTTP clients.

* **Parameters:**
  **protocol** -- The protocol to use in the URL. Defaults to [`scheme`](#proxyproviders.models.proxy.Proxy.scheme), which is
  `http` unless the proxy only supports SOCKS.
* **Returns:**
  Proxy URL in format 'protocol://username:password@host:port'.
  The username and password are percent-encoded, so characters such
  as `@`, `:`, `#` or `/` in them do not change where the URL
  points. A proxy with no username and no password gives
  'protocol://host:port'.

### Example

```pycon
>>> proxy.to_url()
'http://user:pass@192.168.1.1:8080'
>>> proxy.to_url('https')
'https://user:pass@192.168.1.1:8080'
```

<a id="proxyproviders.models.proxy.Proxy.format"></a>

#### format(format_type: Literal[ProxyFormat.URL, ProxyFormat.HTTPX, ProxyFormat.AIOHTTP, ProxyFormat.SCRAPY, ProxyFormat.HOST_PORT_USER_PASS, 'url', 'httpx', 'aiohttp', 'scrapy', 'host_port_user_pass'] = ProxyFormat.URL, \*\*kwargs: Any) → str

#### format(format_type: Literal[ProxyFormat.REQUESTS, ProxyFormat.URLLIB, ProxyFormat.PLAYWRIGHT, ProxyFormat.ENV, 'requests', 'urllib', 'playwright', 'env'], \*\*kwargs: Any) → Dict[str, str]

#### format(format_type: Literal[ProxyFormat.CURL, 'curl'], \*\*kwargs: Any) → List[str]

#### format(format_type: [ProxyFormat](#proxyproviders.models.formats.ProxyFormat) | str, \*\*kwargs: Any) → str | Dict[str, str] | List[str]

Format proxy for different HTTP clients and tools.

A SOCKS-only proxy (`protocols=["socks5"]`) is formatted with its SOCKS scheme.
Your HTTP client needs SOCKS support for that: `requests[socks]` or
`httpx[socks]`. httpx takes SOCKS5 only, and `socks5h` needs httpx 0.28.
Playwright takes a SOCKS proxy only if it has no login. aiohttp, Crawlee, urllib
and Scrapy's default downloader have no built-in SOCKS support.

* **Parameters:**
  * **format_type** -- Output format (default: URL string). See `ProxyFormat`
    for every format and what it is passed to.
  * **kwargs** -- Format-specific options: `protocol` for `URL` and
    `PLAYWRIGHT`, `protocols` for `REQUESTS` and `URLLIB`. These
    `protocols` are the schemes of the addresses you open, such as `https`. For
    SOCKS, set `protocols=["socks5"]` on the proxy itself.
* **Returns:**
  Formatted proxy data

### Examples

```pycon
>>> proxy.format()  # Default URL string
'http://user:pass@192.168.1.1:8080'
```

```pycon
>>> proxy.format(ProxyFormat.REQUESTS)  # requests.get(url, proxies=...)
{'http': 'http://user:pass@192.168.1.1:8080', 'https': 'http://user:pass@192.168.1.1:8080'}
```

```pycon
>>> proxy.format('curl')  # String also works
['-x', 'http://user:pass@192.168.1.1:8080']
```

```pycon
>>> proxy.format(ProxyFormat.HTTPX)  # httpx.Client(proxy=...)
'http://user:pass@192.168.1.1:8080'
```

```pycon
>>> proxy.format(ProxyFormat.PLAYWRIGHT)  # browser.new_context(proxy=...)
{'server': 'http://192.168.1.1:8080', 'username': 'user', 'password': 'pass'}
```

```pycon
>>> proxy.format(ProxyFormat.HOST_PORT_USER_PASS)
'192.168.1.1:8080:user:pass'
```

<a id="proxy-formats"></a>

## Formats

Converters between [`Proxy`](#proxyproviders.models.proxy.Proxy) and the shapes that HTTP
clients, browsers and tools expect.

Each output format is one small function registered in `_FORMATTERS`. Adding a format
means adding a [`ProxyFormat`](#proxyproviders.models.formats.ProxyFormat) member and a function here; nothing else changes.
Parsing the other way (text to proxy fields) lives in [`parse_proxy_string()`](#proxyproviders.models.formats.parse_proxy_string).

<a id="proxyproviders.models.formats.ProxyFormat"></a>

### *class* ProxyFormat(\*values)

Bases: `Enum`

Supported proxy output formats.

<a id="proxyproviders.models.formats.ProxyFormat.REQUESTS"></a>

#### REQUESTS *= 'requests'*

`{"http": url, "https": url}` for the `proxies=` argument of requests

<a id="proxyproviders.models.formats.ProxyFormat.CURL"></a>

#### CURL *= 'curl'*

`["-x", url]` arguments for the curl command line. A login with a line break, a
tab or another character below U+0020 raises `ValueError`, because curl can connect
without the proxy then.

<a id="proxyproviders.models.formats.ProxyFormat.HTTPX"></a>

#### HTTPX *= 'httpx'*

URL string for the `proxy=` argument of `httpx.Client` / `httpx.AsyncClient`

<a id="proxyproviders.models.formats.ProxyFormat.AIOHTTP"></a>

#### AIOHTTP *= 'aiohttp'*

URL string for the `proxy=` argument of aiohttp requests and sessions

<a id="proxyproviders.models.formats.ProxyFormat.PLAYWRIGHT"></a>

#### PLAYWRIGHT *= 'playwright'*

`{"server", "username", "password"}` for the `proxy=` option of Playwright.
An HTTP proxy keeps a login that is only a username or only a password.
`socks5h` without a full login becomes `socks5`.

<a id="proxyproviders.models.formats.ProxyFormat.URL"></a>

#### URL *= 'url'*

`scheme://username:password@host:port` URL string

<a id="proxyproviders.models.formats.ProxyFormat.SCRAPY"></a>

#### SCRAPY *= 'scrapy'*

URL string for `Request(meta={"proxy": ...})` in Scrapy

<a id="proxyproviders.models.formats.ProxyFormat.URLLIB"></a>

#### URLLIB *= 'urllib'*

`{"http": url, "https": url}` for `urllib.request.ProxyHandler`

<a id="proxyproviders.models.formats.ProxyFormat.ENV"></a>

#### ENV *= 'env'*

`HTTP_PROXY` / `HTTPS_PROXY` (and `ALL_PROXY` for SOCKS) environment variables,
in upper and lower case, for subprocesses and tools that read them. curl can
connect without the proxy if the login has a line break, a tab or another character
below U+0020.

<a id="proxyproviders.models.formats.ProxyFormat.HOST_PORT_USER_PASS"></a>

#### HOST_PORT_USER_PASS *= 'host_port_user_pass'*

`host:port:username:password`, the plain-text line many proxy tools import

<a id="proxyproviders.models.formats.format_proxy"></a>

### format_proxy(proxy: [Proxy](#proxyproviders.models.proxy.Proxy), format_type: [ProxyFormat](#proxyproviders.models.formats.ProxyFormat) | str, \*\*kwargs: Any) → str | Dict[str, str] | List[str]

Format `proxy` as `format_type`. See `Proxy.format()`.

<a id="proxyproviders.models.formats.parse_proxy_string"></a>

### parse_proxy_string(text: str) → Dict[str, Any]

Parse one proxy written as text into the fields of a `Proxy`.

Accepted forms:

* a URL: `http://user:pass@host:port`, `socks5://host:port`
* `host:port:user:pass`, the line format many providers export, and `host:port`
* `user:pass@host:port` (treated as http)

Percent-encoded credentials in a URL are decoded. In `host:port:user:pass` the
password is everything after the third colon, so it may itself contain `:` or
`@`. An IPv6 host is written in square brackets, e.g. `[2001:db8::1]:8080`.

* **Raises:**
  **ValueError** -- if the text is not one of these forms. The message never repeats
  the text, which can hold a password.
