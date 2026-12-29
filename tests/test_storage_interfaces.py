"""The storage interfaces can be implemented and used with only the core."""

import ast
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

import pytest
from protocol_checks import assert_implements, assert_matches, members_of

from agent_pfc.core.common.checkpoints import Checkpoint
from agent_pfc.core.common.entries import Entry, EntryKind, ProjectId, ScopeKey
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.projects import Eligibility, Project, Registration
from agent_pfc.core.common.storage import (
    Change,
    ChangeResult,
    ChangeStatus,
    CompactionResult,
    EntryLookup,
    EntryStore,
    EntryWriter,
    Lookup,
    Matches,
    ProjectRegistry,
    ProjectStore,
)
from agent_pfc.core.store_lancedb.store import LanceStore


class FakeProjectStore:
    def __init__(self) -> None:
        self._projects: dict[str, Project] = {}

    def projects(self) -> tuple[Project, ...]:
        return tuple(self._projects.values())

    def save_project(self, project: Project) -> None:
        self._projects[project.id.value] = project

    def delete_project(self, project: ProjectId) -> None:
        self._projects.pop(project.value, None)


class FakeEntryStore:
    def __init__(self) -> None:
        self._checkpoints: dict[tuple[str, str], Checkpoint] = {}

    def checkpoint(self, agent: str, session_id: str) -> Checkpoint | None:
        return self._checkpoints.get((agent, session_id))

    def apply(self, change: Change) -> ChangeResult:
        to = change.to_checkpoint
        stored = self.checkpoint(to.agent, to.session_id)
        if stored == to:
            return ChangeResult(status=ChangeStatus.UNCHANGED, checkpoint=stored)
        if stored != change.from_checkpoint:
            return ChangeResult(status=ChangeStatus.OUT_OF_SEQUENCE, checkpoint=stored)
        self._checkpoints[(to.agent, to.session_id)] = to
        return ChangeResult(status=ChangeStatus.APPLIED, checkpoint=to)

    def entry(self, entry_id: str, eligibility: Eligibility) -> Entry | None:
        return None

    def active_entries(self, eligibility: Eligibility) -> tuple[Entry, ...]:
        return ()

    def names(self, project: ProjectId) -> tuple[str, ...]:
        return ()

    def search(
        self,
        eligibility: Eligibility,
        lookups: Sequence[Lookup],
        kind: EntryKind | None,
        fetch_limit: int,
    ) -> tuple[Matches, ...]:
        if fetch_limit < 1:
            raise Failure(FailureKind.INVALID_INPUT, "fetch_limit must be one or more")
        return tuple(Matches() for _ in lookups)

    def similar(self, scope: ScopeKey, lookup: Lookup, fetch_limit: int) -> Matches:
        return Matches()

    def compact(self, now: str, purge_after_days: int | None) -> CompactionResult:
        return CompactionResult(moved_to_history=0, purged=0, versions_removed=0)


# Each annotation is a check for mypy: the fake is accepted as the protocol.
project_store: ProjectStore = FakeProjectStore()
entry_store: EntryStore = FakeEntryStore()

ID = ProjectId("p-1")


def checkpoint(position: int) -> Checkpoint:
    return Checkpoint(
        agent="a",
        session_id="s",
        file="f",
        position=position,
        last_message_id="m",
        last_message_at="2026-11-26T09:30:00Z",
    )


def test_fakes_are_accepted_as_the_two_storage_protocols_and_work() -> None:
    registration = Registration(path=str(Path.cwd()))
    project = Project(id=ID, registrations=(registration,), active=True)
    project_store.save_project(project)
    assert project_store.projects() == (project,)
    project_store.delete_project(ID)
    project_store.delete_project(ID)
    assert project_store.projects() == ()

    first = Change(from_checkpoint=None, to_checkpoint=checkpoint(1))
    assert entry_store.apply(first).status is ChangeStatus.APPLIED
    assert entry_store.apply(first).status is ChangeStatus.UNCHANGED
    skipped = Change(from_checkpoint=checkpoint(5), to_checkpoint=checkpoint(6))
    assert entry_store.apply(skipped).status is ChangeStatus.OUT_OF_SEQUENCE
    assert entry_store.checkpoint("a", "s") == checkpoint(1)
    assert entry_store.names(ID) == ()
    eligible = Eligibility(project=ID, modules=())
    assert entry_store.entry("e-1", eligible) is None
    assert entry_store.active_entries(eligible) == ()
    eligibility = Eligibility(project=ID, modules=())
    assert entry_store.search(eligibility, [], None, 5) == ()
    with pytest.raises(Failure):
        entry_store.search(eligibility, [], None, 0)
    assert entry_store.compact("2026-11-27T12:00:00Z", None).purged == 0


