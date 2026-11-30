"""What a process records about its own activity."""

from dataclasses import dataclass
from enum import StrEnum

from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.utils.validation import require_offset_time, require_text


class ActivityLevel(StrEnum):
    """How much a record matters, from least to most."""

    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


@dataclass(frozen=True, kw_only=True)
class ActivityRecord:
    """One thing that happened: the shape every process records."""

    at: str
    process: str
    level: ActivityLevel
    # A short fixed name for what happened.
    event: str
    # Words for a person. agent-pfc's own records never hold conversation wording
    # or entry text; another library's message is copied as written, so it may. May
    # be empty, as another library's message can be.
    message: str

    def __post_init__(self) -> None:
        require_offset_time("at", self.at)
        require_text("process", self.process)
        if not isinstance(self.level, ActivityLevel):
            raise _invalid("level must be an ActivityLevel")
        require_text("event", self.event)
        if not isinstance(self.message, str):
            raise _invalid("message must be text")


def _invalid(message: str) -> Failure:
    return Failure(FailureKind.INVALID_INPUT, message)
