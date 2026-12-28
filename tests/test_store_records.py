"""The table shapes of the LanceDB store and the codec of an entry record."""

import json
import traceback

import pyarrow as pa  # type: ignore[import-untyped,unused-ignore]
import pytest
from test_entries import PROJECT, SOURCE, make

from agent_pfc.core.common.checkpoints import Checkpoint
from agent_pfc.core.common.entries import (
    Entry,
    Reach,
    Scope,
    ScopeKey,
    Source,
)
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.projects import Project, Registration
from agent_pfc.core.common.users import UserId
from agent_pfc.core.store_lancedb import tables
from agent_pfc.core.store_lancedb.keys import exact_key, safe_key
from agent_pfc.core.store_lancedb.records import (
    checkpoint_row,
    decode_checkpoint,
    decode_entry,
    decode_project,
    project_row,
    entry_json,
    entry_row,
    scope_columns,
)

LONE_SURROGATE = "user\ud800x"
# A high surrogate followed by a low one, as two code points: a JSON parser reads
# the escapes of such a pair back as one character, which would change the user.
SURROGATE_PAIR = "pair\ud834\udd20x"
USERS = ("ns:Alice", "Alice", LONE_SURROGATE, SURROGATE_PAIR, "ÄÖ", "DOMAIN\\alice")
RETIRED_AT = "2026-11-27T10:00:00Z"


def scoped(key: ScopeKey, speaker: str, **changes: object) -> Entry:
    source = Source(**(SOURCE | {"stated_by": UserId(speaker)}))
    return make(
        scope=Scope(key=key, reason="For the record."), sources=(source,), **changes
    )


def entries() -> list[Entry]:
    keys = [
        ScopeKey(reach=Reach.GLOBAL),
        ScopeKey(reach=Reach.PROJECT, project=PROJECT),
        ScopeKey(reach=Reach.MODULE, project=PROJECT, module_path="src/Core"),
    ]
    found = [scoped(key, "Sam-Mixed") for key in keys]
    for user in USERS:
        key = ScopeKey(
            reach=Reach.MODULE,
            project=PROJECT,
            module_path="src/core",
            user=UserId(user),
        )
        found.append(scoped(key, user))
    found.append(scoped(keys[1], "Sam").with_retirement(RETIRED_AT, "e-2"))
    return found


def test_entry_round_trips_through_the_record_codec() -> None:
    for entry in entries():
        row = entry_row(entry, written_by="w", retired_by=None)
        decoded = decode_entry(row["entry_json"])
        assert decoded == entry
        # == lower-cases a user id, so compare the text exactly as well.
        assert repr(decoded) == repr(entry)
    pair = next(
        entry
        for entry in entries()
        if entry.scope.key.user is not None
        and entry.scope.key.user.value == SURROGATE_PAIR
    )
    stored = decode_entry(entry_json(pair))
    assert stored.scope.key.user is not None
    assert stored.sources[0].stated_by.value == SURROGATE_PAIR
    assert stored.scope.key.user.value == SURROGATE_PAIR
    assert len(stored.scope.key.user.value) == len(SURROGATE_PAIR)
    personal = entries()[-2]
    assert personal.scope.key.user is not None
    assert decode_entry(entry_json(personal)).scope.key.user == personal.scope.key.user


def test_stored_json_is_ascii_and_no_name_holds_a_user_id() -> None:
    for entry in entries():
        text = entry_row(entry, written_by="w", retired_by=None)["entry_json"]
        assert text.isascii()
        json.loads(text)
    surrogate = scoped(
        ScopeKey(reach=Reach.PROJECT, project=PROJECT, user=UserId(LONE_SURROGATE)),
        LONE_SURROGATE,
    )
    row = entry_row(surrogate, written_by="w", retired_by=None)
    # The user is a key of lower-cased hex in the column, not text.
    assert row["user_key"] == safe_key(LONE_SURROGATE)
    assert set(row["user_key"]) <= set("0123456789abcdef")
    assert scope_columns(surrogate.scope.key)["module_key"] is None

    schemas = [
        tables.entries_schema(8, "float32"),
        tables.terms_schema(8, "float32"),
        tables.history_schema(),
        tables.checkpoints_schema(),
        tables.projects_schema(),
        tables.store_meta_schema(),
    ]
    names = [
        *tables.TABLE_NAMES,
        *(name for schema in schemas for name in schema.names),
    ]
    assert tables.TABLE_NAMES == (
        "entries",
        "terms",
        "history",
        "checkpoints",
        "projects",
        "store_meta",
    )
    for user in USERS:
        assert not any(user.lower() in name.lower() for name in names)
        assert not any(safe_key(user) in name for name in names)
    # A key is hex of the text; the module path is kept exactly, never lower-cased.
    upper_key = ScopeKey(reach=Reach.MODULE, project=PROJECT, module_path="src/Core")
    upper = entry_row(scoped(upper_key, "x"), written_by="w", retired_by=None)
    assert upper["module_key"] == exact_key("src/Core")


