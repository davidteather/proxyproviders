"""An opt-in ``requests.Session`` that picks a proxy for every request.

Nothing else in the package uses this module. Import it when you want rotation and
retries handled for you instead of calling ``provider.get_proxy()`` yourself.
"""

import inspect
import threading
from collections import Counter
from contextlib import contextmanager, suppress
from typing import (
    TYPE_CHECKING,
    Any,
    Callable,
    Collection,
    Dict,
    Iterator,
    Optional,
    Union,
)
from urllib.parse import urlsplit

import requests
from requests.utils import prepend_scheme_if_needed, select_proxy
from urllib3 import PoolManager
from urllib3.exceptions import (
    ConnectTimeoutError,
    LocationParseError,
    NewConnectionError,
)
from urllib3.util import parse_url

from .models.formats import TARGET_SCHEMES
from .models.proxy import Proxy, ProxyFormat
from .proxy_provider import ProxyProvider

if TYPE_CHECKING:
    from .algorithms import Algorithm

# Why: a dropped connection may mean the server already acted, so only these are resent
_IDEMPOTENT_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})

# 407 Proxy Authentication Required can only come from the proxy, never the target
_ALWAYS_PROXY_FAILURE_STATUSES = frozenset({407})

_MAX_PROXIES_KEPT_CONNECTED = 100

_sending: "Counter[str]" = Counter()
_sending_lock = threading.RLock()

_REQUEST_SIGNATURE = inspect.signature(requests.Session.request)


class _RotatedProxyURL(str):
    pass


def _has_proxies(proxies: Any) -> bool:
    return any(value is not None for value in (proxies or {}).values())


def _refuse_direct(request: requests.PreparedRequest, proxies: Dict[str, str]) -> None:
    rotated = [k for k, v in proxies.items() if isinstance(v, _RotatedProxyURL)]
    if not rotated:
        return
    url = request.url or ""
    scheme = urlsplit(url).scheme
    if scheme in TARGET_SCHEMES and select_proxy(url, proxies) is None:
        raise requests.exceptions.InvalidSchema(
            f"The proxy picked for this request lists {rotated} in its protocols, not "
            f"'{scheme}', so this {scheme} URL was not requested. If it came from a "
            f"redirect, the request that was redirected had already been sent. If the "
            f"proxy can carry {scheme}, add '{scheme}' to its protocols or leave them "
            f"unset. Otherwise use proxies that list '{scheme}'.",
            request=request,
        )


def _never_sent(error: BaseException) -> bool:
    """Whether a failed request is known not to have reached the target.

    True only when the failure was in connecting to the proxy, or in opening the tunnel
    through it. ``requests`` also raises ``ProxyError`` when a proxy drops the connection
    *after* relaying the request, so the exception type alone does not answer this.
    """
    # Why: __context__ is not followed, it holds whatever the *caller* was handling
    seen = set()
    pending = [error]
    while pending:
        current = pending.pop()
        if id(current) in seen:
            continue
        seen.add(id(current))

        if isinstance(current, (NewConnectionError, ConnectTimeoutError)):
            return True
        if isinstance(current, requests.exceptions.ConnectTimeout):
            return True
        if isinstance(current, OSError) and "Tunnel connection failed" in str(current):
            return True

        linked = [
            getattr(current, "reason", None),
            getattr(current, "original_error", None),
            current.__cause__,
            *current.args,
        ]
        pending.extend(item for item in linked if isinstance(item, BaseException))
    return False


@contextmanager
def _marked_as_sending(proxies: Dict[str, str]) -> Iterator[None]:
    urls = list(proxies.values())
    with _sending_lock:
        _sending.update(urls)
    try:
        yield
    finally:
        with _sending_lock:
            _sending.subtract(urls)
            for url in urls:
                if not _sending[url]:
                    del _sending[url]


def _close_pools(manager: PoolManager) -> None:
    for key in manager.pools.keys():
        pool = manager.pools.get(key)
        if pool is not None:
            pool.close()
    manager.clear()


