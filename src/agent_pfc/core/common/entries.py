"""Memory entries and what they carry.

Every definition checks itself when created, so one that exists is valid.
Failure messages start with the name of the field at fault.
"""

from dataclasses import dataclass
from enum import StrEnum

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.utils.validation import (
    require_offset_time,
    require_position,
    require_text,
)

# Counted as Python string positions, that is, code points.
MAX_TEXT_LENGTH = 500


class EntryKind(StrEnum):
    INSTRUCTION = "instruction"
    DATA_POINT = "data_point"


class EntryStatus(StrEnum):
    ACTIVE = "active"
    RETIRED = "retired"


@dataclass(frozen=True)
class ProjectId:
    """Identity of a project."""

    value: str

    def __post_init__(self) -> None:
        require_text("project", self.value)


@dataclass(frozen=True, kw_only=True)
class Source:
    """Where the message behind an entry is. Its wording is not kept."""

    agent: str
    session_id: str
    file: str
    position: int
    spoken_at: str

    def __post_init__(self) -> None:
        require_text("agent", self.agent)
        require_text("session_id", self.session_id)
        require_text("file", self.file)
        require_position("position", self.position)
        require_offset_time("spoken_at", self.spoken_at)


@dataclass(frozen=True, kw_only=True)
class Provenance:
    """The models that produced an entry."""

    extraction_model: str
    embedding_model: str

    def __post_init__(self) -> None:
        require_text("extraction_model", self.extraction_model)
        require_text("embedding_model", self.embedding_model)


@dataclass(frozen=True, kw_only=True)
class NamedEntity:
    """An official name in an entry's text, from `start` up to, not including, `end`."""

    text: str
    start: int
    end: int

    def __post_init__(self) -> None:
        require_text("entities.text", self.text)
        require_position("entities.start", self.start)
        require_position("entities.end", self.end)
        if self.end - self.start != len(self.text):
            raise _invalid("entities.end must follow start by the length of the name")


@dataclass(frozen=True, kw_only=True)
class Entry:
    """One instruction or data point of one project.

    Only `retire` changes an entry. Entries compare by value and, since they
    can change, cannot be hashed.
    """

    id: str
    project: ProjectId
    kind: EntryKind
    text: str
    entities: tuple[NamedEntity, ...]
    sources: tuple[Source, ...]
    provenance: Provenance
    status: EntryStatus
    retired_at: str | None = None
    replaced_by: str | None = None

    __hash__ = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        # A missing kind or project is reported before anything else.
        for field, value in (("kind", self.kind), ("project", self.project)):
            if value is None or value == "":
                raise _invalid(f"{field} is missing")
        if not isinstance(self.kind, EntryKind):
            raise _invalid("kind must be an EntryKind")
        if not isinstance(self.project, ProjectId):
            raise _invalid("project must be a ProjectId")
        require_text("id", self.id)
        require_text("text", self.text)
        if len(self.text) > MAX_TEXT_LENGTH:
            raise _invalid(f"text must be at most {MAX_TEXT_LENGTH} characters")
        self._check_entities()
        if not isinstance(self.sources, tuple) or not all(
            isinstance(source, Source) for source in self.sources
        ):
            raise _invalid("sources must be a tuple of Source")
        if not self.sources:
            raise _invalid("sources must not be empty")
        if not isinstance(self.provenance, Provenance):
            raise _invalid("provenance must be a Provenance")
        if not isinstance(self.status, EntryStatus):
            raise _invalid("status must be an EntryStatus")
        if self.status is EntryStatus.RETIRED:
            self._check_retirement(self.retired_at, self.replaced_by)
        else:
            for field in ("retired_at", "replaced_by"):
                if getattr(self, field) is not None:
                    raise _invalid(f"{field} must be absent on an active entry")

    def retire(self, retired_at: str, replaced_by: str | None = None) -> None:
        """Retire this entry, once, at the time the caller gives."""
        if self.status is EntryStatus.RETIRED:
            raise _invalid("status is already retired")
        self._check_retirement(retired_at, replaced_by)
        # The only change an entry allows, made past the freeze.
        object.__setattr__(self, "status", EntryStatus.RETIRED)
        object.__setattr__(self, "retired_at", retired_at)
        object.__setattr__(self, "replaced_by", replaced_by)

    def _check_entities(self) -> None:
        if not isinstance(self.entities, tuple) or not all(
            isinstance(entity, NamedEntity) for entity in self.entities
        ):
            raise _invalid("entities must be a tuple of NamedEntity")
        for entity in self.entities:
            if self.text[entity.start : entity.end] != entity.text:
                raise _invalid("entities must each match the text at their positions")

    def _check_retirement(self, retired_at: object, replaced_by: object) -> None:
        require_offset_time("retired_at", retired_at)
        if replaced_by is not None:
            require_text("replaced_by", replaced_by)
            if replaced_by == self.id:
                raise _invalid("replaced_by must name another entry")


def _invalid(message: str) -> Failure:
    return Failure(FailureKind.INVALID_INPUT, message)
