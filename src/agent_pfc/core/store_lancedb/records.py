"""An entry as one row of the entries table, and back.

The entry is kept as ASCII-escaped JSON with a format number, built by the
encoder and decoder core/common has for the contract. Only what a filter needs
is also a column: the status, the reach, the project, and the module and the
user as hex keys. A user id is never part of a table, column or file name.
"""

import json
from typing import Any

from agent_pfc.core.common.checkpoints import Checkpoint
from agent_pfc.core.common.contract_codec import decode_value, encode_value
from agent_pfc.core.common.embedding import EncoderFingerprint
from agent_pfc.core.common.entries import Entry, ScopeKey
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.projects import Project
from agent_pfc.core.store_lancedb.keys import exact_key, key_text, safe_key
from agent_pfc.core.store_lancedb.tables import FORMAT, META_PIN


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
    return _dump("entry", entry)


def checkpoint_row(checkpoint: Checkpoint) -> dict[str, Any]:
    """The columns of a checkpoint."""
    return {
        "agent": checkpoint.agent,
        "session_id": checkpoint.session_id,
        "checkpoint_json": _dump("checkpoint", checkpoint),
    }


def project_row(project: Project) -> dict[str, Any]:
    """The columns of a project."""
    return {
        "id": project.id.value,
        "project_json": _dump("project", project),
        "active": project.active,
    }


def term_row(entry_id: str, text: str) -> dict[str, Any]:
    """The columns of a related term except its vector.

    The key is the exact text in hex, so two terms that differ only in case have
    two rows, as the entry holds them.
    """
    return {
        "entry_id": entry_id,
        "term_key": exact_key(text),
        "term_json": _dump("term", text),
    }


def pin_row(fingerprint: EncoderFingerprint) -> dict[str, Any]:
    """The store_meta row that holds the pinned embedding identity."""
    return {"key": META_PIN, "value": _dump("pin", fingerprint)}


def _dump(name: str, value: object) -> str:
    return json.dumps(
        {"format": FORMAT, name: _protect(encode_value(value))},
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
    return _load(text, "entry", Entry, "entry_json")


def decode_checkpoint(text: object) -> Checkpoint:
    """The checkpoint a stored record holds; refused as decode_entry refuses."""
    return _load(text, "checkpoint", Checkpoint, "checkpoint_json")


def decode_project(text: object) -> Project:
    """The project a stored record holds; refused as decode_entry refuses."""
    return _load(text, "project", Project, "project_json")


def decode_term(text: object) -> str:
    """The text a stored related term holds; refused as decode_entry refuses."""
    return _load(text, "term", str, "term_json")


def decode_pin(text: object) -> EncoderFingerprint:
    """The identity a stored pin holds; refused as decode_entry refuses."""
    return _load(text, "pin", EncoderFingerprint, "store_meta.value")


def _load[T](text: object, name: str, kind: type[T], column: str) -> T:
    value: T | None = None
    try:
        value = _read(text, name, kind)
    except (ValueError, TypeError, RecursionError, Failure):
        pass
    if value is None:
        # Raised outside the handler, so the failure has no cause and no context:
        # either would hold the text of the record or a field name copied from it.
        raise Failure(
            FailureKind.BACKEND_FAILED,
            f"{column} must hold a record of stored format {FORMAT}",
        )
    return value


def _read[T](text: object, name: str, kind: type[T]) -> T:
    """The value in the text, or an error of the parser or the shared decoder."""
    if not isinstance(text, str):
        raise ValueError("not text")
    record = json.loads(
        text, parse_constant=_refuse_constant, object_pairs_hook=_object
    )
    if (
        not isinstance(record, dict)
        or set(record) != {"format", name}
        or type(record["format"]) is not int
        or record["format"] != FORMAT
    ):
        raise ValueError("not a stored record")
    value = decode_value(kind, _restore(record[name]), name)
    assert isinstance(value, kind)
    return value


def _refuse_constant(name: str) -> Any:
    """NaN and the infinities are not JSON."""
    raise ValueError("not JSON")


def _object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """An object whose names are all different: the last of two is not kept."""
    names = [name for name, _ in pairs]
    if len(set(names)) != len(names):
        raise ValueError("a repeated name")
    return dict(pairs)


# A high surrogate followed by a low one is read back by a JSON parser as one
# character, so a user id that holds such a pair would change. A text with one is
# kept as the hex of its UTF-8, with surrogates passed through, under this key.
_PAIR_KEY = "$surrogates"


def _has_pair(text: str) -> bool:
    return any(
        "\ud800" <= first <= "\udbff" and "\udc00" <= second <= "\udfff"
        for first, second in zip(text, text[1:], strict=False)
    )


def _protect(value: Any) -> Any:
    """The encoded entry with each text that holds a surrogate pair set aside."""
    if isinstance(value, str):
        return {_PAIR_KEY: exact_key(value)} if _has_pair(value) else value
    if isinstance(value, list):
        return [_protect(item) for item in value]
    if isinstance(value, dict):
        return {name: _protect(item) for name, item in value.items()}
    return value


def _restore(value: Any) -> Any:
    """The reverse of `_protect`."""
    if isinstance(value, list):
        return [_restore(item) for item in value]
    if isinstance(value, dict):
        if set(value) == {_PAIR_KEY}:
            return key_text(value[_PAIR_KEY])
        return {name: _restore(item) for name, item in value.items()}
    return value
