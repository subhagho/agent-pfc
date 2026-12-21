"""Scopes and retirements."""

import dataclasses
from typing import Any

import pytest
from failure_checks import assert_invalid

from agent_pfc.core.common.entries import (
    ProjectId,
    Reach,
    Retirement,
    Scope,
    ScopeKey,
)
from agent_pfc.core.common.users import UserId

PROJECT = ProjectId("p-1")
KEYS: dict[Reach, dict[str, Any]] = {
    Reach.GLOBAL: {"reach": Reach.GLOBAL},
    Reach.PROJECT: {"reach": Reach.PROJECT, "project": PROJECT},
    Reach.MODULE: {"reach": Reach.MODULE, "project": PROJECT, "module_path": "src/a"},
}
RETIRED_AT = "2026-11-27T12:00:00+05:30"


@pytest.mark.parametrize("user", [None, UserId("u-1")])
@pytest.mark.parametrize("reach", list(Reach))
def test_key_with_the_parts_its_reach_needs_is_accepted(
    reach: Reach, user: UserId | None
) -> None:
    key = ScopeKey(**KEYS[reach], user=user)
    assert (key.reach, key.user) == (reach, user)


@pytest.mark.parametrize(
    ("field", "reach", "changes"),
    [
        ("project", Reach.GLOBAL, {"project": PROJECT}),
        ("module_path", Reach.GLOBAL, {"module_path": "src"}),
        ("project", Reach.PROJECT, {"project": None}),
        ("module_path", Reach.PROJECT, {"module_path": "src"}),
        ("project", Reach.MODULE, {"project": None}),
        ("module_path", Reach.MODULE, {"module_path": None}),
        ("project", Reach.PROJECT, {"project": "p-1"}),
        ("reach", Reach.PROJECT, {"reach": "project"}),
        ("reach", Reach.GLOBAL, {"reach": None}),
        ("user", Reach.GLOBAL, {"user": " "}),
        ("user", Reach.GLOBAL, {"user": 1}),
    ],
)
def test_key_that_does_not_fit_its_reach_is_rejected_naming_the_field(
    field: str, reach: Reach, changes: dict[str, Any]
) -> None:
    assert_invalid(field, lambda: ScopeKey(**(KEYS[reach] | changes)))


@pytest.mark.parametrize(
    "path", ["", ".", "/src", "src/", "../other", "src\\a", "C:/src", 1]
)
def test_module_key_with_a_path_outside_its_project_is_rejected(path: object) -> None:
    assert_invalid(
        "module_path",
        lambda: ScopeKey(**(KEYS[Reach.MODULE] | {"module_path": path})),
    )


@pytest.mark.parametrize("reason", ["", "  ", None])
def test_scope_with_a_blank_reason_is_rejected_naming_reason(reason: Any) -> None:
    key = ScopeKey(**KEYS[Reach.PROJECT])
    assert_invalid("reason", lambda: Scope(key=key, reason=reason))


def test_scope_without_a_key_is_rejected_naming_key() -> None:
    reach: Any = Reach.GLOBAL
    assert_invalid("key", lambda: Scope(key=reach, reason="r"))


def test_keys_of_a_user_in_another_case_are_equal() -> None:
    parts = KEYS[Reach.PROJECT]
    first = ScopeKey(**parts, user=UserId("DOMAIN\\Alice"))
    second = ScopeKey(**parts, user=UserId("domain\\alice"))
    assert first == second and hash(first) == hash(second)


def test_scope_key_takes_a_user_id_and_refuses_a_plain_string() -> None:
    user = UserId("DOMAIN\\alice")
    assert ScopeKey(**KEYS[Reach.GLOBAL], user=user).user == user
    for plain in ("u-1", "DOMAIN\\alice", " ", 1, b"u-1"):
        assert_invalid("user", lambda: ScopeKey(**(KEYS[Reach.GLOBAL] | {"user": plain})))


def test_scope_key_is_personal_exactly_when_it_has_a_user() -> None:
    for reach in Reach:
        assert not ScopeKey(**KEYS[reach]).is_personal
        assert ScopeKey(**KEYS[reach], user=UserId("u-1")).is_personal


def test_keys_are_equal_exactly_when_every_part_is_equal() -> None:
    parts = KEYS[Reach.MODULE] | {"user": UserId("u-1")}
    key = ScopeKey(**parts)
    assert key == ScopeKey(**parts) and hash(key) == hash(ScopeKey(**parts))
    for changes in (
        {"project": ProjectId("p-2")},
        {"module_path": "src/A"},
        {"user": UserId("u-2")},
        {"user": None},
    ):
        assert key != ScopeKey(**(parts | changes))
    assert ScopeKey(**KEYS[Reach.PROJECT]) != ScopeKey(**KEYS[Reach.GLOBAL])
    first, second = Scope(key=key, reason="one"), Scope(key=key, reason="two")
    assert first.key == second.key and first != second


def test_reach_values_and_field_names_equal_the_contract() -> None:
    assert [reach.value for reach in Reach] == ["global", "project", "module"]
    expected = {
        ScopeKey: ["reach", "project", "module_path", "user"],
        Scope: ["key", "reason"],
        Retirement: ["entry_id", "retired_at", "replaced_by"],
    }
    for definition, names in expected.items():
        assert [field.name for field in dataclasses.fields(definition)] == names


@pytest.mark.parametrize("replaced_by", [None, "e-2"])
def test_retirement_accepts_a_time_with_or_without_a_replacement(
    replaced_by: str | None,
) -> None:
    retirement = Retirement(
        entry_id="e-1", retired_at=RETIRED_AT, replaced_by=replaced_by
    )
    assert retirement.replaced_by == replaced_by


@pytest.mark.parametrize(
    ("field", "changes"),
    [
        ("entry_id", {"entry_id": " "}),
        ("retired_at", {"retired_at": "2026-11-27T12:00:00"}),
        ("retired_at", {"retired_at": None}),
        ("replaced_by", {"replaced_by": ""}),
        ("replaced_by", {"replaced_by": "e-1"}),
    ],
)
def test_retirement_with_an_invalid_value_is_rejected_naming_the_field(
    field: str, changes: dict[str, Any]
) -> None:
    values: dict[str, Any] = {"entry_id": "e-1", "retired_at": RETIRED_AT}
    assert_invalid(field, lambda: Retirement(**(values | changes)))
