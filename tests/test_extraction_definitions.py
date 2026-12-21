"""Messages, scope context, candidates and comparisons."""

import dataclasses
from collections.abc import Callable
from typing import Any

import pytest
from failure_checks import assert_invalid
from test_entries import PROJECT, SCOPE, SOURCE, SQLITE, TEXT, make

from agent_pfc.core.common.entries import (
    Entry,
    EntryKind,
    EntryStatus,
    NamedEntity,
    Reach,
    Scope,
    ScopeKey,
    Source,
)
from agent_pfc.core.common.extraction import (
    Candidate,
    Comparison,
    Message,
    MessageRole,
    Outcome,
    ScopeContext,
)
from agent_pfc.core.common.failures import Failure
from agent_pfc.core.common.users import UserId

SECRET = "s3cret-value"
MODULE_KEY = ScopeKey(reach=Reach.MODULE, project=PROJECT, module_path="src/billing")
OTHER_KEY = ScopeKey(reach=Reach.MODULE, project=PROJECT, module_path="src/orders")
GLOBAL_KEY = ScopeKey(reach=Reach.GLOBAL)


def refused(field: str, action: Callable[[], object]) -> None:
    """`action` is refused naming `field`, and the message holds no secret."""
    assert_invalid(field, action)
    with pytest.raises(Failure) as caught:
        action()
    assert SECRET not in caught.value.message


def scope(key: ScopeKey) -> Scope:
    return Scope(key=key, reason="Said about it.")


def candidate(**changes: Any) -> Candidate:
    values: dict[str, Any] = {
        "kind": EntryKind.INSTRUCTION,
        "text": TEXT,
        "entities": (SQLITE,),
        "sources": (Source(**SOURCE),),
        "scope": SCOPE,
    }
    return Candidate(**(values | changes))


def entry(entry_id: str, key: ScopeKey) -> Entry:
    return make(id=entry_id, scope=scope(key))


def message(**changes: Any) -> Message:
    values: dict[str, Any] = {
        "source": Source(**SOURCE),
        "role": MessageRole.USER,
        "text": "Never use SQLite for orders.",
    }
    return Message(**(values | changes))


def test_valid_messages_contexts_candidates_and_comparisons_are_accepted() -> None:
    assert message(role=MessageRole.AGENT).role is MessageRole.AGENT
    assert ScopeContext(project=PROJECT) == ScopeContext(
        project=PROJECT, module_paths=(), user=None
    )
    context = ScopeContext(project=PROJECT, module_paths=("a", "a/b"), user=UserId("sam"))
    assert context.module_paths == ("a", "a/b")
    assert candidate().moved_from is None
    assert candidate(moved_from=OTHER_KEY).moved_from == OTHER_KEY
    assert Comparison(outcome=Outcome.NEW).replaces == ()
    assert [role.value for role in MessageRole] == ["user", "agent"]
    assert [outcome.value for outcome in Outcome] == ["new", "duplicate", "replacement"]


@pytest.mark.parametrize(
    "fields",
    [
        {"outcome": Outcome.DUPLICATE, "duplicate_of": "e-1"},
        {
            "outcome": Outcome.DUPLICATE,
            "duplicate_of_earlier": 0,
            "replaces": ("e-2",),
        },
        {"outcome": Outcome.REPLACEMENT, "replaces_earlier": (1,)},
    ],
)
def test_the_constructed_comparisons_fields_are_asserted(
    fields: dict[str, Any],
) -> None:
    nothing: dict[str, Any] = {
        "duplicate_of": None,
        "duplicate_of_earlier": None,
        "replaces": (),
        "replaces_earlier": (),
    }
    assert dataclasses.asdict(Comparison(**fields)) == nothing | fields


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("source", SECRET),
        ("role", SECRET),
        ("text", ""),
        ("text", "  "),
        ("text", f"{SECRET}\0"),
    ],
)
def test_a_message_refuses_invalid_fields_without_the_value(
    field: str, value: object
) -> None:
    refused(field, lambda: message(**{field: value}))


def test_scope_context_takes_a_user_id_and_refuses_a_plain_string() -> None:
    user = UserId("DOMAIN\\alice")
    assert ScopeContext(project=PROJECT, user=user).user == user
    for plain in ("sam", "DOMAIN\\alice", " ", 1):
        refused("user", lambda: ScopeContext(project=PROJECT, user=plain))  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("project", SECRET),
        ("module_paths", [SECRET]),
        ("module_paths", (f"/{SECRET}",)),
        ("module_paths", (f"{SECRET}/../b",)),
        ("module_paths", (f"{SECRET}\\x",)),
        ("user", " "),
        ("user", f"{SECRET}\0"),
    ],
)
def test_a_scope_context_refuses_invalid_fields_without_the_value(
    field: str, value: object
) -> None:
    changes: dict[str, Any] = {"project": PROJECT, field: value}
    refused(field, lambda: ScopeContext(**changes))


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("kind", SECRET),
        ("scope", SECRET),
        ("text", " "),
        ("text", "x" * 501),
        ("entities", [SQLITE]),
        ("entities", (NamedEntity(text="MySQL", start=11, end=16),)),
        ("sources", ()),
        ("sources", [Source(**SOURCE)]),
        ("sources", (SECRET,)),
        ("moved_from", SECRET),
    ],
)
def test_a_candidate_checks_its_fields_as_an_entry_does(
    field: str, value: object
) -> None:
    refused(field, lambda: candidate(**{field: value}))
    # The same field is refused by an Entry for the same reasons.
    if field != "moved_from":
        with pytest.raises(Failure):
            make(**{field: value})


