import os

import pytest

if os.getenv("GITHUB_ACTIONS"):

    def pytest_itemcollected(item):
        item.add_marker(pytest.mark.filterwarnings("ignore"))

    @pytest.hookimpl(wrapper=True)
    def pytest_runtest_makereport(item, call):
        report = yield
        if report.failed and call.excinfo:
            frames = call.excinfo.traceback.cut(path=item.path)
            report.longrepr = "\n".join([call.excinfo.typename, *map(str, frames)])
        return report

    @pytest.hookimpl(tryfirst=True)
    def pytest_runtest_logreport(report):
        report.sections.clear()
        if isinstance(report, pytest.SubtestReport):
            report.context.kwargs.clear()
