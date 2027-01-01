import logging
import threading
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import (
    TYPE_CHECKING,
    Any,
    Callable,
    Dict,
    Iterator,
    List,
    Optional,
    Tuple,
    cast,
)

import requests
from requests.cookies import RequestsCookieJar, extract_cookies_to_jar

from .exceptions import ProxyFetchException
from .models.proxy import Proxy

if TYPE_CHECKING:
    from .algorithms import Algorithm

logger = logging.getLogger(__name__)


@dataclass
class ProxyConfig:
    """Provides standard shared configuration options for all proxy providers.

    Example:

    .. code-block:: python

        from proxyproviders import Webshare, ProxyConfig

        config = ProxyConfig(refresh_interval=5)
        proxy_provider = Webshare(api_key="your-api-key", config=config)
    """

    refresh_interval: float = 600
    """Duration in seconds after which the proxy list is refreshed to fetch new proxies.
    Set to 0 to disable automatic refreshing after the initial fetch."""

    timeout: float = 30
    """Timeout in seconds for each request to the provider's API, so a stalled connection
    raises instead of hanging forever."""

    refresh_retry_delay: float = 30
    """After an automatic refresh fails and the previous proxy list is served instead, wait
    this many seconds before trying the provider's API again."""

    failure_cooldown: float = 60
    """How long, in seconds, :meth:`ProxyProvider.get_proxy` avoids a proxy after it was
    passed to :meth:`ProxyProvider.report_failure`."""


