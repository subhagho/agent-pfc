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

VERSION = ContractVersion(major=1, minor=0)
PROJECT = ProjectId("p-1")
TIME = "2026-11-27T10:15:00Z"


def source(**changes: str) -> Source:
    values = {"agent": "claude", "session_id": "s-1", **changes}
    return Source(file="h.jsonl", position=0, spoken_at=TIME, **values)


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
    "ScopeKey.user": lambda value: ScopeKey(reach=Reach.GLOBAL, user=value),
    "ScopeContext.user": lambda value: ScopeContext(
        project=PROJECT, module_paths=(), user=value
    ),
    "Eligibility.user": lambda value: Eligibility(
        project=PROJECT, modules=(), user=value
    ),
    "PhraseQueryRequest.user": lambda value: PhraseQueryRequest(
        version=VERSION,
        project=PROJECT,
        paths=(),
        phrases=(QueryPhrase(text="orders"),),
        user=value,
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
