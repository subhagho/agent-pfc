"""The wire form of the memory server contract."""

import json
from typing import Any

import pytest
from project_builders import folder, project, reg
from test_entries import PROJECT, make
from test_extraction_definitions import candidate

from agent_pfc.core.common.checkpoints import Checkpoint
from agent_pfc.core.common.contract_query import (
    CheckpointRequest,
    CheckpointResponse,
    DuplicateCheckRequest,
    DuplicateCheckResponse,
    NamesRequest,
    NamesResponse,
    PhraseQueryRequest,
    PhraseQueryResponse,
    PhraseResults,
    QueryPhrase,
)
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
from agent_pfc.core.common.contract_version import CONTRACT_VERSION, ContractVersion
from agent_pfc.core.common.contract_wire import (
    OPERATION_PATHS,
    decode_message,
    encode_message,
    message_name,
)
from agent_pfc.core.common.entries import EntryKind, ProjectId
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.identity import Located, RegisterOutcome, RemoveOutcome
from agent_pfc.core.common.storage import Matches, ScoredEntry

SECRET = "s3cret-value"
VERSION = CONTRACT_VERSION
KEPT = project("1", reg("a", "repo-1"), reg("b"))
OTHER = project("2", reg("c"))


def registry_messages() -> list[object]:
    registration = reg("a", repo_id="repo-1")
    return [
        RegisterRequest(version=VERSION, registration=registration),
        RegisterRequest(version=VERSION, registration=reg("b")),
        RegisterResponse(
            version=VERSION, project=KEPT, outcome=RegisterOutcome.CREATED
        ),
        RemoveRequest(version=VERSION, registration=registration),
        RemoveResponse(version=VERSION, project=KEPT, outcome=RemoveOutcome.REMOVED),
        RemoveResponse(
            version=VERSION, project=None, outcome=RemoveOutcome.UNCHANGED
        ),
        OverwriteRequest(version=VERSION, registration=registration),
        OverwriteResponse(
            version=VERSION,
            project=KEPT,
            outcome=RegisterOutcome.UPDATED,
            earlier=OTHER,
            deleted=None,
        ),
        OverwriteResponse(
            version=VERSION,
            project=KEPT,
            outcome=RegisterOutcome.UPDATED,
            earlier=None,
            deleted=ProjectId("3"),
        ),
        ResolveRequest(version=VERSION, location=folder("a")),
        ResolveResponse(
            version=VERSION,
            located=Located(project=ProjectId("1"), relative_path="src/a"),
        ),
    ]


def scored(entry_id: str, score: float = 0.5) -> ScoredEntry:
    return ScoredEntry(entry=make(id=entry_id), score=score)


def query_messages() -> list[object]:
    stored = Checkpoint(
        agent="claude",
        session_id="s-1",
        file="/logs/s.jsonl",
        position=3,
        last_message_id="m-1",
        last_message_at="2026-11-26T09:30:00Z",
    )
    phrases = (
        QueryPhrase(text="storing orders", entities=("SQLite",)),
        QueryPhrase(text="the billing module"),
    )
    return [
        PhraseQueryRequest(
            version=VERSION, project=PROJECT, paths=(), phrases=phrases
        ),
        PhraseQueryRequest(
            version=VERSION,
            project=PROJECT,
            paths=("src/billing", "src/a/b"),
            phrases=phrases[:1],
            user="sam",
            kind=EntryKind.DATA_POINT,
        ),
        PhraseQueryResponse(
            version=VERSION,
            results=(
                PhraseResults(matches=(scored("e-1", 0.9), scored("e-2", 1))),
                PhraseResults(),
            ),
        ),
        NamesRequest(version=VERSION, project=PROJECT),
        NamesResponse(version=VERSION, names=("SQLite", "Postgres")),
        NamesResponse(version=VERSION, names=()),
        DuplicateCheckRequest(version=VERSION, project=PROJECT, candidate=candidate()),
        DuplicateCheckResponse(
            version=VERSION,
            matches=Matches(by_text=(scored("e-1"),), by_terms=(scored("e-2"),)),
        ),
        DuplicateCheckResponse(version=VERSION, matches=Matches()),
        CheckpointRequest(version=VERSION, agent="claude", session_id="s-1"),
        CheckpointResponse(version=VERSION, checkpoint=stored),
        CheckpointResponse(version=VERSION, checkpoint=None),
    ]


