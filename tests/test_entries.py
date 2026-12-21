"""Memory entries and what they carry."""

import dataclasses
from typing import Any

import pytest
from failure_checks import assert_invalid

from agent_pfc.core.common.contract_codec import decode_value, encode_value
from agent_pfc.core.common.entries import (
    Entry,
    EntryKind,
    EntryStatus,
    NamedEntity,
    ProjectId,
    Provenance,
    Reach,
    Scope,
    ScopeKey,
    Source,
)
from agent_pfc.core.common.users import UserId

TEXT = "Do not use SQLite for orders."
SQLITE = NamedEntity(text="SQLite", start=11, end=17)
RETIRED_AT = "2026-11-27T12:00:00+05:30"

SOURCE: dict[str, Any] = {
    "agent": "claude-code",
    "session_id": "s-1",
    "file": "/logs/s-1.jsonl",
    "position": 3,
    "spoken_at": "2026-11-26T09:30:00Z",
    "stated_by": UserId("sam"),
}
PROVENANCE: dict[str, Any] = {
    "extraction_model": "local/gemma",
    "embedding_model": "local/qwen",
}
PROJECT = ProjectId("p-1")
SCOPE = Scope(
    key=ScopeKey(reach=Reach.PROJECT, project=PROJECT),
    reason="Said about this project.",
)


def make(**changes: Any) -> Entry:
    values: dict[str, Any] = {
        "id": "e-1",
        "scope": SCOPE,
        "kind": EntryKind.INSTRUCTION,
        "text": TEXT,
        "entities": (SQLITE,),
        "sources": (Source(**SOURCE),),
        "provenance": Provenance(**PROVENANCE),
        "status": EntryStatus.ACTIVE,
    }
    return Entry(**(values | changes))


def test_entry_kind_and_status_values_equal_the_contract() -> None:
    assert [kind.value for kind in EntryKind] == ["instruction", "data_point"]
    assert [status.value for status in EntryStatus] == ["active", "retired"]


@pytest.mark.parametrize("kind", [None, ""])
def test_empty_kind_is_rejected_naming_kind(kind: object) -> None:
    assert_invalid("kind", lambda: make(kind=kind))


@pytest.mark.parametrize("scope", [None, ""])
def test_empty_scope_is_rejected_naming_scope(scope: object) -> None:
    assert_invalid("scope", lambda: make(scope=scope))


def test_missing_kind_or_scope_is_reported_before_other_faults() -> None:
    assert_invalid("kind", lambda: make(kind=None, id="", text=""))
    assert_invalid("scope", lambda: make(scope=None, id="", text=""))


@pytest.mark.parametrize(
    ("reach", "project", "module_path"),
    [
        (Reach.GLOBAL, None, None),
        (Reach.PROJECT, PROJECT, None),
        (Reach.MODULE, PROJECT, "src/billing"),
    ],
)
def test_entry_keeps_a_personal_scope_of_every_reach(
    reach: Reach, project: ProjectId | None, module_path: str | None
) -> None:
    key = ScopeKey(reach=reach, project=project, module_path=module_path, user=UserId("u-1")
    )
    entry = make(scope=Scope(key=key, reason="The user said it is their preference."))
    assert entry.scope.key.reach is reach
    assert entry.scope.key.user == UserId("u-1")


def test_text_with_negation_condition_and_spaces_is_kept_exactly() -> None:
    text = "  Never use SQLite for orders unless a test needs it.  "
    entry = make(text=text, entities=())
    assert entry.text == text


@pytest.mark.parametrize("agent", ["claude\udcff", "claude\0"])
def test_a_source_that_cannot_be_kept_is_rejected_naming_the_field(
    agent: str,
) -> None:
    assert_invalid(
        "agent",
        lambda: Source(
            agent=agent,
            session_id="s",
            file="f",
            position=0,
            spoken_at="2026-11-30T10:00:00+00:00",
            stated_by=UserId("sam"),
        ),
    )


def test_source_has_only_agent_session_file_position_time_and_speaker() -> None:
    names = [field.name for field in dataclasses.fields(Source)]
    assert names == [
        "agent",
        "session_id",
        "file",
        "position",
        "spoken_at",
        "stated_by",
    ]
    assert [field.name for field in dataclasses.fields(Entry)] == [
        "id",
        "scope",
        "kind",
        "text",
        "entities",
        "sources",
        "provenance",
        "status",
        "retired_at",
        "replaced_by",
    ]


