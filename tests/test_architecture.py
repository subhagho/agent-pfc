"""Import direction between the project's packages, and no cycle between modules.

Imports are read statically, so dynamic importing is forbidden outright.
"""

import ast
import sys
from collections.abc import Collection
from graphlib import CycleError, TopologicalSorter
from pathlib import Path

import pytest

ROOT = "agent_pfc"
SOURCE = Path(__file__).parents[1] / "src" / ROOT

# Dotted package path below the root -> what it may import from the project.
# An entry allows that package or module, and everything below it.
# A module belongs to the longest key that prefixes its path.
ALLOWED: dict[str, frozenset[str]] = {
    "core.common": frozenset({"core.utils"}),
    "core.utils": frozenset(),
    "core.locations": frozenset({"core.common", "core.utils"}),
    "core.identity": frozenset({"core.common", "core.utils"}),
    "core.cache.embedding": frozenset({"core.common", "core.utils"}),
    "core.config": frozenset({"core.common", "core.utils", "core.locations"}),
    "core.activity": frozenset(
        {"core.common", "core.utils", "core.locations", "core.config"}
    ),
    "core.client": frozenset(
        {"core.common", "core.utils", "core.config", "core.activity"}
    ),
    "core.machine_user": frozenset({"core.common", "core.utils"}),
    "core.models": frozenset({"core.common", "core.utils"}),
    "core.runtime": frozenset({"core.common", "core.utils"}),
    "core.store_lancedb": frozenset({"core.common", "core.utils"}),
}

# Packages that only group other packages: their __init__ holds only a docstring.
NAMESPACES: frozenset[str] = frozenset({"core", "core.cache"})

# Nothing under this package imports the project from outside it.
CORE = "core"

# Standard-library routes to importing a module by name, or to running code.
LOADER_MODULES = frozenset({"builtins", "importlib", "pkgutil", "runpy"})
DYNAMIC_BUILTINS = frozenset({"__builtins__", "__import__", "eval", "exec"})
# The one module that reads a data file of its own package, and by which import.
RESOURCE_READERS = {f"{ROOT}.core.models.packaged": "importlib.resources"}

# Dotted module name -> (source, whether it is a package's __init__).
Modules = dict[str, tuple[str, bool]]


def _within(path: str, package: str) -> bool:
    return path == package or path.startswith(f"{package}.")


def _imported_names(
    module: str, is_package: bool, source: str, packages: Collection[str]
) -> list[str]:
    """Absolute dotted names of everything `source` imports from the project.

    Importing from one of `packages` may name a submodule, so each imported
    name is kept; importing from anything else counts as importing that module.
    """
    names: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                parts = module.split(".")
                parts = parts[: len(parts) - node.level + (1 if is_package else 0)]
                base = ".".join(parts + ([base] if base else []))
            if base in packages:
                names += [f"{base}.{alias.name}" for alias in node.names]
            else:
                names.append(base)
    return [n for n in names if _within(n, ROOT)]


def _dynamic_imports(source: str) -> list[str]:
    """Ways `source` could import a module that static reading would miss."""
    found: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found += [a.name for a in node.names if _is_loader(a.name)]
        elif isinstance(node, ast.ImportFrom) and not node.level:
            if _is_loader(node.module or ""):
                found.append(node.module or "")
        elif isinstance(node, ast.Name) and node.id in DYNAMIC_BUILTINS:
            found.append(node.id)
        elif isinstance(node, ast.Attribute) and node.attr == "__import__":
            found.append(node.attr)
    return found


def _is_loader(module: str) -> bool:
    return module.split(".")[0] in LOADER_MODULES


def _only_docstring(source: str) -> bool:
    body = ast.parse(source).body
    return not body or (
        len(body) == 1
        and isinstance(body[0], ast.Expr)
        and isinstance(body[0].value, ast.Constant)
        and isinstance(body[0].value.value, str)
    )


def violations(module: str, source: str, is_package: bool = False) -> list[str]:
    dynamic = [
        f"{module} uses {name}"
        for name in _dynamic_imports(source)
        if name != RESOURCE_READERS.get(module)
    ]
    return dynamic + _static_violations(module, source, is_package)


def _static_violations(module: str, source: str, is_package: bool) -> list[str]:
    packages = {ROOT} | {f"{ROOT}.{p}" for p in (*ALLOWED, *NAMESPACES)}
    imported = _imported_names(module, is_package, source, packages)
    path = module.removeprefix(f"{ROOT}.")
    owner = max((key for key in ALLOWED if _within(path, key)), key=len, default=None)
    if owner is None:
        if not (is_package and (module == ROOT or path in NAMESPACES)):
            return [f"{module} is not in the allowed table"]
        if not _only_docstring(source):
            return [f"{module} is a namespace and holds more than a docstring"]
        return []

    found = []
    for name in imported:
        target = name.removeprefix(ROOT).removeprefix(".")
        if _within(owner, CORE) and not _within(target, CORE):
            found.append(f"{module} imports {name}, which is outside the core")
        elif not any(_within(target, p) for p in (owner, *ALLOWED[owner])):
            found.append(f"{module} imports {name}")
    return found


