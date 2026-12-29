"""The LanceDB store: opening it, and its reads.

A read opens the table afresh, so it sees the last committed version of it and
never takes the write lock.
"""

import re
from contextlib import AbstractContextManager
from pathlib import Path, PureWindowsPath
from typing import Any

import lancedb  # type: ignore[import-untyped,unused-ignore]

from agent_pfc.core.common.change_rules import (
    StoredEntry,
    plan_change,
    settled_by_checkpoint,
)
from agent_pfc.core.common.checkpoints import Checkpoint
from agent_pfc.core.common.embedding import EncoderFingerprint
from agent_pfc.core.common.entries import Entry
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.projects import Eligibility, Project
from agent_pfc.core.common.storage import Change, ChangeResult, ChangeStatus
from agent_pfc.core.common.store_mode import StoreSettings
from agent_pfc.core.store_lancedb import tables
from agent_pfc.core.store_lancedb.keys import (
    checkpoint_filter,
    id_filter,
    visibility_filter,
)
from agent_pfc.core.store_lancedb.library import guarded, table_names
from agent_pfc.core.store_lancedb.records import (
    decode_checkpoint,
    decode_entry,
    decode_pin,
    decode_project,
    project_row,
)
from agent_pfc.core.store_lancedb.writes import merge_rows, write_change
from agent_pfc.core.utils.validation import require_text
from agent_pfc.core.utils.write_lock import WriteLock


class LanceStore:
    """The entry writer, the entry lookup and the project registry, on disk."""

    def __init__(
        self, database: Any, lock: WriteLock, settings: StoreSettings
    ) -> None:
        self._database = database
        self._lock = lock
        self._settings = settings

    def apply(self, change: Change) -> ChangeResult:
        """Apply a change, or say why nothing was written.

        Holds the write lock for the whole call. A refusal, a change applied
        before and a change out of sequence write nothing; a failure part-way
        leaves the checkpoint where it was, so the same change can be applied
        again and complete.
        """
        with self._writing():
            session = change.to_checkpoint
            held = self.checkpoint(session.agent, session.session_id)
            # Decided from the checkpoints alone: nothing else is read for it.
            settled = settled_by_checkpoint(change, held)
            if settled is not None:
                return settled
            pinned = self._pinned()
            rows = self._stored_rows(change)
            planned = plan_change(
                change,
                held=held,
                stored=_stored_entries(rows),
                pinned=pinned,
                accepts_personal=self._settings.accepts_personal,
            )
            if isinstance(planned, ChangeResult):
                return planned
            identity = planned.pin or pinned
            guarded(
                "the change",
                lambda: write_change(
                    self._database, planned, session, identity, rows
                ),
            )
            return ChangeResult(status=ChangeStatus.APPLIED, checkpoint=session)

    def save_project(self, project: Project) -> None:
        """Keep a project, replacing the one of the same id, in one table version."""
        with self._writing():
            guarded(
                "the projects table",
                lambda: merge_rows(
                    self._database, tables.PROJECTS, [project_row(project)]
                ),
            )

    def _pinned(self) -> EncoderFingerprint | None:
        rows = self._rows(tables.STORE_META, f"key = '{tables.META_PIN}'")
        return decode_pin(rows[0]["value"]) if rows else None

    def _stored_rows(self, change: Change) -> dict[str, dict[str, Any]]:
        """The rows, from entries and from history, of the entries a change names."""
        ids = sorted(
            {addition.entry.id for addition in change.additions}
            | {retirement.entry_id for retirement in change.retirements}
        )
        if not ids:
            return {}
        rows: dict[str, dict[str, Any]] = {}
        for table in (tables.HISTORY, tables.ENTRIES):
            for row in self._rows(table, id_filter(ids)):
                rows[str(row["id"])] = row
        return rows

    def _writing(self) -> AbstractContextManager[None]:
        """Hold the write lock for a whole write, as long as the settings wait."""
        return self._lock.hold(self._settings.write_wait_seconds)

    def checkpoint(self, agent: str, session_id: str) -> Checkpoint | None:
        rows = self._rows(tables.CHECKPOINTS, checkpoint_filter(agent, session_id))
        return decode_checkpoint(rows[0]["checkpoint_json"]) if rows else None

    def entry(self, entry_id: str, eligibility: Eligibility) -> Entry | None:
        where = f"{id_filter([entry_id])} AND ({visibility_filter(eligibility)})"
        rows = self._rows(tables.ENTRIES, where)
        return decode_entry(rows[0]["entry_json"]) if rows else None

    def active_entries(self, eligibility: Eligibility) -> tuple[Entry, ...]:
        where = f"status = 'active' AND ({visibility_filter(eligibility)})"
        rows = self._rows(tables.ENTRIES, where)
        # Ordered by the id as text, whatever order the table was scanned in.
        rows.sort(key=lambda row: str(row["id"]))
        return tuple(decode_entry(row["entry_json"]) for row in rows)

    def projects(self) -> tuple[Project, ...]:
        rows = self._rows(tables.PROJECTS, None)
        rows.sort(key=lambda row: str(row["id"]))
        return tuple(decode_project(row["project_json"]) for row in rows)

    def _rows(self, table: str, where: str | None) -> list[dict[str, Any]]:
        """The rows of the last committed version of a table that match `where`.

        A table that does not exist yet has no rows: the entries table is made
        when the first entry is stored, as only then is its vector size known.
        """

        def read() -> list[dict[str, Any]]:
            if table not in table_names(self._database):
                return []
            query = self._database.open_table(table).search()
            if where is not None:
                query = query.where(where)
            rows: list[dict[str, Any]] = query.to_arrow().to_pylist()
            return rows

        return guarded(f"the {table} table", read)


