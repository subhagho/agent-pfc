"""Setting up one process's activity logging, over the standard library's."""

import logging
import re
from pathlib import Path

from agent_pfc.core.activity.files import DatedFileHandler
from agent_pfc.core.activity.formatting import (
    EVENT_ATTRIBUTE,
    LEVEL_NUMBERS,
    ActivityFormatter,
)
from agent_pfc.core.common.activity import ActivityLevel
from agent_pfc.core.common.failures import Failure, FailureKind
from agent_pfc.core.common.settings import LoggingSettings
from agent_pfc.core.locations.layout import current_locations
from agent_pfc.core.utils.validation import require_text

# A process name becomes part of a file name.
_PROCESS_NAME = re.compile(r"[a-z][a-z0-9-]*")


class Activity:
    """The one way a process records activity until it closes it."""

    def __init__(self, handler: logging.Handler) -> None:
        """Adds `handler` to the root logger. Use start_activity."""
        root = logging.getLogger()
        self._handler = handler
        self._previous_level = root.level
        # Lowered only as far as needed, so that others still get what they did.
        self._lowered = root.level > handler.level
        if self._lowered:
            root.setLevel(handler.level)
        root.addHandler(handler)
        self._closed = False

    def record(self, level: ActivityLevel, event: str, message: str) -> None:
        """Records one of agent-pfc's own events.

        A value that cannot be recorded raises an invalid_input Failure naming
        it, whatever the level and also after close. `message`, which may be
        empty, never holds conversation or entry text. That rule is for these
        records only: other libraries' messages are copied as written.
        """
        if not isinstance(level, ActivityLevel):
            raise Failure(FailureKind.INVALID_INPUT, "level must be an ActivityLevel")
        require_text("event", event)
        if not isinstance(message, str):
            raise Failure(FailureKind.INVALID_INPUT, "message must be text")
        number = LEVEL_NUMBERS[level]
        if self._closed or number < self._handler.level:
            return
        # Handed straight to our handler, so no other handler can print it.
        self._handler.handle(
            logging.makeLogRecord(
                {
                    "name": __name__,
                    "levelno": number,
                    "levelname": logging.getLevelName(number),
                    "msg": message,
                    EVENT_ATTRIBUTE: event,
                }
            )
        )

    def close(self) -> None:
        """Removes what start_activity added. Closing again does nothing."""
        if self._closed:
            return
        self._closed = True
        root = logging.getLogger()
        root.removeHandler(self._handler)
        # A level someone else has set since is theirs to keep.
        if self._lowered and root.level == self._handler.level:
            root.setLevel(self._previous_level)
        self._handler.close()


def start_activity(process: str, settings: LoggingSettings) -> Activity:
    """Starts writing this process's records, and other libraries', to files."""
    if not isinstance(process, str) or not _PROCESS_NAME.fullmatch(process):
        raise Failure(
            FailureKind.INVALID_INPUT,
            "process must be lower-case letters, digits and hyphens, "
            "starting with a letter",
        )
    directory = Path(settings.directory)
    # The default sits in a shared temporary folder: check agent-pfc's folder too.
    is_default = directory == Path(current_locations().log_dir)
    handler = DatedFileHandler(
        directory,
        process,
        max_bytes=settings.max_size_mb * 1024 * 1024,
        keep_days=settings.keep_days,
        above=directory.parent if is_default else None,
    )
    handler.setLevel(LEVEL_NUMBERS[settings.level])
    handler.setFormatter(ActivityFormatter(process))
    return Activity(handler)