def _also_run(target: str, module: str) -> list[str]:
    """`target`, and the packages above it that importing it from `module` runs.

    A package above `module` is already being imported, so passing through it
    adds nothing. Naming it as the target still counts.
    """
    parts = target.split(".")
    above = [".".join(parts[:end]) for end in range(1, len(parts))]
    return [target] + [name for name in above if not _within(module, name)]


def cycles(modules: Modules) -> list[str]:
    """One import cycle among `modules`, naming them, or nothing if none."""
    # Any parent of a module is a package, with or without an __init__.
    packages = {name for name, (_, is_package) in modules.items() if is_package}
    packages |= {n[:i] for n in modules for i, char in enumerate(n) if char == "."}
    graph: dict[str, set[str]] = {}
    for module, (source, is_package) in modules.items():
        graph[module] = set()
        for name in _imported_names(module, is_package, source, packages):
            # The imported name may be an attribute: find the module holding it.
            while name and name not in modules:
                name = name.rpartition(".")[0]
            if name:
                graph[module].update(
                    run
                    for run in _also_run(name, module)
                    if run in modules and run != module
                )
    try:
        TopologicalSorter(graph).prepare()
    except CycleError as error:
        # graphlib lists each module before the one that imports it.
        return [f"import cycle: {' -> '.join(reversed(error.args[1]))}"]
    return []


def _source_modules() -> Modules:
    modules: Modules = {}
    for path in sorted(SOURCE.rglob("*.py")):
        parts = list(path.relative_to(SOURCE.parent).with_suffix("").parts)
        is_package = parts[-1] == "__init__"
        if is_package:
            parts.pop()
        modules[".".join(parts)] = (path.read_text(), is_package)
    return modules


def test_real_source_tree_follows_table_and_has_no_module_cycle() -> None:
    modules = _source_modules()
    assert modules
    found = []
    for module, (source, is_package) in modules.items():
        found += violations(module, source, is_package)
    assert found + cycles(modules) == []


def _project_imports(package: str) -> dict[str, list[str]]:
    """What each module of `package` imports from the project outside it."""
    modules = _source_modules()
    known = {name for name, (_, is_package) in modules.items() if is_package}
    found = {
        module: [
            name
            for name in _imported_names(module, is_package, source, known)
            if not _within(name, package)
        ]
        for module, (source, is_package) in modules.items()
        if _within(module, package)
    }
    assert found
    return {module: names for module, names in found.items() if names}


def test_utils_imports_nothing_of_the_project() -> None:
    assert ALLOWED["core.utils"] == frozenset()
    assert _project_imports(f"{ROOT}.core.utils") == {}
    assert violations(
        f"{ROOT}.core.utils.x", "from agent_pfc.core.common import failures"
    ) != []


def test_common_imports_only_utils() -> None:
    assert ALLOWED["core.common"] == frozenset({"core.utils"})
    utils = f"{ROOT}.core.utils"
    outside = {
        module: names
        for module, names in _project_imports(f"{ROOT}.core.common").items()
        if not all(_within(name, utils) for name in names)
    }
    assert outside == {}


def test_core_common_imports_nothing_outside_common_and_utils() -> None:
    """From the project, only core.common and core.utils; no backend library."""
    assert ALLOWED["core.common"] == frozenset({"core.utils"})
    allowed = (f"{ROOT}.core.common", f"{ROOT}.core.utils")
    outside = {
        module: [n for n in names if not any(_within(n, a) for a in allowed)]
        for module, names in _project_imports(f"{ROOT}.core.common").items()
    }
    assert {module: names for module, names in outside.items() if names} == {}
    # Nor does it reach for the store or a model runtime by a library of theirs.
    for module, (source, _) in _source_modules().items():
        if _within(module, f"{ROOT}.core.common"):
            for library in BACKEND_LIBRARIES:
                assert not _imports(source, library), (module, library)


def test_write_lock_module_imports_no_store_library_or_project_package() -> None:
    """The lock knows no store and no library: the standard library, and failures.

    `failures` is the one module of its own package, core.utils, that it needs; no
    other package of the project, and no package of a third party, is imported.
    """
    module = f"{ROOT}.core.utils.write_lock"
    source, _ = _source_modules()[module]
    assert _project_imports_of(module) == [f"{ROOT}.core.utils.failures"]
    assert external_imports(source) <= set(sys.stdlib_module_names)
    for library in (*BACKEND_LIBRARIES, *NETWORK_LIBRARIES):
        assert not _imports(source, library), library
    assert not _imports(source, f"{ROOT}.core.store_lancedb")
    # The check finds what it is for.
    assert _imports("import lancedb", "lancedb")
    assert "numpy" in external_imports("import numpy")
    assert violations(
        f"{ROOT}.core.utils.write_lock", "from agent_pfc.core.store_lancedb import x"
    ) != []


