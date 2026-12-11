"""Requests and answers for updating the entries of a session.

The store decides whether an update is applied, unchanged or out of sequence;
this only carries what it is given and what it answers.
"""

from dataclasses import dataclass

from agent_pfc.core.common.checkpoints import Checkpoint
from agent_pfc.core.common.contract_checks import require_instance, require_version
from agent_pfc.core.common.contract_version import ContractVersion
from agent_pfc.core.common.entries import (
    Entry,
    EntryKind,
    EntryStatus,
    NamedEntity,
    ProjectId,
    Provenance,
    Reach,
    Retirement,
    Scope,
    ScopeKey,
    Source,
)
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.storage import ChangeResult, ChangeStatus
from agent_pfc.core.utils.validation import require_text

# Stands in for the embedding model while an entry is only checked: the server
# alone knows which model indexes it, and replaces this when it builds the entry.
_NOT_YET_INDEXED = "server/not-indexed-yet"


@dataclass(frozen=True, kw_only=True)
class NewEntry:
    """An active entry as a worker finds it, before the server indexes it.

    It is checked as an Entry is, and carries the model that wrote it. The
    embedding model is the server's to set.
    """

    id: str
    scope: Scope
    kind: EntryKind
    text: str
    entities: tuple[NamedEntity, ...]
    sources: tuple[Source, ...]
    extraction_model: str

    def __post_init__(self) -> None:
        self.to_entry(_NOT_YET_INDEXED)

    def to_entry(self, embedding_model: str) -> Entry:
        """The active Entry, with the embedding model that indexes it."""
        return Entry(
            id=self.id,
            scope=self.scope,
            kind=self.kind,
            text=self.text,
            entities=self.entities,
            sources=self.sources,
            provenance=Provenance(
                extraction_model=self.extraction_model,
                embedding_model=embedding_model,
            ),
            status=EntryStatus.ACTIVE,
        )


@dataclass(frozen=True, kw_only=True)
class RelatedTerm:
    """A term that names a decision an entry bears on, as the worker words it.

    It is the text of the term only. s5's storage Term also holds the vector of
    those words, which only the server, that owns the embedding model, can make;
    the server turns each RelatedTerm into a Term when it builds the Addition.
    """

    text: str

    def __post_init__(self) -> None:
        require_text("text", self.text)


@dataclass(frozen=True, kw_only=True)
class NewAddition:
    """One new entry and the related terms that also lead to it, possibly none.

    The plan's check, "its list of Term", is carried out with RelatedTerm, as the
    project owner decided on 2026-12-02.
    """

    entry: NewEntry
    terms: tuple[RelatedTerm, ...] = ()

    def __post_init__(self) -> None:
        require_instance("entry", self.entry, NewEntry)
        _require_tuple("terms", self.terms, RelatedTerm)
        texts = [term.text for term in self.terms]
        if len(set(texts)) != len(texts):
            raise _invalid("terms must not repeat")


@dataclass(frozen=True, kw_only=True)
class ScopedRetirement:
    """A retirement with the scope of the entry, so that it can be checked.

    An entry of any scope can be retired; UpdateRequest requires the scope to be
    global or of its project.
    """

    retirement: Retirement
    scope: ScopeKey

    def __post_init__(self) -> None:
        require_instance("retirement", self.retirement, Retirement)
        require_instance("scope", self.scope, ScopeKey)


@dataclass(frozen=True, kw_only=True)
class UpdateRequest:
    """What a session found since `from_checkpoint`, and where it now leaves off."""

    version: ContractVersion
    project: ProjectId
    # None for a session not processed before.
    from_checkpoint: Checkpoint | None
    to_checkpoint: Checkpoint
    additions: tuple[NewAddition, ...] = ()
    retirements: tuple[ScopedRetirement, ...] = ()

    def __post_init__(self) -> None:
        require_version(self.version)
        require_instance("project", self.project, ProjectId)
        require_instance("to_checkpoint", self.to_checkpoint, Checkpoint)
        if self.from_checkpoint is not None:
            require_instance("from_checkpoint", self.from_checkpoint, Checkpoint)
            if (self.from_checkpoint.agent, self.from_checkpoint.session_id) != (
                self.to_checkpoint.agent,
                self.to_checkpoint.session_id,
            ):
                raise _invalid("from_checkpoint must be of the same session")
            if not self.to_checkpoint.is_at_or_after(self.from_checkpoint):
                raise _invalid("to_checkpoint must not be behind from_checkpoint")
        _require_tuple("additions", self.additions, NewAddition)
        _require_tuple("retirements", self.retirements, ScopedRetirement)
        ids = [addition.entry.id for addition in self.additions]
        if len(set(ids)) != len(ids):
            raise _invalid("additions must have distinct entry ids")
        for addition in self.additions:
            if not self._reaches(addition.entry.scope.key):
                raise _invalid("additions must be global or belong to the project")
        retired = [item.retirement.entry_id for item in self.retirements]
        if len(set(retired)) != len(retired):
            raise _invalid("retirements must name distinct entries")
        for item in self.retirements:
            if not self._reaches(item.scope):
                raise _invalid("retirements must be global or of the project")

    def _reaches(self, key: ScopeKey) -> bool:
        """Whether an update of this project may write at this scope."""
        return key.reach is Reach.GLOBAL or key.project == self.project


@dataclass(frozen=True, kw_only=True)
class UpdateResponse:
    """What the store decided, and the ids it stored and retired."""

    version: ContractVersion
    result: ChangeResult
    added: tuple[str, ...] = ()
    retired: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        require_version(self.version)
        require_instance("result", self.result, ChangeResult)
        _require_texts("added", self.added, unique=True)
        _require_texts("retired", self.retired, unique=True)
        if self.result.status is not ChangeStatus.APPLIED and (
            self.added or self.retired
        ):
            raise _invalid("added and retired must be empty unless the update applied")


def _require_texts(field: str, values: object, *, unique: bool = False) -> None:
    if not isinstance(values, tuple):
        raise _invalid(f"{field} must be a tuple of text")
    for value in values:
        require_text(field, value)
    if unique and len(set(values)) != len(values):
        raise _invalid(f"{field} must not repeat")


def _require_tuple(field: str, values: object, kind: type) -> None:
    if not isinstance(values, tuple) or not all(isinstance(v, kind) for v in values):
        raise _invalid(f"{field} must be a tuple of {kind.__name__}")


def _invalid(message: str) -> Failure:
    return Failure(FailureKind.INVALID_INPUT, message)
