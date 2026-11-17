import re
import secrets
from typing import Any, List, Optional, Tuple

import requests

from ..exceptions import ProxyFetchException, ProxyInvalidResponseException
from ..models.proxy import Proxy
from ..proxy_provider import ProxyConfig, ProxyProvider

# Targeting is a run of "-name-value" pairs; values use letters, digits and "_" (spaces
# in place names are written as "_"). "-" is the gateway's separator, so it cannot
# appear inside a value.
_SUFFIX = re.compile(r"(?:-[A-Za-z]+-[A-Za-z0-9_]+)+")
_TTL = re.compile(r"([1-9][0-9]*)([mh])")
_TTL_SECONDS = {"m": 60, "h": 3600}


class NodeMaven(ProxyProvider):
    """NodeMaven is a proxy provider that offers residential and mobile proxies through one gateway.

    Create an account `here <https://nodemaven.com>`_.

    NodeMaven has no list of proxies to fetch: every proxy is the same gateway, and the
    username selects the exit. A sticky session id in the username keeps one exit IP for
    that session, so this provider returns ``sessions`` proxies with distinct session ids.
    The session ids are created once, so a refresh keeps the same exits. Targeting
    (country, region, city, ISP) also goes in the username, through ``username_suffix``.

    Pass your API key (NodeMaven dashboard, Profile): the provider reads your proxy
    username and password from ``GET /api/v2/base/users/me``, so a bad key fails on the
    first fetch. Your proxy username and password from the dashboard work instead of a key.
    The API is documented `here <https://dashboard.nodemaven.com/documentation/v2/>`_.

    :param api_key: Your NodeMaven API key
    :param username: Your NodeMaven proxy username, if you pass no API key
    :param password: Your NodeMaven proxy password, if you pass no API key
    :param sessions: How many sticky sessions to create, each with its own exit IP. With 0 a
        single proxy without a session id is returned, and the exit can change per connection.
    :param username_suffix: Optional targeting appended to the username, e.g. ``"-country-us"``
        or ``"-country-us-region-california"``
    :param ttl: Optional lifetime of each sticky session, in minutes or hours from ``"1m"``
        to ``"24h"``, e.g. ``"30m"`` or ``"2h"``. Needs ``sessions`` of 1 or more.
    :param config: Configuration for the proxy provider. View the ProxyConfig class docs for more information.

    Example:

    .. code-block:: python

        import os

        from proxyproviders import NodeMaven

        # 10 sticky US sessions, each with its own exit IP
        proxy_provider = NodeMaven(
            api_key=os.environ["NODEMAVEN_API_KEY"],
            sessions=10,
            username_suffix="-country-us",
            ttl="30m",
        )

        proxies = proxy_provider.list_proxies()  # 10 proxies, one exit IP each

        # Without an API key, with the proxy username and password from the dashboard
        proxy_provider = NodeMaven(username="your-username", password="your-password")
    """

    _API_URL = "https://dashboard.nodemaven.com/api/v2/base"
    _GATEWAY = "gate.nodemaven.com"
    _PORT = 8080
    # The gateway takes session lifetimes from 1 minute to 24 hours.
    _TTL_RANGE = (60, 86400)

    def __init__(
        self,
        api_key: Optional[str] = None,
        username: Optional[str] = None,
        password: Optional[str] = None,
        sessions: int = 1,
        username_suffix: Optional[str] = None,
        ttl: Optional[str] = None,
        config: Optional[ProxyConfig] = None,
    ):
        super().__init__(config)
        if api_key and (username or password):
            raise ValueError("Pass either api_key or username and password, not both")
        if not api_key and not (username and password):
            raise ValueError(
                "NodeMaven needs an api_key, or both a username and a password"
            )
        if not isinstance(sessions, int) or isinstance(sessions, bool) or sessions < 0:
            raise ValueError("sessions must be an int, 0 or more")
        if username is not None:
            self._check_username(username)
        if username_suffix:
            if not _SUFFIX.fullmatch(username_suffix):
                raise ValueError(
                    "username_suffix must be '-name-value' pairs, e.g. '-country-us-city-new_york'"
                )
            names = username_suffix.split("-")[1::2]
            if {"sid", "ttl"} & {name.lower() for name in names}:
                raise ValueError(
                    "username_suffix must not set sid or ttl; use sessions and ttl instead"
                )
        if ttl is not None:
            if sessions == 0:
                raise ValueError(
                    "ttl needs sticky sessions; it has no effect with sessions=0"
                )
            self._check_ttl(ttl)

        self.api_key = api_key
        self.username = username
        self.password = password
        self.sessions = sessions
        self.username_suffix = username_suffix or ""
        self.ttl = ttl
        # Created once: a refresh must not move a sticky session to a new exit.
        # Hex ids never contain the "-" the gateway splits on.
        self._session_ids = [secrets.token_hex(6) for _ in range(sessions)]

    @staticmethod
    def _check_username(username: str) -> None:
        if "-sid-" in username or "-ttl-" in username:
            raise ValueError(
                "username must be the plain proxy username, without -sid- or -ttl-; "
                "this provider adds the session id"
            )

    @classmethod
    def _check_ttl(cls, ttl: str) -> None:
        match = _TTL.fullmatch(ttl) if isinstance(ttl, str) else None
        if not match:
            raise ValueError("ttl must be minutes or hours, e.g. '30m' or '2h'")
        seconds = int(match.group(1)) * _TTL_SECONDS[match.group(2)]
        low, high = cls._TTL_RANGE
        if not low <= seconds <= high:
            raise ValueError("ttl must be between 1m and 24h")

    def _fetch_proxies(self) -> List[Proxy]:
        username, password = self._credentials()
        base = username + self.username_suffix
        if self.sessions == 0:
            return [self._proxy("rotating", base, password)]

        proxies = []
        for session_id in self._session_ids:
            session_username = f"{base}-sid-{session_id}"
            if self.ttl:
                session_username += f"-ttl-{self.ttl}"
            proxies.append(self._proxy(session_id, session_username, password))
        return proxies

    def _credentials(self) -> Tuple[str, str]:
        if not self.api_key:
            assert self.username is not None and self.password is not None
            return self.username, self.password

        data = self.get_user()
        try:
            username, password = data["proxy_username"], data["proxy_password"]
        except (KeyError, TypeError) as e:
            # The body carries the proxy password, so it is never put in the message.
            raise ProxyInvalidResponseException(
                "users/me answered without proxy_username and proxy_password"
            ) from e
        if not isinstance(username, str) or not isinstance(password, str):
            raise ProxyInvalidResponseException(
                "users/me answered a non-string proxy_username or proxy_password"
            )
        self._check_username(username)
        return username, password

    def get_user(self) -> Any:
        """Fetches the account from ``GET /api/v2/base/users/me``.

        The response holds the proxy password; do not log or print it.

        Response:

        .. code-block:: json

            {
                "proxy_username": "your-proxy-username",
                "proxy_password": "your-proxy-password",
                "email": "you@example.com",
                "data": 1073741824,
                "subscription_status": "active",
                "is_traffic_frozen": "false"
            }

        """
        try:
            response = requests.get(
                f"{self._API_URL}/users/me",
                headers={"Authorization": f"x-api-key {self.api_key}"},
                timeout=self.config.timeout,
                allow_redirects=False,
            )
        except requests.exceptions.RequestException as e:
            raise ProxyFetchException(
                f"Failed to reach the NodeMaven API: {type(e).__name__}"
            ) from e
        if response.status_code != 200:
            raise ProxyFetchException(
                f"NodeMaven API answered {response.status_code} on users/me",
                status_code=response.status_code,
            )
        try:
            return response.json()
        except ValueError as e:
            raise ProxyInvalidResponseException("users/me did not answer JSON") from e

    def _proxy(self, proxy_id: str, username: str, password: str) -> Proxy:
        return Proxy(
            id=proxy_id,
            username=username,
            password=password,
            proxy_address=self._GATEWAY,
            port=self._PORT,
            protocols=["http", "https"],
        )
