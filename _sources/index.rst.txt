.. meta::
   :description: ProxyProviders is a Python library that gives every proxy vendor one interface and hands each proxy to requests, httpx, aiohttp, Playwright or Scrapy.

.. _proxyproviders-quick-start-documentation:

ProxyProviders
==============

.. include:: ../README.md
   :parser: myst_parser.sphinx_
   :start-after: # ProxyProviders
   :end-before: [![codecov]

.. container:: badges

   .. include:: ../README.md
      :parser: myst_parser.sphinx_
      :start-after: Swap providers by changing one line.
      :end-before: ```py

It is free and `MIT licensed <https://github.com/davidteather/proxyproviders/blob/main/LICENSE>`_.

Get started
-----------

.. code-block:: sh

   pip install proxyproviders

**No proxy yet?** The :doc:`quickstart` takes you from nothing to a working request with a free one.

.. code-block:: python

   import requests
   from proxyproviders import ProxyFormat, Webshare

   provider = Webshare(api_key="your-api-key")
   proxy = provider.get_proxy()

   response = requests.get(
       "https://httpbin.org/ip",
       proxies=proxy.format(ProxyFormat.REQUESTS),
       timeout=10,
   )
   print(response.json())

.. _what-it-does:

What it does
------------

.. include:: ../README.md
   :parser: myst_parser.sphinx_
   :start-after: ## What It Does
   :end-before: ## Works With

Where to go next
----------------

* **New here?** :doc:`quickstart`, then :doc:`clients`.
* **Adding proxies to another library?** There are guides for :doc:`curl_cffi <curl-cffi>`, :doc:`youtube-transcript-api <youtube-transcript-api>` and :doc:`JobSpy <jobspy>`.
* **Already have proxies?** Load them as :doc:`your own list <proxy-list>`.
* **Want retries done for you?** :doc:`rotation`.
* **Something broke?** :doc:`troubleshooting`.
* **Using TikTokApi?** Its `proxies guide <https://davidteather.github.io/TikTok-Api/proxies.html>`_ shows where a provider goes.
* **Writing a package?** :doc:`Let your users bring any vendor <in-your-package>`.
* **Looking for a class or an option?** The :doc:`API reference <api>`.
* **New to web scraping?** I made a `free and open-source course <https://go.dteather.com/everything-web-scraping?src=proxyproviders&placement=docs>`_.
* **Using a coding agent?** Give it `llms.txt <llms.txt>`_. Every page also has a Markdown version, from the **Copy page** button or by changing ``.html`` to ``.md`` in its URL.

.. _how-to-support-the-project:

Support the project
-------------------

* Star the `GitHub repository <https://github.com/davidteather/proxyproviders>`_ or `sponsor me <https://go.dteather.com/github-sponsors?src=proxyproviders&placement=docs>`_.
* Ask questions on `Discord <https://go.dteather.com/discord?src=proxyproviders&placement=docs>`_ and report bugs on `GitHub <https://github.com/davidteather/proxyproviders/issues>`_. Pull requests are welcome.
* Tell me what you're doing with it on `LinkedIn <https://www.linkedin.com/in/davidteather/>`_.

.. toctree::
   :caption: Get started
   :hidden:

   install
   quickstart
   get-a-proxy

.. toctree::
   :caption: Guides
   :hidden:

   clients
   proxy-list
   rotation
   failed-proxies
   choosing-a-proxy
   configuration
   socks
   in-your-package
   write-a-provider
   troubleshooting

.. toctree::
   :caption: Libraries
   :hidden:

   curl_cffi <curl-cffi>
   youtube-transcript-api <youtube-transcript-api>
   JobSpy <jobspy>

.. toctree::
   :caption: API reference
   :hidden:

   Overview <api>
   proxyproviders
   proxyprovider
   models
   session
   algorithms
   exceptions
