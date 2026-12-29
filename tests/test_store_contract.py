"""One write contract, held to every store.

The cases are written once against the entry writer and the entry lookup. To run
them against another store, add its factory to FACTORIES: nothing else changes.
"""

import itertools
from collections.abc import Callable
from dataclasses import fields, replace
from pathlib import Path
from typing import NamedTuple, Protocol

import pytest
from failure_checks import assert_invalid
from memory_store import MemoryStore
from test_change_rules import (
    RETIRED_AT,
    addition,
    change,
    checkpoint,
    other_identity_addition,
)
from test_entries import PROJECT, SOURCE, make

from agent_pfc.core.common.change_rules import change_key
from agent_pfc.core.common.entries import (
    Entry,
    EntryStatus,
    ProjectId,
    Reach,
    Retirement,
    Scope,
    ScopeKey,
    Source,
)
from agent_pfc.core.common.projects import Eligibility
from agent_pfc.core.common.storage import (
    Addition,
    ChangeStatus,
    EntryLookup,
    EntryWriter,
)
from agent_pfc.core.common.store_mode import StoreMode, StoreSettings
from agent_pfc.core.common.users import UserId
from agent_pfc.core.store_lancedb import tables
from agent_pfc.core.store_lancedb.keys import id_filter
from agent_pfc.core.store_lancedb.store import LanceStore, open_store


class ContractStore(EntryWriter, EntryLookup, Protocol):
    """What the cases use of a store."""


# A factory makes a store in an empty folder for the settings it is given.
StoreFactory = Callable[[Path, StoreSettings], ContractStore]
# The keys of the changes that wrote and that retired an entry, in that order. They
# are not members of the protocols, so each store says how to read them.
KeysReader = Callable[[ContractStore, str], tuple[str, str | None]]


class Backend(NamedTuple):
    name: str
    factory: StoreFactory
    keys: KeysReader


def _memory_keys(store: ContractStore, entry_id: str) -> tuple[str, str | None]:
    assert isinstance(store, MemoryStore)
    stored = store._entries[entry_id]
    return stored.written_by, stored.retired_by


def _lance_keys(store: ContractStore, entry_id: str) -> tuple[str, str | None]:
    assert isinstance(store, LanceStore)
    rows = store._database.open_table(tables.ENTRIES).search().where(
        id_filter([entry_id])
    ).to_arrow().to_pylist()
    return rows[0]["written_by"], rows[0]["retired_by"]


FACTORIES: list[Backend] = [
    Backend(
        "memory",
        lambda folder, settings: MemoryStore(settings),
        _memory_keys,
    ),
    Backend(
        "lancedb",
        lambda folder, settings: open_store(str(folder), settings),
        _lance_keys,
    ),
]

OTHER_PROJECT = ProjectId("p-2")
LONE_SURROGATE = "user\ud800x"
USERS = ("ns:Alice", "Alice", LONE_SURROGATE)


@pytest.fixture(params=FACTORIES, ids=[backend.name for backend in FACTORIES])
def backend(request: pytest.FixtureRequest) -> Backend:
    backend: Backend = request.param
    return backend


@pytest.fixture
def new_store(
    backend: Backend, tmp_path: Path
) -> Callable[[StoreMode], ContractStore]:
    """Makes a store in the mode given; each call in its own folder."""
    counter = itertools.count()

    def build(mode: StoreMode = StoreMode.LOCAL) -> ContractStore:
        folder = tmp_path / f"store-{next(counter)}"
        folder.mkdir()
        return backend.factory(folder, StoreSettings(mode=mode))

    return build


def scoped(entry_id: str, key: ScopeKey) -> Entry:
    """An entry of the scope, said by the user the scope names, as detected."""
    speaker = key.user or UserId("Sam-MixedCase")
    return make(
        id=entry_id,
        scope=Scope(key=key, reason="For the contract."),
        sources=(Source(**(SOURCE | {"stated_by": speaker})),),
    )


def key(
    reach: Reach,
    module: str | None = None,
    user: str | None = None,
    project: ProjectId = PROJECT,
) -> ScopeKey:
    return ScopeKey(
        reach=reach,
        project=None if reach is Reach.GLOBAL else project,
        module_path=module,
        user=None if user is None else UserId(user),
    )


def sees(
    *modules: str, user: str | None = None, project: ProjectId = PROJECT
) -> Eligibility:
    return Eligibility(
        project=project,
        modules=modules,
        user=None if user is None else UserId(user),
    )


# One entry of each scope, personal ones for each kind of user id.
SCOPES: dict[str, ScopeKey] = {
    "global": key(Reach.GLOBAL),
    "project": key(Reach.PROJECT),
    "other-project": key(Reach.PROJECT, project=OTHER_PROJECT),
    "module-lower": key(Reach.MODULE, "src/core"),
    "module-upper": key(Reach.MODULE, "src/Core"),
    "module-other-project": key(Reach.MODULE, "src/core", project=OTHER_PROJECT),
    **{f"personal-{user}": key(Reach.PROJECT, user=user) for user in USERS},
    "personal-global": key(Reach.GLOBAL, user="Alice"),
    "personal-module": key(Reach.MODULE, "src/core", user="bob"),
}


