<a id="proxyproviders-exceptions"></a>

# Errors

Import these from `proxyproviders`. Catch `ProxyProviderException` to handle a problem with a vendor's API. An empty list is not one: `list_proxies()` returns it, and `get_proxy()` raises `ValueError`. Errors of the request you make through the proxy come from your own client, such as `requests.exceptions.ProxyError`.

<a id="module-proxyproviders.exceptions"></a>

All custom exceptions for the ProxyProvider classes are defined here.

<a id="proxyproviders.exceptions.ProxyProviderException"></a>

### *exception* ProxyProviderException

Bases: `Exception`

Base class for all ProxyProvider errors.

<a id="proxyproviders.exceptions.ProxyFetchException"></a>

### *exception* ProxyFetchException(message: str, status_code: int | None = None)

Bases: [`ProxyProviderException`](#proxyproviders.exceptions.ProxyProviderException)

Raised when there is an error fetching proxies from the provider.

<a id="proxyproviders.exceptions.ProxyConversionException"></a>

### *exception* ProxyConversionException

Bases: [`ProxyProviderException`](#proxyproviders.exceptions.ProxyProviderException)

Raised when there is an error converting proxy data to a standardized format.

<a id="proxyproviders.exceptions.ProxyInvalidResponseException"></a>

### *exception* ProxyInvalidResponseException(response: str)

Bases: [`ProxyProviderException`](#proxyproviders.exceptions.ProxyProviderException)

Raised when the provider returns an invalid response.
