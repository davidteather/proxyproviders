.. meta::
   :description: Every class of ProxyProviders, where to import it from and what it is for.

API reference
=============

A provider gives you :class:`~proxyproviders.models.proxy.Proxy` objects, and each proxy formats itself for your client.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Page
     - What is in it
   * - :doc:`Providers <proxyproviders>`
     - ``Webshare``, ``BrightData``, ``ProxyMonster`` and ``ProxyList``, with the options of each
   * - :doc:`ProxyProvider and ProxyConfig <proxyprovider>`
     - What every provider can do: ``list_proxies()``, ``get_proxy()``, ``report_failure()``
   * - :doc:`Proxy and formats <models>`
     - ``Proxy``, ``ProxyFormat``, ``Proxy.from_string()``, ``proxy.to_url()``
   * - :doc:`Sessions and transports <session>`
     - ``RotatingSession`` for requests, ``RotatingTransport`` and ``AsyncRotatingTransport`` for httpx
   * - :doc:`Algorithms <algorithms>`
     - ``RoundRobin``, ``Random``, ``First`` and the ``Algorithm`` base class
   * - :doc:`Errors <exceptions>`
     - ``ProxyProviderException`` and its subclasses

Import everything from ``proxyproviders``, except the algorithms, which are in ``proxyproviders.algorithms``, and the httpx transports, which are in ``proxyproviders.httpx_transport``:

.. code-block:: python

   from proxyproviders import ProxyConfig, ProxyFormat, RotatingSession, Webshare
   from proxyproviders.algorithms import Random
   from proxyproviders.httpx_transport import RotatingTransport

Nothing here is a coroutine except what you do with ``AsyncRotatingTransport``. The package is typed.

.. only:: human

   You can also browse the :ref:`full index <genindex>` or the :ref:`module index <modindex>`.
