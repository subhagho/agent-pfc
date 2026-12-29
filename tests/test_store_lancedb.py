"""The LanceDB store, on disk."""

import itertools
import os
import threading
from collections.abc import Callable, Sequence
from dataclasses import replace
from pathlib import Path, PureWindowsPath
from types import SimpleNamespace
from typing import Any

import lancedb  # type: ignore[import-untyped,unused-ignore]
import pytest
from failure_checks import assert_invalid
from fake_embedder import FakeEmbedder
from test_change_rules import OTHER_IDENTITY, addition, change, checkpoint
from test_store_keys import test_visibility_filter_equals_includes_on_the_real_table
from test_write_lock import Clock, wait_for_waiting
from test_entries import PROJECT, SOURCE, make

from agent_pfc.core.common.change_rules import change_key
from agent_pfc.core.common.checkpoints import Checkpoint
from agent_pfc.core.common.entries import (
    Entry,
    Reach,
    Retirement,
    Scope,
    ScopeKey,
    Source,
)
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.projects import Eligibility, Project, Registration
from agent_pfc.core.common.storage import ChangeStatus, StoredVector, Term
from agent_pfc.core.common.store_mode import StoreMode, StoreSettings
from agent_pfc.core.common.users import UserId
from agent_pfc.core.store_lancedb import tables, writes
from agent_pfc.core.store_lancedb.records import (
    checkpoint_row,
    decode_entry,
    decode_pin,
    decode_term,
    entry_row,
    project_row,
)
from agent_pfc.core.store_lancedb.keys import exact_key, safe_key
from agent_pfc.core.store_lancedb.store import (
    LanceStore,
    _is_network_share,
    open_store,
)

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
    vector: list[float] | None = None,
    null_vector: bool = False,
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
            "vector": None if null_vector else vector or [0.5] * DIMENSION,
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


PROJECT_RECORD = Project(
    id=PROJECT, registrations=(Registration(path="/work/p"),), active=True
)

# The write methods of the store: every story that adds one adds a row, and the
# test below holds each to the write lock.
WRITE_METHODS: dict[str, Callable[[LanceStore, int], object]] = {
    "apply": lambda store, n: store.apply(
        change(addition(f"e-w{n}"), start=n or None, end=n + 1)
    ),
    "save_project": lambda store, n: store.save_project(
        replace(PROJECT_RECORD, active=n % 2 == 0)
    ),
}
READ_METHODS = {"checkpoint", "entry", "active_entries", "projects"}


def with_terms(entry_id: str, *texts: str) -> Any:
    """An addition of an entry with related terms embedded as the entry is."""
    embedder = FakeEmbedder()
    base = addition(entry_id)
    terms = tuple(
        Term(
            text=text,
            vector=StoredVector(
                fingerprint=embedder.fingerprint, values=embedder.encode([text])[0]
            ),
        )
        for text in texts
    )
    return replace(base, terms=terms)