def _project_imports_of(module: str) -> list[str]:
    """The project modules that one module imports, in order, none repeated."""
    modules = _source_modules()
    known = {name for name, (_, is_package) in modules.items() if is_package}
    source, is_package = modules[module]
    return sorted(set(_imported_names(module, is_package, source, known)))


def _imports(source: str, name: str) -> bool:
    """Whether `source` imports the top-level module `name`, or part of it."""
    found: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and not node.level:
            found.append(node.module or "")
    return any(_within(module, name) for module in found)


def test_only_the_paths_module_of_core_identity_imports_os() -> None:
    # The identity rules read nothing; paths is where the file system is read.
    package = f"{ROOT}.core.identity"
    importing = [
        module
        for module, (source, _) in _source_modules().items()
        if _within(module, package) and _imports(source, "os")
    ]
    assert importing == [f"{package}.paths"]


# What the pure identity modules may import from outside the project: nothing
# here reads files. None allows every name of the module.
PURE_IMPORTS: dict[str, frozenset[str] | None] = {
    "collections.abc": None,
    "dataclasses": None,
    "pathlib": frozenset({"PurePath"}),
}
IDENTITY_PATHS = f"{ROOT}.core.identity.paths"


def _file_access(module: str, is_package: bool, source: str) -> list[str]:
    """Ways `source` could reach the file system, itself or through paths."""
    found = [
        name
        for name in _imported_names(
            module, is_package, source, {f"{ROOT}.core.identity"}
        )
        if _within(name, IDENTITY_PATHS)
    ]
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found += [a.name for a in node.names if not _within(a.name, ROOT)]
        elif isinstance(node, ast.ImportFrom) and not node.level:
            base = node.module or ""
            if not _within(base, ROOT):
                allowed = PURE_IMPORTS.get(base, frozenset())
                found += [
                    f"{base}.{a.name}"
                    for a in node.names
                    if allowed is not None and a.name not in allowed
                ]
        elif isinstance(node, ast.Name) and node.id == "open":
            found.append(node.id)
    return found


def test_only_the_paths_module_of_core_identity_can_read_the_file_system() -> None:
    package = f"{ROOT}.core.identity"
    modules = {
        module: loaded
        for module, loaded in _source_modules().items()
        if _within(module, package) and module != IDENTITY_PATHS
    }
    assert f"{package}.rules" in modules and f"{package}.modules" in modules
    for module, (source, is_package) in modules.items():
        assert _file_access(module, is_package, source) == [], module


@pytest.mark.parametrize(
    "source",
    [
        "from pathlib import Path",
        "from pathlib import PurePath, Path",
        "import pathlib",
        "import shutil",
        "from io import open",
        "from glob import glob",
        "def f():\n    return open('x').read()",
        "from agent_pfc.core.identity.paths import canonical_path",
        "from agent_pfc.core.identity import paths",
        "from . import paths",
        "from .paths import canonical_path",
    ],
)
def test_examples_find_file_system_access(source: str) -> None:
    assert _file_access(f"{ROOT}.core.identity.rules", False, source), source


def test_examples_accept_the_pure_imports() -> None:
    source = (
        "from collections.abc import Sequence\n"
        "from dataclasses import replace\n"
        "from pathlib import PurePath\n"
        "from agent_pfc.core.common.entries import ProjectId\n"
        "from . import modules\n"
    )
    assert _file_access(f"{ROOT}.core.identity.rules", False, source) == []


@pytest.mark.parametrize(
    "source",
    [
        "import os",
        "import os.path",
        "import sys, os as system",
        "from os import listdir",
        "from os.path import realpath",
        "def f():\n    import os",
    ],
)
def test_examples_find_an_import_of_os(source: str) -> None:
    assert _imports(source, "os")
    assert not _imports("from . import os\nimport ossaudiodev", "os")


