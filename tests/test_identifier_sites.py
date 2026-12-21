"""Every identifier a store may turn into a name is checked where it is given."""

from collections.abc import Callable

import pytest

from agent_pfc.core.common.checkpoints import Checkpoint
from agent_pfc.core.common.contract_query import (
    CheckpointRequest,
    PhraseQueryRequest,
    QueryPhrase,
)
from agent_pfc.core.common.contract_version import ContractVersion
from agent_pfc.core.common.entries import ProjectId, Reach, ScopeKey, Source
from agent_pfc.core.common.extraction import ScopeContext
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.projects import Eligibility
from agent_pfc.core.common.users import UserId

VERSION = ContractVersion(major=1, minor=0)
PROJECT = ProjectId("p-1")
TIME = "2026-11-27T10:15:00Z"


def source(**changes: str) -> Source:
    values = {"agent": "claude", "session_id": "s-1", **changes}
    return Source(
        file="h.jsonl", position=0, spoken_at=TIME, stated_by=UserId("sam"), **values
    )


def checkpoint(**changes: str) -> Checkpoint:
    values = {"agent": "claude", "session_id": "s-1", **changes}
    return Checkpoint(
        file="h.jsonl",
        position=0,
        last_message_id="m-1",
        last_message_at=TIME,
        **values,
    )


def request(**changes: str) -> CheckpointRequest:
    values = {"agent": "claude", "session_id": "s-1", **changes}
    return CheckpointRequest(version=VERSION, **values)


SITES: dict[str, Callable[[str], object]] = {
    "project": ProjectId,
    "Source.agent": lambda value: source(agent=value),
    "Source.session_id": lambda value: source(session_id=value),
    "Checkpoint.agent": lambda value: checkpoint(agent=value),
    "Checkpoint.session_id": lambda value: checkpoint(session_id=value),
    "CheckpointRequest.agent": lambda value: request(agent=value),
    "CheckpointRequest.session_id": lambda value: request(session_id=value),
}

# A user id is kept as detected, so it is not held to the file-name rule above:
# a store that turns one into a name encodes it itself. These sites take a UserId.
USER_SITES: dict[str, Callable[[object], object]] = {
    "ScopeKey.user": lambda value: ScopeKey(reach=Reach.GLOBAL, user=value),  # type: ignore[arg-type]
    "ScopeContext.user": lambda value: ScopeContext(
        project=PROJECT,
        module_paths=(),
        user=value,  # type: ignore[arg-type]
    ),
    "Eligibility.user": lambda value: Eligibility(
        project=PROJECT,
        modules=(),
        user=value,  # type: ignore[arg-type]
    ),
    "PhraseQueryRequest.user": lambda value: PhraseQueryRequest(
        version=VERSION,
        project=PROJECT,
        paths=(),
        phrases=(QueryPhrase(text="orders"),),
        user=value,  # type: ignore[arg-type]
    ),
}


@pytest.mark.parametrize("site", SITES)
@pytest.mark.parametrize("value", ["../x", "a\\b", "..", "a\nb"])
def test_an_id_that_could_become_a_path_is_refused(site: str, value: str) -> None:
    with pytest.raises(Failure) as raised:
        SITES[site](value)
    assert raised.value.kind is FailureKind.INVALID_INPUT
    # The message may quote '..' as the rule itself, never as the refused value.
    assert value == ".." or value not in str(raised.value)


@pytest.mark.parametrize("site", SITES)
def test_a_plain_id_is_accepted(site: str) -> None:
    SITES[site]("a-1")


@pytest.mark.parametrize("site", USER_SITES)
@pytest.mark.parametrize("value", ["a-1", "DOMAIN\\alice", "a\nb"])
def test_every_user_site_refuses_a_plain_string_and_a_control_character(
    site: str, value: str
) -> None:
    # A plain string is refused whatever it holds, naming the field.
    with pytest.raises(Failure) as raised:
        USER_SITES[site](value)
    assert raised.value.kind is FailureKind.INVALID_INPUT
    assert str(raised.value).startswith("user")
    assert value not in str(raised.value)
    # A control character cannot reach the site even through a UserId.
    if "\n" in value:
        with pytest.raises(Failure) as made:
            USER_SITES[site](UserId(value))
        assert made.value.kind is FailureKind.INVALID_INPUT
        assert str(made.value).startswith("user")


@pytest.mark.parametrize("site", USER_SITES)
@pytest.mark.parametrize("value", ["../x", "a\\b", "DOMAIN\\alice", "a@b.org"])
def test_every_user_site_keeps_a_user_id_as_detected(site: str, value: str) -> None:
    # Not held to the file-name rule: a store encodes the id into a name itself.
    assert USER_SITES[site](UserId(value)) is not None