def columns(schema: pa.Schema) -> dict[str, tuple[str, bool]]:
    return {field.name: (str(field.type), field.nullable) for field in schema}


def test_table_shapes_have_the_stated_columns_and_a_null_vector() -> None:
    record = {
        "id": ("string", False),
        "status": ("string", False),
        "reach": ("string", False),
        "project": ("string", True),
        "module_key": ("string", True),
        "user_key": ("string", True),
        "entry_json": ("string", False),
        "written_by": ("string", False),
        "retired_by": ("string", True),
    }
    kinds = (("float16", "halffloat"), ("float32", "float"), ("float64", "double"))
    for dtype, arrow in kinds:
        vector = f"fixed_size_list<item: {arrow}>[8]"
        assert columns(tables.entries_schema(8, dtype)) == {
            **record,
            "vector": (vector, True),
        }
        assert columns(tables.terms_schema(8, dtype)) == {
            "entry_id": ("string", False),
            "term_key": ("string", False),
            "term_json": ("string", False),
            "vector": (vector, False),
        }
    assert columns(tables.history_schema()) == {
        **record,
        "retired_at": ("string", False),
    }
    assert "vector" not in tables.history_schema().names
    assert columns(tables.checkpoints_schema()) == {
        "agent": ("string", False),
        "session_id": ("string", False),
        "checkpoint_json": ("string", False),
    }
    assert columns(tables.projects_schema()) == {
        "id": ("string", False),
        "project_json": ("string", False),
        "active": ("bool", False),
    }
    assert columns(tables.store_meta_schema()) == {
        "key": ("string", False),
        "value": ("string", False),
    }
    assert tables.META_KEYS == (
        "format",
        "pin",
        "generation",
        "index_format",
        "last_compacted",
    )
    assert tables.FORMAT == 1

    # The key of each table is a set of its own columns, none of them null; terms
    # are keyed by the entry and the term together.
    schemas_by_table = {
        tables.ENTRIES: tables.entries_schema(8, "float32"),
        tables.TERMS: tables.terms_schema(8, "float32"),
        tables.HISTORY: tables.history_schema(),
        tables.CHECKPOINTS: tables.checkpoints_schema(),
        tables.PROJECTS: tables.projects_schema(),
        tables.STORE_META: tables.store_meta_schema(),
    }
    assert set(tables.TABLE_KEYS) == set(tables.TABLE_NAMES) == set(schemas_by_table)
    assert tables.TABLE_KEYS[tables.TERMS] == ("entry_id", "term_key")
    for name, key_columns in tables.TABLE_KEYS.items():
        for column in key_columns:
            assert schemas_by_table[name].field(column).nullable is False

    # The vector column takes a null, and a vector of the pinned size.
    schema = tables.entries_schema(2, "float32")
    row = entry_row(make(), written_by="w", retired_by=None)
    table = pa.Table.from_pylist(
        [{**row, "vector": None}, {**row, "id": "e-2", "vector": [0.5, 0.5]}],
        schema=schema,
    )
    assert table.column("vector").to_pylist() == [None, [0.5, 0.5]]
    with pytest.raises(pa.ArrowInvalid):
        pa.Table.from_pylist([{**row, "vector": [1.0, 2.0, 3.0]}], schema=schema)


SECRET = "secret-user-text"


