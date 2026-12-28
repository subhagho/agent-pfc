"""The LanceDB store: opening it, and its reads.

A read opens the table afresh, so it sees the last committed version of it and
never takes the write lock.
"""

from contextlib import AbstractContextManager
from pathlib import Path
from typing import Any

import lancedb  # type: ignore[import-untyped,unused-ignore]

from agent_pfc.core.common.checkpoints import Checkpoint
from agent_pfc.core.common.entries import Entry
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.projects import Eligibility, Project
from agent_pfc.core.common.store_mode import StoreSettings
from agent_pfc.core.store_lancedb import tables
from agent_pfc.core.store_lancedb.keys import (
    checkpoint_filter,
    id_filter,
    visibility_filter,
)
from agent_pfc.core.store_lancedb.library import guarded
from agent_pfc.core.store_lancedb.records import (
    decode_checkpoint,
    decode_entry,
    decode_project,
)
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
            if table not in _table_names(self._database):
                return []
            query = self._database.open_table(table).search()
            if where is not None:
                query = query.where(where)
            rows: list[dict[str, Any]] = query.to_arrow().to_pylist()
            return rows

        return guarded(f"the {table} table", read)


def open_store(directory: str, settings: StoreSettings) -> LanceStore:
    """Open the store in `directory`, making it when the folder holds none.

    An empty or absent folder becomes a store of the current format. A folder of a
    format this store does not read is refused before anything in it changes.
    """
    require_text("directory", directory)
    # A Path, never the text: the library reads a text as a URI, so "file:/x" would
    # open "/x" and "s3://bucket/key" would open a network store. A Path is always
    # a folder of this machine, named exactly as given (a "~" is a name here, not
    # a home folder: expanding it is the configuration's work).
    database = guarded(
        "the store folder", lambda: lancedb.connect(Path(directory).absolute())
    )
    guarded("the store folder", lambda: _prepare(database))
    return LanceStore(database, WriteLock(), settings)


def _prepare(database: Any) -> None:
    """Check the format, then make the tables a store has from the start."""
    names = _table_names(database)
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


def _table_names(database: Any) -> set[str]:
    """Every table of the database: the library lists them a page at a time."""
    names: set[str] = set()
    token: str | None = None
    while True:
        page = database.list_tables(page_token=token)
        names.update(page.tables)
        token = page.page_token
        if not token:
            return names
