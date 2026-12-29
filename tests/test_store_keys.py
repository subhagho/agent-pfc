"""The keys and the filters of the LanceDB store."""

import itertools
import sqlite3
from pathlib import Path

import lancedb  # type: ignore[import-untyped,unused-ignore]
import pytest
from failure_checks import assert_invalid

from agent_pfc.core.common.entries import ProjectId, Reach, ScopeKey
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.projects import Eligibility
from agent_pfc.core.common.users import UserId
from agent_pfc.core.store_lancedb import tables
from agent_pfc.core.store_lancedb.keys import (
    checkpoint_filter,
    exact_key,
    id_filter,
    key_text,
    safe_key,
    visibility_filter,
)
from agent_pfc.core.store_lancedb.records import scope_columns

LONE_SURROGATE = "user\ud800x"
USER_IDS = ("alice", "DOMAIN\\Alice", "ns:Alice@example.org", LONE_SURROGATE, "ÄÖ")
MODULE_PATHS = ("src/core", "src/Core", "src/core/store", "docs")
QUOTED = "it's"


def test_safe_key_and_exact_key_reversible() -> None:
    for text in (*USER_IDS, *MODULE_PATHS, "Mixed Case"):
        assert key_text(exact_key(text)) == text
        assert key_text(safe_key(text)) == text.lower()
    assert set(safe_key(LONE_SURROGATE)) <= set("0123456789abcdef")
    assert exact_key("") == ""


def test_safe_key_lower_cases_and_exact_key_does_not() -> None:
    assert safe_key("Alice") == safe_key("alice")
    assert safe_key("Alice") != safe_key("bob")
    assert exact_key("src/Core") != exact_key("src/core")
    assert exact_key("src/core") == exact_key("src/core")


@pytest.mark.parametrize("key", ["xy", "0g", "abc", "A1", "a b", "é1"])
def test_key_text_refuses_a_non_hex_key_and_an_odd_length(key: str) -> None:
    with pytest.raises(Failure) as raised:
        key_text(key)
    assert raised.value.kind is FailureKind.INVALID_INPUT
    assert raised.value.message.startswith("key ")
    assert key not in raised.value.message


def _scope_keys() -> list[ScopeKey]:
    keys = [ScopeKey(reach=Reach.GLOBAL)]
    for project in (ProjectId("p1"), ProjectId("p2"), ProjectId(QUOTED)):
        keys.append(ScopeKey(reach=Reach.PROJECT, project=project))
        keys.extend(
            ScopeKey(reach=Reach.MODULE, project=project, module_path=module)
            for module in MODULE_PATHS
        )
    keys.extend(
        ScopeKey(reach=key.reach, project=key.project, module_path=key.module_path,
                 user=UserId(user))
        for key in list(keys)
        for user in ("Alice", "bob", LONE_SURROGATE)
    )
    return keys


def _table(keys: list[ScopeKey]) -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    connection.execute(
        "CREATE TABLE entries (n INTEGER, reach TEXT, project TEXT, "
        "module_key TEXT, user_key TEXT)"
    )
    for n, key in enumerate(keys):
        connection.execute(
            "INSERT INTO entries VALUES (?, ?, ?, ?, ?)",
            (
                n,
                key.reach.value,
                key.project.value if key.project else None,
                exact_key(key.module_path) if key.module_path is not None else None,
                safe_key(key.user.value) if key.user else None,
            ),
        )
    return connection


def test_visibility_filter_equals_includes() -> None:
    keys = _scope_keys()
    table = _table(keys)
    projects = (ProjectId("p1"), ProjectId(QUOTED), ProjectId("absent"))
    module_sets = ((), ("src/core",), ("src/Core",), ("src/core", "src/Core", "docs"))
    users = (None, UserId("alice"), UserId("BOB"), UserId(LONE_SURROGATE))
    for project, modules, user in itertools.product(projects, module_sets, users):
        eligibility = Eligibility(project=project, modules=modules, user=user)
        wanted = {n for n, key in enumerate(keys) if eligibility.includes(key)}
        found = {
            row[0]
            for row in table.execute(
                f"SELECT n FROM entries WHERE {visibility_filter(eligibility)}"
            )
        }
        assert found == wanted, eligibility