def store_all(store: ContractStore) -> dict[str, Entry]:
    """Apply one change that adds an entry for every scope; the entries by name."""
    entries = {
        name: scoped(f"e-{number}", scope)
        for number, (name, scope) in enumerate(SCOPES.items())
    }
    given = change(
        *(replace(addition(entry.id), entry=entry) for entry in entries.values()),
        end=2,
    )
    assert store.apply(given).status is ChangeStatus.APPLIED
    return entries


def test_added_entry_found_by_id(
    new_store: Callable[[StoreMode], ContractStore],
) -> None:
    store = new_store(StoreMode.LOCAL)
    assert store.checkpoint("claude", "s-1") is None
    entries = store_all(store)
    assert store.checkpoint("claude", "s-1") == checkpoint(2)
    for entry in entries.values():
        scope = entry.scope.key
        owner = None if scope.user is None else scope.user.value
        view = sees("src/core", "src/Core", user=owner, project=scope.project or PROJECT)
        assert store.entry(entry.id, view) == entry
    assert store.entry("missing", sees()) is None


def test_refusal_changes_nothing(
    new_store: Callable[[StoreMode], ContractStore], backend: Backend
) -> None:
    store = new_store(StoreMode.SERVER)
    original = scoped("e-1", key(Reach.PROJECT))
    assert store.apply(
        change(replace(addition("e-1"), entry=original), addition("e-2"), end=2)
    ).status is ChangeStatus.APPLIED
    store.apply(
        change(
            retirements=(Retirement(entry_id="e-2", retired_at=RETIRED_AT),),
            start=2,
            end=3,
        )
    )
    view = sees()
    named = ("e-1", "e-2", "e-5", "e-6", "e-7", "missing")
    # Every view that could see a refused entry, a personal one included.
    views = (view, sees(user="Alice"), sees("src/core", user="Alice"))

    def state() -> tuple[object, ...]:
        # repr, not ==: a UserId compares in lower case and would hide a changed case.
        return (
            tuple(repr(store.active_entries(each)) for each in views),
            tuple(
                repr(store.entry(entry_id, each))
                for each in views
                for entry_id in named
            ),
            store.checkpoint("claude", "s-1"),
            # Which changes wrote and retired the entries: a refusal rewrites neither.
            tuple(backend.keys(store, entry_id) for entry_id in ("e-1", "e-2")),
        )

    before = state()
    personal = scoped("e-5", key(Reach.PROJECT, user="Alice"))
    overwrite = replace(
        addition("e-1"),
        entry=replace(
            original,
            scope=Scope(key=key(Reach.PROJECT), reason="Another reason, to overwrite."),
        ),
    )
    refused = {
        # Each is refused whole: the valid addition it carries is not stored either.
        "entries.id": change(overwrite, addition("e-7"), start=3, end=4),
        "vector.fingerprint": change(
            other_identity_addition("e-6"),
            other_identity_addition("e-7"),
            start=3,
            end=4,
        ),
        "retirements.entry_id": change(
            addition("e-7"),
            retirements=(Retirement(entry_id="missing", retired_at=RETIRED_AT),),
            start=3,
            end=4,
        ),
        # An entry another change retired is not retired again.
        "retirements.entry_id retired": change(
            addition("e-7"),
            retirements=(Retirement(entry_id="e-2", retired_at=RETIRED_AT),),
            start=3,
            end=4,
        ),
        "entry.scope": change(
            replace(addition("e-5"), entry=personal), addition("e-7"), start=3, end=4
        ),
    }
    # An addition that is not active is refused when it is made, so no change can
    # carry it to a store.
    retired_entry = original.with_retirement(RETIRED_AT)
    assert_invalid(
        "entry",
        lambda: Addition(entry=retired_entry, vector=addition("e-1").vector),
    )
    for field, given in refused.items():
        assert_invalid(
            field.split(" ")[0], lambda given=given: store.apply(given)  # type: ignore[misc]
        )
        assert state() == before, field
    assert store.entry("e-1", view) == original
    assert store.checkpoint("claude", "s-1") == checkpoint(3)


def test_retirement_changes_only_retirement_fields(
    new_store: Callable[[StoreMode], ContractStore], backend: Backend
) -> None:
    store = new_store(StoreMode.LOCAL)
    original = make(id="e-1")
    store.apply(change(replace(addition("e-1"), entry=original), end=2))
    retirement = Retirement(entry_id="e-1", retired_at=RETIRED_AT, replaced_by="e-2")
    store.apply(change(addition("e-2"), retirements=(retirement,), start=2, end=3))
    retired = store.entry("e-1", sees())
    assert retired is not None
    changed = {
        field.name
        for field in fields(Entry)
        if getattr(retired, field.name) != getattr(original, field.name)
    }
    assert changed == {"status", "retired_at", "replaced_by"}
    assert retired.status is EntryStatus.RETIRED
    assert (retired.retired_at, retired.replaced_by) == (RETIRED_AT, "e-2")
    # The source keeps the case of the user who said it (UserId == lower-cases).
    assert repr(retired.sources) == repr(original.sources)
    # The change that retired it is recorded and the one that wrote it is kept; the
    # entry that was not retired has no retiring change.
    first_key, second_key = change_key(checkpoint(2)), change_key(checkpoint(3))
    assert backend.keys(store, "e-1") == (first_key, second_key)
    assert backend.keys(store, "e-2") == (second_key, None)


