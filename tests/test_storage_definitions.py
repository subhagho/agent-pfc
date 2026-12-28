"""Vectors, terms, additions, changes, results, lookups and matches."""

import copy
import pickle
from collections.abc import Callable
from dataclasses import fields, replace
from typing import Any

import numpy as np
import pytest
from failure_checks import assert_invalid
from fake_embedder import FakeEmbedder, fake_fingerprint
from test_entries import make

from agent_pfc.core.common.checkpoints import Checkpoint
from agent_pfc.core.common.entries import EntryStatus, Retirement
from agent_pfc.core.common.failures import Failure
from agent_pfc.core.common.storage import (
    Addition,
    Change,
    ChangeResult,
    ChangeStatus,
    CompactionResult,
    Lookup,
    Matches,
    ScoredEntry,
    StoredVector,
    Term,
)

SECRET = "s3cret-value"
OTHER = replace(fake_fingerprint(), model_digest="other")


def refused(field: str, action: Callable[[], object]) -> None:
    assert_invalid(field, action)
    with pytest.raises(Failure) as caught:
        action()
    assert SECRET not in caught.value.message


def vector(text: str = "a", fingerprint: Any = None) -> StoredVector:
    embedder = FakeEmbedder()
    values = embedder.encode([text])[0]
    return StoredVector(fingerprint=fingerprint or embedder.fingerprint, values=values)


def checkpoint(
    position: int = 1, session: str = "s-1", agent: str = "claude"
) -> Checkpoint:
    return Checkpoint(
        agent=agent,
        session_id=session,
        file="/logs/s.jsonl",
        position=position,
        last_message_id="m-1",
        last_message_at="2026-11-26T09:30:00Z",
    )


def addition(
    entry_id: str = "e-1", terms: int = 0, fingerprint: Any = None
) -> Addition:
    return Addition(
        entry=make(id=entry_id),
        vector=vector(entry_id, fingerprint),
        terms=tuple(
            Term(text=f"term {i}", vector=vector(f"t{i}", fingerprint))
            for i in range(terms)
        ),
    )


def scored(entry_id: str, score: float = 0.5) -> ScoredEntry:
    return ScoredEntry(entry=make(id=entry_id), score=score)


def test_a_stored_vector_accepts_a_vector_that_fits_its_identity() -> None:
    assert vector().values.shape == (8,)


@pytest.mark.parametrize(
    "values",
    [
        np.ones(3, np.float32) / np.sqrt(3),
        np.ones(8, np.float64) / np.sqrt(8),
        np.full(8, np.nan, np.float32),
        np.ones(8, np.float32),
        np.zeros(8, np.float32),
        [0.1] * 8,
    ],
    ids=["size", "type", "nan", "norm", "zero", "list"],
)
def test_a_stored_vector_refuses_values_that_do_not_fit(values: Any) -> None:
    fingerprint = fake_fingerprint()
    refused("values", lambda: StoredVector(fingerprint=fingerprint, values=values))
    wrong: Any = SECRET
    refused("fingerprint", lambda: StoredVector(fingerprint=wrong, values=np.ones(8)))


def test_a_term_needs_text_and_a_vector() -> None:
    assert Term(text="term", vector=vector()).text == "term"
    refused("text", lambda: Term(text=" ", vector=vector()))
    refused("text", lambda: Term(text=f"{SECRET}\0", vector=vector()))
    wrong: Any = SECRET
    refused("vector", lambda: Term(text="term", vector=wrong))


def test_an_addition_holds_an_active_entry_its_vector_and_any_number_of_terms() -> None:
    assert addition().terms == ()
    assert len(addition(terms=3).terms) == 3
    assert addition().fingerprint == fake_fingerprint()


@pytest.mark.parametrize(
    ("field", "changes"),
    [
        ("entry", {"entry": SECRET}),
        ("entry", {"entry": make().with_retirement("2026-11-27T12:00:00Z")}),
        ("vector", {"vector": SECRET}),
        ("terms", {"terms": [SECRET]}),
        ("terms", {"terms": (SECRET,)}),
        ("terms", {"terms": (Term(text="t", vector=vector("t", OTHER)),)}),
    ],
)
def test_an_addition_refuses_invalid_fields_and_mixed_identities(
    field: str, changes: dict[str, Any]
) -> None:
    values: dict[str, Any] = {"entry": make(), "vector": vector()} | changes
    refused(field, lambda: Addition(**values))