@pytest.mark.parametrize(
    "text",
    [
        f"not json {SECRET}",
        "",
        f'{{"format": 1, "entry": "{SECRET}"}}',
        f'["{SECRET}"]',
        f'{{"format": 2, "entry": {{"id": "{SECRET}"}}}}',
        f'{{"format": "1", "entry": {{"id": "{SECRET}"}}}}',
        f'{{"format": true, "entry": {{"id": "{SECRET}"}}}}',
        f'{{"entry": {{"id": "{SECRET}"}}}}',
        f'{{"format": 1, "entry": {{"id": "{SECRET}"}}, "extra": 1}}',
        # Not JSON, or JSON that Python reads in its own way.
        '{"format": NaN, "format": 1, "entry": {}}',
        '{"format": 1, "entry": {}, "entry": {}}',
        f'{{"format": Infinity, "format": 1, "entry": "{SECRET}"}}',
        None,
        5,
    ],
)
def test_bad_json_or_an_unknown_format_fails_naming_entry_json(text: object) -> None:
    with pytest.raises(Failure) as raised:
        decode_entry(text)
    assert raised.value.kind is FailureKind.BACKEND_FAILED
    assert raised.value.message.startswith("entry_json ")
    assert SECRET not in raised.value.message
    assert SECRET not in str(raised.value)


def test_an_unknown_format_number_of_a_real_entry_is_refused() -> None:
    record = json.loads(entry_json(make()))
    record["format"] = 2
    with pytest.raises(Failure) as raised:
        decode_entry(json.dumps(record))
    assert raised.value.kind is FailureKind.BACKEND_FAILED
    assert raised.value.message.startswith("entry_json ")


def test_a_bad_record_leaks_no_text_through_its_chain_or_the_stack() -> None:
    texts = [
        f'{{"format": 1, "entry": {{"{SECRET}": 1}}}}',
        '{"format": 1, "entry": ' + "[" * 100_000 + "]" * 100_000 + "}",
        '{"format": 1, "entry": {"$surrogates": 5}}',
        f'{{"format": 1, "entry": {{"$surrogates": "{SECRET}"}}}}',
    ]
    for text in texts:
        with pytest.raises(Failure) as raised:
            decode_entry(text)
        assert raised.value.kind is FailureKind.BACKEND_FAILED
        assert raised.value.message.startswith("entry_json ")
        # No cause and no context: either would hold the record's text.
        assert raised.value.__cause__ is None
        assert raised.value.__context__ is None
        assert SECRET not in "".join(traceback.format_exception(raised.value))


def test_a_real_record_is_refused_when_its_json_is_not_strict() -> None:
    text = entry_json(make())
    assert decode_entry(text) == make()
    for broken in (
        # A member Python would read past, then a good format after it.
        text.replace('{"entry"', '{"format":NaN,"entry"', 1),
        text.replace('{"entry"', '{"format":2,"entry"', 1),
        text[:-1] + ',"format":1}',
    ):
        assert broken != text
        with pytest.raises(Failure) as raised:
            decode_entry(broken)
        assert raised.value.kind is FailureKind.BACKEND_FAILED
        assert raised.value.message.startswith("entry_json ")


def test_checkpoints_and_projects_round_trip_and_refuse_a_bad_record() -> None:
    checkpoint = Checkpoint(
        agent="claude",
        session_id="s-1",
        file="/logs/s.jsonl",
        position=3,
        last_message_id="m-3",
        last_message_at="2026-11-26T09:30:00Z",
    )
    project = Project(
        id=PROJECT,
        registrations=(Registration(path="/work/p", repo_id="r-1"),),
        active=False,
    )
    row = checkpoint_row(checkpoint)
    assert (row["agent"], row["session_id"]) == ("claude", "s-1")
    assert row["checkpoint_json"].isascii()
    assert decode_checkpoint(row["checkpoint_json"]) == checkpoint
    stored = project_row(project)
    assert (stored["id"], stored["active"]) == ("p-1", False)
    assert stored["project_json"].isascii()
    assert decode_project(stored["project_json"]) == project
    for decode, column, text in (
        (decode_checkpoint, "checkpoint_json", project_row(project)["project_json"]),
        (decode_project, "project_json", checkpoint_row(checkpoint)["checkpoint_json"]),
        (decode_checkpoint, "checkpoint_json", "not json"),
    ):
        with pytest.raises(Failure) as raised:
            decode(text)
        assert raised.value.kind is FailureKind.BACKEND_FAILED
        assert raised.value.message.startswith(f"{column} ")