def test_retired_entry_not_in_active_entries(
    new_store: Callable[[StoreMode], ContractStore],
) -> None:
    store = new_store(StoreMode.LOCAL)
    store.apply(change(addition("e-1"), addition("e-2"), end=2))
    retirement = Retirement(entry_id="e-1", retired_at=RETIRED_AT)
    store.apply(change(retirements=(retirement,), start=2, end=3))
    assert [entry.id for entry in store.active_entries(sees())] == ["e-2"]
    assert store.entry("e-1", sees()) is not None
    # An entry added and retired by one change is stored retired.
    both = change(
        addition("e-3"),
        retirements=(Retirement(entry_id="e-3", retired_at=RETIRED_AT),),
        start=3,
        end=4,
    )
    store.apply(both)
    assert [entry.id for entry in store.active_entries(sees())] == ["e-2"]
    stored = store.entry("e-3", sees())
    assert stored is not None and stored.status is EntryStatus.RETIRED


def test_same_change_twice_is_unchanged_and_a_wrong_checkpoint_is_out_of_sequence(
    new_store: Callable[[StoreMode], ContractStore],
) -> None:
    store = new_store(StoreMode.LOCAL)
    first = change(addition("e-1"), end=2)
    assert store.apply(first).status is ChangeStatus.APPLIED
    again = store.apply(first)
    assert again.status is ChangeStatus.UNCHANGED
    assert again.checkpoint == checkpoint(2)
    assert len(store.active_entries(sees())) == 1

    wrong = store.apply(change(addition("e-2"), start=1, end=3))
    assert wrong.status is ChangeStatus.OUT_OF_SEQUENCE
    assert wrong.checkpoint == checkpoint(2)
    assert store.entry("e-2", sees()) is None
    assert store.checkpoint("claude", "s-1") == checkpoint(2)
    # A session the store holds nothing for, asked to continue, is out of sequence.
    unknown = store.apply(
        replace(
            change(addition("e-9")),
            from_checkpoint=checkpoint(1, "s-9"),
            to_checkpoint=checkpoint(2, "s-9"),
        )
    )
    assert unknown.status is ChangeStatus.OUT_OF_SEQUENCE
    assert unknown.checkpoint is None


ELIGIBILITIES = [
    sees(),
    sees("src/core"),
    sees("src/Core"),
    sees("src/core", "src/Core"),
    sees(project=OTHER_PROJECT),
    sees("src/core", project=OTHER_PROJECT),
    sees(user="alice"),
    sees("src/core", user="ALICE"),
    sees(user=LONE_SURROGATE),
    sees(user="bob"),
]


@pytest.mark.parametrize("view", ELIGIBILITIES)
def test_entry_and_active_entries_return_only_what_the_eligibility_includes(
    new_store: Callable[[StoreMode], ContractStore], view: Eligibility
) -> None:
    store = new_store(StoreMode.LOCAL)
    entries = store_all(store)
    wanted = sorted(
        entry.id for entry in entries.values() if view.includes(entry.scope.key)
    )
    assert [entry.id for entry in store.active_entries(view)] == wanted
    for entry in entries.values():
        found = store.entry(entry.id, view)
        assert (found == entry) if view.includes(entry.scope.key) else (found is None)


def test_user_id_round_trips_exactly(
    new_store: Callable[[StoreMode], ContractStore],
) -> None:
    store = new_store(StoreMode.LOCAL)
    entries = store_all(store)
    for user in USERS:
        entry = entries[f"personal-{user}"]
        for asking in (user, user.lower(), user.upper()):
            found = store.entry(entry.id, sees(user=asking))
            if asking.lower() == user.lower():
                # Found for the same user in any case, and as detected.
                assert found is not None and found.scope.key.user is not None
                assert found.scope.key.user.value == user
                # UserId compares in lower case, so compare the text itself.
                assert found.sources[0].stated_by.value == user
            else:
                assert found is None
        # Another user, and nobody, do not see it.
        assert store.entry(entry.id, sees(user="bob")) is None
        assert store.entry(entry.id, sees()) is None
    # An entry of a project scope keeps the case of the user who said it.
    kept = store.entry(entries["project"].id, sees())
    assert kept is not None
    assert kept.sources[0].stated_by.value == "Sam-MixedCase"
    # Alice and ns:Alice are two users.
    only_alice = store.entry(entries["personal-ns:Alice"].id, sees(user="Alice"))
    assert only_alice is None
