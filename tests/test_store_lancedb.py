"""The LanceDB store, on disk."""

import os
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import lancedb  # type: ignore[import-untyped,unused-ignore]
import pytest
from failure_checks import assert_invalid
from test_entries import PROJECT, SOURCE, make

from agent_pfc.core.common.checkpoints import Checkpoint
from agent_pfc.core.common.entries import Entry, Reach, Scope, ScopeKey, Source
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.projects import Eligibility, Project, Registration
from agent_pfc.core.common.store_mode import StoreMode, StoreSettings
from agent_pfc.core.common.users import UserId
from agent_pfc.core.store_lancedb import tables
from agent_pfc.core.store_lancedb.records import (
    checkpoint_row,
    entry_row,
    project_row,
)
from agent_pfc.core.store_lancedb.store import LanceStore, open_store

SETTINGS = StoreSettings(mode=StoreMode.LOCAL)
SEES = Eligibility(project=PROJECT, modules=())
RETIRED_AT = "2026-11-27T10:00:00Z"
DIMENSION = 4


def folder_state(folder: Path) -> list[tuple[str, int, int]]:
    """Every file and folder under `folder` with its size and time of change."""
    found = []
    for root, names, files in os.walk(folder):
        for name in sorted([*names, *files]):
            path = Path(root) / name
            stat = path.stat()
            relative = str(path.relative_to(folder))
            found.append((relative, stat.st_size, stat.st_mtime_ns))
    return sorted(found)


def seed(
    folder: Path,
    entries: Sequence[Entry],
    *,
    written_by: str = "w",
    retired_by: str = "r",
) -> None:
    """Put entries straight into the entries table, as a store with entries has them."""
    database = lancedb.connect(str(folder))
    if tables.ENTRIES not in database.list_tables().tables:
        database.create_table(
            tables.ENTRIES, schema=tables.entries_schema(DIMENSION, "float32")
        )
    rows = [
        {
            **entry_row(
                entry,
                written_by=written_by,
                retired_by=retired_by if entry.status.value == "retired" else None,
            ),
            "vector": [0.5] * DIMENSION,
        }
        for entry in entries
    ]
    database.open_table(tables.ENTRIES).add(rows)


def in_scope(entry_id: str, key: ScopeKey, speaker: str = "sam") -> Entry:
    source = Source(**(SOURCE | {"stated_by": UserId(speaker)}))
    return make(
        id=entry_id,
        scope=Scope(key=key, reason="For the store."),
        sources=(source,),
    )


PROJECT_KEY = ScopeKey(reach=Reach.PROJECT, project=PROJECT)


def test_open_store_creates_format_1_in_an_empty_folder_and_refuses_an_unknown_format(  # noqa: E501
    tmp_path: Path,
) -> None:
    folder = tmp_path / "not-there-yet"
    store = open_store(str(folder), SETTINGS)
    assert isinstance(store, LanceStore)
    database = lancedb.connect(str(folder))
    # The tables a store has from the start; the entries and terms tables come
    # with the first entry, which fixes the size of their vectors.
    assert set(database.list_tables().tables) == {
        tables.HISTORY,
        tables.CHECKPOINTS,
        tables.PROJECTS,
        tables.STORE_META,
    }
    meta = database.open_table(tables.STORE_META).to_arrow().to_pylist()
    assert meta == [{"key": "format", "value": "1"}]
    assert store.active_entries(SEES) == ()
    assert store.projects() == ()

    # Opened again, it is the same store, with its format written once.
    open_store(str(folder), SETTINGS)
    assert len(database.open_table(tables.STORE_META).to_arrow().to_pylist()) == 1

    # An empty folder that exists becomes a store as well.
    empty = tmp_path / "empty"
    empty.mkdir()
    open_store(str(empty), SETTINGS)
    assert tables.STORE_META in lancedb.connect(str(empty)).list_tables().tables

    # A format this store does not know is refused, and nothing changes.
    meta_table = database.open_table(tables.STORE_META)
    meta_table.delete("key = 'format'")
    meta_table.add([{"key": "format", "value": "2"}])
    before = folder_state(folder)
    with pytest.raises(Failure) as raised:
        open_store(str(folder), SETTINGS)
    assert raised.value.kind is FailureKind.BACKEND_FAILED
    assert raised.value.message.startswith("store_meta.format ")
    assert folder_state(folder) == before


