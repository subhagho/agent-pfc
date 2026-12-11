"""Canonical paths, against a real file system."""

import os
from pathlib import Path
from typing import Any

import pytest
from failure_checks import assert_invalid

from agent_pfc.core.common.entries import ProjectId
from agent_pfc.core.common.projects import Registration
from agent_pfc.core.identity.paths import canonical_path
from agent_pfc.core.identity.rules import locate, register


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """A folder holding Repo/Src/Main.py, under a path with no links."""
    root = Path(os.path.realpath(tmp_path))
    (root / "Repo" / "Src").mkdir(parents=True)
    (root / "Repo" / "Src" / "Main.py").write_text("")
    return root


def ignores_case(root: Path) -> bool:
    return (root / "rEPO").exists()


def link(at: Path, target: Path) -> None:
    try:
        at.symlink_to(target, target_is_directory=target.is_dir())
    except OSError:
        pytest.skip("this account cannot create links")


def test_a_stored_spelling_is_returned_unchanged(root: Path) -> None:
    for path in (root, root / "Repo", root / "Repo" / "Src" / "Main.py"):
        assert canonical_path(str(path)) == str(path)
    assert canonical_path(root.anchor) == root.anchor


def test_trailing_separators_and_dots_are_dropped(root: Path) -> None:
    repo = str(root / "Repo")
    assert canonical_path(repo + os.sep) == repo
    assert canonical_path(repo + os.sep + os.sep) == repo
    assert canonical_path(os.sep.join((repo, ".", "Src", ""))) == str(
        root / "Repo" / "Src"
    )


def test_links_are_resolved(root: Path) -> None:
    link(root / "short", root / "Repo" / "Src")
    link(root / "chain", root / "short")
    for name in ("short", "chain"):
        found = canonical_path(str(root / name / "Main.py"))
        assert found == str(root / "Repo" / "Src" / "Main.py")


@pytest.mark.parametrize("removes_dot_dot_first", [False, True])
def test_dot_dot_after_a_link_applies_to_its_target(
    root: Path, monkeypatch: pytest.MonkeyPatch, removes_dot_dot_first: bool
) -> None:
    if removes_dot_dot_first:
        # As realpath does on Windows.
        realpath = os.path.realpath
        monkeypatch.setattr(
            os.path, "realpath", lambda path: realpath(os.path.normpath(path))
        )
    (root / "other").mkdir()
    link(root / "other" / "short", root / "Repo" / "Src")
    path = os.sep.join((str(root), "other", "short", ".."))
    assert canonical_path(path) == str(root / "Repo")
    # Twice over, and then down again.
    path = os.sep.join((str(root), "other", "short", "..", "..", "other"))
    assert canonical_path(path) == str(root / "other")
    assert canonical_path(root.anchor + "..") == root.anchor


def test_missing_parts_are_kept_as_written(root: Path) -> None:
    missing = root / "Repo" / "Gone" / "deeper.TXT"
    assert canonical_path(str(missing)) == str(missing)
    # Below a file nothing exists either.
    below = root / "Repo" / "Src" / "Main.py" / "x"
    assert canonical_path(str(below)) == str(below)
    link(root / "short", root / "Repo")
    found = canonical_path(str(root / "short" / "Gone"))
    assert found == str(root / "Repo" / "Gone")


def test_a_link_to_nothing_gives_its_target(root: Path) -> None:
    link(root / "dangling", root / "nowhere")
    assert canonical_path(str(root / "dangling")) == str(root / "nowhere")


@pytest.mark.parametrize(
    "path", ["", " ", ".", "Repo", "../Repo", "/a\0b", "/a\udcff", None, 7]
)
def test_relative_and_unusable_input_is_refused(path: Any) -> None:
    assert_invalid("path", lambda: canonical_path(path))


