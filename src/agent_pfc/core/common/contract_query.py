"""Requests and answers for querying entries and for reading what is stored.

A query is a list of short context phrases, each with the official names it is
about. The answer holds one ranked list per phrase, each entry once under its
best phrase. The server chooses how many, from its settings.
"""

from dataclasses import dataclass

from agent_pfc.core.common.checkpoints import Checkpoint
from agent_pfc.core.common.contract_checks import require_instance, require_version
from agent_pfc.core.common.contract_version import ContractVersion
from agent_pfc.core.common.entries import EntryKind, EntryStatus, ProjectId
from agent_pfc.core.common.extraction import Candidate
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.storage import Matches, ScoredEntry
from agent_pfc.core.common.users import UserId
from agent_pfc.core.utils.validation import (
    require_identifier,
    require_path_shape,
    require_text,
)


@dataclass(frozen=True, kw_only=True)
class QueryPhrase:
    """One short context phrase and the official names it is about."""

    text: str
    entities: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        require_text("text", self.text)
        _require_texts("entities", self.entities)


@dataclass(frozen=True, kw_only=True)
class PhraseQueryRequest:
    """Asks for the entries that apply to some work, for each phrase.

    With no paths only global and project entries are asked for; each path adds
    the modules that contain it, and the empty path, the project folder, adds
    none. A path may hold a name that no module may hold, such as a device name
    on Windows; the module lookup leaves that name out. With no user no
    personal entries are asked for.
    """

    version: ContractVersion
    project: ProjectId
    # Relative to the project root; the server converts what a caller gives.
    paths: tuple[str, ...]
    phrases: tuple[QueryPhrase, ...]
    user: UserId | None = None
    kind: EntryKind | None = None

    def __post_init__(self) -> None:
        require_version(self.version)
        require_instance("project", self.project, ProjectId)
        if not isinstance(self.paths, tuple):
            raise _invalid("paths must be a tuple of paths")
        for path in self.paths:
            require_path_shape("paths", path, allow_project_root=True)
        if (
            not isinstance(self.phrases, tuple)
            or not self.phrases
            or not all(isinstance(phrase, QueryPhrase) for phrase in self.phrases)
        ):
            raise _invalid("phrases must be a non-empty tuple of QueryPhrase")
        if self.user is not None:
            require_instance("user", self.user, UserId)
        if self.kind is not None:
            require_instance("kind", self.kind, EntryKind)


@dataclass(frozen=True, kw_only=True)
class PhraseResults:
    """The ranked entries of one phrase; empty when nothing matched."""

    matches: tuple[ScoredEntry, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.matches, tuple) or not all(
            isinstance(match, ScoredEntry) for match in self.matches
        ):
            raise _invalid("matches must be a tuple of ScoredEntry")
        if any(match.entry.status is not EntryStatus.ACTIVE for match in self.matches):
            raise _invalid("matches must not hold a retired entry")
        ids = [match.entry.id for match in self.matches]
        if len(set(ids)) != len(ids):
            raise _invalid("matches must hold an entry once")


@dataclass(frozen=True, kw_only=True)
class PhraseQueryResponse:
    version: ContractVersion
    # One per phrase of the request, in its order.
    results: tuple[PhraseResults, ...]

    def __post_init__(self) -> None:
        require_version(self.version)
        if (
            not isinstance(self.results, tuple)
            or not self.results
            or not all(isinstance(result, PhraseResults) for result in self.results)
        ):
            raise _invalid("results must be a non-empty tuple of PhraseResults")
        ids = [match.entry.id for result in self.results for match in result.matches]
        if len(set(ids)) != len(ids):
            raise _invalid("results must hold an entry once, under its best phrase")

    def require_answer_to(self, request: PhraseQueryRequest) -> None:
        """Raise an invalid_input Failure unless there is a list per phrase."""
        if len(self.results) != len(request.phrases):
            raise _invalid("results must hold one list for each phrase of the query")


@dataclass(frozen=True, kw_only=True)
class NamesRequest:
    version: ContractVersion
    project: ProjectId

    def __post_init__(self) -> None:
        require_version(self.version)
        require_instance("project", self.project, ProjectId)


@dataclass(frozen=True, kw_only=True)
class NamesResponse:
    """The official names in use in a project, without repeats."""

    version: ContractVersion
    names: tuple[str, ...]

    def __post_init__(self) -> None:
        require_version(self.version)
        _require_texts("names", self.names, unique=True)


@dataclass(frozen=True, kw_only=True)
class DuplicateCheckRequest:
    """Asks for what is stored near a candidate, from the candidate's own scope."""

    version: ContractVersion
    project: ProjectId
    candidate: Candidate

    def __post_init__(self) -> None:
        require_version(self.version)
        require_instance("project", self.project, ProjectId)
        require_instance("candidate", self.candidate, Candidate)


@dataclass(frozen=True, kw_only=True)
class DuplicateCheckResponse:
    """Matches on text and on related terms, separate and not merged."""

    version: ContractVersion
    matches: Matches

    def __post_init__(self) -> None:
        require_version(self.version)
        require_instance("matches", self.matches, Matches)


@dataclass(frozen=True, kw_only=True)
class CheckpointRequest:
    version: ContractVersion
    agent: str
    session_id: str

    def __post_init__(self) -> None:
        require_version(self.version)
        require_identifier("agent", self.agent)
        require_identifier("session_id", self.session_id)


@dataclass(frozen=True, kw_only=True)
class CheckpointResponse:
    version: ContractVersion
    # None for a session that has not been processed.
    checkpoint: Checkpoint | None

    def __post_init__(self) -> None:
        require_version(self.version)
        if self.checkpoint is not None:
            require_instance("checkpoint", self.checkpoint, Checkpoint)


def _require_texts(field: str, values: object, *, unique: bool = False) -> None:
    if not isinstance(values, tuple):
        raise _invalid(f"{field} must be a tuple of text")
    for value in values:
        require_text(field, value)
    if unique and len(set(values)) != len(values):
        raise _invalid(f"{field} must not repeat")


def _invalid(message: str) -> Failure:
    return Failure(FailureKind.INVALID_INPUT, message)