def table_rows(folder: Path, name: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = (
        lancedb.connect(str(folder)).open_table(name).to_arrow().to_pylist()
    )
    return sorted(rows, key=lambda row: str(row.get("id") or row.get("entry_id")))


def version_of(folder: Path, name: str) -> int:
    version: int = lancedb.connect(str(folder)).open_table(name).version
    return version


def test_apply_then_entry_finds_the_new_entry(tmp_path: Path) -> None:
    store = open_store(str(tmp_path), SETTINGS)
    first = with_terms("e-1", "Caching", "caching")
    given = change(first, addition("e-2"))
    result = store.apply(given)
    assert result.status is ChangeStatus.APPLIED
    assert result.checkpoint == checkpoint(2)
    assert store.checkpoint("claude", "s-1") == checkpoint(2)
    assert store.entry("e-1", SEES) == first.entry
    assert [e.id for e in store.active_entries(SEES)] == ["e-1", "e-2"]
    key = change_key(checkpoint(2))
    entries = table_rows(tmp_path, tables.ENTRIES)
    assert [(row["id"], row["written_by"], row["retired_by"]) for row in entries] == [
        ("e-1", key, None),
        ("e-2", key, None),
    ]
    assert entries[0]["vector"] == pytest.approx(first.vector.values.tolist())
    # Terms differing only in case have two rows, each with its own vector.
    terms = table_rows(tmp_path, tables.TERMS)
    assert [(row["entry_id"], row["term_key"]) for row in terms] == [
        ("e-1", exact_key("Caching")),
        ("e-1", exact_key("caching")),
    ]
    assert [decode_term(row["term_json"]) for row in terms] == ["Caching", "caching"]
    assert terms[1]["vector"] == pytest.approx(first.terms[1].vector.values.tolist())
    # The identity is pinned with the first additions.
    meta = {row["key"]: row["value"] for row in table_rows_by_key(tmp_path)}
    assert decode_pin(meta["pin"]) == first.fingerprint
    assert meta["format"] == "1"
    # A second change, of the same identity, adds to the same tables.
    third = addition("e-3")
    store.apply(change(third, start=2, end=3))
    assert [e.id for e in store.active_entries(SEES)] == ["e-1", "e-2", "e-3"]


def table_rows_by_key(folder: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = (
        lancedb.connect(str(folder))
        .open_table(tables.STORE_META)
        .to_arrow()
        .to_pylist()
    )
    return rows


def test_a_refused_change_writes_nothing(tmp_path: Path) -> None:
    server = open_store(str(tmp_path / "server"), StoreSettings(mode=StoreMode.SERVER))
    personal = ScopeKey(reach=Reach.PROJECT, project=PROJECT, user=UserId("Alice"))
    refused_first = change(
        replace(addition("e-p"), entry=in_scope("e-p", personal))
    )
    before = folder_state(tmp_path / "server")
    assert_invalid("entry.scope", lambda: server.apply(refused_first))
    assert folder_state(tmp_path / "server") == before
    assert server.checkpoint("claude", "s-1") is None

    store = open_store(str(tmp_path / "local"), SETTINGS)
    store.apply(change(addition("e-1")))
    folder = tmp_path / "local"
    before = folder_state(folder)
    refusals = {
        "id used by another change": change(
            addition("e-9"), addition("e-1"), start=2, end=3
        ),
        "retiring an entry that is not stored": change(
            retirements=(Retirement(entry_id="missing", retired_at=RETIRED_AT),),
            start=2,
            end=3,
        ),
        "an identity other than the pinned one": change(
            replace(
                addition("e-8"),
                vector=StoredVector(
                    fingerprint=OTHER_IDENTITY,
                    values=FakeEmbedder().encode(["e-8"])[0],
                ),
            ),
            start=2,
            end=3,
        ),
    }
    for name, refused in refusals.items():
        with pytest.raises(Failure) as raised:
            store.apply(refused)
        assert raised.value.kind is FailureKind.INVALID_INPUT, name
        assert folder_state(folder) == before, name
        assert store.checkpoint("claude", "s-1") == checkpoint(2), name
    assert [e.id for e in store.active_entries(SEES)] == ["e-1"]


def test_retirement_changes_only_the_retirement_fields_on_disk(
    tmp_path: Path,
) -> None:
    store = open_store(str(tmp_path), SETTINGS)
    kept = with_terms("e-1", "caching")
    store.apply(change(kept, addition("e-2")))
    before = {row["id"]: row for row in table_rows(tmp_path, tables.ENTRIES)}
    terms_before = table_rows(tmp_path, tables.TERMS)
    retirement = Retirement(entry_id="e-1", retired_at=RETIRED_AT, replaced_by="e-2")
    version = version_of(tmp_path, tables.ENTRIES)
    result = store.apply(change(retirements=(retirement,), start=2, end=3))
    assert version_of(tmp_path, tables.ENTRIES) == version + 1
    assert result.status is ChangeStatus.APPLIED
    after = {row["id"]: row for row in table_rows(tmp_path, tables.ENTRIES)}
    assert after["e-2"] == before["e-2"]
    changed = {
        name for name in before["e-1"] if before["e-1"][name] != after["e-1"][name]
    }
    assert changed == {"status", "retired_by", "entry_json"}
    assert after["e-1"]["status"] == "retired"
    assert after["e-1"]["retired_by"] == change_key(checkpoint(3))
    assert after["e-1"]["written_by"] == change_key(checkpoint(2))
    # Inside the record only the retired fields differ.
    retired = decode_entry(after["e-1"]["entry_json"])
    assert retired == kept.entry.with_retirement(RETIRED_AT, "e-2")
    assert (retired.retired_at, retired.replaced_by) == (RETIRED_AT, "e-2")
    assert table_rows(tmp_path, tables.TERMS) == terms_before
    assert store.entry("e-1", SEES) == retired
    assert [e.id for e in store.active_entries(SEES)] == ["e-2"]
    # An entry added and retired by one change is stored retired.
    both = change(
        addition("e-3"),
        retirements=(Retirement(entry_id="e-3", retired_at=RETIRED_AT),),
        start=3,
        end=4,
    )
    version = version_of(tmp_path, tables.ENTRIES)
    store.apply(both)
    # Entries added and entries retired by one change are one table version.
    assert version_of(tmp_path, tables.ENTRIES) == version + 1
    found = store.entry("e-3", SEES)
    assert found is not None and found.retired_at == RETIRED_AT
    assert [e.id for e in store.active_entries(SEES)] == ["e-2"]
    # An addition and the retirement of a stored entry are one table version too,
    # so a reader sees the new entry and the old one retired, or neither.
    swap = change(
        addition("e-4"),
        retirements=(Retirement(entry_id="e-2", retired_at=RETIRED_AT),),
        start=4,
        end=5,
    )
    version = version_of(tmp_path, tables.ENTRIES)
    store.apply(swap)
    assert version_of(tmp_path, tables.ENTRIES) == version + 1
    assert [e.id for e in store.active_entries(SEES)] == ["e-4"]


def test_the_same_change_twice_is_unchanged_on_disk(tmp_path: Path) -> None:
    store = open_store(str(tmp_path), SETTINGS)
    given = change(with_terms("e-1", "caching"), addition("e-2"))
    assert store.apply(given).status is ChangeStatus.APPLIED
    before = folder_state(tmp_path)
    again = store.apply(given)
    assert (again.status, again.checkpoint) == (ChangeStatus.UNCHANGED, checkpoint(2))
    assert folder_state(tmp_path) == before
    # A change that does not start where the store is stops writing nothing.
    wrong = change(addition("e-5"), start=7, end=8)
    stale = store.apply(wrong)
    assert (stale.status, stale.checkpoint) == (
        ChangeStatus.OUT_OF_SEQUENCE,
        checkpoint(2),
    )
    assert folder_state(tmp_path) == before
    # Both are decided from the checkpoints alone: with the pin and the entries
    # unreadable, the answer is the same and nothing else is touched.
    lancedb.connect(str(tmp_path)).open_table(tables.STORE_META).update(
        where="key = 'pin'", values={"value": "not json"}
    )
    lancedb.connect(str(tmp_path)).open_table(tables.ENTRIES).update(
        where="id = 'e-1'", values={"entry_json": "not json"}
    )
    before = folder_state(tmp_path)
    assert store.apply(given).status is ChangeStatus.UNCHANGED
    assert store.apply(wrong).status is ChangeStatus.OUT_OF_SEQUENCE
    assert folder_state(tmp_path) == before
    empty = open_store(str(tmp_path / "empty"), SETTINGS)
    first = empty.apply(change(addition("e-1"), start=1, end=2))
    assert first.status is ChangeStatus.OUT_OF_SEQUENCE and first.checkpoint is None


def test_a_change_is_written_in_the_order_that_makes_it_repeatable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = open_store(str(tmp_path), SETTINGS)
    written: list[str] = []
    real = writes._merge

    def watching(database: Any, table: str, rows: Any) -> None:
        written.append(table)
        real(database, table, rows)

    monkeypatch.setattr(writes, "_merge", watching)
    store.apply(change(with_terms("e-1", "caching")))
    # The terms first, the pin with the entries, the checkpoint last.
    assert written == [
        tables.TERMS,
        tables.STORE_META,
        tables.ENTRIES,
        tables.CHECKPOINTS,
    ]
    written.clear()
    store.apply(change(addition("e-2"), start=2, end=3))
    # With no new pin there is no pin to write, and the same order otherwise.
    assert written == [tables.TERMS, tables.ENTRIES, tables.CHECKPOINTS]


def test_tables_left_by_a_change_that_never_pinned_are_made_again(
    tmp_path: Path,
) -> None:
    store = open_store(str(tmp_path), SETTINGS)
    # What a first change leaves when it fails after its tables and terms were
    # made and before it pinned: tables of another vector size, no entries.
    database = lancedb.connect(str(tmp_path))
    database.create_table(tables.ENTRIES, schema=tables.entries_schema(4, "float32"))
    database.create_table(tables.TERMS, schema=tables.terms_schema(4, "float32"))
    store.apply(change(with_terms("e-1", "caching")))
    assert [e.id for e in store.active_entries(SEES)] == ["e-1"]
    assert len(table_rows(tmp_path, tables.TERMS)) == 1
    pin = {row["key"]: row["value"] for row in table_rows_by_key(tmp_path)}["pin"]
    assert decode_pin(pin).dimension == 8


def test_save_project_replaces_the_project_of_the_same_id(tmp_path: Path) -> None:
    store = open_store(str(tmp_path), SETTINGS)
    other = Project(
        id=type(PROJECT)("p-0"),
        registrations=(Registration(path="/work/o"),),
        active=True,
    )
    store.save_project(PROJECT_RECORD)
    store.save_project(other)
    assert store.projects() == (other, PROJECT_RECORD)
    version = version_of(tmp_path, tables.PROJECTS)
    changed = replace(PROJECT_RECORD, active=False)
    store.save_project(changed)
    # One table version for the whole save, and one row for the id.
    assert version_of(tmp_path, tables.PROJECTS) == version + 1
    assert store.projects() == (other, changed)
    assert [row["active"] for row in table_rows(tmp_path, tables.PROJECTS)] == [
        True,
        False,
    ]


def test_write_methods_table_lists_apply_and_save_project(tmp_path: Path) -> None:
    assert {"apply", "save_project"} <= set(WRITE_METHODS)
    # A public method of the store is a read or a write, and a write has a row.
    public = {name for name in vars(LanceStore) if not name.startswith("_")}
    assert public == READ_METHODS | set(WRITE_METHODS)
    # Each write takes the one lock: asked from the thread that holds it, it fails
    # at once naming the writer, and writes nothing.
    store = open_store(str(tmp_path), SETTINGS)
    before = folder_state(tmp_path)
    for name, write in WRITE_METHODS.items():
        with store._lock.hold(60):
            with pytest.raises(Failure) as raised:
                write(store, 0)
        assert raised.value.kind is FailureKind.BACKEND_FAILED, name
        assert raised.value.message.startswith("store.writer"), name
        assert folder_state(tmp_path) == before, name
        write(store, 0)
        before = folder_state(tmp_path)


# --- Threads, stops and failures injected into the table calls ---------------
#
# Threads are ordered with events and the lock's own condition, never with sleeps.
# JOIN only bounds a wait that a wrong test would otherwise make last for ever.

JOIN = 10.0


class Stop:
    """A stop before the next merge into a table (any table when `table` is None).

    The write that reaches it says so (`entered`) and then waits to be let go
    (`go`), or fails at once with `error` when it has one.
    """

    def __init__(self, table: str | None = None, error: Exception | None = None):
        self.table, self.error = table, error
        self.entered = threading.Event()
        self.go = threading.Event()
        self.used = False

    def arrives(self, table: str) -> None:
        self.used = True
        self.entered.set()
        if self.error is not None:
            raise self.error
        assert self.go.wait(JOIN)


class FaultyMerge:
    def __init__(self, real: Any, table: str, database: "FaultyDatabase") -> None:
        self._real, self._table, self._database = real, table, database

    def when_matched_update_all(self, *args: Any, **kwargs: Any) -> "FaultyMerge":
        self._real = self._real.when_matched_update_all(*args, **kwargs)
        return self

    def when_not_matched_insert_all(self, *args: Any, **kwargs: Any) -> "FaultyMerge":
        self._real = self._real.when_not_matched_insert_all(*args, **kwargs)
        return self

    def execute(self, data: Any) -> Any:
        self._database.reaching(self._table)
        return self._real.execute(data)


class FaultyTable:
    def __init__(self, real: Any, name: str, database: "FaultyDatabase") -> None:
        self._real, self._name, self._database = real, name, database

    def merge_insert(self, on: Any) -> FaultyMerge:
        return FaultyMerge(self._real.merge_insert(on), self._name, self._database)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._real, name)


class FaultyDatabase:
    """The store's database, with stops and failures in front of its merges."""

    def __init__(self, real: Any) -> None:
        self._real = real
        self.stops: list[Stop] = []

    def stop(self, table: str | None = None, error: Exception | None = None) -> Stop:
        stop = Stop(table, error)
        self.stops.append(stop)
        return stop

    def reaching(self, table: str) -> None:
        for stop in self.stops:
            if not stop.used and stop.table in (None, table):
                stop.arrives(table)
                return

    def open_table(self, name: str) -> FaultyTable:
        return FaultyTable(self._real.open_table(name), name, self)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._real, name)


