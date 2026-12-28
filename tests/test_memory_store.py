"""The in-memory store that the shared contract test runs against."""

from dataclasses import replace
from typing import Protocol

from failure_checks import assert_invalid
from memory_store import MemoryStore
from protocol_checks import assert_implements, assert_matches
from test_change_rules import (
    RETIRED_AT,
    addition,
    change,
    checkpoint,
    other_identity_addition,
)
from test_entries import PROJECT, make

from agent_pfc.core.common.change_rules import change_key
from agent_pfc.core.common.entries import (
    EntryStatus,
    Reach,
    Retirement,
    Scope,
    ScopeKey,
)
from agent_pfc.core.common.projects import Eligibility, Project, Registration
from agent_pfc.core.common.storage import (
    ChangeStatus,
    EntryLookup,
    EntryWriter,
    ProjectRegistry,
)
from agent_pfc.core.common.store_mode import StoreMode, StoreSettings
from agent_pfc.core.common.users import UserId

SEES = Eligibility(project=PROJECT, modules=())


class _TheThree(EntryWriter, EntryLookup, ProjectRegistry, Protocol):
    """The three protocols together: the members MemoryStore must have, no others."""


def test_memory_store_satisfies_the_three_protocols() -> None:
    assert_matches(MemoryStore, _TheThree)
    for protocol in (EntryWriter, EntryLookup, ProjectRegistry):
        assert_implements(MemoryStore, protocol)


def test_memory_store_stores_what_plan_change_plans() -> None:
    store = MemoryStore()
    first = change(addition("e-1"), addition("e-2"), end=2)
    result = store.apply(first)
    assert result.status is ChangeStatus.APPLIED
    assert result.checkpoint == checkpoint(2)
    assert store.checkpoint("claude", "s-1") == checkpoint(2)
    assert store.entry("e-1", SEES) == first.additions[0].entry
    assert store.active_entries(SEES) == (
        first.additions[0].entry,
        first.additions[1].entry,
    )
    # A retirement changes only what retiring changes; an entry added and retired
    # by one change is stored once, already retired.
    second = Retirement(entry_id="e-1", retired_at=RETIRED_AT)
    third = Retirement(entry_id="e-3", retired_at=RETIRED_AT, replaced_by="e-2")
    both = change(addition("e-3"), retirements=(second, third), start=2, end=3)
    assert store.apply(both).status is ChangeStatus.APPLIED
    retired = store.entry("e-1", SEES)
    assert retired is not None and retired.status is EntryStatus.RETIRED
    assert retired == first.additions[0].entry.with_retirement(RETIRED_AT)
    added_and_retired = store.entry("e-3", SEES)
    assert added_and_retired == both.additions[0].entry.with_retirement(
        RETIRED_AT, "e-2"
    )
    assert [entry.id for entry in store.active_entries(SEES)] == ["e-2"]
    # The same change again is unchanged, and one from the wrong place is not applied.
    assert store.apply(both).status is ChangeStatus.UNCHANGED
    assert store.apply(change(addition("e-4"), start=1, end=9)).status is (
        ChangeStatus.OUT_OF_SEQUENCE
    )
    assert store.entry("e-4", SEES) is None
    assert change_key(checkpoint(3)) != change_key(checkpoint(2))


def test_a_refusal_leaves_the_memory_store_as_it_was() -> None:
    store = MemoryStore(StoreSettings(mode=StoreMode.SERVER))
    assert store.apply(change(addition("e-1"), end=2)).status is ChangeStatus.APPLIED
    before = store.active_entries(SEES), store.checkpoint("claude", "s-1")

    personal = make(
        id="e-5",
        scope=Scope(
            key=ScopeKey(reach=Reach.PROJECT, project=PROJECT, user=UserId("Alice")),
            reason="Said by one user.",
        ),
    )
    refused = [
        # Another change's id, another identity, a missing retirement, a personal
        # entry in server mode: each refused, none written.
        (change(addition("e-1"), start=2, end=3), "entries.id"),
        (change(other_identity_addition("e-6"), start=2, end=3), "vector.fingerprint"),
        (
            change(
                retirements=(Retirement(entry_id="missing", retired_at=RETIRED_AT),),
                start=2,
                end=3,
            ),
            "retirements.entry_id",
        ),
        (
            change(
                replace(addition("e-5"), entry=personal),
                start=2,
                end=3,
            ),
            "entry.scope",
        ),
    ]
    for given, field in refused:
        assert_invalid(field, lambda given=given: store.apply(given))  # type: ignore[misc]
        assert (store.active_entries(SEES), store.checkpoint("claude", "s-1")) == before
    assert store.entry("e-6", SEES) is None


def test_it_returns_an_entry_only_when_the_eligibility_includes_its_scope() -> None:
    store = MemoryStore()
    mine = make(
        id="e-1",
        scope=Scope(
            key=ScopeKey(reach=Reach.PROJECT, project=PROJECT, user=UserId("Alice")),
            reason="Said by one user.",
        ),
    )
    store.apply(change(replace(addition("e-1"), entry=mine), end=2))
    assert store.entry("e-1", replace(SEES, user=UserId("alice"))) == mine
    assert store.entry("e-1", SEES) is None
    assert store.entry("e-1", replace(SEES, user=UserId("bob"))) is None
    assert store.active_entries(SEES) == ()


def test_projects_are_replaced_by_id_and_ordered() -> None:
    store = MemoryStore()
    one = Project(
        id=PROJECT, registrations=(Registration(path="/work/one"),), active=True
    )
    store.save_project(one)
    other = replace(one, id=type(PROJECT)("p-0"))
    store.save_project(other)
    store.save_project(replace(one, active=False))
    assert [(p.id.value, p.active) for p in store.projects()] == [
        ("p-0", True),
        ("p-1", False),
    ]
