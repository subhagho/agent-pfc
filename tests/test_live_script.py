"""The live check script, as far as it can be tried without the model files."""

import runpy
import sys
from pathlib import Path

import pytest

TESTS = Path(__file__).parent
SCRIPT = TESTS / "live" / "check_models.py"


def test_the_live_script_runs_without_the_resource_module(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # None in sys.modules makes the import raise ImportError.
    monkeypatch.setitem(sys.modules, "resource", None)
    script = runpy.run_path(str(SCRIPT))
    assert script["peak_memory"]() == "not measured"
    monkeypatch.setattr(sys, "platform", "win32")
    assert script["peak_memory"]() == "not measured"


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no resource")
def test_the_live_script_measures_memory_where_it_can() -> None:
    assert runpy.run_path(str(SCRIPT))["peak_memory"]().endswith(" MB")


def test_mypy_reports_nothing_for_the_live_script_as_on_windows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    api = pytest.importorskip("mypy.api")
    monkeypatch.setenv("MYPYPATH", str(TESTS.parent / "src"))
    # Its own cache, so that the project's own check is not made to start again.
    cache = TESTS.parent / ".mypy_cache" / "win32"
    out, err, status = api.run(
        ["--platform", "win32", "--cache-dir", str(cache), str(SCRIPT)]
    )
    assert status == 0, out + err