@pytest.mark.parametrize(
    ("fake", "protocol"),
    [
        (FakeProjectStore, ProjectStore),
        (FakeEntryStore, EntryStore),
    ],
)
def test_protocol_members_and_parameters_are_read_from_the_protocol(
    fake: type, protocol: type
) -> None:
    assert_matches(fake, protocol)


def _own(protocol: type) -> set[str]:
    return {name for name in vars(protocol) if not name.startswith("_")}


def test_entry_store_is_the_writer_the_lookup_and_the_rest() -> None:
    assert EntryStore.__bases__ == (EntryWriter, EntryLookup, Protocol)
    assert _own(EntryWriter) == {"checkpoint", "apply"}
    assert _own(EntryLookup) == {"entry", "active_entries"}
    assert _own(EntryStore) == {"names", "search", "similar", "compact"}
    # Every member it had before the split, and the two lookup methods.
    assert members_of(EntryStore) == {
        "checkpoint",
        "apply",
        "names",
        "search",
        "similar",
        "compact",
        "entry",
        "active_entries",
    }
    # A class that has the members of the parts satisfies the whole.
    assert_matches(FakeEntryStore, EntryStore)
    writer: EntryWriter = FakeEntryStore()
    lookup: EntryLookup = FakeEntryStore()
    assert writer.checkpoint("a", "s") is None
    assert lookup.active_entries(Eligibility(project=ID, modules=())) == ()


def test_project_store_keeps_every_member() -> None:
    assert ProjectStore.__bases__ == (ProjectRegistry, Protocol)
    assert _own(ProjectRegistry) == {"projects", "save_project"}
    assert _own(ProjectStore) == {"delete_project"}
    assert members_of(ProjectStore) == {"projects", "save_project", "delete_project"}
    assert_matches(FakeProjectStore, ProjectStore)
    registry: ProjectRegistry = FakeProjectStore()
    assert registry.projects() == ()


def test_a_signature_that_differs_from_the_protocol_is_caught() -> None:
    class Renamed(FakeProjectStore):
        def projects(self) -> tuple[Project, ...]:
            return ()

        def save_project(self, other: Project) -> None:
            pass

        def delete_project(self, project: ProjectId) -> None:
            pass

    with pytest.raises(AssertionError, match="ProjectStore.save_project"):
        assert_matches(Renamed, ProjectStore)


def test_the_fakes_import_only_the_core_and_the_standard_library() -> None:
    imported: set[str] = set()
    for node in ast.walk(ast.parse(Path(__file__).read_text())):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names = [node.module]
        else:
            continue
        for name in names:
            if name.startswith("agent_pfc"):
                assert name.startswith("agent_pfc.core."), name
            imported.add(name.split(".")[0])
    allowed = {"agent_pfc", "protocol_checks", "pytest"}
    assert imported <= set(sys.stdlib_module_names) | allowed, imported


def _as_writer(store: LanceStore) -> EntryWriter:
    return store


def _as_lookup(store: LanceStore) -> EntryLookup:
    return store


def _as_registry(store: LanceStore) -> ProjectRegistry:
    return store


def test_lance_store_implements_the_split_protocols() -> None:
    # Every member, with the same signature, of each part; extra members allowed.
    for protocol in (EntryWriter, EntryLookup, ProjectRegistry):
        assert_implements(LanceStore, protocol)
    # The three parts are all this story builds: the rest of EntryStore (names,
    # search, similar, compact) and delete_project come with later stories, and
    # the check says so until they do. The annotations above are checked by mypy.
    for whole in (EntryStore, ProjectStore):
        with pytest.raises(AssertionError):
            assert_implements(LanceStore, whole)
    # The fakes match the split protocols exactly, as the whole they make up.
    assert_matches(FakeEntryStore, EntryStore)
    assert_matches(FakeProjectStore, ProjectStore)
    assert_implements(FakeEntryStore, EntryWriter)
    assert_implements(FakeEntryStore, EntryLookup)
    assert_implements(FakeProjectStore, ProjectRegistry)
