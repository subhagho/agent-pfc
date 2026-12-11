"""What the parser extracts from a conversation, and the interfaces that do it.

Each value checks itself when created, so one that exists is valid. Failure
messages start with the name of the field at fault and never repeat its value.
The interfaces are implemented once, over an InferenceModel.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from agent_pfc.core.common.entries import (
    MAX_TEXT_LENGTH,
    Entry,
    EntryKind,
    NamedEntity,
    ProjectId,
    Scope,
    ScopeKey,
    Source,
)
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.utils.validation import (
    require_identifier,
    require_position,
    require_relative_path,
    require_text,
)


class MessageRole(StrEnum):
    USER = "user"
    AGENT = "agent"


@dataclass(frozen=True, kw_only=True)
class Message:
    """One message of a conversation, text only, and where it is."""

    source: Source
    role: MessageRole
    text: str

    def __post_init__(self) -> None:
        if not isinstance(self.source, Source):
            raise _invalid("source must be a Source")
        if not isinstance(self.role, MessageRole):
            raise _invalid("role must be a MessageRole")
        require_text("text", self.text)


@dataclass(frozen=True, kw_only=True)
class ScopeContext:
    """What a scope may be chosen from: the project, its modules and the user."""

    project: ProjectId
    module_paths: tuple[str, ...] = ()
    user: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.project, ProjectId):
            raise _invalid("project must be a ProjectId")
        if not isinstance(self.module_paths, tuple):
            raise _invalid("module_paths must be a tuple of paths")
        for path in self.module_paths:
            require_relative_path("module_paths", path)
        if self.user is not None:
            require_identifier("user", self.user)


@dataclass(frozen=True, kw_only=True)
class Candidate:
    """A rule or fact found in a conversation, not yet stored.

    Its kind, text, entities, sources and scope are checked as an Entry checks
    them. `moved_from` is the scope it moves from, when it is a moved rule.
    """

    kind: EntryKind
    text: str
    entities: tuple[NamedEntity, ...]
    sources: tuple[Source, ...]
    scope: Scope
    moved_from: ScopeKey | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.kind, EntryKind):
            raise _invalid("kind must be an EntryKind")
        if not isinstance(self.scope, Scope):
            raise _invalid("scope must be a Scope")
        require_text("text", self.text)
        if len(self.text) > MAX_TEXT_LENGTH:
            raise _invalid(f"text must be at most {MAX_TEXT_LENGTH} characters")
        if not isinstance(self.entities, tuple) or not all(
            isinstance(entity, NamedEntity) for entity in self.entities
        ):
            raise _invalid("entities must be a tuple of NamedEntity")
        for entity in self.entities:
            if self.text[entity.start : entity.end] != entity.text:
                raise _invalid("entities must each match the text at their positions")
        if (
            not isinstance(self.sources, tuple)
            or not self.sources
            or not all(isinstance(source, Source) for source in self.sources)
        ):
            raise _invalid("sources must be a non-empty tuple of Source")
        if self.moved_from is not None and not isinstance(self.moved_from, ScopeKey):
            raise _invalid("moved_from must be a ScopeKey")


class Outcome(StrEnum):
    NEW = "new"
    DUPLICATE = "duplicate"
    REPLACEMENT = "replacement"


@dataclass(frozen=True, kw_only=True)
class Comparison:
    """How a candidate relates to what is stored and to earlier candidates.

    New names nothing. A duplicate names exactly one thing it duplicates, a
    stored entry or an earlier candidate, and may replace entries of the scope
    it moved from. A replacement names at least one thing it replaces and no
    duplicate. Entries are named by id and earlier candidates by position.
    """

    outcome: Outcome
    duplicate_of: str | None = None
    duplicate_of_earlier: int | None = None
    replaces: tuple[str, ...] = ()
    replaces_earlier: tuple[int, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.outcome, Outcome):
            raise _invalid("outcome must be an Outcome")
        if self.duplicate_of is not None:
            require_text("duplicate_of", self.duplicate_of)
        if self.duplicate_of_earlier is not None:
            require_position("duplicate_of_earlier", self.duplicate_of_earlier)
        if not isinstance(self.replaces, tuple):
            raise _invalid("replaces must be a tuple of entry ids")
        for entry_id in self.replaces:
            require_text("replaces", entry_id)
        if not isinstance(self.replaces_earlier, tuple):
            raise _invalid("replaces_earlier must be a tuple of positions")
        for position in self.replaces_earlier:
            require_position("replaces_earlier", position)
        self._check_outcome()

    def _check_outcome(self) -> None:
        duplicates = [
            value
            for value in (self.duplicate_of, self.duplicate_of_earlier)
            if value is not None
        ]
        replaced = bool(self.replaces or self.replaces_earlier)
        if self.outcome is Outcome.NEW and (duplicates or replaced):
            raise _invalid("outcome new must name nothing")
        if self.outcome is Outcome.DUPLICATE and len(duplicates) != 1:
            raise _invalid("outcome duplicate must name exactly one duplicate")
        if self.outcome is Outcome.REPLACEMENT and (duplicates or not replaced):
            raise _invalid(
                "outcome replacement must name what it replaces and no duplicate"
            )

    def require_fits(
        self,
        candidate: Candidate,
        stored: Sequence[Entry],
        earlier: Sequence[Candidate],
    ) -> None:
        """Raise invalid_input unless this names only what it may name.

        It names no id outside `stored` and no position outside `earlier`; it
        duplicates nothing of another scope than the candidate's; and it
        replaces nothing outside the candidate's scope and the scope it moved
        from. Nothing is changed.
        """
        entries = {entry.id: entry for entry in stored}
        key = candidate.scope.key
        replaceable = {key} | ({candidate.moved_from} - {None})
        for field, ids in (
            ("duplicate_of", [self.duplicate_of] if self.duplicate_of else []),
            ("replaces", list(self.replaces)),
        ):
            if any(entry_id not in entries for entry_id in ids):
                raise _invalid(f"{field} must name only entries that were given")
        for field, positions in (
            (
                "duplicate_of_earlier",
                [] if self.duplicate_of_earlier is None else [self.duplicate_of_earlier],
            ),
            ("replaces_earlier", list(self.replaces_earlier)),
        ):
            if any(position >= len(earlier) for position in positions):
                raise _invalid(f"{field} must name only candidates that were given")
        if self.duplicate_of and entries[self.duplicate_of].scope.key != key:
            raise _invalid("duplicate_of must be in the scope of the candidate")
        if (
            self.duplicate_of_earlier is not None
            and earlier[self.duplicate_of_earlier].scope.key != key
        ):
            raise _invalid("duplicate_of_earlier must be in the scope of the candidate")
        if any(entries[i].scope.key not in replaceable for i in self.replaces):
            raise _invalid("replaces must be in the scope of the candidate or its moved_from")
        if any(earlier[i].scope.key not in replaceable for i in self.replaces_earlier):
            raise _invalid(
                "replaces_earlier must be in the scope of the candidate or its moved_from"
            )


class Extractor(Protocol):
    """Finds the rules and facts in a window of a conversation.

    Errors:
      - backend_failed Failure when the model fails or its answer cannot be
        turned into candidates. The message never repeats conversation text, and
        no other model is tried.

    Preconditions: messages are in conversation order.

    Postconditions:
      - `model_name` is provider/model.
      - Each candidate holds one directive or fact with its condition, at most
        500 characters, in standard engineering terms that keep every entity,
        condition and negation (E5, E17).
      - Only what the user states or accepts is returned, judged from the whole
        window including agent messages; a reply such as yes or no is read with
        what it answers, and the candidate states the rule in full (E7, C23).
      - Image content is not processed; what an image showed is taken from the
        agent's later messages (C21).
      - Entities are only names that appear in the candidate text, at their
        positions; known names are reused where they mean the same.
      - A scope reaches the project unless the conversation gives grounds
        otherwise; its project, module and user come from the context, and its
        reason says why.
      - Every source of a candidate is the source of a message in the window.
    """

    @property
    def model_name(self) -> str: ...

    def extract(
        self,
        window: Sequence[Message],
        known_names: Sequence[str],
        context: ScopeContext,
    ) -> tuple[Candidate, ...]:
        """The rules and facts the window yields, possibly none."""
        ...


class Comparer(Protocol):
    """Compares a candidate with similar stored entries and earlier candidates.

    `stored` holds all similar active entries fetched for the candidate's scope,
    and for `moved_from` when present; `earlier` the similar earlier candidates
    of the same run, of those scopes.

    Errors:
      - backend_failed Failure when the model fails or its answer cannot be
        turned into a comparison that fits what was given, including one that
        does not pass Comparison.require_fits. The message never repeats text,
        and no other model is tried.

    Preconditions: every stored entry and earlier candidate has the candidate's
    scope key or its moved_from.

    Postconditions:
      - Every stored entry given is compared; none is left out to shorten the list.
      - The result passes Comparison.require_fits for the same arguments.
    """

    def compare(
        self,
        candidate: Candidate,
        stored: Sequence[Entry],
        earlier: Sequence[Candidate],
    ) -> Comparison:
        """New, a duplicate or a replacement, naming what it duplicates and replaces."""
        ...


class TermWriter(Protocol):
    """Writes the related terms of an instruction or data point.

    Errors:
      - invalid_input Failure when the text is blank.
      - backend_failed Failure when the model fails or its answer holds no usable
        list. The message never repeats the text, and no other model is tried.

    Postconditions: terms are not blank and not repeated.
    """

    def related_terms(self, text: str) -> tuple[str, ...]:
        """Terms naming the decisions the entry bears on (E15, E16)."""
        ...


def _invalid(message: str) -> Failure:
    return Failure(FailureKind.INVALID_INPUT, message)