@pytest.mark.parametrize(
    ("module", "source"),
    [
        # core.common imports only common and utils.
        ("agent_pfc.core.common.entries", "from agent_pfc.core.config import X"),
        ("agent_pfc.core.common.entries", "from ..client import send"),
        ("agent_pfc.core.common.entries", "from agent_pfc.core import config"),
        ("agent_pfc.core.common.entries", "from .. import config"),
        ("agent_pfc.core.common.entries", "def f():\n    from agent_pfc import core"),
        ("agent_pfc.core.common.entries", "import agent_pfc"),
        # Other table edges.
        ("agent_pfc.core.utils.validation", "from agent_pfc.core.locations import X"),
        ("agent_pfc.core.config.loader", "import agent_pfc.core.activity"),
        ("agent_pfc.core.cache.embedding.cache", "from agent_pfc.core.config import X"),
        # Nothing under core imports the project from outside it.
        ("agent_pfc.core.common.entries", "from agent_pfc.worker import parser"),
        # Unlisted packages and modules.
        ("agent_pfc.helpers", ""),
        ("agent_pfc.core.helpers", ""),
        ("agent_pfc.core.cache.query.store", ""),
        # Dynamic importing.
        ("agent_pfc.core.common.x", "import importlib\nimportlib.import_module('x')"),
        ("agent_pfc.core.common.x", "from importlib import import_module"),
        ("agent_pfc.core.common.x", "__import__('agent_pfc.core')"),
        ("agent_pfc.core.common.x", "import builtins\nbuiltins.__import__('x')"),
        ("agent_pfc.core.common.x", "import importlib.util"),
        ("agent_pfc.core.common.x", "from importlib.util import find_spec"),
        ("agent_pfc.core.common.x", "import runpy"),
        ("agent_pfc.core.common.x", "exec('from agent_pfc import core')"),
        ("agent_pfc.core.common.x", "from builtins import __import__ as load"),
        ("agent_pfc.core.common.x", "__builtins__['__imp' 'ort__']('x')"),
    ],
)
def test_examples_reject_forbidden_imports(module: str, source: str) -> None:
    assert violations(module, source), (module, source)


@pytest.mark.parametrize(
    "namespace", ["agent_pfc", "agent_pfc.core", "agent_pfc.core.cache"]
)
def test_examples_reject_a_namespace_with_code(namespace: str) -> None:
    sources = (
        '"""Doc."""\nX = 1',
        "X = 1",
        "import agent_pfc.core.common",
        '"""A."""\n"""B."""',
    )
    for source in sources:
        assert violations(namespace, source, True), source
    # A namespace is a package: a plain module of that name is unlisted.
    assert violations(namespace, '"""Doc."""', False)


def test_examples_reject_a_core_import_outside_core_even_if_listed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    table = {"core.common": frozenset({"worker"}), "worker": frozenset()}
    monkeypatch.setattr(sys.modules[__name__], "ALLOWED", table)
    found = violations("agent_pfc.core.common.x", "import agent_pfc.worker")
    assert len(found) == 1
    assert found[0].endswith("which is outside the core")


def test_examples_give_a_module_to_the_longest_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    table = {
        "core.config": frozenset({"core.common"}),
        "core.config.loader": frozenset({"core.utils"}),
    }
    monkeypatch.setattr(sys.modules[__name__], "ALLOWED", table)
    loader = "agent_pfc.core.config.loader"
    assert violations(loader, "import agent_pfc.core.utils") == []
    assert violations(loader, "import agent_pfc.core.common")
    assert violations("agent_pfc.core.config.model", "import agent_pfc.core.utils")


@pytest.mark.parametrize(
    "modules",
    [
        # Between two modules of one package.
        {
            "agent_pfc.a.x": ("from . import y", False),
            "agent_pfc.a.y": ("from agent_pfc.a.x import X", False),
        },
        # Across packages, through a third module.
        {
            "agent_pfc.a.x": ("import agent_pfc.b.y", False),
            "agent_pfc.b.y": ("from ..c import z", False),
            "agent_pfc.c": ("", True),
            "agent_pfc.c.z": ("def f():\n    from agent_pfc.a.x import X", False),
        },
        # Through a package's __init__.
        {
            "agent_pfc.a": ("from .x import X", True),
            "agent_pfc.a.x": ("from agent_pfc.a import Y", False),
        },
        # Through the __init__ that runs when a submodule is imported.
        {
            "agent_pfc.a.x": ("from agent_pfc.b.y import Y", False),
            "agent_pfc.b": ("from agent_pfc.a.x import X", True),
            "agent_pfc.b.y": ("", False),
        },
    ],
)
def test_examples_reject_a_module_cycle_naming_the_modules(modules: Modules) -> None:
    found = cycles(modules)
    assert len(found) == 1
    named = {name for name in modules if name in found[0].split()}
    assert len(named) >= 2, found