def faulty(store: LanceStore) -> FaultyDatabase:
    """Put the wrapper between the store and its database."""
    database = FaultyDatabase(store._database)
    store._database = database
    return database


class Call:
    """A call made on a thread of its own, with what it returned or failed with."""

    def __init__(self, action: Callable[[], Any]) -> None:
        self.result: Any = None
        self.error: BaseException | None = None
        self._action = action
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self) -> None:
        try:
            self.result = self._action()
        except BaseException as error:
            self.error = error

    def finish(self) -> Any:
        self.thread.join(JOIN)
        assert not self.thread.is_alive()
        if self.error is not None:
            raise self.error
        return self.result

    def failure(self) -> Failure:
        self.thread.join(JOIN)
        assert not self.thread.is_alive()
        assert isinstance(self.error, Failure)
        return self.error


def snapshot(folder: Path) -> dict[str, list[dict[str, Any]]]:
    """Every row of the tables a change writes, in the order of their keys."""
    state: dict[str, list[dict[str, Any]]] = {}
    for name in (tables.ENTRIES, tables.TERMS, tables.STORE_META, tables.CHECKPOINTS):
        rows = lancedb.connect(str(folder)).open_table(name).to_arrow().to_pylist()
        state[name] = sorted(rows, key=lambda row: [str(v) for v in row.values()])
    return state


