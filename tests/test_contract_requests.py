"""Requests and answers of the memory server contract."""

import dataclasses
from typing import Any

import pytest
from failure_checks import assert_invalid
from test_entries import PROJECT, SCOPE, SOURCE, make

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
from agent_pfc.core.common.contract_version import ContractVersion
from agent_pfc.core.common.contract_update import (
    NewAddition,
    NewEntry,
    RelatedTerm,
    ScopedRetirement,
    UpdateRequest,
    UpdateResponse,
)
from agent_pfc.core.common.entries import (
    EntryKind,
    EntryStatus,
    NamedEntity,
    ProjectId,
    Reach,
    Retirement,
    Scope,
    ScopeKey,
    Source,
)
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.identity import Located, RegisterOutcome, RemoveOutcome
from agent_pfc.core.common.projects import Eligibility
from agent_pfc.core.common.users import UserId
from agent_pfc.core.identity.modules import modules_containing
from agent_pfc.core.common.storage import (
    ChangeResult,
    ChangeStatus,
    Matches,
    ScoredEntry,
)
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


PROJECT_ID = ProjectId("1")


def query(**changes: Any) -> PhraseQueryRequest:
    values: dict[str, Any] = {
        "version": VERSION,
        "project": PROJECT_ID,
        "paths": (),
        "phrases": (QueryPhrase(text="storing orders", entities=("SQLite",)),),
    }
    return PhraseQueryRequest(**(values | changes))


def scored(entry_id: str, score: float = 1.0, **changes: Any) -> ScoredEntry:
    return ScoredEntry(entry=make(id=entry_id, **changes), score=score)


def test_a_query_with_no_paths_asks_only_for_global_and_project_entries() -> None:
    request = query()
    assert request.project == PROJECT_ID
    assert request.paths == ()
    assert request.user is None
    assert request.kind is None
    # The definition that decides eligibility agrees: no module applies.
    eligibility = Eligibility(
        project=request.project, modules=request.paths, user=request.user
    )
    assert eligibility.includes(ScopeKey(reach=Reach.GLOBAL))
    assert eligibility.includes(ScopeKey(reach=Reach.PROJECT, project=PROJECT_ID))
    module = ScopeKey(reach=Reach.MODULE, project=PROJECT_ID, module_path="src")
    assert not eligibility.includes(module)
    # Paths and a user widen the question; they are kept as given.
    wider = query(paths=("src", "src/a"), user=UserId("sam"), kind=EntryKind.DATA_POINT)
    assert Eligibility(project=PROJECT_ID, modules=wider.paths).includes(module)
    assert (wider.user, wider.kind) == (UserId("sam"), EntryKind.DATA_POINT)
    assert query(phrases=(QueryPhrase(text="x"),)).phrases[0].entities == ()


def test_phrase_query_request_takes_a_user_id_and_refuses_a_plain_string() -> None:
    user = UserId("DOMAIN\\alice")
    assert query(user=user).user == user
    for plain in ("sam", "DOMAIN\\alice", "", " ", 1):
        assert_invalid("user", lambda: query(user=plain))


@pytest.mark.parametrize(
    "changes",
    [
        {"phrases": ()},
        {"phrases": [QueryPhrase(text="x")]},
        {"phrases": ("x",)},
        {"paths": ["src"]},
        {"paths": ("/abs",)},
        {"paths": ("a/../b",)},
        {"user": ""},
        {"user": "sam"},
        {"kind": "instruction"},
        {"project": "1"},
        {"version": None},
    ],
)
def test_a_query_with_no_phrases_or_a_blank_phrase_is_refused(
    changes: dict[str, Any],
) -> None:
    refused(query, **changes)


@pytest.mark.parametrize(
    "phrase",
    [
        {"text": ""},
        {"text": "  "},
        {"text": None},
        {"text": "x", "entities": ("",)},
        {"text": "x", "entities": ["a"]},
    ],
)
def test_a_blank_phrase_or_entity_is_refused(phrase: dict[str, Any]) -> None:
    refused(QueryPhrase, **phrase)


def test_a_query_answer_refuses_repeats_and_retired_entries_and_allows_no_match() -> (
    None
):
    first = PhraseResults(matches=(scored("e-1", 0.9), scored("e-2", 0.5)))
    empty = PhraseResults()
    answer = PhraseQueryResponse(version=VERSION, results=(first, empty))
    assert answer.results[1].matches == ()
    two = query(phrases=(QueryPhrase(text="a"), QueryPhrase(text="b")))
    answer.require_answer_to(two)
    # One list for each phrase: a query of one phrase is not answered by two.
    refused(answer.require_answer_to, query())

    # An entry may be under one phrase only.
    again = PhraseResults(matches=(scored("e-1", 0.1),))
    refused(PhraseQueryResponse, version=VERSION, results=(first, again))
    # An entry may not repeat in one list, and a retired entry is never returned.
    refused(PhraseResults, matches=(scored("e-1"), scored("e-1")))
    retired = make(id="e-3").with_retirement("2026-11-27T09:30:00Z")
    assert retired.status is EntryStatus.RETIRED
    refused(PhraseResults, matches=(ScoredEntry(entry=retired, score=1.0),))
    refused(PhraseQueryResponse, version=VERSION, results=())
    refused(PhraseQueryResponse, version=VERSION, results=[first])


def test_names_duplicate_check_and_checkpoint_values_carry_what_they_hold() -> None:
    assert NamesRequest(version=VERSION, project=PROJECT_ID).project == PROJECT_ID
    names = NamesResponse(version=VERSION, names=("SQLite", "Postgres"))
    assert names.names == ("SQLite", "Postgres")
    assert NamesResponse(version=VERSION, names=()).names == ()
    refused(NamesResponse, version=VERSION, names=("SQLite", "SQLite"))
    refused(NamesResponse, version=VERSION, names=("",))
    refused(NamesResponse, version=VERSION, names=["SQLite"])

    from test_extraction_definitions import candidate

    asked = DuplicateCheckRequest(
        version=VERSION, project=PROJECT_ID, candidate=candidate()
    )
    assert asked.candidate == candidate()
    refused(DuplicateCheckRequest, version=VERSION, project=PROJECT_ID, candidate=None)
    found = Matches(by_text=(scored("e-1"),), by_terms=(scored("e-2"),))
    assert DuplicateCheckResponse(version=VERSION, matches=found).matches == found
    refused(DuplicateCheckResponse, version=VERSION, matches=(scored("e-1"),))

    ask = CheckpointRequest(version=VERSION, agent="claude", session_id="s-1")
    assert (ask.agent, ask.session_id) == ("claude", "s-1")
    refused(CheckpointRequest, version=VERSION, agent="", session_id="s-1")
    refused(CheckpointRequest, version=VERSION, agent="claude", session_id=None)
    stored = Checkpoint(
        agent="claude",
        session_id="s-1",
        file="/logs/s.jsonl",
        position=3,
        last_message_id="m-1",
        last_message_at="2026-11-26T09:30:00Z",
    )
    assert CheckpointResponse(version=VERSION, checkpoint=stored).checkpoint == stored
    assert CheckpointResponse(version=VERSION, checkpoint=None).checkpoint is None
    refused(CheckpointResponse, version=VERSION, checkpoint="s-1")


def stored_checkpoint(position: int = 3, session: str = "s-1") -> Checkpoint:
    return Checkpoint(
        agent="claude",
        session_id=session,
        file="/logs/s.jsonl",
        position=position,
        last_message_id="m-1",
        last_message_at="2026-11-26T09:30:00Z",
    )


def new_entry(entry_id: str = "e-1", **changes: Any) -> NewEntry:
    values: dict[str, Any] = {
        "id": entry_id,
        "scope": SCOPE,
        "kind": EntryKind.INSTRUCTION,
        "text": "Do not use SQLite for orders.",
        "entities": (NamedEntity(text="SQLite", start=11, end=17),),
        "sources": (Source(**SOURCE),),
        "extraction_model": "local/gemma",
    }
    return NewEntry(**(values | changes))


def update(**changes: Any) -> UpdateRequest:
    values: dict[str, Any] = {
        "version": VERSION,
        "project": PROJECT,
        "from_checkpoint": None,
        "to_checkpoint": stored_checkpoint(),
        "additions": (
            NewAddition(entry=new_entry(), terms=(RelatedTerm(text="orders storage"),)),
        ),
    }
    return UpdateRequest(**(values | changes))


def test_an_unchanged_or_out_of_sequence_answer_carries_no_ids() -> None:
    kept = stored_checkpoint()
    for status in (ChangeStatus.UNCHANGED, ChangeStatus.OUT_OF_SEQUENCE):
        result = ChangeResult(status=status, checkpoint=kept)
        assert UpdateResponse(version=VERSION, result=result).added == ()
        refused(UpdateResponse, version=VERSION, result=result, added=("e-1",))
        refused(UpdateResponse, version=VERSION, result=result, retired=("e-2",))
    applied = ChangeResult(status=ChangeStatus.APPLIED, checkpoint=kept)
    done = UpdateResponse(
        version=VERSION, result=applied, added=("e-1",), retired=("e-2",)
    )
    assert (done.added, done.retired) == (("e-1",), ("e-2",))
    refused(UpdateResponse, version=VERSION, result=applied, added=("e-1", "e-1"))
    refused(UpdateResponse, version=VERSION, result=applied, added=["e-1"])
    refused(UpdateResponse, version=VERSION, result="applied")


def test_an_out_of_sequence_answer_carries_the_stored_checkpoint_and_no_ids() -> None:
    kept = stored_checkpoint(position=9)
    answer = UpdateResponse(
        version=VERSION,
        result=ChangeResult(status=ChangeStatus.OUT_OF_SEQUENCE, checkpoint=kept),
    )
    assert answer.result.checkpoint == kept
    assert answer.added == answer.retired == ()
    # A session the store holds nothing for has no checkpoint to return.
    nothing = ChangeResult(status=ChangeStatus.OUT_OF_SEQUENCE, checkpoint=None)
    assert UpdateResponse(version=VERSION, result=nothing).result.checkpoint is None


def test_an_update_request_refuses_what_the_contract_forbids() -> None:
    request = update()
    assert request.from_checkpoint is None
    assert request.retirements == ()
    retire = Retirement(entry_id="e-9", retired_at="2026-11-27T09:30:00Z")
    project_key = ScopeKey(reach=Reach.PROJECT, project=PROJECT)
    ok = update(retirements=(ScopedRetirement(retirement=retire, scope=project_key),))
    assert ok.retirements[0].retirement == retire
    global_key = ScopeKey(reach=Reach.GLOBAL)
    update(retirements=(ScopedRetirement(retirement=retire, scope=global_key),))

    # An addition belongs to the project or is global, and each id is used once.
    elsewhere = Scope(
        key=ScopeKey(reach=Reach.PROJECT, project=ProjectId("p-2")), reason="Said."
    )
    refused(update, additions=(NewAddition(entry=new_entry(scope=elsewhere)),))
    twice = (NewAddition(entry=new_entry()), NewAddition(entry=new_entry()))
    refused(update, additions=twice)
    refused(
        update,
        retirements=(
            ScopedRetirement(retirement=retire, scope=project_key),
            ScopedRetirement(retirement=retire, scope=global_key),
        ),
    )
    # The checkpoints are of one session, and the lists are tuples.
    refused(update, from_checkpoint=stored_checkpoint(session="s-2"))
    refused(update, additions=[NewAddition(entry=new_entry())])
    refused(update, to_checkpoint=None)
    refused(update, project="p-1")


def test_a_new_entry_carries_the_extraction_model_and_an_addition_its_terms() -> None:
    entry = new_entry()
    assert entry.extraction_model == "local/gemma"
    assert not hasattr(entry, "provenance")
    # The server indexes it and sets the embedding model.
    built = entry.to_entry("local/qwen")
    assert built.provenance.embedding_model == "local/qwen"
    assert built.provenance.extraction_model == "local/gemma"
    assert built.status is EntryStatus.ACTIVE
    refused(new_entry, text="")
    refused(new_entry, extraction_model=" ")
    refused(new_entry, entities=(NamedEntity(text="Mongo", start=0, end=5),))
    refused(new_entry, sources=())

    terms = (RelatedTerm(text="orders storage"), RelatedTerm(text="database choice"))
    addition = NewAddition(entry=entry, terms=terms)
    assert [term.text for term in addition.terms] == [
        "orders storage",
        "database choice",
    ]
    assert NewAddition(entry=entry).terms == ()
    # A term is its text only: the vector is the server's to make.
    refused(RelatedTerm, text="")
    refused(NewAddition, entry=entry, terms=("orders storage",))
    refused(NewAddition, entry=entry, terms=[RelatedTerm(text="a")])
    # A term is used once.
    twice = (RelatedTerm(text="a"), RelatedTerm(text="a"))
    refused(NewAddition, entry=entry, terms=twice)
    refused(NewAddition, entry="e-1")


def test_new_entry_refuses_a_bare_extraction_model_and_builds_unindexed() -> None:
    assert_invalid("extraction_model", lambda: new_entry(extraction_model="gemma"))
    # It is checked while the embedding model is still the placeholder.
    entry = new_entry()
    assert entry.extraction_model == "local/gemma"
    assert_invalid("embedding_model", lambda: entry.to_entry("qwen"))


RETIRE = Retirement(entry_id="e-9", retired_at="2026-11-27T09:30:00Z")


def retiring(**key: Any) -> tuple[ScopedRetirement, ...]:
    return (ScopedRetirement(retirement=RETIRE, scope=ScopeKey(**key)),)


@pytest.mark.parametrize(
    "key",
    [
        {"reach": Reach.MODULE, "project": PROJECT, "module_path": "src"},
        {"reach": Reach.PROJECT, "project": PROJECT, "user": UserId("sam")},
        {"reach": Reach.MODULE, "project": PROJECT, "module_path": "a", "user": UserId("sam")},
        {"reach": Reach.GLOBAL, "user": UserId("sam")},
    ],
)
def test_a_module_and_a_personal_retirement_of_the_project_are_accepted(
    key: dict[str, Any],
) -> None:
    assert update(retirements=retiring(**key)).retirements[0].scope == ScopeKey(**key)


@pytest.mark.parametrize(
    "key",
    [
        {"reach": Reach.PROJECT},
        {"reach": Reach.MODULE, "module_path": "src"},
        {"reach": Reach.PROJECT, "user": UserId("sam")},
    ],
)
def test_a_retirement_of_another_project_is_refused(key: dict[str, Any]) -> None:
    foreign = retiring(project=ProjectId("p-2"), **key)
    assert_invalid("retirements", lambda: update(retirements=foreign))


def test_a_backward_checkpoint_of_the_same_file_is_accepted_by_an_update() -> None:
    later, earlier = stored_checkpoint(position=9), stored_checkpoint(position=8)
    moved = update(from_checkpoint=later, to_checkpoint=earlier)
    assert moved.to_checkpoint.position == 8
    update(from_checkpoint=later, to_checkpoint=later)


def test_an_update_still_refuses_a_checkpoint_of_another_session() -> None:
    other = dataclasses.replace(stored_checkpoint(position=9), session_id="s-other")
    assert_invalid(
        "from_checkpoint",
        lambda: update(from_checkpoint=other, to_checkpoint=stored_checkpoint()),
    )


@pytest.mark.parametrize("paths", [("",), ("", "src/a")])
def test_phrase_query_paths_accept_the_project_folder(paths: tuple[str, ...]) -> None:
    assert query(paths=paths).paths == paths


@pytest.mark.parametrize(
    "paths",
    [
        ("src/a.py", "drivers/aux.c"),
        ("con", "nul/x", "a./b", "a /b"),
        ("src/a:b", "COM1.txt"),
    ],
)
def test_a_query_with_a_reserved_name_path_is_accepted_and_the_lookup_skips_it(
    paths: tuple[str, ...],
) -> None:
    request = query(paths=paths)
    assert request.paths == paths
    listed = modules_containing(request.paths)
    assert not {"aux.c", "con", "nul", "COM1.txt"} & set(listed)
    assert all("/aux.c" not in module for module in listed)


def test_the_lookup_of_a_query_with_a_reserved_name_lists_the_other_modules() -> None:
    request = query(paths=("src/a.py", "drivers/aux.c"))
    assert modules_containing(request.paths) == ("src", "src/a.py", "drivers")


@pytest.mark.parametrize(
    "path", ["/abs", "a\\b", "c:/d", "a//b", "a/", "a/./b", "a/../b", " ", "a/ /b"]
)
def test_a_query_path_that_is_not_a_relative_path_is_still_refused(path: str) -> None:
    assert_invalid("paths", lambda: query(paths=(path,)))


def test_a_module_scope_for_a_folder_with_a_reserved_name_is_still_refused() -> None:
    assert_invalid(
        "module_path",
        lambda: ScopeKey(
            reach=Reach.MODULE, project=PROJECT_ID, module_path="drivers/aux"
        ),
    )