def test_a_candidate_failure_never_repeats_the_text() -> None:
    with pytest.raises(Failure) as caught:
        candidate(text=SECRET * 100, entities=(NamedEntity(text="x", start=0, end=1),))
    assert SECRET not in caught.value.message
    with pytest.raises(Failure) as caught:
        candidate(text=SECRET * 100)
    assert SECRET not in caught.value.message


@pytest.mark.parametrize(
    "changes",
    [
        {"outcome": "new"},
        {"outcome": Outcome.NEW, "duplicate_of": "e-1"},
        {"outcome": Outcome.NEW, "duplicate_of_earlier": 0},
        {"outcome": Outcome.NEW, "replaces": ("e-1",)},
        {"outcome": Outcome.NEW, "replaces_earlier": (0,)},
        {"outcome": Outcome.DUPLICATE},
        {
            "outcome": Outcome.DUPLICATE,
            "duplicate_of": "e-1",
            "duplicate_of_earlier": 0,
        },
        {"outcome": Outcome.REPLACEMENT},
        {"outcome": Outcome.REPLACEMENT, "replaces": ("e-1",), "duplicate_of": "e-2"},
        {
            "outcome": Outcome.REPLACEMENT,
            "replaces_earlier": (0,),
            "duplicate_of_earlier": 1,
        },
    ],
)
def test_a_comparison_names_only_what_its_outcome_allows(
    changes: dict[str, Any],
) -> None:
    assert_invalid("outcome", lambda: Comparison(**changes))


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("duplicate_of", " "),
        ("duplicate_of", f"{SECRET}\0"),
        ("duplicate_of", 3),
        ("duplicate_of_earlier", -1),
        ("duplicate_of_earlier", True),
        ("replaces", [SECRET]),
        ("replaces", (" ",)),
        ("replaces", (f"{SECRET}\0",)),
        ("replaces_earlier", (0.5,)),
        ("replaces_earlier", (-1,)),
    ],
)
def test_a_comparison_refuses_invalid_fields_without_the_value(
    field: str, value: object
) -> None:
    changes: dict[str, Any] = {"outcome": Outcome.REPLACEMENT, field: value}
    refused(field, lambda: Comparison(**changes))


def fits(comparison: Comparison, **changes: Any) -> None:
    arguments: dict[str, Any] = {
        "candidate": candidate(scope=scope(MODULE_KEY)),
        "stored": [entry("e-1", MODULE_KEY), entry("e-2", MODULE_KEY)],
        "earlier": [candidate(scope=scope(MODULE_KEY))],
    }
    comparison.require_fits(**(arguments | changes))


def test_require_fits_accepts_what_was_given_in_the_candidates_scope() -> None:
    fits(Comparison(outcome=Outcome.NEW))
    fits(Comparison(outcome=Outcome.DUPLICATE, duplicate_of="e-1"))
    fits(Comparison(outcome=Outcome.DUPLICATE, duplicate_of_earlier=0))
    fits(
        Comparison(
            outcome=Outcome.REPLACEMENT,
            replaces=("e-1", "e-2"),
            replaces_earlier=(0,),
        )
    )


@pytest.mark.parametrize(
    ("field", "changes"),
    [
        ("duplicate_of", {"outcome": Outcome.DUPLICATE, "duplicate_of": "e-9"}),
        ("replaces", {"outcome": Outcome.REPLACEMENT, "replaces": ("e-1", "e-9")}),
        (
            "duplicate_of_earlier",
            {"outcome": Outcome.DUPLICATE, "duplicate_of_earlier": 1},
        ),
        (
            "replaces_earlier",
            {"outcome": Outcome.REPLACEMENT, "replaces_earlier": (5,)},
        ),
    ],
)
def test_require_fits_refuses_an_id_or_position_not_given(
    field: str, changes: dict[str, Any]
) -> None:
    assert_invalid(field, lambda: fits(Comparison(**changes)))