def test_a_change_holds_checkpoints_of_one_session_and_distinct_additions() -> None:
    first = Change(from_checkpoint=None, to_checkpoint=checkpoint(1))
    assert first.additions == () and first.retirements == ()
    change = Change(
        from_checkpoint=checkpoint(1),
        to_checkpoint=checkpoint(2),
        additions=(addition("e-1"), addition("e-2", terms=2)),
        retirements=(Retirement(entry_id="e-0", retired_at="2026-11-27T12:00:00Z"),),
    )
    assert len(change.additions) == 2


@pytest.mark.parametrize(
    ("field", "changes"),
    [
        ("to_checkpoint", {"to_checkpoint": SECRET}),
        ("from_checkpoint", {"from_checkpoint": SECRET}),
        ("from_checkpoint", {"from_checkpoint": checkpoint(session="other")}),
        ("from_checkpoint", {"from_checkpoint": checkpoint(agent="other")}),
        ("additions", {"additions": [addition()]}),
        ("additions", {"additions": (SECRET,)}),
        ("additions", {"additions": (addition("e-1"), addition("e-1"))}),
        (
            "additions",
            {"additions": (addition("e-1"), addition("e-2", fingerprint=OTHER))},
        ),
        ("retirements", {"retirements": (SECRET,)}),
        ("retirements", {"retirements": [SECRET]}),
    ],
)
def test_a_change_refuses_invalid_values_and_mixed_identities(
    field: str, changes: dict[str, Any]
) -> None:
    values: dict[str, Any] = {
        "from_checkpoint": None,
        "to_checkpoint": checkpoint(),
    } | changes
    refused(field, lambda: Change(**values))


def test_results_accept_valid_values_and_refuse_invalid_ones() -> None:
    assert [status.value for status in ChangeStatus] == [
        "applied",
        "unchanged",
        "out_of_sequence",
    ]
    ChangeResult(status=ChangeStatus.APPLIED, checkpoint=checkpoint())
    ChangeResult(status=ChangeStatus.OUT_OF_SEQUENCE, checkpoint=None)
    wrong: Any = SECRET
    applied, unchanged = ChangeStatus.APPLIED, ChangeStatus.UNCHANGED
    refused("status", lambda: ChangeResult(status=wrong, checkpoint=checkpoint()))
    refused("checkpoint", lambda: ChangeResult(status=applied, checkpoint=None))
    refused("checkpoint", lambda: ChangeResult(status=unchanged, checkpoint=None))
    refused("checkpoint", lambda: ChangeResult(status=applied, checkpoint=wrong))
    counts = CompactionResult(moved_to_history=0, purged=2, versions_removed=1)
    assert counts.purged == 2


@pytest.mark.parametrize("field", ["moved_to_history", "purged", "versions_removed"])
@pytest.mark.parametrize("value", [-1, 1.5, True, SECRET])
def test_a_compaction_result_refuses_invalid_counts(field: str, value: object) -> None:
    values: dict[str, Any] = {"moved_to_history": 0, "purged": 0, "versions_removed": 0}
    refused(field, lambda: CompactionResult(**(values | {field: value})))


def test_lookups_scored_entries_and_matches_accept_valid_values() -> None:
    assert Lookup(vector=vector()).names == ()
    assert Lookup(vector=vector(), names=("SQLite",)).names == ("SQLite",)
    assert scored("e-1", 3).score == 3
    assert scored("e-1", -2.5).score == -2.5
    assert Matches() == Matches(by_text=(), by_terms=())
    # An entry may be in both lists, once in each.
    both = Matches(by_text=(scored("e-1"), scored("e-2")), by_terms=(scored("e-1"),))
    assert len(both.by_text) == 2 and len(both.by_terms) == 1


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("vector", SECRET),
        ("names", [SECRET]),
        ("names", (" ",)),
        ("names", (f"{SECRET}\0",)),
    ],
)
def test_a_lookup_refuses_invalid_fields_without_the_value(
    field: str, value: object
) -> None:
    values: dict[str, Any] = {"vector": vector(), field: value}
    refused(field, lambda: Lookup(**values))


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("entry", SECRET),
        ("score", float("nan")),
        ("score", float("inf")),
        ("score", True),
        ("score", SECRET),
    ],
)
def test_a_scored_entry_refuses_invalid_fields_without_the_value(
    field: str, value: object
) -> None:
    values: dict[str, Any] = {"entry": make(), "score": 1.0, field: value}
    refused(field, lambda: ScoredEntry(**values))