@pytest.mark.parametrize(
    ("module", "source"),
    [
        ("agent_pfc.core.common.entries", "from agent_pfc.core.common import failures"),
        ("agent_pfc.core.common.entries", "from .failures import Failure"),
        ("agent_pfc.core.common.entries", "from ..utils import validation"),
        ("agent_pfc.core.common.entries", "from agent_pfc.core import utils"),
        ("agent_pfc.core.utils.validation", "from agent_pfc.core.utils import X"),
        ("agent_pfc.core.cache.embedding.disk", "from agent_pfc.core.utils import X"),
        ("agent_pfc.core.client.http", "import agent_pfc.core.activity"),
        ("agent_pfc.core.common.entries", "import dataclasses\nfrom enum import Enum"),
    ],
)
def test_allowed_examples_for_nested_packages_are_accepted(
    module: str, source: str
) -> None:
    assert violations(module, source) == [], (module, source)


def test_allowed_examples_include_namespaces_and_acyclic_modules() -> None:
    assert violations("agent_pfc", '"""Doc."""', True) == []
    assert violations("agent_pfc.core", '"""Doc."""', True) == []
    assert violations("agent_pfc.core.cache", "", True) == []
    # A package's relative import stays inside that package.
    assert violations("agent_pfc.core.common", "from .failures import X", True) == []
    # common and utils may import each other as packages, without a module cycle.
    modules: Modules = {
        "agent_pfc.core.common.failures": ("", False),
        "agent_pfc.core.common.entries": ("from ..utils import validation", False),
        "agent_pfc.core.utils.validation": (
            "from agent_pfc.core.common.failures import Failure",
            False,
        ),
        "agent_pfc.core.common": ('"""Doc."""', True),
        "agent_pfc.core.utils": ('"""Doc."""', True),
    }
    assert cycles(modules) == []
    # An __init__ may re-export modules of its package that import each other.
    package: Modules = {
        "agent_pfc.a": ("from .x import X", True),
        "agent_pfc.a.x": ("from agent_pfc.a.y import Y", False),
        "agent_pfc.a.y": ("", False),
    }
    assert cycles(package) == []


# The libraries that run a model or keep the store. Only their backends may import them.
# This enforces the imports only, not the names a module may mention.
BACKEND_LIBRARIES = ("llama_cpp", "lancedb", "pyarrow")
# The modules that may import llama_cpp, as two modules may import httpx.
LLAMA_EMBEDDER = f"{ROOT}.core.runtime.llama_embedder"
LLAMA_INFERENCE = f"{ROOT}.core.runtime.llama_inference"
LLAMA_BACKENDS = (LLAMA_EMBEDDER, LLAMA_INFERENCE)
# The package that may import lancedb and pyarrow, with everything below it.
STORE_BACKEND = f"{ROOT}.core.store_lancedb"
STORE_LIBRARIES = ("lancedb", "pyarrow")


def backend_violations(module: str, source: str) -> list[str]:
    """The backend libraries `source` imports that `module` may not."""
    return [
        f"{module} imports {library}"
        for library in BACKEND_LIBRARIES
        if _imports(source, library)
        and not (library == "llama_cpp" and module in LLAMA_BACKENDS)
        and not (library in STORE_LIBRARIES and _within(module, STORE_BACKEND))
    ]


def test_backend_libraries_hold_llama_cpp_lancedb_and_pyarrow() -> None:
    assert BACKEND_LIBRARIES == ("llama_cpp", "lancedb", "pyarrow")
    assert set(STORE_LIBRARIES) <= set(BACKEND_LIBRARIES)


def test_only_store_lancedb_may_import_lancedb_or_pyarrow() -> None:
    assert STORE_BACKEND in _source_modules()
    assert "core.store_lancedb" in ALLOWED
    for library in STORE_LIBRARIES:
        for source in (f"import {library}", f"from {library} import Thing"):
            # Anywhere in the store package is allowed ...
            for module in (STORE_BACKEND, f"{STORE_BACKEND}.keys"):
                assert backend_violations(module, source) == [], (module, source)
            # ... and anywhere else is refused, the model runtime included.
            for module in (
                f"{ROOT}.core.common.storage",
                f"{ROOT}.core.utils.files",
                f"{ROOT}.core.runtime.factory",
                LLAMA_EMBEDDER,
                f"{ROOT}.core.models.store",
                f"{ROOT}.core.store_lancedbx.keys",
            ):
                assert backend_violations(module, source) == [
                    f"{module} imports {library}"
                ], (module, source)
    # The store package does not gain llama_cpp, and the runtime does not gain the store's.
    assert backend_violations(f"{STORE_BACKEND}.keys", "import llama_cpp")
    assert not backend_violations(LLAMA_INFERENCE, "import llama_cpp")
    # The store package follows the import table like any other package.
    assert ALLOWED["core.store_lancedb"] == {"core.common", "core.utils"}
    assert violations(f"{STORE_BACKEND}.keys", f"import {ROOT}.core.models")