def test_entry_found_after_reopen(tmp_path: Path) -> None:
    store = open_store(str(tmp_path), SETTINGS)
    first = with_terms("e-1", "caching")
    store.apply(change(first, addition("e-2")))
    store.save_project(PROJECT_RECORD)
    # Close the connection to the folder, and let go of the store.
    store._database.close()
    assert not store._database.is_open()
    del store
    # Another store on the same folder, as after a restart: all of it is there.
    reopened = open_store(str(tmp_path), SETTINGS)
    assert reopened.entry("e-1", SEES) == first.entry
    assert [e.id for e in reopened.active_entries(SEES)] == ["e-1", "e-2"]
    assert reopened.checkpoint("claude", "s-1") == checkpoint(2)
    assert reopened.projects() == (PROJECT_RECORD,)
    # The pin was kept: a change of another identity is still refused, one of the
    # same identity still goes through.
    other = replace(
        addition("e-8"),
        vector=StoredVector(
            fingerprint=OTHER_IDENTITY, values=FakeEmbedder().encode(["e-8"])[0]
        ),
    )
    assert_invalid(
        "vector.fingerprint", lambda: reopened.apply(change(other, start=2, end=3))
    )
    reopened.apply(change(addition("e-3"), start=2, end=3))
    assert [e.id for e in reopened.active_entries(SEES)] == ["e-1", "e-2", "e-3"]