@pytest.mark.parametrize("field", ["by_text", "by_terms"])
def test_matches_refuse_invalid_lists_and_an_entry_twice_in_one_list(
    field: str,
) -> None:
    twice = (scored("e-1"), scored("e-2"), scored("e-1", 0.1))
    refused(field, lambda: Matches(**{field: twice}))
    for bad in ([scored("e-1")], (SECRET,)):
        changes: dict[str, Any] = {field: bad}
        refused(field, lambda: Matches(**changes))


def test_writing_to_the_source_array_leaves_a_stored_vector_read_only() -> None:
    source = FakeEmbedder().encode(["a"])[0].copy()
    expected = source.copy()
    held = StoredVector(fingerprint=fake_fingerprint(), values=source)
    source[:] = 0
    np.testing.assert_array_equal(held.values, expected)
    assert held.values.dtype == expected.dtype
    with pytest.raises(ValueError):
        held.values[0] = 1.0
    with pytest.raises(ValueError):
        held.values.setflags(write=True)


def _copies(held: StoredVector) -> dict[str, StoredVector]:
    return {
        "copy": copy.copy(held),
        "deepcopy": copy.deepcopy(held),
        "pickle": pickle.loads(pickle.dumps(held)),
    }


def test_a_stored_vector_stays_read_only_after_copy_deepcopy_and_pickle() -> None:
    held = vector("a")
    for name, made in _copies(held).items():
        assert made is not held, name
        assert made.fingerprint == held.fingerprint, name
        np.testing.assert_array_equal(made.values, held.values)
        assert not made.values.flags.writeable, name
        with pytest.raises(ValueError):
            made.values[0] = 1.0
        with pytest.raises(ValueError):
            made.values.setflags(write=True)


def test_a_copy_of_a_stored_vector_owns_its_values() -> None:
    held = vector("a")
    made = copy.deepcopy(held)
    assert not np.shares_memory(made.values, held.values)


def test_a_stored_vector_that_does_not_fit_is_still_refused_after_rebuilding() -> None:
    # The rebuild checks the values again, so state that no longer fits is refused.
    other = replace(fake_fingerprint(), dimension=3)
    reduced = vector("a").__reduce__()
    refused("values", lambda: reduced[0](other, reduced[1][1]))


def test_addition_refuses_repeated_term_texts() -> None:
    terms = (
        Term(text="database", vector=vector("a")),
        Term(text="database", vector=vector("b")),
    )
    refused("terms", lambda: Addition(entry=make(), vector=vector(), terms=terms))


def test_change_refuses_repeated_retirements() -> None:
    retirement = Retirement(entry_id="e-0", retired_at="2026-11-27T12:00:00Z")
    refused(
        "retirements",
        lambda: Change(
            from_checkpoint=None,
            to_checkpoint=checkpoint(),
            retirements=(retirement, retirement),
        ),
    )


def test_a_change_refuses_a_from_checkpoint_of_another_session() -> None:
    for other in (checkpoint(1, session="s-2"), checkpoint(1, agent="codex")):
        refused(
            "from_checkpoint",
            lambda: Change(from_checkpoint=other, to_checkpoint=checkpoint(2)),
        )


def test_a_backward_checkpoint_of_the_same_file_is_accepted_by_a_change() -> None:
    backward = Change(from_checkpoint=checkpoint(2), to_checkpoint=checkpoint(1))
    assert backward.to_checkpoint.position == 1
    Change(from_checkpoint=checkpoint(2), to_checkpoint=checkpoint(2))


def test_change_has_no_graph_field() -> None:
    assert [field.name for field in fields(Change)] == [
        "from_checkpoint",
        "to_checkpoint",
        "additions",
        "retirements",
    ]
    # What a change holds besides is as it was.
    assert [field.name for field in fields(Addition)] == ["entry", "vector", "terms"]
    assert [field.name for field in fields(ChangeResult)] == ["status", "checkpoint"]
    assert [field.name for field in fields(Retirement)] == [
        "entry_id",
        "retired_at",
        "replaced_by",
    ]
    assert [field.name for field in fields(Checkpoint)] == [
        "agent",
        "session_id",
        "file",
        "position",
        "last_message_id",
        "last_message_at",
    ]