def test_require_fits_refuses_a_duplicate_of_another_scope() -> None:
    other = entry("e-3", OTHER_KEY)
    stored = [entry("e-1", MODULE_KEY), other]
    assert_invalid(
        "duplicate_of",
        lambda: fits(
            Comparison(outcome=Outcome.DUPLICATE, duplicate_of="e-3"), stored=stored
        ),
    )
    # Not even the moved_from scope may be duplicated.
    moved = candidate(scope=scope(MODULE_KEY), moved_from=OTHER_KEY)
    assert_invalid(
        "duplicate_of",
        lambda: fits(
            Comparison(outcome=Outcome.DUPLICATE, duplicate_of="e-3"),
            candidate=moved,
            stored=stored,
        ),
    )
    earlier = [candidate(scope=scope(OTHER_KEY))]
    assert_invalid(
        "duplicate_of_earlier",
        lambda: fits(
            Comparison(outcome=Outcome.DUPLICATE, duplicate_of_earlier=0),
            earlier=earlier,
        ),
    )


def test_require_fits_refuses_a_replacement_outside_the_scope_and_moved_from() -> None:
    stored = [
        entry("e-1", MODULE_KEY),
        entry("e-3", OTHER_KEY),
        entry("e-4", GLOBAL_KEY),
    ]
    replace_other = Comparison(outcome=Outcome.REPLACEMENT, replaces=("e-3",))
    assert_invalid("replaces", lambda: fits(replace_other, stored=stored))
    moved = candidate(scope=scope(MODULE_KEY), moved_from=OTHER_KEY)
    assert_invalid(
        "replaces",
        lambda: fits(
            Comparison(outcome=Outcome.REPLACEMENT, replaces=("e-4",)),
            candidate=moved,
            stored=stored,
        ),
    )
    earlier = [candidate(scope=scope(GLOBAL_KEY))]
    assert_invalid(
        "replaces_earlier",
        lambda: fits(
            Comparison(outcome=Outcome.REPLACEMENT, replaces_earlier=(0,)),
            candidate=moved,
            earlier=earlier,
        ),
    )


def test_require_fits_accepts_a_moved_rule_replacing_entries_of_moved_from() -> None:
    moved = candidate(scope=scope(MODULE_KEY), moved_from=OTHER_KEY)
    stored = [entry("e-1", MODULE_KEY), entry("e-3", OTHER_KEY)]
    earlier = [candidate(scope=scope(OTHER_KEY))]
    # A duplicate at the destination that also replaces the entries moved from.
    fits(
        Comparison(
            outcome=Outcome.DUPLICATE,
            duplicate_of="e-1",
            replaces=("e-3",),
            replaces_earlier=(0,),
        ),
        candidate=moved,
        stored=stored,
        earlier=earlier,
    )


def test_require_fits_changes_nothing() -> None:
    comparison = Comparison(outcome=Outcome.REPLACEMENT, replaces=("e-1",))
    stored = [entry("e-1", MODULE_KEY)]
    earlier = [candidate(scope=scope(MODULE_KEY))]
    wanted = candidate(scope=scope(MODULE_KEY))
    before = (comparison, list(stored), list(earlier), wanted)
    fits(comparison, stored=stored, earlier=earlier, candidate=wanted)
    assert (comparison, stored, earlier, wanted) == before
    assert stored[0].status is EntryStatus.ACTIVE


@pytest.mark.parametrize(
    ("field", "changes"),
    [
        (
            "replaces",
            {
                "outcome": Outcome.DUPLICATE,
                "duplicate_of": "e-1",
                "replaces": ("e-2", "e-1"),
            },
        ),
        (
            "replaces_earlier",
            {
                "outcome": Outcome.DUPLICATE,
                "duplicate_of_earlier": 0,
                "replaces_earlier": (0,),
            },
        ),
    ],
)
def test_a_duplicate_that_replaces_what_it_duplicates_is_refused(
    field: str, changes: dict[str, Any]
) -> None:
    assert_invalid(field, lambda: Comparison(**changes))


@pytest.mark.parametrize(
    ("field", "value"),
    [("replaces", ("e-1", "e-2", "e-1")), ("replaces_earlier", (1, 1))],
)
def test_a_repeated_id_or_position_in_replaces_is_refused(
    field: str, value: object
) -> None:
    changes: dict[str, Any] = {"outcome": Outcome.REPLACEMENT, field: value}
    assert_invalid(field, lambda: Comparison(**changes))


@pytest.mark.parametrize(
    "changes",
    [
        {"text": " "},
        {"text": "x" * 501},
        {"entities": [SQLITE]},
        {"entities": (NamedEntity(text="MySQL", start=11, end=16),)},
        {"sources": ()},
        {"sources": [Source(**SOURCE)]},
        {"sources": ("elsewhere",)},
    ],
)
def test_candidate_and_entry_refuse_the_same_bad_text_entities_and_sources(
    changes: dict[str, Any],
) -> None:
    messages = []
    for build in (candidate, make):
        with pytest.raises(Failure) as caught:
            build(**changes)
        messages.append(caught.value.message)
    assert messages[0] == messages[1]


def test_candidate_module_paths_still_refuse_the_project_folder() -> None:
    assert_invalid(
        "module_paths", lambda: ScopeContext(project=PROJECT, module_paths=("",))
    )
    assert_invalid(
        "module_path",
        lambda: ScopeKey(reach=Reach.MODULE, project=PROJECT, module_path=""),
    )