FIRST = lambda: change(with_terms("e-1", "caching"), addition("e-2"))  # noqa: E731
SECOND = lambda: change(  # noqa: E731
    with_terms("e-3", "memory"),
    retirements=(Retirement(entry_id="e-1", retired_at=RETIRED_AT),),
    start=2,
    end=3,
)
POINTS = [
    ("first", tables.TERMS),
    ("first", tables.STORE_META),
    ("first", tables.ENTRIES),
    ("first", tables.CHECKPOINTS),
    ("second", tables.TERMS),
    ("second", tables.ENTRIES),
    ("second", tables.CHECKPOINTS),
]


@pytest.mark.parametrize(("which", "point"), POINTS)
def test_part_failure_then_repeat_stores_nothing_twice(
    tmp_path: Path, which: str, point: str
) -> None:
    clean = open_store(str(tmp_path / "clean"), SETTINGS)
    clean.apply(FIRST())
    if which == "second":
        clean.apply(SECOND())
    wanted = snapshot(tmp_path / "clean")

    store = open_store(str(tmp_path / "broken"), SETTINGS)
    if which == "second":
        store.apply(FIRST())
    held = store.checkpoint("claude", "s-1")
    cause = RuntimeError("the disk is full")
    faulty(store).stop(point, error=cause)
    given = SECOND() if which == "second" else FIRST()
    with pytest.raises(Failure) as raised:
        store.apply(given)
    assert raised.value.kind is FailureKind.BACKEND_FAILED
    assert raised.value.__cause__ is cause
    # The checkpoint stays where it was, and the lock is free for the next write.
    assert store.checkpoint("claude", "s-1") == held
    assert store._lock.waiting == 0

    # The same change again completes it, as if it had gone through the first time.
    result = store.apply(given)
    assert result.status is ChangeStatus.APPLIED
    assert snapshot(tmp_path / "broken") == wanted
    assert store.apply(given).status is ChangeStatus.UNCHANGED
    assert snapshot(tmp_path / "broken") == wanted


