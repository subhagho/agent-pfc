"""An entry as one row of the entries table, and back.

The entry is kept as ASCII-escaped JSON with a format number, built by the
encoder and decoder core/common has for the contract. Only what a filter needs
is also a column: the status, the reach, the project, and the module and the
user as hex keys. A user id is never part of a table, column or file name.
"""

import json
from typing import Any

from agent_pfc.core.common.contract_codec import decode_value, encode_value
from agent_pfc.core.common.entries import Entry, ScopeKey
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.store_lancedb.keys import exact_key, safe_key
from agent_pfc.core.store_lancedb.tables import FORMAT


def scope_columns(key: ScopeKey) -> dict[str, str | None]:
    """The scope columns a filter reads; absent parts are null."""
    return {
        "reach": key.reach.value,
        "project": None if key.project is None else key.project.value,
        "module_key": None if key.module_path is None else exact_key(key.module_path),
        "user_key": None if key.user is None else safe_key(key.user.value),
    }


def entry_row(
    entry: Entry, *, written_by: str, retired_by: str | None
) -> dict[str, Any]:
    """The columns of an entry except its vector."""
    return {
        "id": entry.id,
        "status": entry.status.value,
        **scope_columns(entry.scope.key),
        "entry_json": entry_json(entry),
        "written_by": written_by,
        "retired_by": retired_by,
    }


def entry_json(entry: Entry) -> str:
    """The entry as pure ASCII JSON; a lone surrogate is escaped, not refused."""
    return json.dumps(
        {"format": FORMAT, "entry": encode_value(entry)},
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
    )


def decode_entry(text: object) -> Entry:
    """The entry a stored record holds.

    Refuses bad JSON, a format this store does not read and an entry that its own
    definition refuses, with a backend_failed Failure that names entry_json and
    never repeats the text.
    """
    try:
        if not isinstance(text, str):
            raise ValueError("not text")
        record = json.loads(text)
        if (
            not isinstance(record, dict)
            or set(record) != {"format", "entry"}
            or type(record["format"]) is not int
            or record["format"] != FORMAT
        ):
            raise ValueError("not a stored entry")
        entry = decode_value(Entry, record["entry"], "entry")
    except (ValueError, Failure) as error:
        raise Failure(
            FailureKind.BACKEND_FAILED,
            f"entry_json must hold an entry of stored format {FORMAT}",
        ) from error
    assert isinstance(entry, Entry)
    return entry
