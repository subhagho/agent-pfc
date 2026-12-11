"""How far each session has been processed."""

from dataclasses import dataclass

from agent_pfc.core.utils.validation import (
    require_identifier,
    require_offset_time,
    require_position,
    require_text,
)


@dataclass(frozen=True, kw_only=True)
class Checkpoint:
    """Where to proceed from in one session of one agent.

    `position` is the offset in `file` where the next read of the session starts,
    in the unit of that agent's history reader, which alone compares it.
    """

    agent: str
    session_id: str
    file: str
    position: int
    last_message_id: str
    last_message_at: str

    def __post_init__(self) -> None:
        require_identifier("agent", self.agent)
        require_identifier("session_id", self.session_id)
        require_text("file", self.file)
        require_position("position", self.position)
        require_text("last_message_id", self.last_message_id)
        require_offset_time("last_message_at", self.last_message_at)

    def is_at_or_after(self, earlier: "Checkpoint") -> bool:
        """Whether this is not behind `earlier`, a checkpoint of the same session.

        Positions of different files do not compare: a session that moved to
        another file is taken to have moved on.
        """
        return self.file != earlier.file or self.position >= earlier.position
