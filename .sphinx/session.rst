.. meta::
   :description: RotatingSession for requests, and RotatingTransport and AsyncRotatingTransport for httpx, which rotate proxies and retry.

Sessions and transports
=======================

:doc:`rotation` explains how these behave and when they send a request again.

.. _rotating-session:

RotatingSession
---------------

.. automodule:: proxyproviders.session
   :members:
   :show-inheritance:

.. _rotating-httpx-transports:

httpx transports
----------------

.. automodule:: proxyproviders.httpx_transport
   :members: RotatingTransport, AsyncRotatingTransport
   :show-inheritance:
