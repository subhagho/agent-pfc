"""The rules every store follows when it applies a change."""

import ast
from dataclasses import replace
from pathlib import Path

import pytest
from failure_checks import assert_invalid
from fake_embedder import FakeEmbedder, fake_fingerprint
from test_entries import PROJECT, SCOPE, make

import agent_pfc.core.common.change_rules as change_rules
from agent_pfc.core.common.change_rules import (
    ChangePlan,
    PlannedEntry,
    StoredEntry,
    change_key,
    plan_change,
    settled_by_checkpoint,
)
from agent_pfc.core.common.checkpoints import Checkpoint
from agent_pfc.core.common.entries import (
    EntryStatus,
    Reach,
    Retirement,
    Scope,
    ScopeKey,
)
from agent_pfc.core.common.failures import Failure
from agent_pfc.core.common.storage import (
    Addition,
    Change,
    ChangeResult,
    ChangeStatus,
    StoredVector,
)
from agent_pfc.core.common.users import UserId

OTHER_IDENTITY = replace(fake_fingerprint(), model_digest="other")
RETIRED_AT = "2026-11-27T10:00:00Z"


def checkpoint(position: int, session: str = "s-1") -> Checkpoint:
    return Checkpoint(
        agent="claude",
        session_id=session,
        file="/logs/s.jsonl",
        position=position,
        last_message_id=f"m-{position}",
        last_message_at="2026-11-26T09:30:00Z",
    )


def addition(entry_id: str = "e-1", **changes: object) -> Addition:
    embedder = FakeEmbedder()
    vector = StoredVector(
        fingerprint=embedder.fingerprint, values=embedder.encode([entry_id])[0]
    )
    return Addition(entry=make(id=entry_id, **changes), vector=vector)


def other_identity_addition(entry_id: str = "e-1", **changes: object) -> Addition:
    embedder = FakeEmbedder()
    vector = StoredVector(
        fingerprint=OTHER_IDENTITY, values=embedder.encode([entry_id])[0]
    )
    return Addition(entry=make(id=entry_id, **changes), vector=vector)


def change(
    *additions: Addition,
    retirements: tuple[Retirement, ...] = (),
    start: int | None = None,
    end: int = 2,
) -> Change:
    return Change(
        from_checkpoint=None if start is None else checkpoint(start),
        to_checkpoint=checkpoint(end),
        additions=additions,
        retirements=retirements,
    )


def stored(
    entry_id: str, written_by: str, retired_by: str | None = None
) -> StoredEntry:
    entry = make(id=entry_id)
    if retired_by is not None:
        entry = entry.with_retirement(RETIRED_AT)
    return StoredEntry(entry=entry, written_by=written_by, retired_by=retired_by)


def plan(
    given: Change,
    *,
    held: Checkpoint | None = None,
    entries: dict[str, StoredEntry] | None = None,
    pinned: object = None,
    accepts_personal: bool = True,
) -> ChangePlan | ChangeResult:
    return plan_change(
        given,
        held=held,
        stored=entries or {},
        pinned=pinned,  # type: ignore[arg-type]
        accepts_personal=accepts_personal,
    )


def the_plan(result: ChangePlan | ChangeResult) -> ChangePlan:
    assert isinstance(result, ChangePlan)
    return result


KEY = change_key(checkpoint(2))
PERSONAL = Scope(
    key=ScopeKey(reach=Reach.PROJECT, project=PROJECT, user=UserId("Alice")),
    reason="personal",
)


def test_unchanged_and_out_of_sequence_come_before_the_pin_and_the_pin_before_ids_scopes_and_mode() -> None:
    # Every later fault at once: another identity, a used id, a missing
    # retirement and a personal entry in a store that refuses it.
    faulty = change(
        other_identity_addition("used", scope=PERSONAL),
        retirements=(Retirement(entry_id="missing", retired_at=RETIRED_AT),),
        start=1,
        end=2,
    )
    entries = {"used": stored("used", "another-change")}
    pinned = fake_fingerprint()

    # Already applied: unchanged, with the checkpoint held, whatever else is wrong.
    done = plan(
        faulty,
        held=checkpoint(2),
        entries=entries,
        pinned=pinned,
        accepts_personal=False,
    )
    assert done == ChangeResult(
        status=ChangeStatus.UNCHANGED, checkpoint=checkpoint(2)
    )
    # Not following what is held: out of sequence.
    behind = plan(
        faulty, held=checkpoint(5), entries=entries, pinned=pinned, accepts_personal=False
    )
    assert behind == ChangeResult(
        status=ChangeStatus.OUT_OF_SEQUENCE, checkpoint=checkpoint(5)
    )
    # A session the store holds nothing for, and a change that is not its first.
    none_held = plan(faulty, held=None, entries=entries, pinned=pinned)
    assert none_held == ChangeResult(
        status=ChangeStatus.OUT_OF_SEQUENCE, checkpoint=None
    )

    # Then the pin comes before the ids ...
    with pytest.raises(Failure) as pin:
        plan(
            faulty,
            held=checkpoint(1),
            entries=entries,
            pinned=pinned,
            accepts_personal=False,
        )
    assert pin.value.message.startswith("vector.fingerprint ")
    # ... the ids before the retirements ...
    same_identity = change(
        addition("used", scope=PERSONAL),
        retirements=(Retirement(entry_id="missing", retired_at=RETIRED_AT),),
        start=1,
    )
    with pytest.raises(Failure) as used:
        plan(same_identity, held=checkpoint(1), entries=entries, accepts_personal=False)
    assert used.value.message.startswith("entries.id ")
    # ... and the retirements before the scope and the mode.
    unused = change(
        addition("fresh", scope=PERSONAL),
        retirements=(Retirement(entry_id="missing", retired_at=RETIRED_AT),),
        start=1,
    )
    with pytest.raises(Failure) as retire:
        plan(unused, held=checkpoint(1), accepts_personal=False)
    assert retire.value.message.startswith("retirements.entry_id ")
    only_scope = change(addition("fresh", scope=PERSONAL), start=1)
    with pytest.raises(Failure) as scope:
        plan(only_scope, held=checkpoint(1), accepts_personal=False)
    assert scope.value.message.startswith("entry.scope ")


def test_repeated_change_skips_what_its_own_key_wrote_or_retired() -> None:
    first, second, third = addition("a"), addition("b"), addition("c")
    given = change(
        first,
        second,
        third,
        retirements=(
            Retirement(entry_id="a", retired_at=RETIRED_AT),
            Retirement(entry_id="old", retired_at=RETIRED_AT),
            Retirement(entry_id="older", retired_at=RETIRED_AT),
        ),
    )
    entries = {
        # Stored by this change but not yet retired: still to be retired.
        "a": stored("a", KEY),
        # Stored by this change: skipped.
        "b": stored("b", KEY),
        # Retired by this change before: skipped. Not yet retired: to retire.
        "old": stored("old", "earlier", retired_by=KEY),
        "older": stored("older", "earlier"),
    }
    result = the_plan(plan(given, entries=entries, pinned=fake_fingerprint()))
    assert result.change_key == KEY
    assert result.pin is None
    assert [planned.addition.entry.id for planned in result.additions] == ["c"]
    assert [r.entry_id for r in result.retirements] == ["older", "a"]
    # A first try plans everything and pins the identity.
    first_try = the_plan(plan(given, entries={
        "old": stored("old", "earlier"),
        "older": stored("older", "earlier"),
    }))
    assert first_try.pin == fake_fingerprint()
    assert [p.addition.entry.id for p in first_try.additions] == ["a", "b", "c"]
    assert [r.entry_id for r in first_try.retirements] == ["old", "older"]
    # The identity is pinned once.
    assert the_plan(plan(given, pinned=fake_fingerprint(), entries={
        "old": stored("old", "earlier"),
        "older": stored("older", "earlier"),
    })).pin is None


def test_checkpoints_alone_settle_unchanged_and_out_of_sequence() -> None:
    given = change(addition("e-1"), start=1, end=2)
    unchanged = settled_by_checkpoint(given, checkpoint(2))
    assert unchanged == ChangeResult(
        status=ChangeStatus.UNCHANGED, checkpoint=checkpoint(2)
    )
    stale = settled_by_checkpoint(given, checkpoint(7))
    assert stale == ChangeResult(
        status=ChangeStatus.OUT_OF_SEQUENCE, checkpoint=checkpoint(7)
    )
    assert settled_by_checkpoint(given, None) == ChangeResult(
        status=ChangeStatus.OUT_OF_SEQUENCE, checkpoint=None
    )
    # When the checkpoints do not decide, the answer is none: the rest is planned.
    assert settled_by_checkpoint(given, checkpoint(1)) is None
    assert settled_by_checkpoint(change(addition("e-1")), None) is None


def test_used_id_refused() -> None:
    secret = "secret-id-7731"
    given = change(addition(secret))
    for status_by in (None, "other"):
        entries = {secret: stored(secret, "another-change", retired_by=status_by)}
        with pytest.raises(Failure) as caught:
            plan(given, entries=entries)
        assert caught.value.message.startswith("entries.id ")
        assert secret not in caught.value.message


