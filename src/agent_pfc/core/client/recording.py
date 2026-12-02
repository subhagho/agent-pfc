"""What the client needs of whatever records its activity."""

from typing import Protocol

from agent_pfc.core.common.activity import ActivityLevel


class ActivityRecorder(Protocol):
    """Records one event. Activity.record of core.activity satisfies it."""

    def record(self, level: ActivityLevel, event: str, message: str) -> None: ...