def test_reader_sees_whole_change_or_none(tmp_path: Path) -> None:
    store = open_store(str(tmp_path), SETTINGS)
    store.apply(change(addition("e-1"), addition("e-2")))
    database = faulty(store)
    before_entries = database.stop(tables.ENTRIES)
    before_checkpoint = database.stop(tables.CHECKPOINTS)
    swap = change(
        addition("e-4"),
        addition("e-5"),
        retirements=(Retirement(entry_id="e-1", retired_at=RETIRED_AT),),
        start=2,
        end=3,
    )
    writer = Call(lambda: store.apply(swap))

    def read() -> tuple[list[str], Checkpoint | None]:
        reader = Call(
            lambda: (
                [e.id for e in store.active_entries(SEES)],
                store.checkpoint("claude", "s-1"),
            )
        )
        return reader.finish()  # type: ignore[no-any-return]

    # Before the entries are merged: none of the change.
    assert before_entries.entered.wait(JOIN)
    assert read() == (["e-1", "e-2"], checkpoint(2))
    before_entries.go.set()
    # After them, before the checkpoint: all of the change, the retirement too.
    assert before_checkpoint.entered.wait(JOIN)
    assert read() == (["e-2", "e-4", "e-5"], checkpoint(2))
    before_checkpoint.go.set()
    assert writer.finish().status is ChangeStatus.APPLIED
    assert read() == (["e-2", "e-4", "e-5"], checkpoint(3))


@pytest.mark.parametrize("name", list(WRITE_METHODS))
def test_reader_not_blocked_by_write_lock(tmp_path: Path, name: str) -> None:
    store = open_store(str(tmp_path), SETTINGS)
    WRITE_METHODS["apply"](store, 0)
    WRITE_METHODS["save_project"](store, 0)
    stop = faulty(store).stop()
    writer = Call(lambda: WRITE_METHODS[name](store, 1))
    assert stop.entered.wait(JOIN)
    # The writer is inside the lock and has not finished: every read still returns.
    assert store._lock._holder is not None
    reads = [
        Call(lambda: store.entry("e-w0", SEES)),
        Call(lambda: store.active_entries(SEES)),
        Call(lambda: store.checkpoint("claude", "s-1")),
        Call(lambda: store.projects()),
    ]
    results = [read.finish() for read in reads]
    assert results[0] is not None and results[0].id == "e-w0"
    assert [e.id for e in results[1]] == ["e-w0"]
    assert results[2] == checkpoint(1)
    assert results[3] == (PROJECT_RECORD,)
    assert writer.thread.is_alive() and store._lock.waiting == 0
    stop.go.set()
    writer.finish()


@pytest.mark.parametrize("name", list(WRITE_METHODS))
def test_write_methods_take_the_lock(tmp_path: Path, name: str) -> None:
    store = open_store(str(tmp_path), SETTINGS)
    before = folder_state(tmp_path)
    held = threading.Event()
    release = threading.Event()

    def hold() -> None:
        with store._lock.hold(JOIN):
            held.set()
            assert release.wait(JOIN)

    holder = Call(hold)
    assert held.wait(JOIN)
    # Another thread's write waits behind it, and writes nothing until its turn.
    write = Call(lambda: WRITE_METHODS[name](store, 0))
    wait_for_waiting(store._lock, 1)
    assert write.thread.is_alive()
    assert folder_state(tmp_path) == before
    release.set()
    holder.finish()
    write.finish()
    assert folder_state(tmp_path) != before


@pytest.mark.parametrize("name", list(WRITE_METHODS))
def test_second_write_waits_then_goes_ahead(tmp_path: Path, name: str) -> None:
    store = open_store(str(tmp_path), SETTINGS)
    stop = faulty(store).stop()
    first = Call(lambda: WRITE_METHODS[name](store, 0))
    assert stop.entered.wait(JOIN)
    second = Call(lambda: WRITE_METHODS[name](store, 1))
    wait_for_waiting(store._lock, 1)
    # The first is inside the lock, the second waits and has written nothing.
    assert first.thread.is_alive() and second.thread.is_alive()
    if name == "apply":
        assert store.checkpoint("claude", "s-1") is None
        assert store.active_entries(SEES) == ()
    else:
        assert store.projects() == ()
    stop.go.set()
    first.finish()
    second.finish()
    # Both went through, the first before the second.
    if name == "apply":
        assert store.checkpoint("claude", "s-1") == checkpoint(2)
        assert [e.id for e in store.active_entries(SEES)] == ["e-w0", "e-w1"]
    else:
        assert store.projects() == (replace(PROJECT_RECORD, active=False),)