def test_no_module_of_the_core_imports_a_model_runtime_or_store_library() -> None:
    core = f"{ROOT}.{CORE}"
    modules = {
        module: source
        for module, (source, _) in _source_modules().items()
        if _within(module, core)
    }
    # The new interfaces are among what is checked.
    for new in (
        "common.embedding",
        "common.inference",
        "common.extraction",
        "common.storage",
    ):
        assert f"{core}.{new}" in modules, new
    importing = [
        found
        for module, source in modules.items()
        for found in backend_violations(module, source)
    ]
    assert importing == []


@pytest.mark.parametrize("library", BACKEND_LIBRARIES)
@pytest.mark.parametrize(
    "template",
    [
        "import {name}",
        "import {name} as backend",
        "import {name}.submodule",
        "import os, {name}",
        "from {name} import Thing",
        "from {name} import Thing as Other",
        "from {name}.submodule import Thing",
        "from {name} import *",
        "def f():\n    import {name}",
        "try:\n    import {name}\nexcept ImportError:\n    pass",
        "if True:\n    from {name} import Thing",
    ],
)
def test_examples_find_every_import_form_of_a_backend_library(
    library: str, template: str
) -> None:
    assert _imports(template.format(name=library), library)


@pytest.mark.parametrize("library", BACKEND_LIBRARIES)
def test_examples_do_not_find_what_only_resembles_a_backend_library(
    library: str,
) -> None:
    for source in (
        f"import {library}x",
        f"import x{library}",
        f"from . import {library}",
        f"from .{library} import Thing",
        f"import other.{library}",
        f"{library} = 1",
        f"# import {library}",
        f'"""import {library}"""',
    ):
        assert not _imports(source, library), source


# What the modules of the memory server contract may import from outside the
# project: values and checks only. Nothing here reaches a network, a file or a
# model. Each is a module name, with the names it may take from it (None: all).
CONTRACT_IMPORTS: dict[str, frozenset[str] | None] = {
    "collections.abc": None,
    "dataclasses": None,
    "enum": None,
    "types": None,
    "typing": None,
    "pathlib": frozenset({"PurePath"}),
    # Only the reading of text: contract_error reads the body of a failed answer.
    "json": frozenset({"loads"}),
}
# Modules and names that reach a network, a file or a process, for the examples.
CONTRACT_PREFIX = "contract_"
COMMON = f"{ROOT}.core.common"


def _contract_modules() -> Modules:
    return {
        module: loaded
        for module, loaded in _source_modules().items()
        if module.startswith(f"{COMMON}.{CONTRACT_PREFIX}")
    }


def contract_violations(source: str) -> list[str]:
    """What `source` imports beyond the project and the contract's own imports.

    Project imports are held to core.common and core.utils by the table; here the
    rest is checked: any module outside the project that is not in the list, and
    any use of `open`.
    """
    found: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            # A whole module is taken only where every name of it is safe: with
            # `import pathlib` the whole of pathlib, Path.read_text included, is in.
            found += [
                a.name
                for a in node.names
                if not _within(a.name, ROOT)
                and CONTRACT_IMPORTS.get(a.name, frozenset()) is not None
            ]
        elif isinstance(node, ast.ImportFrom) and not node.level:
            base = node.module or ""
            if _within(base, ROOT):
                continue
            allowed = CONTRACT_IMPORTS.get(base, frozenset())
            found += [
                f"{base}.{a.name}"
                for a in node.names
                if allowed is not None and a.name not in allowed
            ]
        elif isinstance(node, ast.Name) and node.id in {
            "open",
            "__import__",
            "eval",
            "exec",
        }:
            found.append(node.id)
    return found


def test_the_contract_modules_import_only_core_utils_no_http_file_or_backend() -> None:
    modules = _contract_modules()
    names = {module.rsplit(".", 1)[1] for module in modules}
    assert {
        "contract_version",
        "contract_failures",
        "contract_checks",
        "contract_registry",
        "contract_query",
        "contract_update",
        "contract_codec",
        "contract_wire",
        "contract_error",
    } <= names
    for module, (source, is_package) in modules.items():
        # Project imports: only core.common and core.utils, as the table says.
        assert violations(module, source, is_package) == [], module
        for imported in _imported_names(module, is_package, source, set()):
            if _within(imported, ROOT):
                assert _within(imported, COMMON) or _within(
                    imported, f"{ROOT}.core.utils"
                ), (module, imported)
        # Outside the project: no HTTP, file, process or backend library.
        assert contract_violations(source) == [], module
        for library in BACKEND_LIBRARIES:
            assert not _imports(source, library), (module, library)


