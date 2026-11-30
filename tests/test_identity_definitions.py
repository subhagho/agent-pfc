"""The answers of the project identity rules."""

import dataclasses
from pathlib import Path
from typing import Any

import pytest
from failure_checks import assert_invalid

from agent_pfc.core.common.entries import ProjectId
from agent_pfc.core.common.identity import (
    Located,
    Overwritten,
    Registered,
    RegisterOutcome,
    Removed,
    RemoveOutcome,
)
from agent_pfc.core.common.projects import Project, Registration

ID = ProjectId("p-1")
LOSER = ProjectId("p-2")
PROJECT = Project(
    id=ID,
    registrations=(Registration(path=str(Path.cwd() / "repo")),),
    active=True,
)
VALID: dict[type, dict[str, Any]] = {
    Registered: {"project": PROJECT, "outcome": RegisterOutcome.CREATED},
    Overwritten: {
        "project": PROJECT,
        "outcome": RegisterOutcome.UPDATED,
        "earlier": None,
        "deleted": LOSER,
    },
    Removed: {"project": PROJECT, "outcome": RemoveOutcome.REMOVED},
    Located: {"project": ID, "relative_path": "a/b"},
}


def test_outcomes_are_the_agreed_ones() -> None:
    assert [str(outcome) for outcome in RegisterOutcome] == [
        "created",
        "reactivated",
        "updated",
        "unchanged",
    ]
    assert [str(outcome) for outcome in RemoveOutcome] == ["removed", "unchanged"]


@pytest.mark.parametrize("definition", VALID)
def test_results_hold_their_fields_and_are_frozen(definition: type) -> None:
    result = definition(**VALID[definition])
    fields = [field.name for field in dataclasses.fields(result)]
    assert fields == list(VALID[definition])
    for field, value in VALID[definition].items():
        assert getattr(result, field) == value
        with pytest.raises(dataclasses.FrozenInstanceError):
            setattr(result, field, value)


def test_absent_projects_and_the_project_folder_itself_are_accepted() -> None:
    kept = Overwritten(**(VALID[Overwritten] | {"earlier": PROJECT, "deleted": None}))
    assert kept.earlier == PROJECT
    overwritten = Overwritten(**(VALID[Overwritten] | {"deleted": None}))
    assert (overwritten.earlier, overwritten.deleted) == (None, None)
    assert Removed(project=None, outcome=RemoveOutcome.UNCHANGED).project is None
    assert Located(project=ID, relative_path="").relative_path == ""
    # A name no module path may hold is still a location.
    assert Located(project=ID, relative_path="a\\b").relative_path == "a\\b"


@pytest.mark.parametrize(
    ("definition", "field", "value"),
    [
        (Registered, "project", ID),
        (Registered, "outcome", "created"),
        (Overwritten, "project", None),
        (Overwritten, "outcome", RemoveOutcome.UNCHANGED),
        (Overwritten, "earlier", ID),
        (Overwritten, "deleted", PROJECT),
        (Removed, "project", ID),
        (Removed, "outcome", RegisterOutcome.UNCHANGED),
        (Located, "project", PROJECT),
        (Located, "relative_path", None),
    ],
)
def test_a_value_of_the_wrong_type_is_rejected_naming_the_field(
    definition: type, field: str, value: object
) -> None:
    assert_invalid(field, lambda: definition(**(VALID[definition] | {field: value})))


@pytest.mark.parametrize(
    ("definition", "field", "changes"),
    [
        (Overwritten, "deleted", {"deleted": ID}),
        (Overwritten, "deleted", {"earlier": PROJECT}),
        (Removed, "project", {"project": None}),
        (Removed, "project", {"outcome": RemoveOutcome.UNCHANGED}),
        (Located, "relative_path", {"relative_path": "/a"}),
        (Located, "relative_path", {"relative_path": "/"}),
        (Located, "relative_path", {"relative_path": ".."}),
        (Located, "relative_path", {"relative_path": "a/../b"}),
    ],
)
def test_an_impossible_result_is_rejected_naming_the_field(
    definition: type, field: str, changes: dict[str, Any]
) -> None:
    assert_invalid(field, lambda: definition(**(VALID[definition] | changes)))


@pytest.mark.parametrize("path", ["a..b", "..a/b..", "...", "c:", "a\\.."])
def test_names_that_only_resemble_leaving_the_folder_are_accepted(path: str) -> None:
    assert Located(project=ID, relative_path=path).relative_path == path
