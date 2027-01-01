import re
from typing import Dict, List, Optional
from urllib.parse import quote

import requests

from ..exceptions import (
    ProxyConversionException,
    ProxyFetchException,
    ProxyInvalidResponseException,
)
from ..models.proxy import Proxy
from ..proxy_provider import ProxyConfig, ProxyProvider


class ProxyMonster(ProxyProvider):
    """proxy.monster is a proxy provider that offers residential, static ISP, datacenter and IPv6 proxies.

    Create an account `here <https://go.dteather.com/proxy-monster?src=proxyproviders&placement=docstring>`__ (affiliate link).

    Create an API key with the read permission in the dashboard, under Developers. The service ID is the ``id`` that `GET /services <https://github.com/proxy-monster/docs/blob/main/docs/api-reference/services.md#list-services>`__ returns for one of your services.

    The API documentation is `here <https://github.com/proxy-monster/docs>`__

    A service with fixed IPs (static ISP or dedicated datacenter) gives one proxy per IP. A gateway service (residential, unlimited, rotating datacenter or IPv6) gives a single proxy, and the gateway changes the exit IP. For ``https``, a client that reuses its connection keeps the same one, see :ref:`rotating-gateway`. The list does not say where a proxy is, so ``country_code`` is always None.

    If the list cannot be fetched, look at the ``status_code`` of the :class:`~proxyproviders.exceptions.ProxyFetchException`. 403 means that the API key lacks the read permission or is not allowed from your IP address, 404 that the service ID is wrong, and 409 that the service is still being set up or not active.

    :param api_key: Your proxy.monster API key
    :param service_id: The ID of the service to fetch proxies for
    :param country: Optional 2-letter country code to exit from, for residential services
    :param protocol: The protocol used to connect to the proxies, ``"http"`` (default) or ``"socks5"``. With ``"socks5"``, requests looks up the website's name on your machine and not through the proxy
    :param config: Configuration for the proxy provider. View the ProxyConfig class docs for more information.

    Example:

    .. code-block:: python

        from proxyproviders import ProxyMonster

        # One proxy per IP for a static ISP or datacenter service
        proxy_provider = ProxyMonster(api_key="your-api-key", service_id="your-service-id")
        proxies = proxy_provider.list_proxies()

        # The rotating gateway of a residential service, exiting from Germany
        proxy_provider = ProxyMonster(api_key="your-api-key", service_id="your-service-id", country="DE")
        proxy = proxy_provider.get_proxy()
    """

    _BASE_URL = "https://dashboard.proxy.monster/api/v1"
    _PROTOCOLS: Dict[str, List[str]] = {
        "http": ["http", "https"],
        "socks5": ["socks5"],
    }

    def __init__(
        self,
        api_key: str,
        service_id: str,
        country: Optional[str] = None,
        protocol: str = "http",
        config: Optional[ProxyConfig] = None,
    ):
        super().__init__(config)
        if (
            not isinstance(service_id, str)
            or not re.fullmatch(r"\S+", service_id)
            or service_id in (".", "..")
        ):
            raise ValueError("service_id must be the ID of a service, without spaces")
        if protocol not in self._PROTOCOLS:
            raise ValueError('protocol must be "http" or "socks5"')
        if country is not None and not re.fullmatch("[A-Za-z]{2}", str(country)):
            raise ValueError("country must be a 2-letter country code, e.g. 'US'")
        self.api_key = api_key
        self.service_id = service_id
        self.country = country.upper() if country else None
        self.protocol = protocol

    def _fetch_proxies(self) -> List[Proxy]:
        """Fetches the proxy list of the service and converts it to the standardized Proxy format."""
        params = {"format": "host_port_user_pass", "protocol": self.protocol}
        if self.country:
            params["country"] = self.country

        try:
            response = self._send_with_api_key(
                requests.get,
                f"{self._BASE_URL}/services/{quote(self.service_id, safe='')}/proxy-list",
                f"Bearer {self.api_key}",
                params=params,
            )
            response.raise_for_status()
        except requests.exceptions.RequestException as e:
            raise ProxyFetchException(
                f"Failed to fetch proxies: {str(e)}",
                status_code=None if e.response is None else e.response.status_code,
            ) from e

        try:
            lines = response.json()["lines"]
        except (ValueError, KeyError, TypeError):
            lines = None
        if not isinstance(lines, list):
            raise ProxyInvalidResponseException("'lines' is not a list")

        return [self._convert_to_proxy(line) for line in lines]

    def _convert_to_proxy(self, line: str) -> Proxy:
        """Converts a ``host:port:username:password`` line to the shared Proxy format."""
        try:
            return Proxy.from_string(
                line, protocols=list(self._PROTOCOLS[self.protocol])
            )
        except (AttributeError, ValueError) as e:
            raise ProxyConversionException(
                f"Failed to convert proxy data: {str(e)}"
            ) from e
