"""Run the core over one exported chat (a JSON file with a `history` list).

Prints counts only. Usage: export_run.py <path to export>
"""

import json
import sys
from collections import Counter
from typing import Any

from agent_pfc.core.common.checkpoints import Checkpoint
from agent_pfc.core.common.entries import Source
from agent_pfc.core.common.extraction import Message, MessageRole
from agent_pfc.core.common.users import UserId

HARNESS = ("# AGENTS.md instructions", "<environment_context")
# An export names no user, and this run prints counts only.
SPEAKER = UserId("export")


def text_of(record: dict[str, Any]) -> str:
    parts = record.get("content") or []
    return "\n".join(p.get("text", "") for p in parts if isinstance(p, dict))


def main(path: str) -> None:
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    counts: Counter[str] = Counter()
    kept: list[tuple[int, Message]] = []
    for record in data["history"]:
        if record.get("type") != "message":
            counts["not_a_message(tool etc.)"] += 1
            continue
        text = text_of(record)
        if record["role"] == "user" and text.lstrip().startswith(HARNESS):
            counts["harness_dropped"] += 1
            continue
        source = Source(
            agent="codex",
            session_id=data["thread"]["id"],
            file=path.rsplit("/", 1)[-1],
            position=record["source_record_index"],
            spoken_at=record["timestamp"],
            stated_by=SPEAKER,
        )
        role = MessageRole.USER if record["role"] == "user" else MessageRole.AGENT
        kept.append((source.position, Message(source=source, role=role, text=text)))
        counts[f"kept_{role.value}"] += 1
    print(dict(counts))

    # Resume check: cut after every kept message; the checkpoint is that
    # message. Messages after its position must be exactly the rest.
    wrong = 0
    for i, (position, message) in enumerate(kept):
        Checkpoint(
            agent="codex",
            session_id=message.source.session_id,
            file=message.source.file,
            position=position,
            last_message_id=f"rec-{position}",
            last_message_at=message.source.spoken_at,
        )
        resumed = [p for p, _ in kept if p > position]
        if resumed != [p for p, _ in kept[i + 1 :]]:
            wrong += 1
    print(f"cut points {len(kept)}, resumed wrongly {wrong}")

    order = [p for p, _ in kept]
    print("positions strictly increasing:", order == sorted(set(order)))
    runs = sum(
        1
        for (_, a), (_, b) in zip(kept, kept[1:])
        if a.role == b.role == MessageRole.AGENT
    )
    print("agent messages directly after an agent message:", runs)


if __name__ == "__main__":
    main(sys.argv[1])
