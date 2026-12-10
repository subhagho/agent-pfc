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
