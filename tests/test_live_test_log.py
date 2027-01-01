from pathlib import Path

import pytest

pytest_plugins = ["pytester"]

LIVE_CONFTEST = Path(__file__).parent / "integration" / "conftest.py"


@pytest.mark.parametrize(
    "failing_line",
    [
        "connect(LOGIN)",
        "assert not LOGIN",
        "assert print(LOGIN)",
        "assert request.addfinalizer(lambda: print(LOGIN))",
        "assert warnings.warn(LOGIN)",
        "raise ValueError(LOGIN)",
        "with subtests.test(): assert print(LOGIN)",
    ],
)
def test_failing_live_test_hides_the_login_on_github(
    failing_line, pytester, monkeypatch
):
    pytester.makeconftest(LIVE_CONFTEST.read_text())
    pytester.makepyfile(
        test_vendor=f"""
        import os
        import warnings

        LOGIN = os.environ["LOGIN"]

        def connect(login):
            raise ConnectionError

        def test_live(request, subtests):
            {failing_line}
        """
    )
    monkeypatch.setenv("LOGIN", "made-up-login")

    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    assert "made-up-login" in pytester.runpytest().stdout.str()

    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    log = pytester.runpytest().stdout.str()
    assert "made-up-login" not in log
    assert "test_vendor.py::test_live" in log
    assert failing_line in log