def test_visibility_filter_equals_includes_on_the_real_table(tmp_path: Path) -> None:
    keys = _scope_keys()
    database = lancedb.connect(str(tmp_path))
    table = database.create_table(
        tables.ENTRIES, schema=tables.entries_schema(2, "float32")
    )
    table.add(
        [
            {
                "id": str(n),
                "status": "active",
                **scope_columns(key),
                "entry_json": "{}",
                "written_by": "w",
                "retired_by": None,
                "vector": None,
            }
            for n, key in enumerate(keys)
        ]
    )
    projects = (ProjectId("p1"), ProjectId(QUOTED), ProjectId("absent"))
    module_sets = ((), ("src/core",), ("src/Core",), ("src/core", "src/Core", "docs"))
    users = (None, UserId("alice"), UserId("BOB"), UserId(LONE_SURROGATE))
    for project, modules, user in itertools.product(projects, module_sets, users):
        eligibility = Eligibility(project=project, modules=modules, user=user)
        wanted = {n for n, key in enumerate(keys) if eligibility.includes(key)}
        rows = table.search().where(visibility_filter(eligibility)).limit(10_000)
        found = {int(row["id"]) for row in rows.to_arrow().to_pylist()}
        assert found == wanted, eligibility


def test_visibility_filter_holds_no_raw_user_text() -> None:
    eligibility = Eligibility(
        project=ProjectId(QUOTED),
        modules=("src/Core",),
        user=UserId("Alice@example.org"),
    )
    text = visibility_filter(eligibility)
    assert "Alice" not in text and "alice" not in text
    assert "src/Core" not in text
    assert "'it''s'" in text
    assert exact_key("src/Core") in text and safe_key("Alice@example.org") in text


def test_id_filter_doubles_quotes_selects_nothing_for_an_empty_list_and_refuses_a_non_identifier() -> None:
    connection = sqlite3.connect(":memory:")
    connection.execute("CREATE TABLE entries (id TEXT)")
    ids = ("a", QUOTED, "ns.b-1")
    connection.executemany("INSERT INTO entries VALUES (?)", [(i,) for i in ids])

    def selected(wanted: tuple[str, ...]) -> set[str]:
        return {
            row[0]
            for row in connection.execute(
                f"SELECT id FROM entries WHERE {id_filter(wanted)}"
            )
        }

    assert selected(("a",)) == {"a"}
    assert selected((QUOTED, "ns.b-1")) == {QUOTED, "ns.b-1"}
    assert selected(("missing",)) == set()
    assert selected(()) == set()
    assert "'it''s'" in id_filter([QUOTED])
    assert_invalid("ids", lambda: id_filter(["a/b"]))
    assert_invalid("ids", lambda: id_filter(["a", ""]))
    assert_invalid("ids", lambda: id_filter(["x'; DROP|"]))


def test_checkpoint_filter_selects_one_session_and_refuses_a_non_identifier() -> None:
    connection = sqlite3.connect(":memory:")
    connection.execute("CREATE TABLE checkpoints (agent TEXT, session_id TEXT)")
    pairs = [("claude", "s-1"), ("claude", "s-2"), ("codex", "s-1"), ("it's", "s-1")]
    connection.executemany("INSERT INTO checkpoints VALUES (?, ?)", pairs)

    def selected(agent: str, session: str) -> list[tuple[str, str]]:
        found = connection.execute(
            f"SELECT agent, session_id FROM checkpoints WHERE {checkpoint_filter(agent, session)}"
        )
        return list(found)

    assert selected("claude", "s-2") == [("claude", "s-2")]
    assert selected("it's", "s-1") == [("it's", "s-1")]
    assert selected("claude", "s-9") == []
    assert_invalid("agent", lambda: checkpoint_filter("a/b", "s-1"))
    assert_invalid("session_id", lambda: checkpoint_filter("claude", "x|y"))
