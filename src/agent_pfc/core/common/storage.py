"""What a store keeps and returns, and the interfaces every store implements.

Each value checks itself when created, so one that exists is valid. Failure
messages start with the name of the field at fault and never repeat its value.
These definitions name no product: the store design implements the interfaces.
"""

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol

import numpy as np

from agent_pfc.core.common.checkpoints import Checkpoint
from agent_pfc.core.common.embedding import EncoderFingerprint
from agent_pfc.core.common.entries import (
    Entry,
    EntryKind,
    EntryStatus,
    ProjectId,
    Retirement,
    ScopeKey,
)
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.projects import Eligibility, Project
from agent_pfc.core.common.vector_checks import vector_fault
from agent_pfc.core.utils.validation import require_position, require_text


@dataclass(frozen=True, kw_only=True, eq=False)
class StoredVector:
    """A vector with the identity of the embedder that produced it.

    The values must fit the identity: its size and type, finite, of unit length.
    They are copied and cannot be written, so they stay as they were checked.
    """

    fingerprint: EncoderFingerprint
    values: np.ndarray

    def __post_init__(self) -> None:
        if not isinstance(self.fingerprint, EncoderFingerprint):
            raise _invalid("fingerprint must be an EncoderFingerprint")
        if not isinstance(self.values, np.ndarray):
            raise _invalid("values must be an array")
        fault = vector_fault(self.values, self.fingerprint)
        if fault:
            raise _invalid(f"values must fit the fingerprint: {fault}")
        # Over bytes, so that it cannot be made writable again.
        copy = np.frombuffer(self.values.tobytes(), dtype=self.values.dtype)
        object.__setattr__(self, "values", copy)

    def __reduce__(self) -> tuple[Callable[..., "StoredVector"], tuple[Any, ...]]:
        # Copies and pickles are built again through the constructor, which checks
        # the values and makes them read-only; the default would not.
        return (_stored_vector, (self.fingerprint, self.values))


def _stored_vector(fingerprint: EncoderFingerprint, values: np.ndarray) -> StoredVector:
    return StoredVector(fingerprint=fingerprint, values=values)


@dataclass(frozen=True, kw_only=True)
class Term:
    """A related term and its vector. It points to the entry it is added with."""

    text: str
    vector: StoredVector

    def __post_init__(self) -> None:
        require_text("text", self.text)
        if not isinstance(self.vector, StoredVector):
            raise _invalid("vector must be a StoredVector")


@dataclass(frozen=True, kw_only=True)
class Addition:
    """An active entry to store, its vector and its terms, possibly none.

    Each term points to the entry by being part of the addition: one entry to
    many terms, none repeated. All vectors are of one embedding identity.
    """

    entry: Entry
    vector: StoredVector
    terms: tuple[Term, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.entry, Entry):
            raise _invalid("entry must be an Entry")
        if self.entry.status is not EntryStatus.ACTIVE:
            raise _invalid("entry must be active")
        if not isinstance(self.vector, StoredVector):
            raise _invalid("vector must be a StoredVector")
        if not isinstance(self.terms, tuple) or not all(
            isinstance(term, Term) for term in self.terms
        ):
            raise _invalid("terms must be a tuple of Term")
        if len({term.text for term in self.terms}) != len(self.terms):
            raise _invalid("terms must not repeat")
        if any(term.vector.fingerprint != self.fingerprint for term in self.terms):
            raise _invalid("terms must be embedded as the entry is")

    @property
    def fingerprint(self) -> EncoderFingerprint:
        return self.vector.fingerprint


@dataclass(frozen=True, kw_only=True)
class Change:
    """One step of a session: what it adds and retires, and where it leaves off.

    `from_checkpoint` is what the store must hold for the session when the
    change is applied, absent for its first change. Both checkpoints are of one
    session; their positions are not compared. Additions have distinct ids
    and one embedding identity; retirements name distinct entries.
    """

    from_checkpoint: Checkpoint | None
    to_checkpoint: Checkpoint
    additions: tuple[Addition, ...] = ()
    retirements: tuple[Retirement, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.to_checkpoint, Checkpoint):
            raise _invalid("to_checkpoint must be a Checkpoint")
        if self.from_checkpoint is not None:
            if not isinstance(self.from_checkpoint, Checkpoint):
                raise _invalid("from_checkpoint must be a Checkpoint")
            if (self.from_checkpoint.agent, self.from_checkpoint.session_id) != (
                self.to_checkpoint.agent,
                self.to_checkpoint.session_id,
            ):
                raise _invalid(
                    "from_checkpoint must be of the session of to_checkpoint"
                )
        if not isinstance(self.additions, tuple) or not all(
            isinstance(addition, Addition) for addition in self.additions
        ):
            raise _invalid("additions must be a tuple of Addition")
        ids = [addition.entry.id for addition in self.additions]
        if len(set(ids)) != len(ids):
            raise _invalid("additions must have distinct entry ids")
        if len({addition.fingerprint for addition in self.additions}) > 1:
            raise _invalid("additions must be embedded alike")
        if not isinstance(self.retirements, tuple) or not all(
            isinstance(retirement, Retirement) for retirement in self.retirements
        ):
            raise _invalid("retirements must be a tuple of Retirement")
        retired = [retirement.entry_id for retirement in self.retirements]
        if len(set(retired)) != len(retired):
            raise _invalid("retirements must name distinct entries")


