"""Memory entries and what they carry.

Every definition checks itself when created, so one that exists is valid.
Failure messages start with the name of the field at fault.
"""

from dataclasses import dataclass, replace
from enum import StrEnum

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.users import UserId
from agent_pfc.core.utils.validation import (
    require_identifier,
    require_model_name,
    require_offset_time,
    require_position,
    require_relative_path,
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
        require_identifier("project", self.value)


class Reach(StrEnum):
    """How far an entry's rule or fact reaches."""

    GLOBAL = "global"
    PROJECT = "project"
    MODULE = "module"


@dataclass(frozen=True, kw_only=True)
class ScopeKey:
    """What identifies a scope. Entries share a scope when their keys are equal.

    A project key names a project, a module key also a directory within it, and
    a global key neither. A key with a user is personal to that user.
    """

    reach: Reach
    project: ProjectId | None = None
    module_path: str | None = None
    user: UserId | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.reach, Reach):
            raise _invalid("reach must be a Reach")
        needs_project = self.reach is not Reach.GLOBAL
        needs_module = self.reach is Reach.MODULE
        for field, value, needed in (
            ("project", self.project, needs_project),
            ("module_path", self.module_path, needs_module),
        ):
            if needed and value is None:
                raise _invalid(f"{field} is required for {self.reach} reach")
            if not needed and value is not None:
                raise _invalid(f"{field} must be absent for {self.reach} reach")
        if self.project is not None and not isinstance(self.project, ProjectId):
            raise _invalid("project must be a ProjectId")
        if self.module_path is not None:
            require_relative_path("module_path", self.module_path)
        if self.user is not None and not isinstance(self.user, UserId):
            raise _invalid("user must be a UserId")

    @property
    def is_personal(self) -> bool:
        """Whether the key is personal to a user."""
        return self.user is not None


@dataclass(frozen=True, kw_only=True)
class Scope:
    """A scope key and why it was chosen."""

    key: ScopeKey
    reason: str

    def __post_init__(self) -> None:
        if not isinstance(self.key, ScopeKey):
            raise _invalid("key must be a ScopeKey")
        require_text("reason", self.reason)


@dataclass(frozen=True, kw_only=True)
class Retirement:
    """A request to retire one entry."""

    entry_id: str
    retired_at: str
    replaced_by: str | None = None

    def __post_init__(self) -> None:
        require_text("entry_id", self.entry_id)
        _check_retirement(self.entry_id, self.retired_at, self.replaced_by)


@dataclass(frozen=True, kw_only=True)
class Source:
    """Where the message behind an entry is, and who said it.

    Its wording is not kept. The speaker is kept on the source, not on the entry,
    because an entry on a server can be merged from messages of several users.
    """

    agent: str
    session_id: str
    file: str
    position: int
    spoken_at: str
    stated_by: UserId

    def __post_init__(self) -> None:
        require_identifier("agent", self.agent)
        require_identifier("session_id", self.session_id)
        require_text("file", self.file)
        require_position("position", self.position)
        require_offset_time("spoken_at", self.spoken_at)
        if not isinstance(self.stated_by, UserId):
            raise _invalid("stated_by must be a UserId")


@dataclass(frozen=True, kw_only=True)
class Provenance:
    """The models that produced an entry, each as provider/model."""

    extraction_model: str
    embedding_model: str

    def __post_init__(self) -> None:
        require_model_name("extraction_model", self.extraction_model)
        require_model_name("embedding_model", self.embedding_model)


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
    """One instruction or data point, with the scope it applies to.

    An entry never changes: retiring gives a new one. Entries compare and hash
    by value.
    """

    id: str
    scope: Scope
    kind: EntryKind
    text: str
    entities: tuple[NamedEntity, ...]
    sources: tuple[Source, ...]
    provenance: Provenance
    status: EntryStatus
    retired_at: str | None = None
    replaced_by: str | None = None

    def __post_init__(self) -> None:
        # A missing kind or scope is reported before anything else.
        for field, value in (("kind", self.kind), ("scope", self.scope)):
            if value is None or value == "":
                raise _invalid(f"{field} is missing")
        if not isinstance(self.kind, EntryKind):
            raise _invalid("kind must be an EntryKind")
        if not isinstance(self.scope, Scope):
            raise _invalid("scope must be a Scope")
        require_identifier("id", self.id)
        require_content(self.text, self.entities, self.sources)
        if not isinstance(self.provenance, Provenance):
            raise _invalid("provenance must be a Provenance")
        if not isinstance(self.status, EntryStatus):
            raise _invalid("status must be an EntryStatus")
        if self.status is EntryStatus.RETIRED:
            _check_retirement(self.id, self.retired_at, self.replaced_by)
        else:
            for field in ("retired_at", "replaced_by"):
                if getattr(self, field) is not None:
                    raise _invalid(f"{field} must be absent on an active entry")

    def with_retirement(
        self, retired_at: str, replaced_by: str | None = None
    ) -> "Entry":
        """This entry retired at the time the caller gives; this one is unchanged."""
        if self.status is EntryStatus.RETIRED:
            raise _invalid("status is already retired")
        return replace(
            self,
            status=EntryStatus.RETIRED,
            retired_at=retired_at,
            replaced_by=replaced_by,
        )


def require_content(text: object, entities: object, sources: object) -> None:
    """What a candidate and an entry hold in common: the text, names and sources.

    One check for both, so that a candidate that is accepted can be stored.
    """
    checked = require_text("text", text)
    if len(checked) > MAX_TEXT_LENGTH:
        raise _invalid(f"text must be at most {MAX_TEXT_LENGTH} characters")
    if not isinstance(entities, tuple) or not all(
        isinstance(entity, NamedEntity) for entity in entities
    ):
        raise _invalid("entities must be a tuple of NamedEntity")
    for entity in entities:
        if checked[entity.start : entity.end] != entity.text:
            raise _invalid("entities must each match the text at their positions")
    if not isinstance(sources, tuple) or not all(
        isinstance(source, Source) for source in sources
    ):
        raise _invalid("sources must be a tuple of Source")
    if not sources:
        raise _invalid("sources must not be empty")


def _check_retirement(entry_id: str, retired_at: object, replaced_by: object) -> None:
    require_offset_time("retired_at", retired_at)
    if replaced_by is not None:
        require_text("replaced_by", replaced_by)
        if replaced_by == entry_id:
            raise _invalid("replaced_by must name another entry")


def _invalid(message: str) -> Failure:
    return Failure(FailureKind.INVALID_INPUT, message)