@pytest.mark.parametrize(
    "source",
    [
        "import http.client",
        "from http import client",
        "import urllib.request",
        "from urllib import request",
        "import socket",
        "import requests",
        "import httpx",
        "import aiohttp",
        "import os",
        "import json",
        "import subprocess",
        "import shutil",
        "from pathlib import Path",
        "import pathlib",
        "import pathlib as p",
        "import dataclasses, pathlib",
        "from pathlib import PurePath, Path",
        "from os import path",
        "import llama_cpp",
        "import lancedb",
        "import pyarrow",
        "data = open('x').read()",
        "mod = __import__('socket')",
        "eval('1')",
        "exec('import socket')",
        "import importlib",
        "import builtins",
    ],
)
def test_examples_find_an_http_file_process_or_backend_use_in_a_contract(
    source: str,
) -> None:
    assert contract_violations(source) != []


def test_examples_accept_what_a_contract_module_may_import() -> None:
    for source in (
        "from dataclasses import dataclass, fields",
        "from enum import Enum, StrEnum",
        "from typing import Any, get_type_hints",
        "import types",
        "from collections.abc import Mapping",
        "from pathlib import PurePath",
        "from json import loads",
        "from agent_pfc.core.common.failures import Failure",
    ):
        assert contract_violations(source) == [], source


def test_the_earlier_stories_suite_still_passes_with_the_contract_modules() -> None:
    # The contract adds modules to core.common and no row to the table, so every
    # rule the earlier stories set keeps holding for them as for the rest.
    assert ALLOWED["core.common"] == frozenset({"core.utils"})
    assert not [key for key in ALLOWED if key.startswith("core.common.")]
    assert set(ALLOWED) == {
        "core.common",
        "core.utils",
        "core.locations",
        "core.identity",
        "core.cache.embedding",
        "core.config",
        "core.activity",
        "core.client",
        # Added by model management, which gives the contract no new import.
        "core.models",
        # Added by the model runtime, which takes the same two packages.
        "core.runtime",
        # Added by user identity, whose machine-user provider reads the system.
        "core.machine_user",
        # Added by the store, the one package that may import lancedb and pyarrow.
        "core.store_lancedb",
    }
    # And the real tree, the contract modules included, follows the table.
    assert _contract_modules()
    test_real_source_tree_follows_table_and_has_no_module_cycle()


def test_contract_error_follows_the_contract_module_restrictions() -> None:
    module = f"{COMMON}.contract_error"
    source, is_package = _contract_modules()[module]
    assert violations(module, source, is_package) == []
    assert contract_violations(source) == []
    assert contract_violations("from json import load, dump") != []


def test_core_client_follows_its_row_of_the_import_table() -> None:
    client = {
        module: loaded
        for module, loaded in _source_modules().items()
        if _within(module, f"{ROOT}.core.client")
    }
    assert {m.rsplit(".", 1)[1] for m in client} >= {
        "transport",
        "retry",
        "recording",
    }
    assert ALLOWED["core.client"] == frozenset(
        {"core.common", "core.utils", "core.config", "core.activity"}
    )
    for module, (source, is_package) in client.items():
        assert violations(module, source, is_package) == [], module


def test_core_client_is_a_package_whose_init_holds_only_a_docstring() -> None:
    source, is_package = _source_modules()[f"{ROOT}.core.client"]
    assert is_package
    assert _only_docstring(source)
    assert "core.client" not in NAMESPACES


HTTPX_TRANSPORT = f"{ROOT}.core.client.httpx_transport"
HTTPX_FETCHER = f"{ROOT}.core.models.httpx_fetcher"
# What reaches the network, besides the model runtime and the store.
NETWORK_LIBRARIES = (
    "httpx",
    "http",
    "urllib",
    "socket",
    "ssl",
    "requests",
    "aiohttp",
    "urllib3",
    "websockets",
)


def test_only_the_transport_and_the_fetcher_modules_import_httpx() -> None:
    importing = sorted(
        module
        for module, (source, _) in _source_modules().items()
        if _imports(source, "httpx")
    )
    assert importing == [HTTPX_TRANSPORT, HTTPX_FETCHER], importing
    # A module that did would be named, whatever the form of its import.
    for source in ("import httpx", "from httpx import Client", "import httpx.x as h"):
        assert _imports(source, "httpx"), source
    # What is allowed: the name only resembles it, or is a comment or text.
    for source in ("import httpx2", "# import httpx", 'text = "import httpx"'):
        assert not _imports(source, "httpx")


# What the modules of core.client other than the transport may import from outside
# the project: values, time and text, nothing that reaches a network or a file.
CLIENT_EXTERNAL_IMPORTS = frozenset(
    {"collections", "dataclasses", "enum", "json", "math", "time", "typing"}
)


def external_imports(source: str) -> set[str]:
    """The top-level names of what `source` imports from outside the project."""
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and not node.level:
            names = [node.module or ""]
        else:
            continue
        found |= {n.split(".")[0] for n in names if not _within(n, ROOT)}
    return found


