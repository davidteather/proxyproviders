(() => {
  const root = document.documentElement.dataset.content_root || "./";
  const file = location.pathname.split("/").pop().replace(/\.html$/, "") || "index";
  const page = `${location.pathname.includes("/providers/") ? "providers/" : ""}${file}.html`;
  const providers = {
    "webshare": "providers/webshare.html",
    "brightdata": "providers/brightdata.html",
    "id3": "providers/brightdata.html",
    "proxymonster": "providers/proxy_monster.html",
    "proxylist": "providers/proxy_list.html",
  };
  const moved = {
    "index.html": {
      ...providers,
      "table-of-contents": "index.html#where-to-go-next",
      "installation": "install.html",
      "works-with": "clients.html#works-with",
      "supported-proxy-providers": "get-a-proxy.html",
      "quick-start-guide": "quickstart.html",
      "using-proxies-with-your-http-client": "clients.html",
      "python-requests-with-rotating-proxies": "clients.html#python-requests-with-rotating-proxies",
      "httpx-proxy": "clients.html#httpx-proxy",
      "aiohttp-proxy": "clients.html#aiohttp-proxy",
      "playwright-proxy-in-python": "clients.html#playwright-proxy-in-python",
      "scrapy-proxy": "clients.html#scrapy-proxy",
      "crawlee-for-python-proxy": "clients.html#crawlee-for-python-proxy",
      "curl-and-subprocesses": "clients.html#curl-and-subprocesses",
      "use-your-own-proxy-list": "proxy-list.html",
      "automatic-rotation-and-retries": "rotation.html",
      "reporting-failed-proxies": "failed-proxies.html",
      "choosing-which-proxy-you-get": "choosing-a-proxy.html",
      "configuration": "configuration.html",
      "socks-proxies": "socks.html",
      "making-your-own-proxy-provider": "write-a-provider.html",
      "proxyproviders-supported-providers": "proxyproviders.html",
      "providers": "proxyproviders.html",
      "proxyprovider-shared-interface": "proxyprovider.html",
      "proxyprovider": "proxyprovider.html",
      "rotating-session": "session.html#rotating-session",
      "session": "session.html",
      "rotating-httpx-transports": "session.html#rotating-httpx-transports",
      "proxyproviders-models": "models.html",
      "models": "models.html",
      "proxy-formats": "models.html#proxy-formats",
      "proxyproviders-exceptions": "exceptions.html",
      "errors": "exceptions.html",
    },
    "proxyproviders.html": providers,
  };
  const modules = {
    "proxy_provider": "proxyprovider.html",
    "session": "session.html",
    "httpx_transport": "session.html",
    "models": "models.html",
    "exceptions": "exceptions.html",
  };

  const forward = () => {
    const hash = location.hash.slice(1);
    if (!hash || document.getElementById(hash)) return;

    let target = Object.hasOwn(moved[page] || {}, hash) && moved[page][hash];
    const match = hash.match(/^(?:module-)?proxyproviders\.(\w+)(?:\.(\w+))?/);
    if (!target && match) {
      const file = match[1] === "providers" ? `providers/${match[2]}.html` : modules[match[1]];
      if (file) target = `${file}#${hash.replace("models.proxy.ProxyFormat", "models.formats.ProxyFormat")}`;
    }
    if (target && target !== `${page}#${hash}`) location.replace(root + target);
  };

  forward();
  window.addEventListener("hashchange", forward);
})();