def test_non_active_addition_refused() -> None:
    # The constructors refuse it before any rule runs.
    retired = make(id="r").with_retirement(RETIRED_AT)
    vector = addition("r").vector
    assert_invalid("entry", lambda: Addition(entry=retired, vector=vector))
    assert retired.status is EntryStatus.RETIRED


def test_retirement_of_a_missing_or_another_changes_entry_refused() -> None:
    secret = "secret-entry-4412"
    retire = (Retirement(entry_id=secret, retired_at=RETIRED_AT),)
    given = change(retirements=retire)
    cases: list[dict[str, StoredEntry]] = [
        {},
        {secret: stored(secret, "earlier", retired_by="another-change")},
    ]
    for entries in cases:
        with pytest.raises(Failure) as caught:
            plan(given, entries=entries)
        assert caught.value.message.startswith("retirements.entry_id ")
        assert secret not in caught.value.message
    # An entry this change added and stored, but another change retired, is
    # refused too, and not dropped from the plan.
    mine = change(
        addition("mine"),
        retirements=(Retirement(entry_id="mine", retired_at=RETIRED_AT),),
    )
    with pytest.raises(Failure) as taken:
        plan(mine, entries={"mine": stored("mine", KEY, retired_by="another-change")})
    assert taken.value.message.startswith("retirements.entry_id ")
    # An entry retired by this change before is not an error; it is skipped.
    done = the_plan(plan(given, entries={secret: stored(secret, "e", retired_by=KEY)}))
    assert done.retirements == ()
    # An entry stored and active is retired.
    live = the_plan(plan(given, entries={secret: stored(secret, "earlier")}))
    assert live.retirements == retire


def test_entry_added_and_retired_in_one_change_is_planned_once() -> None:
    retirement = Retirement(entry_id="e-1", retired_at=RETIRED_AT)
    given = change(addition("e-1"), addition("e-2"), retirements=(retirement,))
    result = the_plan(plan(given))
    assert result.additions[0] == PlannedEntry(
        addition=given.additions[0], retirement=retirement
    )
    assert result.additions[1].retirement is None
    assert [p.addition.entry.id for p in result.additions] == ["e-1", "e-2"]
    assert result.retirements == ()
    # Applied again with the entry stored already retired by this change: nothing.
    again = the_plan(
        plan(
            given,
            entries={"e-1": stored("e-1", KEY, retired_by=KEY)},
            pinned=fake_fingerprint(),
        )
    )
    assert [p.addition.entry.id for p in again.additions] == ["e-2"]
    assert again.retirements == ()
    # A retirement must be of the entry it is planned with.
    with pytest.raises(Failure):
        PlannedEntry(
            addition=given.additions[0],
            retirement=Retirement(entry_id="e-2", retired_at=RETIRED_AT),
        )


def test_personal_entry_refused_when_accepts_personal_is_false() -> None:
    given = change(addition("p-1", scope=PERSONAL))
    assert the_plan(plan(given, accepts_personal=True)).additions
    with pytest.raises(Failure) as caught:
        plan(given, accepts_personal=False)
    assert caught.value.message.startswith("entry.scope ")
    assert "Alice" not in caught.value.message
    # An entry that is not personal is accepted either way.
    shared = change(addition("s-1", scope=SCOPE))
    assert the_plan(plan(shared, accepts_personal=False)).additions
    # Another identity: refused naming the vector, without the identity.
    other = change(other_identity_addition(), start=None)
    with pytest.raises(Failure) as identity:
        plan(other, pinned=fake_fingerprint())
    assert identity.value.message.startswith("vector.fingerprint ")
    assert "other" not in identity.value.message


def test_equal_checkpoints_give_equal_change_keys() -> None:
    assert change_key(checkpoint(2)) == change_key(checkpoint(2))
    assert change_key(checkpoint(2)) != change_key(checkpoint(3))
    assert change_key(checkpoint(2)) != change_key(checkpoint(2, session="s-2"))
    keys = {change_key(checkpoint(n)) for n in range(50)}
    assert len(keys) == 50
    assert {len(key) for key in keys} == {64}
    assert all(set(key) <= set("0123456789abcdef") for key in keys)
    # Text outside ASCII, and outside the first plane, still gives a plain key.
    odd = replace(checkpoint(1), file="/logs/\u00e9\U0001f600.jsonl")
    assert change_key(odd).isascii()
    # No user id is hashed: a checkpoint holds none.
    assert "user" not in {field for field in Checkpoint.__dataclass_fields__}


def test_the_module_imports_only_the_core_and_the_standard_library() -> None:
    source = Path(change_rules.__file__).read_text()
    imported: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imported |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
    for name in imported:
        assert name.startswith(("agent_pfc.core.common", "agent_pfc.core.utils")) or (
            name in {"json", "hashlib", "dataclasses", "collections.abc"}
        ), name
