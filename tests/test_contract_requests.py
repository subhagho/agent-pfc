"""Requests and answers of the memory server contract."""

import dataclasses
from typing import Any

import pytest

from agent_pfc.core.common.contract_registry import (
    OverwriteRequest,
    OverwriteResponse,
    RegisterRequest,
    RegisterResponse,
    RemoveRequest,
    RemoveResponse,
    ResolveRequest,
    ResolveResponse,
)
from agent_pfc.core.common.contract_version import ContractVersion
from agent_pfc.core.common.entries import ProjectId
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.identity import Located, RegisterOutcome, RemoveOutcome
from project_builders import folder, project, reg

VERSION = ContractVersion(major=1, minor=0)


def refused(build: Any, *args: Any, **kwargs: Any) -> Failure:
    with pytest.raises(Failure) as raised:
        build(*args, **kwargs)
    assert raised.value.kind is FailureKind.INVALID_INPUT
    return raised.value


def test_register_remove_and_overwrite_requests_carry_the_path_and_repo_id() -> None:
    registration = reg("a", repo_id="repo-1")
    for request_type in (RegisterRequest, RemoveRequest, OverwriteRequest):
        request = request_type(version=VERSION, registration=registration)
        assert request.version == VERSION
        assert request.registration.path == folder("a")
        assert request.registration.repo_id == "repo-1"
    # Without an ID, register and remove still carry the path alone.
    for request_type in (RegisterRequest, RemoveRequest):
        alone = request_type(version=VERSION, registration=reg("b"))
        assert alone.registration.repo_id is None
    # Nothing is converted or repaired on the way.
    plain = RegisterRequest(version=VERSION, registration=reg("a"))
    assert plain.registration == reg("a")
    frozen = RegisterRequest(version=VERSION, registration=registration)
    with pytest.raises(dataclasses.FrozenInstanceError):
        frozen.version = VERSION  # type: ignore[misc]
    for build in (RegisterRequest, RemoveRequest, OverwriteRequest):
        no_version = refused(build, version=None, registration=registration)
        assert "version" in no_version.message
        no_registration = refused(build, version=VERSION, registration="text")
        assert "registration" in no_registration.message


def test_registry_answers_carry_the_outcome_and_refuse_earlier_with_deleted() -> None:
    kept = project("1", reg("a", "r"))
    other = project("2", reg("b"))
    registered = RegisterResponse(
        version=VERSION, project=kept, outcome=RegisterOutcome.CREATED
    )
    assert (registered.project, registered.outcome) == (kept, RegisterOutcome.CREATED)
    removed = RemoveResponse(
        version=VERSION, project=kept, outcome=RemoveOutcome.REMOVED
    )
    assert removed.project == kept
    nothing = RemoveResponse(
        version=VERSION, project=None, outcome=RemoveOutcome.UNCHANGED
    )
    assert nothing.project is None
    moved = OverwriteResponse(
        version=VERSION,
        project=kept,
        outcome=RegisterOutcome.UPDATED,
        earlier=other,
        deleted=None,
    )
    assert (moved.earlier, moved.deleted) == (other, None)
    gone = OverwriteResponse(
        version=VERSION,
        project=kept,
        outcome=RegisterOutcome.UPDATED,
        earlier=None,
        deleted=ProjectId("2"),
    )
    assert gone.deleted == ProjectId("2")
    resolved = ResolveResponse(
        version=VERSION, located=Located(project=ProjectId("1"), relative_path="src")
    )
    assert resolved.located.relative_path == "src"

    both = {"earlier": other, "deleted": ProjectId("3")}
    failure = refused(
        OverwriteResponse,
        version=VERSION,
        project=kept,
        outcome=RegisterOutcome.UPDATED,
        **both,
    )
    assert "deleted" in failure.message
    # A removal without a project, and an unknown outcome, are refused too.
    refused(
        RemoveResponse, version=VERSION, project=None, outcome=RemoveOutcome.REMOVED
    )
    refused(RegisterResponse, version=VERSION, project=kept, outcome="created")
    refused(
        RegisterResponse, version=None, project=kept, outcome=RegisterOutcome.CREATED
    )
    refused(ResolveResponse, version=VERSION, located="src")
    # Every answer names the version it speaks.
    refused(
        RemoveResponse, version="1.0", project=None, outcome=RemoveOutcome.UNCHANGED
    )
    refused(
        OverwriteResponse,
        version=None,
        project=kept,
        outcome=RegisterOutcome.UPDATED,
        earlier=None,
        deleted=None,
    )
    refused(ResolveResponse, version=None, located=resolved.located)


def test_an_overwrite_request_without_a_repo_id_is_refused_as_invalid_input() -> None:
    failure = refused(OverwriteRequest, version=VERSION, registration=reg("a"))
    assert "repo_id" in failure.message


def test_a_resolve_request_carries_an_absolute_location() -> None:
    assert ResolveRequest(version=VERSION, location=folder("a")).location == folder("a")
    for location in ("", "relative/path", None, "a\0b"):
        refused(ResolveRequest, version=VERSION, location=location)
