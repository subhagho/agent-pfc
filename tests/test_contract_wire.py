"""The wire form of the memory server contract."""

import json
from dataclasses import replace
from typing import Any

import pytest
from failure_checks import assert_invalid
from project_builders import folder, project, reg
from test_entries import PROJECT, SCOPE, SOURCE, make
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
from agent_pfc.core.common.contract_update import (
    NewAddition,
    NewEntry,
    RelatedTerm,
    ScopedRetirement,
    UpdateRequest,
    UpdateResponse,
)
from agent_pfc.core.common.contract_version import CONTRACT_VERSION, ContractVersion
from agent_pfc.core.common.contract_wire import (
    OPERATION_PATHS,
    decode_message,
    encode_message,
    message_name,
)
from agent_pfc.core.common.entries import (
    EntryKind,
    NamedEntity,
    ProjectId,
    Reach,
    Retirement,
    Scope,
    ScopeKey,
    Source,
)
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.users import UserId
from agent_pfc.core.common.identity import Located, RegisterOutcome, RemoveOutcome
from agent_pfc.core.common.storage import (
    ChangeResult,
    ChangeStatus,
    Matches,
    ScoredEntry,
)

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
            user=UserId("sam"),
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


def stored(position: int = 3) -> Checkpoint:
    return Checkpoint(
        agent="claude",
        session_id="s-1",
        file="/logs/s.jsonl",
        position=position,
        last_message_id="m-1",
        last_message_at="2026-11-26T09:30:00Z",
    )


def new_entry(entry_id: str = "e-1") -> NewEntry:
    return NewEntry(
        id=entry_id,
        scope=SCOPE,
        kind=EntryKind.INSTRUCTION,
        text="Do not use SQLite for orders.",
        entities=(NamedEntity(text="SQLite", start=11, end=17),),
        sources=(Source(**SOURCE),),
        extraction_model="local/gemma",
    )


def update_messages() -> list[object]:
    retire = Retirement(
        entry_id="e-9", retired_at="2026-11-27T09:30:00Z", replaced_by="e-1"
    )
    terms = (RelatedTerm(text="orders storage"), RelatedTerm(text="database choice"))
    return [
        # A first update of a session: no checkpoint to start from.
        UpdateRequest(
            version=VERSION,
            project=PROJECT,
            from_checkpoint=None,
            to_checkpoint=stored(),
            additions=(NewAddition(entry=new_entry(), terms=terms),),
        ),
        UpdateRequest(
            version=VERSION,
            project=PROJECT,
            from_checkpoint=stored(3),
            to_checkpoint=stored(5),
            additions=(NewAddition(entry=new_entry("e-2")),),
            retirements=(
                ScopedRetirement(
                    retirement=retire,
                    scope=ScopeKey(reach=Reach.PROJECT, project=PROJECT),
                ),
                ScopedRetirement(
                    retirement=Retirement(
                        entry_id="e-8", retired_at="2026-11-27T09:30:00Z"
                    ),
                    scope=ScopeKey(reach=Reach.GLOBAL),
                ),
            ),
        ),
        UpdateRequest(
            version=VERSION,
            project=PROJECT,
            from_checkpoint=None,
            to_checkpoint=stored(),
        ),
        UpdateResponse(
            version=VERSION,
            result=ChangeResult(status=ChangeStatus.APPLIED, checkpoint=stored()),
            added=("e-1",),
            retired=("e-9",),
        ),
        UpdateResponse(
            version=VERSION,
            result=ChangeResult(status=ChangeStatus.UNCHANGED, checkpoint=stored()),
        ),
        UpdateResponse(
            version=VERSION,
            result=ChangeResult(status=ChangeStatus.OUT_OF_SEQUENCE, checkpoint=None),
        ),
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


def test_the_update_request_and_answer_round_trip() -> None:
    for message in update_messages():
        assert decode_as_sent(message) == message
    first = encode_message(update_messages()[0])
    assert first["from_checkpoint"] is None
    additions = first["additions"]
    assert additions[0]["terms"] == [  # type: ignore[index]
        {"text": "orders storage"},
        {"text": "database choice"},
    ]
    # A new entry carries the model that wrote it and no embedding model.
    entry = additions[0]["entry"]  # type: ignore[index]
    assert entry["extraction_model"] == "local/gemma"
    assert "provenance" not in entry
    assert "embedding_model" not in entry
    # An answer that applied carries its ids; one out of sequence may have no
    # checkpoint.
    assert encode_message(update_messages()[3])["added"] == ["e-1"]
    assert encode_message(update_messages()[5])["result"] == {
        "status": "out_of_sequence",
        "checkpoint": None,
    }


def test_an_update_keeps_stated_by_through_the_wire_codec() -> None:
    first = Source(**(SOURCE | {"stated_by": UserId("DOMAIN\\Alice")}))
    second = Source(**(SOURCE | {"position": 4, "stated_by": UserId("bob@Example.org")}))
    entry = replace(new_entry(), sources=(first, second))
    request = UpdateRequest(
        version=VERSION,
        project=PROJECT,
        from_checkpoint=None,
        to_checkpoint=stored(),
        additions=(NewAddition(entry=entry),),
    )
    received = decode_as_sent(request)
    assert received == request
    assert isinstance(received, UpdateRequest)
    # The names arrive exactly as detected: namespace and case as given.
    kept = received.additions[0].entry.sources
    assert [source.stated_by.value for source in kept] == [
        "DOMAIN\\Alice",
        "bob@Example.org",
    ]
    sent = encode_message(request)["additions"][0]["entry"]["sources"]  # type: ignore[index]
    assert [source["stated_by"] for source in sent] == [
        {"value": "DOMAIN\\Alice"},
        {"value": "bob@Example.org"},
    ]


def test_an_update_request_still_takes_only_global_or_project_entries_whoever_stated_them() -> (
    None
):
    def adding(key: ScopeKey, stated_by: str) -> UpdateRequest:
        source = Source(**(SOURCE | {"stated_by": UserId(stated_by)}))
        entry = replace(
            new_entry(), scope=Scope(key=key, reason="why"), sources=(source,)
        )
        return UpdateRequest(
            version=VERSION,
            project=PROJECT,
            from_checkpoint=None,
            to_checkpoint=stored(),
            additions=(NewAddition(entry=entry),),
        )

    sam = UserId("sam")
    for speaker in ("sam", "DOMAIN\\alice", "someone-else"):
        # Global and project entries are taken, personal or not, whoever spoke.
        adding(ScopeKey(reach=Reach.GLOBAL), speaker)
        adding(ScopeKey(reach=Reach.PROJECT, project=PROJECT), speaker)
        adding(ScopeKey(reach=Reach.GLOBAL, user=sam), speaker)
        adding(ScopeKey(reach=Reach.PROJECT, project=PROJECT, user=sam), speaker)
        # An entry of another project is refused, whoever spoke.
        for key in (
            ScopeKey(reach=Reach.PROJECT, project=ProjectId("p-2")),
            ScopeKey(reach=Reach.PROJECT, project=ProjectId("p-2"), user=sam),
        ):
            assert_invalid("additions", lambda: adding(key, speaker))


@pytest.mark.parametrize("user", [None, UserId("sam"), UserId("DOMAIN\\Alice")])
def test_an_update_with_a_module_retirement_round_trips(user: UserId | None) -> None:
    scope = ScopeKey(
        reach=Reach.MODULE, project=PROJECT, module_path="src", user=user
    )
    retirement = Retirement(entry_id="e-9", retired_at="2026-11-27T09:30:00Z")
    request = UpdateRequest(
        version=VERSION,
        project=PROJECT,
        from_checkpoint=None,
        to_checkpoint=stored(),
        retirements=(ScopedRetirement(retirement=retirement, scope=scope),),
    )
    assert decode_as_sent(request) == request


def test_the_wire_fixtures_use_provider_model_and_a_bare_name_is_refused() -> None:
    request = good(update_messages()[1])
    addition = request["additions"][0]
    inner = addition["entry"]
    assert inner["extraction_model"] == "local/gemma"
    bare = addition | {"entry": inner | {"extraction_model": "gemma"}}
    failed = refused("update.request", request | {"additions": [bare]})
    assert "extraction_model must be provider/model" in failed.message


def test_update_data_of_the_wrong_form_is_refused_as_invalid_input() -> None:
    request = good(update_messages()[1])
    name = "update.request"
    refused(name, request | {"extra": 1})
    missing = {k: v for k, v in request.items() if k != "retirements"}
    assert "retirements" in refused(name, missing).message
    refused(name, request | {"from_checkpoint": "s-1"})
    refused(name, request | {"additions": {}})
    # A retirement of another project's entry is refused as built.
    foreign = {
        "reach": "module",
        "project": {"value": "p-2"},
        "module_path": "src",
        "user": None,
    }
    changed = [{**request["retirements"][0], "scope": foreign}]
    refused(name, request | {"retirements": changed})
    # A term that repeats, one that is not text, and a new entry with a bad field.
    entry = request["additions"][0]
    twice = [{"text": "a"}, {"text": "a"}]
    refused(name, request | {"additions": [entry | {"terms": twice}]})
    refused(name, request | {"additions": [entry | {"terms": ["a"]}]})
    refused(name, request | {"additions": [entry | {"terms": [{"text": 4}]}]})
    inner = entry["entry"]
    refused(name, request | {"additions": [entry | {"entry": inner | {"text": ""}}]})
    unknown = inner | {"embedding_model": SECRET}
    refused(name, request | {"additions": [entry | {"entry": unknown}]})
    # Answers: ids on an update that did not apply, and a repeated id.
    answer = good(update_messages()[4])
    refused("update.response", answer | {"added": ["e-1"]})
    applied = good(update_messages()[3])
    refused("update.response", applied | {"added": ["e-1", "e-1"]})
    nonsense = {"status": SECRET, "checkpoint": None}
    refused("update.response", applied | {"result": nonsense})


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


def test_a_hostile_version_number_is_refused_not_a_crash() -> None:
    request = good(RegisterRequest(version=VERSION, registration=reg("a")))
    for number in (10**400, 10**5000, 2**31):
        data = request | {"version": {"major": number, "minor": 0}}
        with pytest.raises(Failure) as raised:
            decode_message("register.request", data)
        assert raised.value.kind is FailureKind.INVALID_INPUT


def test_a_message_that_changed_after_it_was_built_is_not_encoded() -> None:
    answer = PhraseQueryResponse(
        version=VERSION,
        results=(PhraseResults(matches=(scored("e-1"), scored("e-2"))),),
    )
    assert encode_message(answer)["results"]
    # A retired entry put past the freeze into an answer that was checked.
    held = answer.results[0].matches[0]
    retired = held.entry.with_retirement("2026-11-27T09:30:00Z")
    object.__setattr__(held, "entry", retired)
    with pytest.raises(Failure) as raised:
        encode_message(answer)
    assert raised.value.kind is FailureKind.INVALID_INPUT
    assert "retired" in raised.value.message


def test_every_operation_has_exactly_one_path_and_no_two_share_one() -> None:
    messages = registry_messages() + query_messages() + update_messages()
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
