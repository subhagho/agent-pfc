"""How a planned change reaches the tables.

Every write here is a merge on the key of its table, so doing it again changes
nothing a second time: that is what lets a change that failed part-way be applied
again. The caller holds the write lock and has had the change planned.
"""

from collections.abc import Sequence
from typing import Any

import pyarrow as pa  # type: ignore[import-untyped,unused-ignore]

from agent_pfc.core.common.change_rules import ChangePlan
from agent_pfc.core.common.checkpoints import Checkpoint
from agent_pfc.core.common.embedding import EncoderFingerprint
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.store_lancedb import tables
from agent_pfc.core.store_lancedb.library import table_names
from agent_pfc.core.store_lancedb.records import (
    checkpoint_row,
    decode_entry,
    entry_row,
    pin_row,
    term_row,
)


def write_change(
    database: Any,
    plan: ChangePlan,
    checkpoint: Checkpoint,
    identity: EncoderFingerprint | None,
    stored_rows: dict[str, dict[str, Any]],
) -> None:
    """Write a plan: the tables, the terms, the pin with the entries, the checkpoint.

    `identity` is the embedding identity the store holds or this change pins; it
    is absent only when the store holds no entry and the change adds none.
    `stored_rows` are the entries rows of the entries the plan retires.
    """
    if identity is None and (plan.additions or plan.retirements):
        raise Failure(
            FailureKind.BACKEND_FAILED, "store_meta.pin must hold the identity pinned"
        )
    if identity is not None:
        _make_tables(database, identity, pinning=plan.pin is not None)
        _merge(database, tables.TERMS, _term_rows(plan))
        if plan.pin is not None:
            _merge(database, tables.STORE_META, [pin_row(plan.pin)])
        _merge(database, tables.ENTRIES, _entry_rows(plan, stored_rows))
    _merge(database, tables.CHECKPOINTS, [checkpoint_row(checkpoint)])


def merge_rows(database: Any, table: str, rows: Sequence[dict[str, Any]]) -> None:
    """Replace the rows of `table` that share a key with `rows`, add the others."""
    _merge(database, table, rows)


def _make_tables(
    database: Any, identity: EncoderFingerprint, *, pinning: bool
) -> None:
    """The entries and terms tables, whose vectors are of the pinned size.

    A store with no pin holds no entry, so tables a failed first change left
    empty of entries, made for an identity this change does not pin, are made
    again for this one.
    """
    wanted = {
        tables.ENTRIES: tables.entries_schema(identity.dimension, identity.dtype),
        tables.TERMS: tables.terms_schema(identity.dimension, identity.dtype),
    }
    if pinning and _holds_no_entry(database):
        existing = table_names(database)
        for name, schema in wanted.items():
            if name in existing and database.open_table(name).schema != schema:
                database.drop_table(name)
    for name, schema in wanted.items():
        database.create_table(name, schema=schema, exist_ok=True)


def _holds_no_entry(database: Any) -> bool:
    return (
        tables.ENTRIES not in table_names(database)
        or database.open_table(tables.ENTRIES).count_rows() == 0
    )


def _term_rows(plan: ChangePlan) -> list[dict[str, Any]]:
    rows = []
    for item in plan.additions:
        for term in item.addition.terms:
            rows.append(
                {
                    **term_row(item.addition.entry.id, term.text),
                    tables.VECTOR: term.vector.values.tolist(),
                }
            )
    return rows


def _entry_rows(
    plan: ChangePlan,
    stored_rows: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """The additions, as retired when this change retires them, and the retired."""
    key = plan.change_key
    rows: list[dict[str, Any]] = []
    for item in plan.additions:
        entry = item.addition.entry
        retired_by = None
        if item.retirement is not None:
            entry = entry.with_retirement(
                item.retirement.retired_at, item.retirement.replaced_by
            )
            retired_by = key
        rows.append(
            {
                **entry_row(entry, written_by=key, retired_by=retired_by),
                tables.VECTOR: item.addition.vector.values.tolist(),
            }
        )
    for retirement in plan.retirements:
        row = stored_rows[retirement.entry_id]
        # The stored row again, with only the retirement changed in it.
        retired = decode_entry(row["entry_json"]).with_retirement(
            retirement.retired_at, retirement.replaced_by
        )
        rows.append(
            {
                **entry_row(retired, written_by=row["written_by"], retired_by=key),
                tables.VECTOR: row[tables.VECTOR],
            }
        )
    return rows


def _merge(database: Any, table: str, rows: Sequence[dict[str, Any]]) -> None:
    if not rows:
        return
    handle = database.open_table(table)
    data = pa.Table.from_pylist(list(rows), schema=handle.schema)
    (
        handle.merge_insert(list(tables.TABLE_KEYS[table]))
        .when_matched_update_all()
        .when_not_matched_insert_all()
        .execute(data)
    )
