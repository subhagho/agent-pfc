"""Which module paths apply to a set of paths."""

from typing import Any

import pytest
from failure_checks import assert_invalid

from agent_pfc.core.identity.modules import modules_containing
from agent_pfc.core.utils.validation import require_relative_path


def test_parents_and_the_path_itself_are_listed_shallowest_first() -> None:
    assert modules_containing(["a/b/c.py"]) == ("a", "a/b", "a/b/c.py")
    assert modules_containing(["top"]) == ("top",)


def test_a_nested_path_lists_no_sibling_or_child() -> None:
    assert modules_containing(["src/core"]) == ("src", "src/core")


def test_repeats_are_listed_once_in_order_of_first_appearance() -> None:
    paths = ["a/b/c", "d", "a/e", "a/b", "d"]
    assert modules_containing(paths) == ("a", "a/b", "a/b/c", "d", "a/e")


def test_the_project_folder_and_no_paths_list_nothing() -> None:
    assert modules_containing([]) == ()
    assert modules_containing([""]) == ()
    assert modules_containing(("", "a")) == ("a",)


@pytest.mark.parametrize(
    ("path", "listed"),
    [
        ("a/b\\c/d", ("a",)),
        ("a\\b", ()),
        ("c:/d", ()),
        ("c:", ()),
        # Only a leading drive letter is refused.
        ("a/c:/d", ("a", "a/c:", "a/c:/d")),
        # A blank first name is no module, so nothing below it is listed.
        (" /d", ()),
        ("a/b\0/d", ("a",)),
        ("a/\udcff", ("a",)),
    ],
)
def test_unrepresentable_names_are_left_out_with_all_below_them(
    path: str, listed: tuple[str, ...]
) -> None:
    found = modules_containing([path, "z/y"])
    assert found == (*listed, "z", "z/y")
    for module in found:
        assert require_relative_path("modules", module) == module


@pytest.mark.parametrize(
    "paths",
    [
        ["/"],
        ["/a"],
        ["a/"],
        ["a//b"],
        ["."],
        ["a/./b"],
        [".."],
        ["a/.."],
        # Refused even after a good path, and below an unrepresentable name.
        ["a", "b/../c"],
        ["a\\b/.."],
        [None],
        [7],
        "a/b",
    ],
)
def test_malformed_paths_are_rejected_naming_the_argument(paths: Any) -> None:
    assert_invalid("relative_paths", lambda: modules_containing(paths))
