"""The declared dependencies of the project."""

import tomllib
from pathlib import Path

PYPROJECT = Path(__file__).parent.parent / "pyproject.toml"


def test_pyproject_declares_llama_cpp_python_as_a_required_dependency() -> None:
    declared = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["project"]
    names = [
        requirement.split(">")[0].split("=")[0].split("<")[0].strip().lower()
        for requirement in declared["dependencies"]
    ]
    assert "llama-cpp-python" in names


def _declared() -> list[str]:
    declared = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["project"]
    return list(declared["dependencies"])


def test_lancedb_is_a_declared_dependency_with_a_minimum_version() -> None:
    found = [r for r in _declared() if r.split(">")[0].strip().lower() == "lancedb"]
    assert len(found) == 1
    # A minimum such as lancedb>=0.42.1: a dotted version of whole numbers.
    version = found[0].split(">=")[1].split(",")[0].strip()
    assert [part.isdigit() for part in version.split(".")] == [True] * len(
        version.split(".")
    )
    assert len(version.split(".")) >= 2


def test_lancedb_and_pyarrow_import_in_the_project_environment() -> None:
    import importlib

    for name in ("lancedb", "pyarrow"):
        assert importlib.import_module(name).__name__ == name