def test_no_other_core_client_module_imports_a_backend_or_network_library() -> None:
    client = {
        module: source
        for module, (source, _) in _source_modules().items()
        if _within(module, f"{ROOT}.core.client") and module != HTTPX_TRANSPORT
    }
    assert client
    # Only what is listed may be imported, so no library that is not named here
    # (ftplib, smtplib, socketserver, asyncio) gets in either.
    unlisted = [
        f"{module} imports {name}"
        for module, source in client.items()
        for name in sorted(external_imports(source) - CLIENT_EXTERNAL_IMPORTS)
    ]
    assert unlisted == []
    # The named backend and network libraries are not in the list, so are refused.
    more = ("ftplib", "smtplib", "socketserver", "asyncio")
    named = {*BACKEND_LIBRARIES, *NETWORK_LIBRARIES, *more}
    assert not named & CLIENT_EXTERNAL_IMPORTS
    for library in sorted(named):
        assert external_imports(f"import {library}") - CLIENT_EXTERNAL_IMPORTS
        assert external_imports(f"from {library}.x import y") - CLIENT_EXTERNAL_IMPORTS
    assert not external_imports("from agent_pfc.core.common import failures")
    # The one module that may import them is the transport, and only httpx.
    transport = _source_modules()[HTTPX_TRANSPORT][0]
    for library in (*BACKEND_LIBRARIES, *NETWORK_LIBRARIES):
        assert _imports(transport, library) is (library == "httpx"), library


def test_no_core_module_imports_a_runtime_or_store_library_with_httpx() -> None:
    assert HTTPX_TRANSPORT in _source_modules()
    test_no_module_of_the_core_imports_a_model_runtime_or_store_library()


def test_the_contract_module_rules_still_hold_for_contract_error() -> None:
    test_contract_error_follows_the_contract_module_restrictions()
    names = {m.rsplit(".", 1)[1] for m in _contract_modules()}
    assert "contract_error" in names


def test_the_earlier_stories_suite_still_passes_with_the_client_modules() -> None:
    # The client adds modules to core.client, a package the table already had, and
    # no row: every rule the earlier stories set keeps holding for them.
    assert ALLOWED["core.client"] == frozenset(
        {"core.common", "core.utils", "core.config", "core.activity"}
    )
    assert not [key for key in ALLOWED if key.startswith("core.client.")]
    test_the_earlier_stories_suite_still_passes_with_the_contract_modules()
    test_core_client_follows_its_row_of_the_import_table()
    test_core_client_is_a_package_whose_init_holds_only_a_docstring()


def test_only_the_packaged_manifest_module_may_import_package_resources() -> None:
    reader = f"{ROOT}.core.models.packaged"
    source = "from importlib.resources import files"
    assert violations(reader, source) == []
    assert violations(f"{ROOT}.core.models.manifest", source)
    for other in ("import importlib", "from importlib import import_module"):
        assert violations(reader, other), other


def test_the_models_package_depends_on_common_and_utils_only() -> None:
    package = f"{ROOT}.core.models"
    assert ALLOWED["core.models"] == {"core.common", "core.utils"}
    modules = {
        module: found
        for module, found in _source_modules().items()
        if _within(module, package)
    }
    assert HTTPX_FETCHER in modules
    for module, (source, is_package) in modules.items():
        assert violations(module, source, is_package) == [], module
    # Every other package of the project is refused.
    for other in ALLOWED.keys() - {"core.models", "core.common", "core.utils"}:
        assert violations(f"{package}.store", f"import {ROOT}.{other}"), other


def test_the_runtime_package_depends_on_common_and_utils_only() -> None:
    package = f"{ROOT}.core.runtime"
    assert ALLOWED["core.runtime"] == {"core.common", "core.utils"}
    modules = {
        module: found
        for module, found in _source_modules().items()
        if _within(module, package)
    }
    assert {LLAMA_EMBEDDER, LLAMA_INFERENCE} <= modules.keys()
    for module, (source, is_package) in modules.items():
        assert violations(module, source, is_package) == [], module
    # Every other package of the project is refused.
    for other in ALLOWED.keys() - {"core.runtime", "core.common", "core.utils"}:
        assert violations(f"{package}.factory", f"import {ROOT}.{other}"), other


def test_only_the_backend_modules_import_llama_cpp() -> None:
    importing = sorted(
        module
        for module, (source, _) in _source_modules().items()
        if _imports(source, "llama_cpp")
    )
    assert importing == sorted(LLAMA_BACKENDS), importing
    # A module that did would be named, whatever the form of its import.
    for source in ("import llama_cpp", "from llama_cpp import Llama"):
        assert _imports(source, "llama_cpp"), source
    for source in ("import llama_cpp2", "# import llama_cpp", 'x = "import llama_cpp"'):
        assert not _imports(source, "llama_cpp")
