"""Session checkpoints."""

import dataclasses
from typing import Any

import pytest

from agent_pfc.core.common.checkpoints import Checkpoint
from agent_pfc.core.common.failures import Failure, FailureKind

CHECKPOINT: dict[str, Any] = {
    "agent": "claude-code",
    "session_id": "s-1",
    "file": "/logs/s-1.jsonl",
    "position": 42,
    "last_message_id": "m-7",
    "last_message_at": "2026-11-26T09:30:00Z",
}


def test_checkpoint_accepts_position_zero() -> None:
    values = CHECKPOINT | {"position": 0}
    assert dataclasses.asdict(Checkpoint(**values)) == values


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("agent", ""),
        ("session_id", None),
        ("file", "  "),
        ("position", -1),
        ("position", True),
        ("last_message_id", ""),
        ("last_message_at", "2026-11-26T09:30:00"),
        ("last_message_at", "yesterday"),
    ],
)
def test_invalid_checkpoint_value_is_rejected_naming_the_field(
    field: str, value: object
) -> None:
    with pytest.raises(Failure) as raised:
        Checkpoint(**(CHECKPOINT | {field: value}))
    assert raised.value.kind is FailureKind.INVALID_INPUT
    assert raised.value.message.startswith(f"{field} ")
