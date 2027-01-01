import os
import socket
from datetime import datetime

import pytest


@pytest.fixture(scope="module", autouse=True)
def only_the_vendor_api(request):
    api_host = getattr(request.module, "API_HOST", None)
    look_up, connect = socket.getaddrinfo, socket.socket.connect
    api_addresses = set()

    def look_up_the_api(host, *args, **kwargs):
        if host != api_host:
            pytest.fail("A live test may only connect to its API_HOST")
        found = look_up(host, *args, **kwargs)
        api_addresses.update(address for *_, address in found)
        return found

    def connect_to_the_api(self, address):
        if address not in api_addresses:
            pytest.fail("A live test may only connect to its API_HOST")
        return connect(self, address)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(socket, "getaddrinfo", look_up_the_api)
        patch.setattr(socket.socket, "connect", connect_to_the_api)
        yield


@pytest.fixture
def assert_readable():
    def check(proxies):
        assert proxies
        for proxy in proxies:
            assert isinstance(proxy.id, str) and proxy.id
            assert isinstance(proxy.proxy_address, str) and proxy.proxy_address
            assert type(proxy.port) is int and 0 < proxy.port < 65536
            assert isinstance(proxy.username, str) and proxy.username
            assert isinstance(proxy.password, str) and proxy.password
            assert isinstance(proxy.country_code, str | None)
            assert isinstance(proxy.city_name, str | None)
            assert isinstance(proxy.created_at, datetime | None)
            assert proxy.protocols and all(isinstance(p, str) for p in proxy.protocols)

    return check


if os.getenv("GITHUB_ACTIONS"):

    def pytest_itemcollected(item):
        item.add_marker(pytest.mark.filterwarnings("ignore"))

    @pytest.hookimpl(wrapper=True)
    def pytest_runtest_makereport(item, call):
        report = yield
        if report.failed and call.excinfo:
            frames = call.excinfo.traceback.cut(path=item.path)
            error = call.excinfo.typename
            status = getattr(call.excinfo.value, "status_code", None)
            if isinstance(status, int):
                error += f", status {status:d}"
            report.longrepr = "\n".join([error, *map(str, frames)])
        return report

    @pytest.hookimpl(tryfirst=True)
    def pytest_runtest_logreport(report):
        report.sections.clear()
        if isinstance(report, pytest.SubtestReport):
            report.context.kwargs.clear()
