.. meta::
   :description: The errors ProxyProviders raises when a vendor's API fails, and how to catch them all.

.. _proxyproviders-exceptions:

Errors
======

Import these from ``proxyproviders``. Catch ``ProxyProviderException`` to handle a problem with a vendor's API. An empty list is not one: ``list_proxies()`` returns it, and ``get_proxy()`` raises ``ValueError``. Errors of the request you make through the proxy come from your own client, such as ``requests.exceptions.ProxyError``.

.. automodule:: proxyproviders.exceptions
   :members:
   :undoc-members:
   :show-inheritance:
