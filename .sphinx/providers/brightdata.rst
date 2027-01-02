.. meta::
   :description: Get Bright Data proxies in Python with an API key and a zone, through the super proxy or one per IP.

Bright Data
===========

:ref:`Create the provider <create-provider>` with your API key and zone, then :doc:`use it with your HTTP client </clients>`.

.. _brightdata-certificate:

The certificate for https
-------------------------

If ``https`` addresses fail with ``CERTIFICATE_VERIFY_FAILED``, you probably need Bright Data's certificate. It is for Web Unlocker and SERP API zones of accounts without `KYC verification <https://docs.brightdata.com/products/residential/network-access#kyc-verification>`__.

Download it from `Bright Data's certificate page <https://docs.brightdata.com/general/account/ssl-certificate>`__, unzip it and pass the path of ``brightdata_root_ca_44445.crt`` to your client. ``provider`` is your ``BrightData`` provider.

With requests. With ``RotatingSession``, pass ``verify=`` on each call too, because ``session.verify`` loses to the environment variable ``REQUESTS_CA_BUNDLE``:

.. code-block:: python

    import requests
    from proxyproviders import ProxyFormat

    response = requests.get(
        "https://httpbin.org/ip",
        proxies=provider.get_proxy().format(ProxyFormat.REQUESTS),
        verify="brightdata_root_ca_44445.crt",
        timeout=10,
    )

With httpx:

.. code-block:: python

    import ssl

    import httpx
    from proxyproviders import ProxyFormat

    context = ssl.create_default_context(cafile="brightdata_root_ca_44445.crt")
    proxy = provider.get_proxy().format(ProxyFormat.HTTPX)

    with httpx.Client(proxy=proxy, verify=context) as client:
        response = client.get("https://httpbin.org/ip")

With a rotating transport, pass it there instead: ``RotatingTransport(provider, verify=context)``, or ``AsyncRotatingTransport(provider, verify=context)`` in async code.

The client then trusts only this certificate, so use it only for requests through Bright Data.

The certificate works only on port ``44445``, which ``BrightData`` uses since version 0.4.0. Older versions use port ``33335``, and `Bright Data's guide <https://docs.brightdata.com/general/account/ssl-certificate-migration>`__ says that its certificate stopped working on September 25, 2026. If a firewall limits outgoing traffic, allow ``brd.superproxy.io`` on port ``44445``.

Reference
---------

.. automodule:: proxyproviders.providers.brightdata
   :members:
   :undoc-members:
   :show-inheritance:
