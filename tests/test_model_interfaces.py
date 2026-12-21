"""The model interfaces can be implemented and used with only the core."""

import ast
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest
from protocol_checks import assert_matches

from agent_pfc.core.common.entries import (
    Entry,
    EntryKind,
    ProjectId,
    Reach,
    Scope,
    ScopeKey,
    Source,
)
from agent_pfc.core.common.extraction import (
    Candidate,
    Comparer,
    Comparison,
    Extractor,
    Message,
    Outcome,
    ScopeContext,
    TermWriter,
)
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.users import UserId
from agent_pfc.core.common.inference import InferenceModel


class FakeInference:
    """Answers with the text it was given, once the arguments are valid."""

    @property
    def model_name(self) -> str:
        return "fake/inference"

    def complete(
        self, instructions: str, text: str, answer_shape: Mapping[str, object]
    ) -> Mapping[str, object]:
        if not instructions.strip() or not text.strip():
            raise Failure(FailureKind.INVALID_INPUT, "instructions and text are needed")
        return {"answer": text}


class FakeExtractor:
    @property
    def model_name(self) -> str:
        return "fake/extractor"

    def extract(
        self,
        window: Sequence[Message],
        known_names: Sequence[str],
        context: ScopeContext,
    ) -> tuple[Candidate, ...]:
        return ()


class FakeComparer:
    def compare(
        self,
        candidate: Candidate,
        stored: Sequence[Entry],
        earlier: Sequence[Candidate],
    ) -> Comparison:
        return Comparison(outcome=Outcome.NEW)


class FakeTermWriter:
    def related_terms(self, text: str) -> tuple[str, ...]:
        if not text.strip():
            raise Failure(FailureKind.INVALID_INPUT, "text must not be blank")
        return ("terms",)


# Each annotation is a check for mypy: the fake is accepted as the protocol.
inference: InferenceModel = FakeInference()
extractor: Extractor = FakeExtractor()
comparer: Comparer = FakeComparer()
term_writer: TermWriter = FakeTermWriter()

PROJECT = ProjectId("p-1")


def test_fakes_are_accepted_as_the_four_model_protocols_and_work() -> None:
    assert inference.model_name == "fake/inference"
    assert extractor.model_name == "fake/extractor"
    assert inference.complete("do", "this", {}) == {"answer": "this"}
    with pytest.raises(Failure) as caught:
        inference.complete(" ", "this", {})
    assert caught.value.kind is FailureKind.INVALID_INPUT
    assert extractor.extract([], [], ScopeContext(project=PROJECT)) == ()
    candidate = Candidate(
        kind=EntryKind.INSTRUCTION,
        text="Keep it.",
        entities=(),
        sources=(
            Source(
                agent="a",
                session_id="s",
                file="f",
                position=0,
                spoken_at="2026-11-26T09:30:00Z",
                stated_by=UserId("sam"),
            ),
        ),
        scope=Scope(key=ScopeKey(reach=Reach.PROJECT, project=PROJECT), reason="r"),
    )
    assert comparer.compare(candidate, [], []).outcome is Outcome.NEW
    assert term_writer.related_terms("text") == ("terms",)
    with pytest.raises(Failure):
        term_writer.related_terms(" ")


@pytest.mark.parametrize(
    ("fake", "protocol"),
    [
        (FakeInference, InferenceModel),
        (FakeExtractor, Extractor),
        (FakeComparer, Comparer),
        (FakeTermWriter, TermWriter),
    ],
)
def test_protocol_members_and_parameters_are_read_from_the_protocol(
    fake: type, protocol: type
) -> None:
    assert_matches(fake, protocol)


def test_the_fakes_import_only_the_core_and_the_standard_library() -> None:
    imported: set[str] = set()
    for node in ast.walk(ast.parse(Path(__file__).read_text())):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names = [node.module]
        else:
            continue
        for name in names:
            if name.startswith("agent_pfc"):
                assert name.startswith("agent_pfc.core."), name
            imported.add(name.split(".")[0])
    allowed = {"agent_pfc", "protocol_checks", "pytest"}
    assert imported <= set(sys.stdlib_module_names) | allowed, imported
