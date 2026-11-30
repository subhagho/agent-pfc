"""Registrations, projects and eligibility."""

import dataclasses
from pathlib import Path
from typing import Any

import pytest
from failure_checks import assert_invalid

from agent_pfc.core.common.entries import ProjectId, Reach, ScopeKey
from agent_pfc.core.common.projects import Eligibility, Project, Registration

# Absolute on whichever platform runs the tests.
PATH = str(Path.cwd() / "repo")
PROJECT = ProjectId("p-1")
OTHER = ProjectId("p-2")


def project_key(project: ProjectId = PROJECT, user: str | None = None) -> ScopeKey:
    return ScopeKey(reach=Reach.PROJECT, project=project, user=user)


def module_key(
    path: str, project: ProjectId = PROJECT, user: str | None = None
) -> ScopeKey:
    return ScopeKey(reach=Reach.MODULE, project=project, module_path=path, user=user)


def test_registration_and_project_keep_valid_values() -> None:
    registration = Registration(path=PATH, repo_id=" Opaque/ID ")
    assert (registration.path, registration.repo_id) == (PATH, " Opaque/ID ")
    assert Registration(path=PATH).repo_id is None
    for active in (True, False):
        project = Project(id=PROJECT, registrations=(registration,), active=active)
        assert project.active is active


@pytest.mark.parametrize(
    ("field", "changes"),
    [
        ("path", {"path": ""}),
        ("path", {"path": None}),
        ("path", {"path": "relative/repo"}),
        ("path", {"path": "."}),
        ("path", {"path": PATH + "\0b"}),
        ("path", {"path": PATH + "\udcff"}),
        ("repo_id", {"repo_id": "id\0"}),
        ("repo_id", {"repo_id": " "}),
        ("repo_id", {"repo_id": 7}),
    ],
)
def test_invalid_registration_is_rejected_naming_the_field(
    field: str, changes: dict[str, Any]
) -> None:
    assert_invalid(field, lambda: Registration(**({"path": PATH} | changes)))


@pytest.mark.parametrize(
    ("field", "changes"),
    [
        ("id", {"id": "p-1"}),
        ("registrations", {"registrations": ()}),
        ("registrations", {"registrations": [Registration(path=PATH)]}),
        ("registrations", {"registrations": (PATH,)}),
        ("active", {"active": 1}),
        ("active", {"active": None}),
    ],
)
def test_invalid_project_is_rejected_naming_the_field(
    field: str, changes: dict[str, Any]
) -> None:
    values: dict[str, Any] = {
        "id": PROJECT,
        "registrations": (Registration(path=PATH),),
        "active": True,
    }
    assert_invalid(field, lambda: Project(**(values | changes)))


@pytest.mark.parametrize(
    ("field", "changes"),
    [
        ("project", {"project": None}),
        ("modules", {"modules": ["src"]}),
        ("modules", {"modules": "src"}),
        ("modules", {"modules": ("src", "../other")}),
        ("user", {"user": ""}),
    ],
)
def test_invalid_eligibility_is_rejected_naming_the_field(
    field: str, changes: dict[str, Any]
) -> None:
    values: dict[str, Any] = {"project": PROJECT, "modules": ()}
    assert_invalid(field, lambda: Eligibility(**(values | changes)))


def test_project_definition_field_names_equal_the_contract() -> None:
    expected = {
        Registration: ["path", "repo_id"],
        Project: ["id", "registrations", "active"],
        Eligibility: ["project", "modules", "user"],
    }
    for definition, names in expected.items():
        assert [field.name for field in dataclasses.fields(definition)] == names


def test_eligibility_includes_global_project_and_listed_module_keys_only() -> None:
    eligibility = Eligibility(project=PROJECT, modules=("src/billing/api",))
    assert eligibility.includes(ScopeKey(reach=Reach.GLOBAL))
    assert eligibility.includes(project_key())
    assert eligibility.includes(module_key("src/billing/api"))
    # Parents, children, siblings and other spellings are not added.
    for path in ("src", "src/billing", "src/billing/api/v1", "src/Billing/api"):
        assert not eligibility.includes(module_key(path))
    assert not eligibility.includes(project_key(OTHER))
    assert not eligibility.includes(module_key("src/billing/api", OTHER))
    without_modules = Eligibility(project=PROJECT, modules=())
    assert without_modules.includes(project_key())
    assert not without_modules.includes(module_key("src"))


def test_eligibility_includes_a_personal_key_only_for_its_own_user() -> None:
    keys = [
        ScopeKey(reach=Reach.GLOBAL, user="u-1"),
        project_key(user="u-1"),
        module_key("src", user="u-1"),
    ]
    for user, included in (
        ("u-1", True),
        ("u-2", False),
        ("U-1", False),
        (None, False),
    ):
        eligibility = Eligibility(project=PROJECT, modules=("src",), user=user)
        assert [eligibility.includes(key) for key in keys] == [included] * 3
    own = Eligibility(project=PROJECT, modules=("src",), user="u-1")
    # Being the user does not widen the reach.
    assert not own.includes(project_key(OTHER, user="u-1"))
    assert not own.includes(module_key("docs", user="u-1"))
    # Shared keys apply whoever asks.
    assert own.includes(project_key())