def _lock_failure(message: str) -> Failure:
    """The failure a write reports when the lock cannot be taken."""
    return Failure(FailureKind.BACKEND_FAILED, message)


def _stored_entries(rows: dict[str, dict[str, Any]]) -> dict[str, StoredEntry]:
    return {
        entry_id: StoredEntry(
            entry=decode_entry(row["entry_json"]),
            written_by=row["written_by"],
            retired_by=row["retired_by"],
        )
        for entry_id, row in rows.items()
    }


def open_store(directory: str, settings: StoreSettings) -> LanceStore:
    """Open the store in `directory`, making it when the folder holds none.

    An empty or absent folder becomes a store of the current format. A folder of a
    format this store does not read is refused before anything in it changes. This
    opens a folder of this machine only: a network share (a UNC path) is refused
    with an invalid_input Failure, before anything is made. A store on remote
    storage for a central server is opened by its own call, from settings.
    """
    require_text("directory", directory)
    # Judged as given and as made absolute, so that a relative name under a working
    # folder that is itself a share is judged by where it lands. A Path, never the text: the
    # library reads a text as a URI, so "file:/x" would open "/x" and
    # "s3://bucket/key" would open a network store. A Path is always a folder of
    # this machine, named exactly as given (a "~" is a name here, not a home
    # folder: expanding it is the configuration's work).
    folder = guarded("the store folder", lambda: Path(directory).absolute())
    if _is_network_share(directory) or _is_network_share(str(folder)):
        raise Failure(
            FailureKind.INVALID_INPUT, "directory must be a folder of this machine"
        )
    database = guarded("the store folder", lambda: lancedb.connect(folder))
    guarded("the store folder", lambda: _prepare(database))
    return LanceStore(database, WriteLock(_lock_failure), settings)


# The drive of a Windows path that names a volume of this machine in the extended
# forms, such as \\\\?\\C: and \\\\.\\C:.
_LOCAL_VOLUME = re.compile(r"\\\\[?.]\\[A-Za-z]:")


def _is_network_share(directory: str) -> bool:
    """Whether the path names a share on another machine in the Windows way.

    The Windows reading is made on every platform: the share forms
    \\\\server\\share and //server/share, and the extended forms that do not name
    a drive letter (\\\\?\\UNC\\..., \\\\.\\pipe\\...), whose target cannot be told
    from a share by the text.
    """
    drive = PureWindowsPath(directory).drive
    return drive.startswith("\\\\") and not _LOCAL_VOLUME.fullmatch(drive)


def _prepare(database: Any) -> None:
    """Check the format, then make the tables a store has from the start."""
    names = table_names(database)
    if tables.STORE_META in names:
        _check_format(database.open_table(tables.STORE_META))
    # The entries and terms tables are made with the first entry, which fixes the
    # size and type of their vectors. store_meta comes last, so a folder that has
    # it was made whole.
    for name, schema in (
        (tables.HISTORY, tables.history_schema()),
        (tables.CHECKPOINTS, tables.checkpoints_schema()),
        (tables.PROJECTS, tables.projects_schema()),
        (tables.STORE_META, tables.store_meta_schema()),
    ):
        if name not in names:
            database.create_table(name, schema=schema)
    meta = database.open_table(tables.STORE_META)
    if not _format_rows(meta):
        meta.add([{"key": tables.META_FORMAT, "value": str(tables.FORMAT)}])


def _check_format(meta: Any) -> None:
    for row in _format_rows(meta):
        if row["value"] != str(tables.FORMAT):
            raise Failure(
                FailureKind.BACKEND_FAILED,
                "store_meta.format is not a format this store reads",
            )


def _format_rows(meta: Any) -> list[dict[str, Any]]:
    where = f"key = '{tables.META_FORMAT}'"
    rows: list[dict[str, Any]] = meta.search().where(where).to_arrow().to_pylist()
    return rows
