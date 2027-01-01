import re
from datetime import datetime
from typing import Any, Dict, List, Optional

import requests

from ..exceptions import (
    ProxyConversionException,
    ProxyFetchException,
    ProxyInvalidResponseException,
)
from ..models.proxy import Proxy
from ..proxy_provider import ProxyConfig, ProxyProvider


class Webshare(ProxyProvider):
    """Webshare is a proxy provider that offers residential and datacenter proxies.

    Create an account for webshare `here <https://go.dteather.com/webshare?src=proxyproviders&placement=docstring>`__ (affiliate link) to get started with 10 free data center proxies.

    You can find your API key in the Webshare dashboard `here <https://dashboard.webshare.io/userapi/keys>`__

    You can find a list of all available parameters in the Webshare API documentation `here <https://apidocs.webshare.io/proxy-list/list#parameters>`__

    A residential plan needs ``search_params={"mode": "backbone"}``. Webshare then sends no address, so the proxies use its gateway, ``p.webshare.io``. This follows Webshare's documentation and has not been tried with such a plan.

    :param api_key: Your Webshare API key
    :param search_params: Optional parameters to include in the API requests
    :param config: Configuration for the proxy provider. View the ProxyConfig class docs for more information.

    Example:

    .. code-block:: python

        from proxyproviders import Webshare

        # Initialize the Webshare API client with an API key and optional parameters
        proxy_provider = Webshare(api_key="your-api-key", search_params={"country_code__in": "US"})

        # Fetch proxies
        proxies = proxy_provider.list_proxies()

        # With config
        from proxyproviders import ProxyConfig

        config = ProxyConfig(refresh_interval=60)
        proxy_provider = Webshare(api_key="your-api-key", search_params={"country_code__in": "US"}, config=config)

        # Fetch proxies
        proxies = proxy_provider.list_proxies()
    """

    _BASE_URL = "https://proxy.webshare.io/api/v2"
    _PROTOCOLS = ["http", "https"]

    def __init__(
        self,
        api_key: str,
        search_params: Optional[Dict[str, Any]] = None,
        config: Optional[ProxyConfig] = None,
    ):
        super().__init__(config)
        self.api_key = api_key
        self.search_params = search_params or {}

    def _fetch_proxies(self) -> List[Proxy]:
        """Fetches proxies from Webshare API and converts them to the standardized Proxy format."""
        all_proxies: List[Proxy] = []
        page = 0
        previous = None

        while True:
            page += 1
            default_params = {
                "mode": "direct",
                "page": page,
                "page_size": 100,
            }

            params = {**default_params, **self.search_params}
            try:
                response = self._send_with_api_key(
                    requests.get,
                    f"{self._BASE_URL}/proxy/list",
                    f"Token {self.api_key}",
                    params=params,
                )
                response.raise_for_status()  # Raises HTTPError for bad responses
            except requests.exceptions.RequestException as e:
                raise ProxyFetchException(
                    f"Failed to fetch proxies: {str(e)}",
                    status_code=None if e.response is None else e.response.status_code,
                ) from e

            try:
                data = response.json()
            except ValueError:
                data = None
            if not isinstance(data, dict):
                raise ProxyInvalidResponseException("not a JSON object")

            proxy_data = data.get("results")
            if proxy_data is None:
                raise ProxyInvalidResponseException(
                    f"'results' is missing or null, the fields are {list(data)}"
                )
            if not isinstance(proxy_data, list):
                raise ProxyInvalidResponseException("'results' is not a list")

            answer = str(data) if proxy_data else ""
            if answer == previous:
                break
            previous = answer

            all_proxies.extend([self._convert_to_proxy(proxy) for proxy in proxy_data])

            if "page" in self.search_params or data.get("next") is None:
                break

        return all_proxies

    def _convert_to_proxy(self, data: Dict[str, Any]) -> Proxy:
        """Converts Webshare's proxy data to the shared Proxy format."""
        try:
            address = data["proxy_address"]
            if address is None and self.search_params.get("mode") == "backbone":
                address = "p.webshare.io"
            return Proxy(
                id=data["id"],
                username=data["username"],
                password=data["password"],
                proxy_address=address,
                port=int(data["port"]),
                country_code=data.get("country_code"),
                city_name=data.get("city_name"),
                created_at=self._parse_timestamp(data.get("created_at")),
                protocols=list(self._PROTOCOLS),
            )
        except ValueError:
            raise ProxyConversionException(
                "Failed to convert proxy data: 'port' is not a number"
            ) from None
        except (KeyError, OverflowError, TypeError) as e:
            raise ProxyConversionException(
                f"Failed to convert proxy data: {str(e)}"
            ) from e

    def _parse_timestamp(self, timestamp: Optional[str]) -> Optional[datetime]:
        """Parses an ISO 8601 timestamp string into a datetime object."""
        if timestamp:
            try:
                timestamp = re.sub(
                    r"(?<=[:T]\d\d)\.\d+",
                    lambda part: part[0][:7].ljust(7, "0"),
                    timestamp,
                )
                return datetime.fromisoformat(re.sub("Z$", "+00:00", timestamp))
            except ValueError:
                return None
        return None