class ChangeStatus(StrEnum):
    APPLIED = "applied"
    UNCHANGED = "unchanged"
    OUT_OF_SEQUENCE = "out_of_sequence"


@dataclass(frozen=True, kw_only=True)
class ChangeResult:
    """What applying a change did, and the checkpoint the store now holds.

    The checkpoint is absent only for an out of sequence change of a session
    the store holds nothing for.
    """

    status: ChangeStatus
    checkpoint: Checkpoint | None

    def __post_init__(self) -> None:
        if not isinstance(self.status, ChangeStatus):
            raise _invalid("status must be a ChangeStatus")
        if self.checkpoint is not None and not isinstance(self.checkpoint, Checkpoint):
            raise _invalid("checkpoint must be a Checkpoint")
        if self.checkpoint is None and self.status is not ChangeStatus.OUT_OF_SEQUENCE:
            raise _invalid(
                "checkpoint is required unless the change was out of sequence"
            )


@dataclass(frozen=True, kw_only=True)
class CompactionResult:
    """What a compaction did, as counts."""

    moved_to_history: int
    purged: int
    versions_removed: int

    def __post_init__(self) -> None:
        require_position("moved_to_history", self.moved_to_history)
        require_position("purged", self.purged)
        require_position("versions_removed", self.versions_removed)


@dataclass(frozen=True, kw_only=True)
class Lookup:
    """What to search for: a vector and the official names that apply to it."""

    vector: StoredVector
    names: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.vector, StoredVector):
            raise _invalid("vector must be a StoredVector")
        if not isinstance(self.names, tuple):
            raise _invalid("names must be a tuple of names")
        for name in self.names:
            require_text("names", name)


@dataclass(frozen=True, kw_only=True)
class ScoredEntry:
    """An entry and how well it matched; higher is better."""

    entry: Entry
    score: float

    def __post_init__(self) -> None:
        if not isinstance(self.entry, Entry):
            raise _invalid("entry must be an Entry")
        if (
            not isinstance(self.score, int | float)
            or isinstance(self.score, bool)
            # A whole number is finite, and a huge one overflows isfinite.
            or (isinstance(self.score, float) and not math.isfinite(self.score))
        ):
            raise _invalid("score must be a finite number")


@dataclass(frozen=True, kw_only=True)
class Matches:
    """What one lookup matched: entries by their text and by their related terms.

    Each list is ranked and holds an entry once; an entry may be in both.
    """

    by_text: tuple[ScoredEntry, ...] = ()
    by_terms: tuple[ScoredEntry, ...] = ()

    def __post_init__(self) -> None:
        for field in ("by_text", "by_terms"):
            matches = getattr(self, field)
            if not isinstance(matches, tuple) or not all(
                isinstance(match, ScoredEntry) for match in matches
            ):
                raise _invalid(f"{field} must be a tuple of ScoredEntry")
            ids = [match.entry.id for match in matches]
            if len(set(ids)) != len(ids):
                raise _invalid(f"{field} must hold an entry once")


class ProjectRegistry(Protocol):
    """Keeps the registered projects: reads them and saves one.

    Errors: backend_failed Failure when the store cannot be read or written, or
    when a write waits longer than the store's write wait for its turn.

    Preconditions: save_project is called by the indexer thread; the write lock
    keeps its write apart from that of the compaction thread, so the caller does
    not coordinate.

    Postconditions:
      - projects is a read; it does not take the write lock.
      - save_project takes the write lock for the whole call and replaces the
        project of the same id.
    """

    def projects(self) -> tuple[Project, ...]:
        """Every saved project, active or not, ordered by id."""
        ...

    def save_project(self, project: Project) -> None: ...