def test_open_store_completes_a_folder_that_was_left_part_made(tmp_path: Path) -> None:
    folder = tmp_path / "store"
    open_store(str(folder), SETTINGS)
    database = lancedb.connect(str(folder))
    # A crash after the tables were made and before the format was written.
    database.open_table(tables.STORE_META).delete("key = 'format'")
    database.drop_table(tables.PROJECTS)
    store = open_store(str(folder), SETTINGS)
    assert store.projects() == ()
    meta = database.open_table(tables.STORE_META).to_arrow().to_pylist()
    assert meta == [{"key": "format", "value": "1"}]


def test_entry_returns_none_alike_for_a_missing_id_and_a_hidden_entry(
    tmp_path: Path,
) -> None:
    store = open_store(str(tmp_path), SETTINGS)
    key = ScopeKey(reach=Reach.PROJECT, project=PROJECT, user=UserId("Alice"))
    mine = in_scope("e-1", key)
    shared = in_scope("e-2", PROJECT_KEY)
    seed(tmp_path, [mine, shared])
    alice = replace(SEES, user=UserId("ALICE"))
    assert store.entry("e-1", alice) == mine
    assert store.entry("e-2", SEES) == shared
    # Nobody, or another user, sees it: the same answer as for an id never stored.
    assert store.entry("e-1", SEES) is None
    assert store.entry("e-1", replace(SEES, user=UserId("bob"))) is None
    assert store.entry("e-3", alice) is None
    # Another project's entry is hidden in the same way.
    other = Eligibility(project=type(PROJECT)("p-2"), modules=())
    assert store.entry("e-2", other) is None
    # An id no entry could have is refused, as the identifier rule says.
    assert_invalid("ids", lambda: store.entry("a/b", SEES))


def test_entry_returns_a_retired_entry_with_its_retirement(tmp_path: Path) -> None:
    store = open_store(str(tmp_path), SETTINGS)
    retired = in_scope("e-1", PROJECT_KEY).with_retirement(RETIRED_AT, "e-2")
    seed(tmp_path, [retired])
    found = store.entry("e-1", SEES)
    assert found == retired
    assert found is not None
    assert (found.retired_at, found.replaced_by) == (RETIRED_AT, "e-2")
    assert store.active_entries(SEES) == ()


def test_active_entries_are_in_id_text_order(tmp_path: Path) -> None:
    store = open_store(str(tmp_path), SETTINGS)
    ids = ["e-10", "e-9", "e-2", "E-1", "e-1", "e-100"]
    entries = [in_scope(entry_id, PROJECT_KEY) for entry_id in ids]
    bobs = ScopeKey(reach=Reach.PROJECT, project=PROJECT, user=UserId("bob"))
    hidden = in_scope("e-0", bobs)
    retired = in_scope("e-5", PROJECT_KEY).with_retirement(RETIRED_AT)
    seed(tmp_path, [*entries, hidden, retired])
    found = store.active_entries(SEES)
    # Text order: capitals first, and 'e-10' before 'e-2'.
    assert [entry.id for entry in found] == sorted(ids)
    assert [entry.id for entry in found] == [
        "E-1", "e-1", "e-10", "e-100", "e-2", "e-9",
    ]
    bob = store.active_entries(replace(SEES, user=UserId("Bob")))
    assert [entry.id for entry in bob] == [
        "E-1", "e-0", "e-1", "e-10", "e-100", "e-2", "e-9",
    ]


def test_a_read_does_not_take_the_write_lock(tmp_path: Path) -> None:
    store = open_store(str(tmp_path), SETTINGS)
    seed(tmp_path, [in_scope("e-1", PROJECT_KEY)])
    database = lancedb.connect(str(tmp_path))
    checkpoint = Checkpoint(
        agent="claude",
        session_id="s-1",
        file="/logs/s.jsonl",
        position=1,
        last_message_id="m-1",
        last_message_at="2026-11-26T09:30:00Z",
    )
    database.open_table(tables.CHECKPOINTS).add([checkpoint_row(checkpoint)])
    project = Project(
        id=PROJECT, registrations=(Registration(path="/work/p"),), active=True
    )
    database.open_table(tables.PROJECTS).add([project_row(project)])
    # The lock is not re-entrant: a read that asked for it from the thread that
    # holds it would fail at once.
    with store._lock.hold(60):
        assert store.entry("e-1", SEES) is not None
        assert [e.id for e in store.active_entries(SEES)] == ["e-1"]
        assert store.checkpoint("claude", "s-1") == checkpoint
        assert store.checkpoint("claude", "s-2") is None
        assert store.projects() == (project,)