def decode_as_sent(message: object) -> object:
    # Through real JSON, so that nothing but JSON can have been carried.
    sent = json.loads(json.dumps(encode_message(message)))
    return decode_message(message_name(message), sent)


def refused(operation: str, data: object) -> Failure:
    with pytest.raises(Failure) as raised:
        decode_message(operation, data)
    assert raised.value.kind is FailureKind.INVALID_INPUT
    assert SECRET not in raised.value.message
    return raised.value


def good(message: object) -> dict[str, Any]:
    return json.loads(json.dumps(encode_message(message)))


def test_every_registry_message_encodes_and_decodes_to_an_equal_value() -> None:
    for message in registry_messages():
        assert decode_as_sent(message) == message
    encoded = encode_message(registry_messages()[0])
    assert encoded["version"] == {"major": VERSION.major, "minor": VERSION.minor}
    assert encoded["registration"] == {"path": folder("a"), "repo_id": "repo-1"}
    # An enumeration travels as its value, and a missing project as null.
    answer = encode_message(registry_messages()[5])
    assert answer["project"] is None
    assert answer["outcome"] == "unchanged"


def test_every_query_names_duplicate_and_checkpoint_message_round_trips() -> None:
    for message in query_messages():
        assert decode_as_sent(message) == message
    asked = encode_message(query_messages()[1])
    assert asked["paths"] == ["src/billing", "src/a/b"]
    assert asked["kind"] == "data_point"
    assert asked["phrases"] == [
        {"text": "storing orders", "entities": ["SQLite"]}
    ]
    # An answer keeps a phrase that matched nothing as an empty list.
    answer = encode_message(query_messages()[2])
    assert answer["results"][1] == {"matches": []}  # type: ignore[index]


def test_query_data_with_a_blank_phrase_or_an_unknown_field_is_refused() -> None:
    request = good(query_messages()[0])
    name = "query.request"
    blank = {"text": " ", "entities": []}
    failure = refused(name, request | {"phrases": [blank]})
    assert "phrases[0]" in failure.message
    assert "text" in failure.message
    refused(name, request | {"phrases": []})
    refused(name, request | {"phrases": [{"text": "x", "entities": [""]}]})
    refused(name, request | {"phrases": [{"text": "x"}]})
    refused(name, request | {"phrases": [{"text": "x", "entities": [], "z": 1}]})
    refused(name, request | {"paths": ["/abs"]})
    refused(name, request | {"paths": "src"})
    refused(name, request | {"kind": "other"})
    refused(name, request | {"extra": True})
    # Answers: an entry under two phrases, and a wrong type of score.
    answer = good(query_messages()[2])
    first = answer["results"][0]["matches"]
    twice = [{"matches": first}, {"matches": first}]
    refused("query.response", answer | {"results": twice})
    bad = [dict(first[0]) | {"score": "high"}]
    refused("query.response", answer | {"results": [{"matches": bad}]})
    refused("query.response", answer | {"results": []})
    names = good(query_messages()[4])
    refused("names.response", names | {"names": ["a", "a"]})
    refused("names.response", names | {"names": [SECRET, 3]})
    refused("checkpoint.request", good(query_messages()[9]) | {"agent": ""})
    refused("checkpoint.response", good(query_messages()[10]) | {"checkpoint": 5})
    refused("duplicate_check.request", good(query_messages()[6]) | {"candidate": None})