def test_text_of_501_characters_is_rejected_and_500_accepted() -> None:
    assert len(make(text="x" * 500, entities=()).text) == 500
    assert_invalid("text", lambda: make(text="x" * 501, entities=()))


@pytest.mark.parametrize(
    "entity",
    [
        NamedEntity(text="SQLite", start=10, end=16),
        NamedEntity(text="sqlite", start=11, end=17),
        NamedEntity(text="orders..", start=22, end=30),
        NamedEntity(text="SQLite", start=100, end=106),
    ],
)
def test_entity_that_differs_from_the_text_is_rejected(entity: NamedEntity) -> None:
    assert_invalid("entities", lambda: make(entities=(SQLITE, entity)))


def test_tags_after_non_latin_text_and_repeated_names_are_accepted() -> None:
    text = "डेटा 🚀 Redis, not Redis Cluster"
    first, second = text.index("Redis"), text.rindex("Redis")
    entities = tuple(
        NamedEntity(text="Redis", start=start, end=start + 5)
        for start in (first, second)
    )
    assert make(text=text, entities=entities).entities == entities
    assert make(entities=()).entities == ()


@pytest.mark.parametrize("replaced_by", [None, "e-2"])
def test_with_retirement_returns_a_new_entry_and_leaves_the_receiver_active(
    replaced_by: str | None,
) -> None:
    entry = make()
    before = dataclasses.asdict(entry)
    retired = entry.with_retirement(RETIRED_AT, replaced_by)
    assert retired is not entry
    assert entry == make()
    assert entry.status is EntryStatus.ACTIVE
    assert dataclasses.asdict(retired) == before | {
        "status": EntryStatus.RETIRED,
        "retired_at": RETIRED_AT,
        "replaced_by": replaced_by,
    }


@pytest.mark.parametrize("replaced_by", [None, "e-3"])
def test_a_retired_entry_cannot_be_retired_again(replaced_by: str | None) -> None:
    retired = make().with_retirement(RETIRED_AT, "e-2")
    before = dataclasses.asdict(retired)
    assert_invalid(
        "status",
        lambda: retired.with_retirement("2026-11-28T00:00:00Z", replaced_by),
    )
    assert dataclasses.asdict(retired) == before


@pytest.mark.parametrize(
    ("field", "retired_at", "replaced_by"),
    [
        ("retired_at", "2026-11-27T12:00:00", None),
        ("retired_at", "", "e-2"),
        ("retired_at", None, None),
        ("replaced_by", RETIRED_AT, " "),
        ("replaced_by", RETIRED_AT, "e-1"),
        ("replaced_by", RETIRED_AT, 2),
    ],
)
def test_with_retirement_refuses_an_invalid_value(
    field: str, retired_at: Any, replaced_by: Any
) -> None:
    entry = make()
    assert_invalid(field, lambda: entry.with_retirement(retired_at, replaced_by))
    assert entry == make()


def test_with_retirement_without_a_time_is_a_programming_error() -> None:
    with pytest.raises(TypeError):
        make().with_retirement()  # type: ignore[call-arg]


def test_retired_entry_needs_a_time_and_active_entry_has_none() -> None:
    retired = EntryStatus.RETIRED
    for replaced_by in (None, "e-2"):
        entry = make(status=retired, retired_at=RETIRED_AT, replaced_by=replaced_by)
        assert entry.status is retired
    assert_invalid("retired_at", lambda: make(status=retired))
    assert_invalid("retired_at", lambda: make(status=retired, replaced_by="e-2"))
    assert_invalid("retired_at", lambda: make(status=retired, retired_at="today"))
    assert_invalid(
        "replaced_by",
        lambda: make(status=retired, retired_at=RETIRED_AT, replaced_by="e-1"),
    )
    assert_invalid("retired_at", lambda: make(retired_at=RETIRED_AT))
    assert_invalid("replaced_by", lambda: make(replaced_by="e-2"))


def test_assigning_a_field_of_an_entry_directly_is_rejected() -> None:
    entry = make()
    for field in dataclasses.fields(Entry):
        with pytest.raises(dataclasses.FrozenInstanceError):
            setattr(entry, field.name, None)
    assert entry == make()