def test_library_and_record_errors_become_backend_failed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = open_store(str(tmp_path), SETTINGS)
    seed(tmp_path, [in_scope("e-1", PROJECT_KEY)])
    cause = RuntimeError("the library failed")

    def broken(name: str) -> Any:
        raise cause

    monkeypatch.setattr(store._database, "open_table", broken)
    with pytest.raises(Failure) as raised:
        store.entry("e-1", SEES)
    assert raised.value.kind is FailureKind.BACKEND_FAILED
    assert raised.value.__cause__ is cause
    monkeypatch.undo()

    # A record that does not decode is a failure naming its column, with no text.
    database = lancedb.connect(str(tmp_path))
    row = entry_row(in_scope("e-9", PROJECT_KEY), written_by="w", retired_by=None)
    bad = {**row, "entry_json": "not json secret-text", "vector": [0.5] * DIMENSION}
    database.open_table(tables.ENTRIES).add([bad])
    with pytest.raises(Failure) as raised:
        store.entry("e-9", SEES)
    assert raised.value.kind is FailureKind.BACKEND_FAILED
    assert raised.value.message.startswith("entry_json ")
    assert "secret-text" not in raised.value.message


def test_the_write_lock_waits_as_long_as_the_settings_say(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = StoreSettings(mode=StoreMode.LOCAL, write_wait_seconds=7)
    store = open_store(str(tmp_path), settings)
    asked: list[float] = []
    real = store._lock.hold

    def spy(timeout_seconds: float) -> Any:
        asked.append(timeout_seconds)
        return real(timeout_seconds)

    monkeypatch.setattr(store._lock, "hold", spy)
    with store._writing():
        assert store.active_entries(SEES) == ()
    assert asked == [7]
    assert store._lock.waiting == 0


def test_every_table_is_found_when_the_library_lists_them_in_pages(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / "store"
    open_store(str(folder), SETTINGS)
    database = lancedb.connect(str(folder))
    real = type(database).list_tables

    def one_name_a_page(
        self: Any, *args: Any, page_token: str | None = None, **kwargs: Any
    ) -> Any:
        everything = sorted(real(self).tables)
        start = 0 if page_token is None else everything.index(page_token) + 1
        names = everything[start : start + 1]
        last = start + 1 >= len(everything)
        return SimpleNamespace(tables=names, page_token=None if last else names[-1])

    monkeypatch.setattr(type(database), "list_tables", one_name_a_page)
    # The store_meta table is not on the first page: an unknown format in it must
    # still be refused, and nothing may be made before that.
    meta = database.open_table(tables.STORE_META)
    meta.delete("key = 'format'")
    meta.add([{"key": "format", "value": "2"}])
    before = folder_state(folder)
    with pytest.raises(Failure) as raised:
        open_store(str(folder), SETTINGS)
    assert raised.value.message.startswith("store_meta.format ")
    assert folder_state(folder) == before


NAMES = ["file:/store", "s3://bucket/store", "plain", "~no-such-user-here/store"]


@pytest.mark.parametrize("name", NAMES)
def test_the_directory_is_always_a_folder_of_this_machine_named_as_given(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    monkeypatch.chdir(tmp_path)
    open_store(name, SETTINGS)
    # The folder is under the working folder, with the name as given, and nothing
    # was made at the place the text would mean as a URI.
    assert (tmp_path / name / f"{tables.STORE_META}.lance").is_dir()
    assert not Path("/store").exists()
    # Only the first part of the name is a folder of the working folder.
    top = name.split("/")[0]
    assert sorted(path.name for path in tmp_path.iterdir()) == [top]