class ProjectStore(ProjectRegistry, Protocol):
    """Keeps the registered projects and deletes one with its entries.

    Errors: backend_failed Failure when the store cannot be read or written.

    Preconditions: delete_project is called by the indexer thread, under the same
    write lock as save_project.

    Postconditions:
      - delete_project removes every entry whose scope key names the project,
        active, retired and in history, with its vectors and keyword index, and
        then the project record; global entries stay.
      - Calling delete_project again after a failure completes it; for an
        unknown project it does nothing.
      - Deleted data is not returned from then on, and no older table version
        holds it after the next compaction.
      - On an overwrite the caller deletes the losing project before it saves
        the receiving one.
    """

    def delete_project(self, project: ProjectId) -> None: ...


class EntryWriter(Protocol):
    """Stores the changes of a session and holds where each session was left off.

    Errors:
      - invalid_input Failure when an addition is not active or uses an id already
        used by a different change; a retirement names an entry that is not stored
        or is already retired by a different change; a vector's fingerprint differs
        from that of the vectors stored; or an entry is personal and the store's
        mode does not accept personal entries. Nothing changes.
      - backend_failed Failure when the store cannot be read or written, or when a
        write waits longer than the store's write wait for its turn.

    Preconditions: apply is called by the indexer thread; the compaction thread is
    the only other writer, and the write lock keeps their writes apart, so the
    caller does not coordinate.

    Postconditions:
      - apply takes the write lock for the whole call; a write that finds it held
        waits, and waiters go ahead in arrival order. checkpoint is a read and
        does not take it.
      - After a failure at any point, applying the same change again leaves no
        entry and no term stored twice, and the checkpoint advances only when
        every addition is stored with all its terms.
      - Only a retirement changes an existing entry; additions are applied
        before retirements.
    """

    def checkpoint(self, agent: str, session_id: str) -> Checkpoint | None:
        """Where the session was left off, or None if it has not been processed."""
        ...

    def apply(self, change: Change) -> ChangeResult:
        """Store additions with their term vectors, retire, and step the checkpoint."""
        ...


class EntryLookup(Protocol):
    """Reads entries by id, and the active ones, for one view of the store.

    Errors: backend_failed Failure when the store cannot be read.

    Postconditions:
      - Both are reads; they do not take the write lock and do not wait for a
        write, and a result holds all of a change or none of it.
      - Only entries the eligibility includes are returned.
    """

    def entry(self, entry_id: str, eligibility: Eligibility) -> Entry | None:
        """The entry exactly as stored, active or retired, or None.

        None when no entry has the id or the eligibility does not include it; the
        two cases cannot be told apart.
        """
        ...

    def active_entries(self, eligibility: Eligibility) -> tuple[Entry, ...]:
        """Every active entry the eligibility includes, ordered by id as text."""
        ...


class EntryStore(EntryWriter, EntryLookup, Protocol):
    """Keeps entries with their vectors and related terms, and finds them.

    The writing and the lookup are those of EntryWriter and EntryLookup.

    Errors:
      - invalid_input Failure when fetch_limit is below one. Nothing changes.
      - backend_failed Failure when the store cannot be read or written.

    Preconditions: compact is called by the compaction thread; the write lock
    keeps its write apart from the indexer thread's.

    Postconditions:
      - Each Matches holds a list matched on entry text and a list matched on
        related terms, each ranked, at most fetch_limit long and holding an entry
        once; term matches never take places in the text list, and an entry may
        be in both.
      - Scores are comparable across both lists and all lookups of one call, and
        higher is better.
      - The store applies no score threshold, merges nothing and removes no entry
        because another list holds it.
      - search returns only entries the eligibility includes; similar returns
        only entries whose scope key equals the one given; neither returns a
        retired entry.
      - In the text list, a loosely matching tagged name makes an entry a
        candidate for the lookup that carries the name; exact name matches rank
        ahead of looser ones, which do not crowd out strong vector results;
        missing a relevant entry is worse than returning an extra one.
      - Only tagged entities are keyword indexed; term text is kept with its vector.
      - compact takes the write lock, moves retired entries to history without
        their vectors, term vectors or keyword index, purges history older than
        purge_after_days when given, and removes old table versions.
    """

    def names(self, project: ProjectId) -> tuple[str, ...]:
        """The official names stored for the project."""
        ...

    def search(
        self,
        eligibility: Eligibility,
        lookups: Sequence[Lookup],
        kind: EntryKind | None,
        fetch_limit: int,
    ) -> tuple[Matches, ...]:
        """One Matches per lookup, in order; at most fetch_limit in each list."""
        ...

    def similar(self, scope: ScopeKey, lookup: Lookup, fetch_limit: int) -> Matches:
        """The entries of exactly this scope similar to a new entry's lookup."""
        ...

    def compact(self, now: str, purge_after_days: int | None) -> CompactionResult: ...


def _invalid(message: str) -> Failure:
    return Failure(FailureKind.INVALID_INPUT, message)