def test_decoding_data_of_the_wrong_form_is_refused_as_invalid_input() -> None:
    request = good(RegisterRequest(version=VERSION, registration=reg("a", "r")))
    name = "register.request"
    # An unknown field, at the top and inside a part.
    refused(name, request | {"extra": 1})
    nested = request | {"registration": request["registration"] | {"extra": 1}}
    assert "registration.extra" in refused(name, nested).message
    # A missing field, even one that has a default in code.
    missing = dict(request)
    del missing["registration"]
    assert "registration" in refused(name, missing).message
    no_repo = {"path": folder("a")}
    gap = refused(name, request | {"registration": no_repo})
    assert "registration.repo_id" in gap.message
    # A wrong type, a flag for a number, and a refused value.
    refused(name, request | {"registration": {"path": 7, "repo_id": None}})
    refused(name, request | {"registration": {"path": "relative", "repo_id": SECRET}})
    refused(name, request | {"registration": "a"})
    refused(name, [request])
    refused(name, None)
    flag = request | {"version": {"major": True, "minor": 0}}
    refused(name, flag)
    # A value of an enumeration that does not exist, and a list that is not one.
    answer = good(
        RegisterResponse(version=VERSION, project=KEPT, outcome=RegisterOutcome.CREATED)
    )
    refused("register.response", answer | {"outcome": SECRET})
    refused("register.response", answer | {"outcome": 1})
    projects = answer["project"]
    refused(
        "register.response",
        answer | {"project": projects | {"registrations": {"0": 1}}},
    )
    refused(
        "register.response", answer | {"project": projects | {"registrations": []}}
    )
    # Nothing is repaired: a path with spaces around it is not trimmed.
    padded = decode_message(
        name, request | {"registration": {"path": folder("a") + "  ", "repo_id": None}}
    )
    assert padded.registration.path == folder("a") + "  "  # type: ignore[attr-defined]
    # An operation that does not exist, and a message sent in the wrong direction.
    refused("nothing.request", request)
    refused("register", request)
    refused("register.response", request)
    # Only a contract message can be sent.
    for value in (None, "register", {"a": 1}, KEPT):
        with pytest.raises(Failure) as raised:
            encode_message(value)
        assert raised.value.kind is FailureKind.INVALID_INPUT


def test_an_incompatible_version_raises_incompatible_version() -> None:
    request = good(RegisterRequest(version=VERSION, registration=reg("a")))
    name = "register.request"

    def failing(version: object) -> Failure:
        with pytest.raises(Failure) as raised:
            decode_message(name, request | {"version": version})
        return raised.value

    clashes = ((VERSION.major + 1, 0), (0, 0), (VERSION.major, VERSION.minor + 1))
    for major, minor in clashes:
        failure = failing({"major": major, "minor": minor})
        assert failure.kind is FailureKind.INCOMPATIBLE_VERSION
        assert f"{major}.{minor}" in failure.message
        assert str(VERSION) in failure.message
    # The version is read before the rest: a message of a newer shape still
    # gives incompatible_version, not a complaint about its fields.
    newer = {"version": {"major": VERSION.major + 1, "minor": 0}, "other": "shape"}
    with pytest.raises(Failure) as raised:
        decode_message(name, newer)
    assert raised.value.kind is FailureKind.INCOMPATIBLE_VERSION
    # A sender whose minor is not above ours is understood.
    older = ContractVersion(major=VERSION.major, minor=0)
    assert decode_message(name, request | {"version": {"major": 1, "minor": 0}})
    assert older.compatible_with(older)
    # A version that is missing or malformed is invalid input, not a version clash.
    refused(name, {k: v for k, v in request.items() if k != "version"})
    refused(name, request | {"version": "1.0"})
    refused(name, request | {"version": {"major": 1}})


def test_every_operation_has_exactly_one_path_and_no_two_share_one() -> None:
    messages = registry_messages() + query_messages()
    operations = {message_name(m).split(".")[0] for m in messages}
    assert set(OPERATION_PATHS) >= operations
    paths = list(OPERATION_PATHS.values())
    assert len(set(paths)) == len(paths)
    for name, path in OPERATION_PATHS.items():
        assert path == f"/v{VERSION.major}/{name}"
        assert path.startswith("/")
    # A path is read only: nothing changes where a message goes.
    with pytest.raises(TypeError):
        OPERATION_PATHS["register"] = "/other"  # type: ignore[index]
