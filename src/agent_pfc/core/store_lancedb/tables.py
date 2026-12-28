"""The tables of the store: their fixed names and the shape of each.

Names are a fixed set of words, never made from a user id or a path the caller
gives. Only the columns a filter needs are real columns; the rest of a record is
kept as JSON.
"""

import numpy as np
import pyarrow as pa  # type: ignore[import-untyped,unused-ignore]

ENTRIES = "entries"
TERMS = "terms"
HISTORY = "history"
CHECKPOINTS = "checkpoints"
PROJECTS = "projects"
STORE_META = "store_meta"
TABLE_NAMES = (ENTRIES, TERMS, HISTORY, CHECKPOINTS, PROJECTS, STORE_META)

# The columns that identify a row of each table: a write that replaces a row
# merges on these, and no two rows of a table share them.
TABLE_KEYS: dict[str, tuple[str, ...]] = {
    ENTRIES: ("id",),
    TERMS: ("entry_id", "term_key"),
    HISTORY: ("id",),
    CHECKPOINTS: ("agent", "session_id"),
    PROJECTS: ("id",),
    STORE_META: ("key",),
}

# The format of the stored records and of the folder, written to store_meta.
FORMAT = 1

# The keys of store_meta, one list for every story that writes to it.
META_FORMAT = "format"
META_PIN = "pin"
META_GENERATION = "generation"
META_INDEX_FORMAT = "index_format"
META_LAST_COMPACTED = "last_compacted"
META_KEYS = (
    META_FORMAT,
    META_PIN,
    META_GENERATION,
    META_INDEX_FORMAT,
    META_LAST_COMPACTED,
)

VECTOR = "vector"


def vector_type(dimension: int, dtype: str) -> pa.DataType:
    """A fixed-size list of the pinned dimension and floating point type."""
    return pa.list_(pa.from_numpy_dtype(np.dtype(dtype)), dimension)


def entries_schema(dimension: int, dtype: str) -> pa.Schema:
    """One row per entry, active or retired; the vector is null for a stub."""
    return pa.schema(
        [
            *_record_fields(),
            pa.field(VECTOR, vector_type(dimension, dtype), nullable=True),
        ]
    )


def terms_schema(dimension: int, dtype: str) -> pa.Schema:
    """One row per related term of an entry, keyed by (entry_id, term_key)."""
    return pa.schema(
        [
            pa.field("entry_id", pa.string(), nullable=False),
            pa.field("term_key", pa.string(), nullable=False),
            pa.field("term_json", pa.string(), nullable=False),
            pa.field(VECTOR, vector_type(dimension, dtype), nullable=False),
        ]
    )


def history_schema() -> pa.Schema:
    """Entries moved out of the entries table: the same scope columns, no vector."""
    return pa.schema(
        [*_record_fields(), pa.field("retired_at", pa.string(), nullable=False)]
    )


def checkpoints_schema() -> pa.Schema:
    """One row per agent and session."""
    return pa.schema(
        [
            pa.field("agent", pa.string(), nullable=False),
            pa.field("session_id", pa.string(), nullable=False),
            pa.field("checkpoint_json", pa.string(), nullable=False),
        ]
    )


def projects_schema() -> pa.Schema:
    """One row per project, as JSON, with the flag a filter needs."""
    return pa.schema(
        [
            pa.field("id", pa.string(), nullable=False),
            pa.field("project_json", pa.string(), nullable=False),
            pa.field("active", pa.bool_(), nullable=False),
        ]
    )


def store_meta_schema() -> pa.Schema:
    """Key and value, for the keys in META_KEYS."""
    return pa.schema(
        [
            pa.field("key", pa.string(), nullable=False),
            pa.field("value", pa.string(), nullable=False),
        ]
    )


def _record_fields() -> list[pa.Field]:
    """The columns that entries and history share."""
    return [
        pa.field("id", pa.string(), nullable=False),
        pa.field("status", pa.string(), nullable=False),
        pa.field("reach", pa.string(), nullable=False),
        pa.field("project", pa.string(), nullable=True),
        pa.field("module_key", pa.string(), nullable=True),
        pa.field("user_key", pa.string(), nullable=True),
        pa.field("entry_json", pa.string(), nullable=False),
        pa.field("written_by", pa.string(), nullable=False),
        pa.field("retired_by", pa.string(), nullable=True),
    ]