class RotatingSession(requests.Session):
    """A ``requests.Session`` that routes each request through a proxy from a provider.

    Every request asks the provider for a proxy. If the request fails to get through the
    proxy, the proxy is reported with
    :meth:`~proxyproviders.proxy_provider.ProxyProvider.report_failure` and the request
    is tried again on the next one, up to ``max_retries`` more times. It works with any
    provider, including :class:`~proxyproviders.providers.proxy_list.ProxyList`.

    What counts as a failed proxy, and when the request is sent again:

    * Failing to connect to the proxy, or to open a tunnel through it: retried for any
      HTTP method, because the request never reached the target.
    * Any other connection error or timeout, such as a proxy that drops the connection
      or stops responding: retried for ``GET``, ``HEAD`` and ``OPTIONS`` only. Other
      methods may already have been acted on, so the error is raised instead.
    * A ``407 Proxy Authentication Required`` response, or any status you list in
      ``retry_statuses``: retried for any method.

    A ``POST`` can still be sent more than once after the target has answered it. If
    following its redirect, or a request made by a response hook, then fails because a
    proxy cannot be reached, the ``POST`` is sent again.

    Connections are kept open for reuse for the 100 proxies used last.

    Anything else, including ordinary error statuses such as 404 or 500, is returned or
    raised exactly as ``requests`` would. A TLS error is raised without blaming the
    proxy, since it usually comes from the target. A slow target cannot be told apart
    from a slow proxy, so a read timeout counts against the proxy. Deciding that a
    response means "banned" is left to you: list statuses in ``retry_statuses`` or call
    ``report_failure`` yourself.

    A proxy whose ``protocols`` lists ``http`` but not ``https`` cannot carry an
    ``https`` URL, and the other way round. When such a proxy is picked, the request or
    redirect raises ``requests.exceptions.InvalidSchema`` instead of going out without a
    proxy. The proxy is not reported and no other one is tried. :meth:`request` uses a
    proxy for that scheme from ``session.proxies`` or the environment instead, if there is
    one. :meth:`send` uses only one from the environment, and only after a redirect.

    A request made with an explicit ``proxies=`` argument is sent as given, with no
    rotation. In :meth:`request`, a map that is empty or has only ``None`` values counts
    as not given, so the request is rotated. Use ``{"http": "", "https": ""}`` to send one
    without a proxy. Settings from :meth:`merge_environment_settings` hold proxies only if
    you pass some or ``session.proxies`` covers the URL, so a prepared request sent with
    them is otherwise rotated. Requests that upload files or stream their body are sent
    once and never retried, since the body cannot be read twice.

    :param provider: Where proxies come from
    :param algorithm: Selection algorithm, as for ``provider.get_proxy()``. Defaults to the
        provider's round robin.
    :param max_retries: How many more proxies to try after the first one fails
    :param retry_statuses: Extra response status codes treated as a failed proxy, e.g.
        ``{403, 429}`` for a target that blocks proxies. 407 is always included.

    Example:

    .. code-block:: python

        from proxyproviders import Webshare
        from proxyproviders.session import RotatingSession

        session = RotatingSession(Webshare(api_key="your-api-key"), max_retries=3)

        response = session.get("https://httpbin.org/ip", timeout=10)
        print(response.json(), session.last_proxy)
    """

    def __init__(
        self,
        provider: ProxyProvider,
        algorithm: Optional["Algorithm"] = None,
        max_retries: int = 2,
        retry_statuses: Collection[int] = (),
    ):
        super().__init__()
        if max_retries < 0:
            raise ValueError("max_retries must be 0 or more")
        self.provider = provider
        self.algorithm = algorithm
        self.max_retries = max_retries
        self.retry_statuses = frozenset(retry_statuses) | _ALWAYS_PROXY_FAILURE_STATUSES
        self.last_proxy: Optional[Proxy] = None
        """The proxy used for the most recent request, whether it succeeded or not."""

    def request(
        self,
        method: Union[str, bytes],
        url: Union[str, bytes],
        *args: Any,
        **kwargs: Any,
    ) -> requests.Response:
        """Send a request through a proxy from the provider, retrying on the next proxy
        if this one fails. Takes the same arguments as ``requests.Session.request``."""
        bound = _REQUEST_SIGNATURE.bind(self, method, url, *args, **kwargs)
        options = dict(bound.arguments)
        for name in ("self", "method", "url"):
            options.pop(name)

        if _has_proxies(options.get("proxies")):
            return requests.Session.request(self, method, url, **options)

        method_name = (
            method.decode() if isinstance(method, bytes) else str(method)
        ).upper()

        def attempt(proxies: Dict[str, str]) -> requests.Response:
            return requests.Session.request(
                self, method, url, **{**options, "proxies": proxies}
            )

        return self._rotate(method_name, self._replayable(options), attempt)

    def send(
        self, request: requests.PreparedRequest, **kwargs: Any
    ) -> requests.Response:
        """Send a prepared request. Rotates like :meth:`request` unless ``proxies`` is given."""
        if kwargs.get("proxies"):
            _refuse_direct(request, kwargs["proxies"])
            with _marked_as_sending(kwargs["proxies"]):
                return super().send(request, **kwargs)

        def attempt(proxies: Dict[str, str]) -> requests.Response:
            _refuse_direct(request, proxies)
            return requests.Session.send(
                self, request, **{**kwargs, "proxies": proxies}
            )

        replayable = request.body is None or isinstance(request.body, (str, bytes))
        return self._rotate((request.method or "GET").upper(), replayable, attempt)

    def merge_environment_settings(
        self, url: Any, proxies: Any, stream: Any, verify: Any, cert: Any
    ) -> Any:
        given = None if proxies is None else dict(proxies)
        own = {k: v for k, v in (self.proxies or {}).items() if k not in (given or {})}
        keep = _has_proxies(given) or select_proxy(url, own) is not None
        settings = super().merge_environment_settings(url, given, stream, verify, cert)
        if not keep:
            settings["proxies"] = {}
        return settings

    def rebuild_proxies(
        self, prepared_request: requests.PreparedRequest, proxies: Any
    ) -> Any:
        rebuilt = super().rebuild_proxies(  # type: ignore[no-untyped-call]  # untyped in types-requests
            prepared_request, proxies
        )
        prepared_request.headers.pop("Proxy-Authorization", None)
        return rebuilt

    def _rotate(
        self,
        method_name: str,
        replayable: bool,
        attempt: Callable[[Dict[str, str]], requests.Response],
    ) -> requests.Response:
        attempts = self.max_retries + 1 if replayable else 1

        for number in range(attempts):
            is_last = number == attempts - 1
            proxy = self.provider.get_proxy(self.algorithm)
            self.last_proxy = proxy

            proxies = proxy.format(ProxyFormat.REQUESTS)
            try:
                with _marked_as_sending(proxies):
                    response = attempt(
                        {k: _RotatedProxyURL(v) for k, v in proxies.items()}
                    )
            except requests.exceptions.SSLError:
                raise
            except (
                requests.exceptions.ConnectionError,
                requests.exceptions.Timeout,
            ) as error:
                self.provider.report_failure(proxy)
                safe_to_resend = (
                    _never_sent(error) or method_name in _IDEMPOTENT_METHODS
                )
                if is_last or not safe_to_resend:
                    raise
                continue
            except requests.exceptions.InvalidURL as error:
                try:
                    for url in proxies.values():
                        parse_url(url)
                except LocationParseError:
                    raise requests.exceptions.InvalidURL(
                        f"The proxy picked for this request has an address or a port "
                        f"that is not valid. Its port is {proxy.port}.",
                        request=error.request,
                    ) from None
                raise
            finally:
                self._close_connections_of_older_proxies(proxies.values())

            if response.status_code in self.retry_statuses:
                self.provider.report_failure(proxy)
                if is_last:
                    return response
                response.close()
                continue

            self.provider.report_success(proxy)
            return response

        raise AssertionError(
            "unreachable: the loop returns or raises"
        )  # pragma: no cover

    def _close_connections_of_older_proxies(self, used: Collection[str]) -> None:
        recent: Dict[str, None] = self.__dict__.setdefault("_recent_proxies", {})
        with _sending_lock:
            for url in used:
                recent.pop(url, None)
                recent[url] = None
            for url in list(recent)[:-_MAX_PROXIES_KEPT_CONNECTED]:
                if url in _sending:
                    continue
                del recent[url]
                with suppress(Exception):
                    key = prepend_scheme_if_needed(url, "http")  # type: ignore[no-untyped-call]  # untyped in types-requests
                    for adapter in list(self.adapters.values()):
                        manager = getattr(adapter, "proxy_manager", {}).get(key)
                        if isinstance(manager, PoolManager):
                            _close_pools(manager)

    @staticmethod
    def _replayable(options: Dict[str, Any]) -> bool:
        """Whether the request body can be sent a second time."""
        if options.get("files"):
            # File objects are read to the end on the first attempt
            return False
        body = options.get("data")
        return body is None or isinstance(body, (str, bytes, dict, list, tuple))