def test_a_result_that_is_not_usable_text_is_refused(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # As for a link to a name that UTF-8 cannot encode.
    unusable = str(root / "a\udcff")
    monkeypatch.setattr(os.path, "realpath", lambda path: unusable)
    assert_invalid("path", lambda: canonical_path(str(root)))


def test_another_case_returns_the_stored_names_where_case_is_ignored(
    root: Path,
) -> None:
    if not ignores_case(root):
        pytest.skip("this volume tells cases apart")
    stored = root / "Repo" / "Src" / "Main.py"
    spelled = str(root / "rEPO" / "SRC" / "main.PY")
    assert canonical_path(spelled) == str(stored)
    # Missing parts keep their case below the corrected ones.
    found = canonical_path(str(root / "REPO" / "Gone" / "X"))
    assert found == str(root / "Repo" / "Gone" / "X")
    link(root / "short", root / "repo" / "src")
    assert canonical_path(str(root / "SHORT")) == str(root / "Repo" / "Src")


def test_differently_cased_folders_stay_distinct_where_case_matters(
    root: Path,
) -> None:
    if ignores_case(root):
        pytest.skip("this volume ignores case")
    (root / "repo").mkdir()
    for name in ("Repo", "repo", "REPO"):
        assert canonical_path(str(root / name)) == str(root / name)


def test_an_exact_name_is_kept_among_names_differing_only_in_case(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A folder as a volume that tells cases apart lists it, on any volume.
    names = ["REPO", "Repo", "repo"]
    listdir, lstat = os.listdir, os.lstat
    spellings = {str(root / name) for name in names}
    monkeypatch.setattr(
        os, "listdir", lambda path: names if path == str(root) else listdir(path)
    )
    monkeypatch.setattr(
        os,
        "lstat",
        lambda path, **kwargs: lstat(
            str(root / "Repo") if path in spellings else path, **kwargs
        ),
    )
    for name in names:
        assert canonical_path(str(root / name)) == str(root / name)


@pytest.mark.skipif(os.name != "nt", reason="only Windows has drive letters")
def test_a_drive_letter_is_returned_in_upper_case(root: Path) -> None:
    path = str(root)
    assert canonical_path(path[0].lower() + path[1:]) == path[0].upper() + path[1:]


def test_a_parent_that_cannot_be_listed_keeps_the_spelling_given(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    if not ignores_case(root):
        pytest.skip("another case finds nothing on this volume")
    listdir = os.listdir

    def refuse(path: str) -> list[str]:
        if path == str(root / "Repo"):
            raise PermissionError(path)
        return listdir(path)

    monkeypatch.setattr(os, "listdir", refuse)
    found = canonical_path(str(root / "REPO" / "SRC" / "MAIN.PY"))
    # Only the part whose parent is unlisted is left; those around it are not.
    assert found == str(root / "Repo" / "SRC" / "Main.py")


def test_a_part_that_cannot_be_examined_keeps_it_and_the_rest_as_given(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    lstat = os.lstat

    def refuse(path: str, *args: Any, **kwargs: Any) -> os.stat_result:
        if path.casefold() == str(root / "Repo" / "Src").casefold():
            raise PermissionError(path)
        return lstat(path, *args, **kwargs)

    monkeypatch.setattr(os, "lstat", refuse)
    spelled = root / "Repo" / "sRC" / "mAIN.py"
    assert canonical_path(str(spelled)) == str(spelled)


def test_an_entry_that_cannot_be_examined_is_passed_over(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    if not ignores_case(root):
        pytest.skip("another case finds nothing on this volume")
    listdir, lstat = os.listdir, os.lstat
    # An entry listed and then gone, which is tried before the stored name.
    gone = str(root / "REPo")
    refused: list[str] = []

    def list_gone(path: str) -> list[str]:
        names = listdir(path)
        return [*names, "REPo"] if path == str(root) else names

    def refuse(path: str, *args: Any, **kwargs: Any) -> os.stat_result:
        if path == gone:
            refused.append(path)
            raise FileNotFoundError(path)
        return lstat(path, *args, **kwargs)

    monkeypatch.setattr(os, "listdir", list_gone)
    monkeypatch.setattr(os, "lstat", refuse)
    assert canonical_path(str(root / "REPO")) == str(root / "Repo")
    assert refused == [gone]


def test_a_link_that_cannot_be_read_leaves_the_path_as_given(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    link(root / "short", root / "Repo")

    def refuse(path: str, *args: Any, **kwargs: Any) -> str:
        raise PermissionError(path)

    monkeypatch.setattr(os, "readlink", refuse)
    path = os.sep.join((str(root), "short", "..", "Repo"))
    # The '..' stays: without the link's target its meaning is unknown.
    assert canonical_path(path) == path


def test_too_long_a_chain_of_links_is_refused(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # How realpath fails on a chain of about a thousand links.
    def recurse(path: str) -> str:
        raise RecursionError

    monkeypatch.setattr(os.path, "realpath", recurse)
    assert_invalid("path", lambda: canonical_path(str(root)))


def test_a_session_path_and_a_query_path_locate_the_same_project(
    root: Path,
) -> None:
    link(root / "short", root / "Repo")
    registered = Registration(path=canonical_path(str(root / "short") + os.sep))
    known = [register([], registered, ProjectId("one")).project]
    spellings = [
        str(root / "Repo" / "Src"),
        str(root / "short" / "Src"),
        os.sep.join((str(root), "short", "Src", "..", "Src", "")),
    ]
    if ignores_case(root):
        spellings.append(str(root / "REPO" / "src"))
    for spelled in spellings:
        found = locate(known, canonical_path(spelled))
        assert (found.project, found.relative_path) == (ProjectId("one"), "Src")


def test_the_parent_listing_is_read_once_while_unchanged_and_again_after_a_rename(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = root / "Repo" / "Src"
    (folder / "Other.py").write_text("")
    listdir = os.listdir
    listed: list[str] = []

    def counted(path: str) -> list[str]:
        listed.append(path)
        return listdir(path)

    monkeypatch.setattr(os, "listdir", counted)
    for name in ("Main.py", "Other.py", "Main.py"):
        assert canonical_path(str(folder / name)) == str(folder / name)
    assert listed.count(str(folder)) == 1

    (folder / "Other.py").rename(folder / "Renamed.py")
    # A coarse clock could give the folder the time it had.
    changed = os.stat(folder).st_mtime_ns + 1_000_000_000
    os.utime(folder, ns=(changed, changed))
    renamed = str(folder / "Renamed.py")
    assert canonical_path(renamed) == renamed
    assert listed.count(str(folder)) == 2
