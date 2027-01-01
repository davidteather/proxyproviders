"""An opt-in ``requests.Session`` that picks a proxy for every request.

Nothing else in the package uses this module. Import it when you want rotation and
retries handled for you instead of calling ``provider.get_proxy()`` yourself.
"""

import inspect
from contextvars import ContextVar
from dataclasses import dataclass
from itertools import dropwhile
from traceback import walk_tb
from typing import (
    TYPE_CHECKING,
    Any,
    Callable,
    Collection,
    Dict,
    Iterator,
    List,
    Optional,
    Union,
)
from urllib.parse import urlsplit

import requests
from requests.utils import select_proxy
from urllib3.exceptions import ConnectTimeoutError, NewConnectionError

from .models.formats import TARGET_SCHEMES
from .models.proxy import Proxy, ProxyFormat
from .proxy_provider import ProxyProvider

if TYPE_CHECKING:
    from .algorithms import Algorithm

# Why: a dropped connection may mean the server already acted, so only these are resent
_IDEMPOTENT_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})

# Over https a proxy's own 407 is raised as an error, so a 407 response is the target's
_ALWAYS_PROXY_FAILURE_STATUSES = frozenset({407})

_REQUEST_SIGNATURE = inspect.signature(requests.Session.request)


class _RotatedProxyURL(str):
    pass


@dataclass
class _Sent:
    request: requests.PreparedRequest
    through_proxy: bool
    response: Optional[requests.Response] = None


_sent_in_attempt: ContextVar[Optional[List[_Sent]]] = ContextVar(
    "_sent_in_attempt", default=None
)


def _has_proxies(proxies: Any) -> bool:
    return any(value is not None for value in (proxies or {}).values())


def _record_or_refuse(
    request: requests.PreparedRequest, proxies: Dict[str, str]
) -> _Sent:
    rotated = [k for k, v in proxies.items() if isinstance(v, _RotatedProxyURL)]
    if not rotated:
        return _Sent(request, through_proxy=False)
    url = request.url or ""
    scheme = urlsplit(url).scheme
    selected = select_proxy(url, proxies)
    if scheme in TARGET_SCHEMES and selected is None:
        raise requests.exceptions.InvalidSchema(
            f"The proxy picked for this request lists {rotated} in its protocols, not "
            f"'{scheme}', so this {scheme} URL was not requested. If it came from a "
            f"redirect, the request that was redirected had already been sent. If the "
            f"proxy can carry {scheme}, add '{scheme}' to its protocols or leave them "
            f"unset. Otherwise use proxies that list '{scheme}'.",
            request=request,
        )
    sent = _Sent(request, selected is None or isinstance(selected, _RotatedProxyURL))
    sent_in_attempt = _sent_in_attempt.get()
    if sent_in_attempt is not None:
        sent_in_attempt.append(sent)
    return sent


def _same_request(one: requests.PreparedRequest, other: Any) -> bool:
    return isinstance(other, requests.PreparedRequest) and (
        (one.method, one.url, one.body) == (other.method, other.url, other.body)
    )


def _causes(error: BaseException) -> Iterator[BaseException]:
    # Why: __context__ is not followed, it holds whatever the *caller* was handling
    seen = set()
    pending = [error]
    while pending:
        current = pending.pop()
        if id(current) in seen:
            continue
        seen.add(id(current))
        yield current

        linked = [
            getattr(current, "reason", None),
            getattr(current, "original_error", None),
            current.__cause__,
            *current.args,
        ]
        pending.extend(item for item in linked if isinstance(item, BaseException))