class ProxyProvider(ABC):
    """
    Base class for all proxy providers that provides shared functionality across all providers.

    You'll need to use a specific provider to fetch proxies and this shouldn't directly be initialized. However, this class is useful for
    type hinting and for creating custom providers that are not included in the library, although consider contributing them to the library if you are making them.

    :param config: Configuration for the proxy provider. View the ProxyConfig class docs for more information.
    """

    def __init__(self, config: Optional[ProxyConfig] = None):
        if config is None:
            config = ProxyConfig()

        self.config: ProxyConfig = config
        self._proxies: Optional[List[Proxy]] = None
        self._last_refresh: Optional[datetime] = None
        self._retry_refresh_after: Optional[datetime] = None
        # Proxies reported as failing, and when each may be handed out again
        self._cooldowns: Dict[Tuple[str, int, str, str], datetime] = {}
        # Guards the cached proxies and timestamps
        self._lock = threading.Lock()
        # Held while fetching, so concurrent callers trigger one fetch instead of one each
        self._refresh_lock = threading.Lock()

        # Initialize default algorithm (RoundRobin for state persistence)
        from .algorithms import RoundRobin

        self._default_algorithm = RoundRobin()

    def __getstate__(self) -> Dict[str, Any]:
        with self._lock:
            return {
                **self.__dict__,
                "_cooldowns": dict(self._cooldowns),
                "_lock": None,
                "_refresh_lock": None,
            }

    def __setstate__(self, state: Dict[str, Any]) -> None:
        self.__dict__.update(state)
        self._lock = threading.Lock()
        self._refresh_lock = threading.Lock()

    def list_proxies(self, force_refresh: bool = False) -> List[Proxy]:
        """
        Returns the stored proxies, fetching them from the provider first when they are
        missing or older than ``refresh_interval``.

        Safe to call from several threads: when the list is stale only one thread fetches
        and the others wait for its result.

        If an automatic refresh fails and an earlier list is available, that list is
        returned and a warning is logged, so one failed call to the provider's API does not
        take your proxies away. The error is raised when there is nothing to fall back on,
        or when ``force_refresh`` is True.

        :param force_refresh: If True, fetches new proxies even if the list is not considered stale.
        """
        if force_refresh or self._refresh_due():
            with self._refresh_lock:
                # Another thread may have refreshed while this one waited for the lock
                if force_refresh or self._refresh_due():
                    self._refresh(force_refresh)

        with self._lock:
            return list(self._proxies) if self._proxies else []

    def get_proxy(self, algorithm: Optional["Algorithm"] = None) -> Proxy:
        """Get a single proxy using the specified selection algorithm.

        :param algorithm: Selection algorithm to use. If None, uses the provider's default RoundRobin algorithm.
        :return: Selected proxy
        :raises ValueError: If no proxies are available

        Example:
            >>> from proxyproviders import Webshare
            >>> from proxyproviders.algorithms import Random, RoundRobin
            >>>
            >>> provider = Webshare(api_key="your-key")
            >>>
            >>> # Uses default RoundRobin (cycles through proxies)
            >>> proxy = provider.get_proxy()
            >>>
            >>> # Uses Random selection
            >>> proxy = provider.get_proxy(Random())
            >>>
            >>> # One-liner with requests
            >>> import requests
            >>> from proxyproviders.models.proxy import ProxyFormat
            >>> requests.get("https://httpbin.org/ip", proxies=provider.get_proxy().format(ProxyFormat.REQUESTS))
        """
        proxies = self.list_proxies()
        if not proxies:
            raise ValueError("No proxies available from provider")

        # If every proxy is cooling down, handing one out beats failing outright
        candidates = self._without_cooling_down(proxies) or proxies

        if algorithm is None:
            algorithm = self._default_algorithm

        return algorithm.select(candidates)

    def report_failure(self, proxy: Proxy, cooldown: Optional[float] = None) -> None:
        """Tell the provider a proxy just failed, so :meth:`get_proxy` avoids it for a while.

        Nothing calls this for you unless you use
        :class:`~proxyproviders.session.RotatingSession`; it is how your own code feeds
        back a connection error, a ban or a bad response. The proxy stays in
        :meth:`list_proxies` and comes back into rotation once the cooldown has passed. If
        every proxy is cooling down, :meth:`get_proxy` still returns one.

        :param proxy: The proxy that failed
        :param cooldown: Seconds to avoid it for. Defaults to ``ProxyConfig.failure_cooldown``.
            ``float("inf")`` avoids it until :meth:`report_success`.

        Example:
            >>> proxy = provider.get_proxy()
            >>> try:
            ...     requests.get(url, proxies=proxy.format(ProxyFormat.REQUESTS), timeout=10)
            ... except (
            ...     requests.exceptions.ConnectionError,
            ...     requests.exceptions.Timeout,
            ... ):
            ...     provider.report_failure(proxy)
        """
        if cooldown is None:
            cooldown = self.config.failure_cooldown
        until = datetime.now(timezone.utc) + timedelta(seconds=min(cooldown, 1e9))
        with self._lock:
            self._cooldowns[self._health_key(proxy)] = until

    def report_success(self, proxy: Proxy) -> None:
        """Clear a failure reported for a proxy, putting it back into rotation right away."""
        with self._lock:
            self._cooldowns.pop(self._health_key(proxy), None)

    def available_proxies(self) -> List[Proxy]:
        """Like :meth:`list_proxies`, without the proxies currently cooling down after
        :meth:`report_failure`."""
        return self._without_cooling_down(self.list_proxies())

    #
    # Internal Methods
    #
    @abstractmethod
    def _fetch_proxies(self) -> List[Proxy]:
        """Fetch proxies from the provider implementation.
        This is not meant to be called directly, as it will always pull from the API even if not stale.
        Do not call :meth:`list_proxies` in here: it waits for this fetch to finish.
        """
        pass

    def _send_with_api_key(
        self,
        send: Callable[..., requests.Response],
        url: str,
        authorization: str,
        **kwargs: Any,
    ) -> requests.Response:
        if not authorization.isascii() or {"\r", "\n"} & set(authorization):
            raise ProxyFetchException(
                "The API key has a line break or a non-ASCII character in it"
            )

        answers: List[int] = []

        def note_answers(request: requests.PreparedRequest) -> requests.PreparedRequest:
            cast(Any, request).register_hook(
                "response", lambda answer, **_: answers.append(answer.status_code)
            )
            return request

        headers = {"Authorization": authorization}
        cookies = RequestsCookieJar()
        for _ in range(31):
            try:
                response = send(
                    url,
                    headers=headers,
                    cookies=cookies,
                    auth=note_answers,
                    timeout=self.config.timeout,
                    allow_redirects=False,
                    **kwargs,
                )
            except ValueError as e:
                if not answers or isinstance(e, requests.exceptions.RequestException):
                    raise
                raise ProxyFetchException(
                    "The provider's API redirected to an address that is not valid",
                    status_code=answers[-1],
                ) from None
            target = getattr(getattr(response, "next", None), "url", None)
            if not isinstance(target, str):
                return response
            if headers and cast(Any, requests.Session()).should_strip_auth(url, target):
                headers = {}
            cast(Any, extract_cookies_to_jar)(cookies, response.request, response.raw)
            url, kwargs = target, {**kwargs, "params": None}
        raise requests.exceptions.TooManyRedirects(
            "Exceeded 30 redirects.", response=response
        )

    @staticmethod
    def _health_key(proxy: Proxy) -> Tuple[str, int, str, str]:
        # Not Proxy.id: gateway providers reuse one address with a login per exit
        return (proxy.proxy_address, proxy.port, proxy.username, proxy.password)

    def _without_cooling_down(self, proxies: List[Proxy]) -> List[Proxy]:
        now = datetime.now(timezone.utc)
        with self._lock:
            if not self._cooldowns:
                return proxies
            self._cooldowns = {
                key: until for key, until in self._cooldowns.items() if until > now
            }
            cooling = set(self._cooldowns)
        return [p for p in proxies if self._health_key(p) not in cooling]

    def should_refresh(self) -> bool:
        """Returns True if the proxy list should be refreshed based on the refresh_interval."""
        with self._lock:
            if self._proxies is None or self._last_refresh is None:
                return True

            if self.config.refresh_interval > 0:
                elapsed = datetime.now().timestamp() - self._last_refresh.timestamp()
                return elapsed >= self.config.refresh_interval

            return False

    def _refresh_due(self) -> bool:
        """Whether list_proxies should call the provider now."""
        with self._lock:
            has_proxies = bool(self._proxies)
            retry_after = self._retry_refresh_after

        if (
            has_proxies
            and retry_after is not None
            and datetime.now(timezone.utc) < retry_after
        ):
            # A recent refresh failed and the previous list is being served
            return False

        return self.should_refresh() or not has_proxies

    def _refresh(self, force_refresh: bool) -> None:
        """Fetches proxies and stores them. Must be called with _refresh_lock held."""
        try:
            fetched = self._fetch_proxies()
            proxies = list(fetched) if isinstance(fetched, Iterator) else fetched
        except Exception:
            with self._lock:
                has_proxies = bool(self._proxies)
                if has_proxies and not force_refresh:
                    self._retry_refresh_after = datetime.now(timezone.utc) + timedelta(
                        seconds=min(self.config.refresh_retry_delay, 1e9)
                    )
            if force_refresh or not has_proxies:
                raise
            logger.warning(
                "Refreshing proxies failed, serving the previous list. "
                "Retrying in %s seconds.",
                self.config.refresh_retry_delay,
                exc_info=True,
            )
            return

        self._set_proxies(proxies)

    def _set_proxies(self, proxies: List[Proxy]) -> None:
        """Sets the list of proxies and updates the last refresh time."""
        with self._lock:
            self._proxies = proxies
            self._last_refresh = datetime.now()
            self._retry_refresh_after = None
