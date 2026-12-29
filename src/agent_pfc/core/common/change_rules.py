"""The rules every store follows when it applies a change.

Pure: nothing here reads or writes. A store gathers what it holds that the
change touches, asks for a plan, and writes the plan. The same rules serve every
store, so two stores cannot disagree about a change.
"""

import hashlib
import json
from collections.abc import Mapping
from dataclasses import asdict, dataclass

from agent_pfc.core.common.checkpoints import Checkpoint
from agent_pfc.core.common.embedding import EncoderFingerprint
from agent_pfc.core.common.entries import Entry, Retirement
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.storage import (
    Addition,
    Change,
    ChangeResult,
    ChangeStatus,
)
from agent_pfc.core.utils.validation import require_text


@dataclass(frozen=True, kw_only=True)
class StoredEntry:
    """An entry as stored, and the keys of the changes that wrote and retired it."""

    entry: Entry
    written_by: str
    retired_by: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.entry, Entry):
            raise _invalid("entry must be an Entry")
        require_text("written_by", self.written_by)
        if self.retired_by is not None:
            require_text("retired_by", self.retired_by)


@dataclass(frozen=True, kw_only=True)
class PlannedEntry:
    """An addition to store, and the retirement of it by the same change, if any."""

    addition: Addition
    retirement: Retirement | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.addition, Addition):
            raise _invalid("addition must be an Addition")
        if self.retirement is not None:
            if not isinstance(self.retirement, Retirement):
                raise _invalid("retirement must be a Retirement")
            if self.retirement.entry_id != self.addition.entry.id:
                raise _invalid("retirement must be of the entry added")


@dataclass(frozen=True, kw_only=True)
class ChangePlan:
    """What a store still has to write for a change.

    `pin` is the identity to pin, absent when the store has pinned one already or
    the change adds nothing. `additions` are the entries still to be stored;
    `retirements` retire entries already stored.
    """

    change_key: str
    pin: EncoderFingerprint | None
    additions: tuple[PlannedEntry, ...] = ()
    retirements: tuple[Retirement, ...] = ()

    def __post_init__(self) -> None:
        require_text("change_key", self.change_key)


def change_key(checkpoint: Checkpoint) -> str:
    """A fixed-length text that identifies the change that ends at `checkpoint`.

    It is the hash of the checkpoint's canonical JSON, in ASCII, so equal
    checkpoints give equal keys. A checkpoint holds no user id.
    """
    canonical = json.dumps(
        asdict(checkpoint),
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("ascii")).hexdigest()


def settled_by_checkpoint(
    change: Change, held: Checkpoint | None
) -> ChangeResult | None:
    """The result the checkpoints alone decide, or None when they do not.

    A change whose to_checkpoint is held was applied (unchanged); one whose
    from_checkpoint is not what is held does not follow it (out of sequence).
    A store asks this first, before it reads anything else.
    """
    if change.to_checkpoint == held:
        return ChangeResult(status=ChangeStatus.UNCHANGED, checkpoint=held)
    if change.from_checkpoint != held:
        return ChangeResult(status=ChangeStatus.OUT_OF_SEQUENCE, checkpoint=held)
    return None


def plan_change(
    change: Change,
    *,
    held: Checkpoint | None,
    stored: Mapping[str, StoredEntry],
    pinned: EncoderFingerprint | None,
    accepts_personal: bool,
) -> ChangePlan | ChangeResult:
    """A result when nothing is to be written, otherwise the plan to write.

    The checks run in one fixed order. First the checkpoints alone decide whether
    the change was applied already (unchanged) or does not follow what is held
    (out of sequence). Then the identity pin, then the ids, the retirements, and
    the scope against the store's mode. All are checked before the plan is
    returned, so a refused change writes nothing.

    `stored` holds the entries, active, retired or in history, whose ids the
    change names. An entry that this same change wrote or retired is skipped,
    which lets a change repeated after a part write complete. Failures name the
    field and never repeat a value.
    """
    settled = settled_by_checkpoint(change, held)
    if settled is not None:
        return settled
    key = change_key(change.to_checkpoint)

    pin = _pin(change, pinned)
    written = _written(change, stored, key)
    retirements = {retirement.entry_id: retirement for retirement in change.retirements}
    to_retire = _retirements(change, retirements, stored, key)
    _require_scopes(change, accepts_personal)

    planned = tuple(
        PlannedEntry(addition=addition, retirement=retirements.get(addition.entry.id))
        for addition in change.additions
        if addition.entry.id not in written
    )
    # An entry this change stored on an earlier try and did not retire yet.
    unretired = tuple(
        retirement
        for retirement in change.retirements
        if retirement.entry_id in written
        and stored[retirement.entry_id].retired_by is None
    )
    return ChangePlan(
        change_key=key,
        pin=pin,
        additions=planned,
        retirements=to_retire + unretired,
    )


def _pin(change: Change, pinned: EncoderFingerprint | None) -> EncoderFingerprint | None:
    """The identity to pin, absent when there is none to pin."""
    if not change.additions:
        return None
    identity = change.additions[0].fingerprint
    if pinned is None:
        return identity
    if identity != pinned:
        raise _invalid("vector.fingerprint must be that of the vectors stored")
    return None


def _written(change: Change, stored: Mapping[str, StoredEntry], key: str) -> set[str]:
    """The ids of additions this change stored already; another's id is refused."""
    written: set[str] = set()
    for addition in change.additions:
        found = stored.get(addition.entry.id)
        if found is None:
            continue
        if found.written_by != key:
            raise _invalid("entries.id must not be an id used by another change")
        written.add(addition.entry.id)
    return written


def _retirements(
    change: Change,
    retirements: Mapping[str, Retirement],
    stored: Mapping[str, StoredEntry],
    key: str,
) -> tuple[Retirement, ...]:
    """The retirements of entries already stored that are still to be made."""
    added = {addition.entry.id for addition in change.additions}
    to_retire: list[Retirement] = []
    for entry_id, retirement in retirements.items():
        found = stored.get(entry_id)
        if entry_id in added and found is None:
            # Added and retired by this change, and not stored yet: planned once.
            continue
        if found is None or found.retired_by not in (None, key):
            raise _invalid(
                "retirements.entry_id must be an entry that is stored and not "
                "retired by another change"
            )
        if found.retired_by is None and entry_id not in added:
            to_retire.append(retirement)
    return tuple(to_retire)


def _require_scopes(change: Change, accepts_personal: bool) -> None:
    if accepts_personal:
        return
    if any(addition.entry.scope.key.is_personal for addition in change.additions):
        raise _invalid(
            "entry.scope must not be personal in a store that does not keep "
            "personal entries"
        )


def _invalid(message: str) -> Failure:
    return Failure(FailureKind.INVALID_INPUT, message)