def _never_sent(error: BaseException) -> bool:
    """Whether a failed request is known not to have reached the target.

    True only when the failure was in connecting to the proxy, or in opening the tunnel
    through it. ``requests`` also raises ``ProxyError`` when a proxy drops the connection
    *after* relaying the request, so the exception type alone does not answer this.
    """
    for cause in _causes(error):
        if isinstance(cause, (NewConnectionError, ConnectTimeoutError)):
            return True
        if isinstance(cause, requests.exceptions.ConnectTimeout):
            return True
        if isinstance(cause, OSError) and "Tunnel connection failed" in str(cause):
            return True
    return False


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
    * Any other connection error or timeout, such as a proxy that drops the connection,
      cuts the body short or stops responding: retried for ``GET``, ``HEAD`` and
      ``OPTIONS`` only. Other methods may already have been acted on, so the error is
      raised instead.
    * A ``407 Proxy Authentication Required`` response to an ``http`` URL, or any status
      you list in ``retry_statuses``: retried for any method. For an ``https`` URL the
      proxy's own 407 is a failure to open the tunnel, so a 407 response comes from the
      target. Unless you list 407, it does not count against the proxy and is retried
      for ``GET``, ``HEAD`` and ``OPTIONS`` only.

    Once the target has answered a ``POST``, a later failure, from following its redirect
    or from a request that a response hook or auth handler makes, does not send the
    ``POST`` again. Neither does the status of a page that it redirected to or that a hook
    returned. The exception is a hook or auth handler that sends the same ``POST`` once
    more, as digest login does: what happens to that one counts as if it was the first.

    A ``GET`` is sent again when the later failure is a connection error or timeout, or
    the status is one you listed, and its hooks run again. Other errors are raised at
    once, such as an ``HTTPError`` from a hook, a certificate that cannot be verified, or
    a body cut short or tunnel closed in a request that the hook made.

    A request that a hook or auth handler makes with a session can count against the proxy
    only if it is sent with the ``proxies`` the hook was given. With ``stream=True`` you
    read the body after the request has returned, so a failure while reading it is neither
    retried nor counted.

    Anything else, including ordinary error statuses such as 404 or 500, is returned or
    raised exactly as ``requests`` would. A TLS error such as a certificate that cannot
    be verified is raised without blaming the proxy, since it usually comes from the
    target. A target that is slow or drops the connection cannot be told apart from a
    proxy that does, so that counts against the proxy. Deciding that a response means
    "banned" is left to you: list statuses in ``retry_statuses`` or call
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
    once and never retried, since the body cannot be read twice. The exception is a
    prepared ``files=`` upload given to :meth:`send`: its body is in memory, so it is
    retried like any other.

    :param provider: Where proxies come from
    :param algorithm: Selection algorithm, as for ``provider.get_proxy()``. Defaults to the
        provider's round robin.
    :param max_retries: How many more proxies to try after the first one fails
    :param retry_statuses: Extra response status codes treated as a failed proxy, e.g.
        ``{403, 429}`` for a target that blocks proxies. 407 is always included for
        ``http`` URLs.

    Example:

    .. code-block:: python

        from proxyproviders import Webshare
        from proxyproviders.session import RotatingSession

        session = RotatingSession(Webshare(api_key="your-api-key"), max_retries=3)

        response = session.get("https://httpbin.org/ip", timeout=10)
        print(response.json(), session.last_proxy)
    """

    _retry_407_from_target = False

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
        self._retry_407_from_target = 407 in retry_statuses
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
            sent = _record_or_refuse(request, kwargs["proxies"])
            sent.response = super().send(request, **kwargs)
            return sent.response

        def attempt(proxies: Dict[str, str]) -> requests.Response:
            sent = _record_or_refuse(request, proxies)
            sent.response = requests.Session.send(
                self, request, **{**kwargs, "proxies": proxies}
            )
            return sent.response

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
            sent: List[_Sent] = []
            token = _sent_in_attempt.set(sent)
            try:
                response = attempt({k: _RotatedProxyURL(v) for k, v in proxies.items()})
            except (
                requests.exceptions.ConnectionError,
                requests.exceptions.Timeout,
                requests.exceptions.ChunkedEncodingError,
            ) as error:
                steps = [
                    frame.f_code.co_name
                    for frame, _ in walk_tb(error.__traceback__)
                    if frame.f_code.co_name != "send"
                    or isinstance(frame.f_locals.get("self"), requests.Session)
                ]
                sent_by_hook_or_auth = "send" in dropwhile(
                    lambda step: step not in ("dispatch_hook", "prepare_request"), steps
                )

                tls_error = isinstance(error, requests.exceptions.SSLError)
                cut_off = isinstance(
                    error, requests.exceptions.ChunkedEncodingError
                ) or (
                    tls_error
                    and any(type(e).__name__ == "SSLEOFError" for e in _causes(error))
                )
                if (tls_error and not cut_off) or (cut_off and sent_by_hook_or_auth):
                    raise

                unanswered = [s for s in sent if s.response is None]
                last = unanswered[-1] if unanswered else None
                failed = getattr(error, "request", None)
                if (last is None or last.through_proxy) and (
                    not sent_by_hook_or_auth
                    or (last is not None and last.request is failed)
                ):
                    self.provider.report_failure(proxy)

                answered = bool(unanswered) and (
                    "resolve_redirects" in steps
                    or "dispatch_hook" in steps
                    and not _same_request(unanswered[0].request, failed)
                )
                safe_to_resend = method_name in _IDEMPOTENT_METHODS or (
                    _never_sent(error) and not answered
                )
                if is_last or not safe_to_resend:
                    raise
                continue
            finally:
                _sent_in_attempt.reset(token)

            if response.status_code in self.retry_statuses:
                through_proxy, answered = True, False
                final = getattr(response, "request", None)
                returned_by = [
                    s for s in sent if getattr(s.response, "request", None) is final
                ]
                if returned_by and isinstance(final, requests.PreparedRequest):
                    target_sent_407 = (
                        response.status_code == 407
                        and str(final.url).startswith("https:")
                        and not self._retry_407_from_target
                    )
                    first, last = returned_by[0], returned_by[-1]
                    sent_elsewhere = bool(
                        (last.request.hooks or {}).get("response")
                    ) and not _same_request(last.request, final)
                    through_proxy = last.through_proxy and not (
                        target_sent_407 or sent_elsewhere
                    )
                    redirected = first is not last and any(
                        earlier.is_redirect for earlier in response.history
                    )
                    answered = (
                        target_sent_407
                        or sent_elsewhere
                        or redirected
                        or not _same_request(first.request, last.request)
                    )
                if through_proxy:
                    self.provider.report_failure(proxy)
                if is_last or (answered and method_name not in _IDEMPOTENT_METHODS):
                    return response
                response.close()
                continue

            self.provider.report_success(proxy)
            return response

        raise AssertionError(
            "unreachable: the loop returns or raises"
        )  # pragma: no cover

    @staticmethod
    def _replayable(options: Dict[str, Any]) -> bool:
        """Whether the request body can be sent a second time."""
        if options.get("files"):
            # File objects are read to the end on the first attempt
            return False
        body = options.get("data")
        return body is None or isinstance(body, (str, bytes, dict, list, tuple))