def test_an_entry_can_be_hashed_and_put_in_a_set() -> None:
    first, second = make(), make()
    assert first is not second and first == second
    assert hash(first) == hash(second)
    retired = first.with_retirement(RETIRED_AT)
    assert {first, second, retired, make(id="e-2")} == {first, retired, make(id="e-2")}
    assert len({first, second, retired, make(id="e-2")}) == 3


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("id", " "),
        ("id", 1),
        ("kind", "instruction"),
        ("scope", SCOPE.key),
        ("text", " "),
        ("text", None),
        ("entities", [SQLITE]),
        ("entities", ("SQLite",)),
        ("sources", []),
        ("sources", [Source(**SOURCE)]),
        ("sources", ("s-1",)),
        ("sources", ()),
        ("provenance", None),
        ("status", "active"),
    ],
)
def test_wrong_entry_values_are_rejected_naming_the_field(
    field: str, value: object
) -> None:
    assert_invalid(field, lambda: make(**{field: value}))


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("agent", ""),
        ("session_id", None),
        ("file", " "),
        ("position", -1),
        ("position", True),
        ("spoken_at", "2026-11-26T09:30:00"),
    ],
)
def test_invalid_source_values_are_rejected_naming_the_field(
    field: str, value: object
) -> None:
    assert_invalid(field, lambda: Source(**(SOURCE | {field: value})))


def test_source_refuses_a_missing_or_plain_string_stated_by() -> None:
    # Built in code, a plain string is refused by the Source itself.
    for plain in ("sam", "DOMAIN\\alice", "", None, 1):
        assert_invalid("stated_by", lambda: Source(**(SOURCE | {"stated_by": plain})))
    assert Source(**SOURCE).stated_by == UserId("sam")
    # Left out of the call, it is a required argument, like every other field.
    without = {key: value for key, value in SOURCE.items() if key != "stated_by"}
    with pytest.raises(TypeError, match="stated_by"):
        Source(**without)
    # Where a source arrives from another process, a missing or plain-string
    # stated_by is refused as invalid input, naming the field.
    sent = encode_value(Source(**SOURCE))
    assert isinstance(sent, dict)
    missing = {key: value for key, value in sent.items() if key != "stated_by"}
    for data in (missing, sent | {"stated_by": "sam"}, sent | {"stated_by": None}):
        assert_invalid("source.stated_by", lambda: decode_value(Source, data, "source"))
    assert decode_value(Source, sent, "source") == Source(**SOURCE)


def test_an_entry_keeps_the_stated_by_of_each_of_its_sources() -> None:
    first = Source(**(SOURCE | {"stated_by": UserId("DOMAIN\\Alice")}))
    second = Source(**(SOURCE | {"position": 4, "stated_by": UserId("bob")}))
    entry = make(sources=(first, second))
    assert [source.stated_by for source in entry.sources] == [
        UserId("DOMAIN\\Alice"),
        UserId("bob"),
    ]
    # The text of each is kept as it was detected, not as it is compared.
    assert [source.stated_by.value for source in entry.sources] == [
        "DOMAIN\\Alice",
        "bob",
    ]


@pytest.mark.parametrize("field", ["extraction_model", "embedding_model"])
def test_invalid_provenance_values_are_rejected_naming_the_field(field: str) -> None:
    assert_invalid(field, lambda: Provenance(**(PROVENANCE | {field: ""})))


@pytest.mark.parametrize("field", ["extraction_model", "embedding_model"])
@pytest.mark.parametrize("name", ["gemma", "/gemma", "local/", "local/ ", " /gemma"])
def test_provenance_refuses_a_bare_model_name_and_accepts_provider_model(
    field: str, name: str
) -> None:
    assert_invalid(field, lambda: Provenance(**(PROVENANCE | {field: name})))
    full = "huggingface/Qwen/Qwen3-Embedding-0.6B-GGUF"
    assert getattr(Provenance(**(PROVENANCE | {field: full})), field) == full


@pytest.mark.parametrize(
    ("field", "values"),
    [
        ("entities.text", {"text": " ", "start": 0, "end": 1}),
        ("entities.start", {"text": "Go", "start": -1, "end": 1}),
        ("entities.end", {"text": "Go", "start": 0, "end": True}),
        ("entities.end", {"text": "Go", "start": 0, "end": 3}),
    ],
)
def test_invalid_entity_values_are_rejected_naming_the_field(
    field: str, values: dict[str, Any]
) -> None:
    assert_invalid(field, lambda: NamedEntity(**values))


def test_project_identifiers_compare_by_value_and_are_hashable() -> None:
    assert ProjectId("p-1") == ProjectId("p-1")
    assert len({ProjectId("p-1"), ProjectId("p-1"), ProjectId("p-2")}) == 2
    assert_invalid("project", lambda: ProjectId(None))  # type: ignore[arg-type]
    assert_invalid("project", lambda: ProjectId(" "))