@pytest.mark.parametrize("name", list(WRITE_METHODS))
def test_a_wait_past_the_limit_fails_naming_store_writer_and_the_write_in_progress_completes(  # noqa: E501
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    settings = StoreSettings(mode=StoreMode.LOCAL, write_wait_seconds=5)
    store = open_store(str(tmp_path), settings)
    clock = Clock(monkeypatch, store._lock)
    stop = faulty(store).stop()
    inside = Call(lambda: WRITE_METHODS[name](store, 0))
    assert stop.entered.wait(JOIN)
    late = Call(lambda: WRITE_METHODS[name](store, 1))
    wait_for_waiting(store._lock, 1)
    # The limit passes, as the clock says, and the waiting write gives up.
    clock.pass_time(100)
    failure = late.failure()
    assert failure.kind is FailureKind.BACKEND_FAILED
    assert failure.message.startswith("store.writer ")
    assert store._lock.waiting == 0
    # The write in progress is not harmed: it completes, and the late one wrote nothing.
    stop.go.set()
    inside.finish()
    if name == "apply":
        assert [e.id for e in store.active_entries(SEES)] == ["e-w0"]
        assert store.checkpoint("claude", "s-1") == checkpoint(1)
    else:
        assert store.projects() == (PROJECT_RECORD,)


@pytest.mark.parametrize("name", list(WRITE_METHODS))
def test_a_write_that_fails_inside_the_lock_releases_it(
    tmp_path: Path, name: str
) -> None:
    store = open_store(str(tmp_path), SETTINGS)
    cause = RuntimeError("the library failed")
    stop = faulty(store).stop(error=cause)
    first = Call(lambda: WRITE_METHODS[name](store, 0))
    assert stop.entered.wait(JOIN)
    failure = first.failure()
    assert failure.kind is FailureKind.BACKEND_FAILED
    assert failure.__cause__ is cause
    # The lock is free again, and the next write goes ahead.
    assert store._lock._holder is None and store._lock.waiting == 0
    WRITE_METHODS[name](store, 0)
    if name == "apply":
        assert [e.id for e in store.active_entries(SEES)] == ["e-w0"]


def test_a_waiting_write_goes_ahead_when_the_write_ahead_of_it_fails(
    tmp_path: Path,
) -> None:
    store = open_store(str(tmp_path), SETTINGS)
    cause = RuntimeError("the library failed")
    stop = faulty(store).stop(error=cause)
    # Both writes queue behind a holder, so the order is the lock's: the first
    # fails inside the lock, and the second, already waiting, goes ahead.
    gate = threading.Event()
    release = threading.Event()

    def hold() -> None:
        with store._lock.hold(JOIN):
            gate.set()
            assert release.wait(JOIN)

    holder = Call(hold)
    assert gate.wait(JOIN)
    first = Call(lambda: store.apply(change(addition("e-1"))))
    wait_for_waiting(store._lock, 1)
    second = Call(lambda: store.apply(change(addition("e-2"))))
    wait_for_waiting(store._lock, 2)
    release.set()
    holder.finish()
    assert first.failure().__cause__ is cause
    assert stop.used
    assert second.finish().status is ChangeStatus.APPLIED
    assert [e.id for e in store.active_entries(SEES)] == ["e-2"]


def test_no_table_or_path_holds_a_user_id(tmp_path: Path) -> None:
    store = open_store(str(tmp_path), SETTINGS)
    users = ("ns:Alice", "Alice", "user\ud800x")
    entries = []
    for number, user in enumerate(users):
        key = ScopeKey(reach=Reach.PROJECT, project=PROJECT, user=UserId(user))
        entries.append(in_scope(f"e-{number}", key, speaker=user))
    store.apply(
        change(
            *(
                replace(addition(entry.id), entry=entry)
                for entry in entries
            )
        )
    )
    assert store.active_entries(replace(SEES, user=UserId("alice")))
    names = [
        os.path.join(root, name)[len(str(tmp_path)) :].lower()
        for root, folders, files in os.walk(tmp_path)
        for name in [*folders, *files]
    ]
    listed = lancedb.connect(str(tmp_path)).list_tables().tables
    names += [name.lower() for name in listed]
    assert names
    for user in users:
        for form in {user, user.lower(), safe_key(user), exact_key(user)}:
            assert not [name for name in names if form.lower() in name], user


def test_history_terms_and_store_meta_have_the_stated_columns_and_a_null_vector(
    tmp_path: Path,
) -> None:
    store = open_store(str(tmp_path), SETTINGS)
    database = lancedb.connect(str(tmp_path))
    # Made empty at once, with the shapes later stories rely on.
    assert database.open_table(tables.HISTORY).schema == tables.history_schema()
    assert database.open_table(tables.HISTORY).count_rows() == 0
    assert database.open_table(tables.STORE_META).schema == tables.store_meta_schema()
    store.apply(change(with_terms("e-1", "caching")))
    fingerprint = addition("e-1").fingerprint
    dimension, dtype = fingerprint.dimension, fingerprint.dtype
    assert database.open_table(tables.TERMS).schema == tables.terms_schema(
        dimension, dtype
    )
    assert database.open_table(tables.ENTRIES).schema == tables.entries_schema(
        dimension, dtype
    )
    meta = {row["key"] for row in table_rows_by_key(tmp_path)}
    assert meta == {tables.META_FORMAT, tables.META_PIN}
    assert meta <= set(tables.META_KEYS)
    # The key of each table is made of columns it has; terms are keyed by both.
    for name, key_columns in tables.TABLE_KEYS.items():
        assert set(key_columns) <= set(database.open_table(name).schema.names), name
    # An entry stored without a vector is read like any other.
    stub = in_scope("e-stub", PROJECT_KEY)
    seed(tmp_path, [stub], null_vector=True)
    assert store.entry("e-stub", SEES) == stub
    rows = table_rows(tmp_path, tables.ENTRIES)
    assert [row["vector"] for row in rows if row["id"] == "e-stub"] == [None]


REPEATS = 5


def test_the_concurrency_cases_repeat_without_a_failure(tmp_path: Path) -> None:
    """Each case of the LanceDB store, again and again, each in a folder of its own.

    The ordered concurrency cases above all, then the failure, reopen, privacy,
    shape and filter cases: none of them depends on timing, so none may fail on a
    later run.
    """
    folders = (tmp_path / f"case-{number}" for number in itertools.count())

    def fresh() -> Path:
        folder = next(folders)
        folder.mkdir()
        return folder

    for _ in range(REPEATS):
        for name in WRITE_METHODS:
            test_reader_not_blocked_by_write_lock(fresh(), name)
            test_write_methods_take_the_lock(fresh(), name)
            test_second_write_waits_then_goes_ahead(fresh(), name)
            with pytest.MonkeyPatch.context() as patch:
                test_a_wait_past_the_limit_fails_naming_store_writer_and_the_write_in_progress_completes(  # noqa: E501
                    fresh(), patch, name
                )
            test_a_write_that_fails_inside_the_lock_releases_it(fresh(), name)
        test_reader_sees_whole_change_or_none(fresh())
        test_a_waiting_write_goes_ahead_when_the_write_ahead_of_it_fails(fresh())
        test_entry_found_after_reopen(fresh())
        for which, point in POINTS:
            test_part_failure_then_repeat_stores_nothing_twice(fresh(), which, point)
        test_no_table_or_path_holds_a_user_id(fresh())
        test_history_terms_and_store_meta_have_the_stated_columns_and_a_null_vector(
            fresh()
        )
        test_visibility_filter_equals_includes_on_the_real_table(fresh())


NETWORK_SHARES = [
    "\\\\server\\share\\store",
    "//server/share/store",
    "\\\\?\\UNC\\server\\share\\store",
    "\\\\.\\pipe\\store",
]


@pytest.mark.parametrize("path", NETWORK_SHARES)
def test_a_network_share_is_refused_before_anything_is_made(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, path: str
) -> None:
    monkeypatch.chdir(tmp_path)
    with pytest.raises(Failure) as raised:
        open_store(path, SETTINGS)
    assert raised.value.kind is FailureKind.INVALID_INPUT
    assert raised.value.message.startswith("directory ")
    assert "server" not in raised.value.message
    # Nothing was made where the text could point: not under the working folder.
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("path", ["store", "./store", "a/b/store", "file:/store"])
def test_a_folder_of_this_machine_is_not_taken_for_a_share(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, path: str
) -> None:
    monkeypatch.chdir(tmp_path)
    open_store(path, SETTINGS)
    assert any(tmp_path.iterdir())


@pytest.mark.parametrize(
    "path",
    [
        "C:\\store",
        "C:/store",
        "\\\\?\\C:\\store",
        "\\\\.\\d:\\store",
        "/var/store",
        "store",
    ],
)
def test_a_local_drive_or_absolute_path_is_not_taken_for_a_share(path: str) -> None:
    # Classified by its text alone, so that nothing is opened on this machine.
    assert not _is_network_share(path)


@pytest.mark.parametrize("path", NETWORK_SHARES)
def test_a_network_share_is_classified_as_one(path: str) -> None:
    assert _is_network_share(path)


def test_a_relative_name_under_a_share_is_refused_by_where_it_lands(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # What a Windows working folder on a share gives: the name made absolute lands
    # on the share. Made on any platform by naming the share as the base.
    monkeypatch.setattr(
        Path, "absolute", lambda self: PureWindowsPath("\\\\server\\share") / self
    )
    monkeypatch.chdir(tmp_path)
    with pytest.raises(Failure) as raised:
        open_store("store", SETTINGS)
    assert raised.value.kind is FailureKind.INVALID_INPUT
    assert list(tmp_path.iterdir()) == []
