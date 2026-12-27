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

    Create an account `here <https://proxy.monster>`_.

    Create an API key with the read permission in the dashboard, under Developers. The service ID is the ``id`` that ``GET /services`` returns for one of your services.

    The API documentation is `here <https://github.com/proxy-monster/docs>`_

    A service with fixed IPs (static ISP or dedicated datacenter) gives one proxy per IP. A gateway service (residential, unlimited, rotating datacenter or IPv6) gives a single proxy, and the gateway rotates the exit IP.

    :param api_key: Your proxy.monster API key
    :param service_id: The ID of the service to fetch proxies for
    :param country: Optional 2-letter country code to exit from, for residential services
    :param protocol: The protocol used to connect to the proxies, ``"http"`` (default) or ``"socks5"``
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
        if not service_id:
            raise ValueError("service_id is required")
        if protocol not in self._PROTOCOLS:
            raise ValueError('protocol must be "http" or "socks5"')
        if country is not None and not (
            len(country) == 2 and country.isascii() and country.isalpha()
        ):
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
            response = requests.get(
                f"{self._BASE_URL}/services/{quote(self.service_id, safe='')}/proxy-list",
                params=params,
                headers={"Authorization": f"Bearer {self.api_key}"},
                timeout=self.config.timeout,
            )
            response.raise_for_status()
        except requests.exceptions.RequestException as e:
            raise ProxyFetchException(f"Failed to fetch proxies: {str(e)}") from e

        # The body holds proxy passwords, so it is left out of the exception
        try:
            lines = response.json()["lines"]
        except (ValueError, KeyError, TypeError) as e:
            raise ProxyInvalidResponseException(
                "The response has no list of proxies"
            ) from e
        if not isinstance(lines, list):
            raise ProxyInvalidResponseException("The response has no list of proxies")

        return [self._convert_to_proxy(line) for line in lines]

    def _convert_to_proxy(self, line: str) -> Proxy:
        """Converts a ``host:port:username:password`` line to the shared Proxy format."""
        try:
            host, port, username, password = line.split(":", 3)
            port_number = int(port)
        except (AttributeError, ValueError):
            # "from None" because the original error can quote part of the line
            raise ProxyConversionException(
                "Failed to convert proxy data: expected host:port:username:password"
            ) from None

        return Proxy(
            id=f"{host}:{port_number}",
            username=username,
            password=password,
            proxy_address=host,
            port=port_number,
            country_code=self.country,
            protocols=list(self._PROTOCOLS[self.protocol]),
        )
