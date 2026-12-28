"""An in-memory store that follows the rules of a change, for the contract test.

It writes what `plan_change` plans and nothing else, and reads an entry only when
`Eligibility.includes` accepts its scope key. The contract test holds the
on-disk store to what this one does.
"""

from agent_pfc.core.common.change_rules import (
    ChangePlan,
    StoredEntry,
    plan_change,
)
from agent_pfc.core.common.checkpoints import Checkpoint
from agent_pfc.core.common.embedding import EncoderFingerprint
from agent_pfc.core.common.entries import Entry, EntryStatus
from agent_pfc.core.common.projects import Eligibility, Project
from agent_pfc.core.common.storage import Change, ChangeResult, ChangeStatus
from agent_pfc.core.common.store_mode import StoreMode, StoreSettings


class MemoryStore:
    """The entry writer, the entry lookup and the project registry, held in memory."""

    def __init__(self, settings: StoreSettings | None = None) -> None:
        self._settings = settings or StoreSettings(mode=StoreMode.LOCAL)
        self._entries: dict[str, StoredEntry] = {}
        self._pin: EncoderFingerprint | None = None
        self._checkpoints: dict[tuple[str, str], Checkpoint] = {}
        self._projects: dict[str, Project] = {}

    def checkpoint(self, agent: str, session_id: str) -> Checkpoint | None:
        return self._checkpoints.get((agent, session_id))

    def apply(self, change: Change) -> ChangeResult:
        held = self.checkpoint(
            change.to_checkpoint.agent, change.to_checkpoint.session_id
        )
        planned = plan_change(
            change,
            held=held,
            stored=self._named_by(change),
            pinned=self._pin,
            accepts_personal=self._settings.accepts_personal,
        )
        if isinstance(planned, ChangeResult):
            return planned
        # plan_change has refused or decided everything: from here nothing fails.
        self._write(planned, change.to_checkpoint)
        return ChangeResult(
            status=ChangeStatus.APPLIED, checkpoint=change.to_checkpoint
        )

    def entry(self, entry_id: str, eligibility: Eligibility) -> Entry | None:
        found = self._entries.get(entry_id)
        if found is None or not eligibility.includes(found.entry.scope.key):
            return None
        return found.entry

    def active_entries(self, eligibility: Eligibility) -> tuple[Entry, ...]:
        return tuple(
            stored.entry
            for _, stored in sorted(self._entries.items())
            if stored.entry.status is EntryStatus.ACTIVE
            and eligibility.includes(stored.entry.scope.key)
        )

    def projects(self) -> tuple[Project, ...]:
        return tuple(project for _, project in sorted(self._projects.items()))

    def save_project(self, project: Project) -> None:
        self._projects[project.id.value] = project

    def _named_by(self, change: Change) -> dict[str, StoredEntry]:
        """The stored entries the change names."""
        ids = {addition.entry.id for addition in change.additions} | {
            retirement.entry_id for retirement in change.retirements
        }
        return {i: self._entries[i] for i in sorted(ids) if i in self._entries}

    def _write(self, planned: ChangePlan, checkpoint: Checkpoint) -> None:
        key = planned.change_key
        for item in planned.additions:
            entry = item.addition.entry
            retirement = item.retirement
            if retirement is not None:
                entry = entry.with_retirement(
                    retirement.retired_at, retirement.replaced_by
                )
            self._entries[entry.id] = StoredEntry(
                entry=entry,
                written_by=key,
                retired_by=key if retirement is not None else None,
            )
        for retirement in planned.retirements:
            existing = self._entries[retirement.entry_id]
            self._entries[retirement.entry_id] = StoredEntry(
                entry=existing.entry.with_retirement(
                    retirement.retired_at, retirement.replaced_by
                ),
                written_by=existing.written_by,
                retired_by=key,
            )
        if planned.pin is not None:
            self._pin = planned.pin
        self._checkpoints[(checkpoint.agent, checkpoint.session_id)] = checkpoint
