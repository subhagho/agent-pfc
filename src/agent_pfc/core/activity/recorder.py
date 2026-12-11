"""Setting up one process's activity logging, over the standard library's."""

import logging
import re
import threading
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


class _RootLevel:
    """Keeps the root logger low enough for the open activities, in any order.

    It lowers the level only as far as needed, so that others still get what they
    did, and a level someone else sets is theirs to keep.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        # The level each open activity needs.
        self._needed: list[int] = []
        # The level without them, and the one this last set.
        self._without = self._set = logging.NOTSET

    def need(self, level: int) -> None:
        root = logging.getLogger()
        with self._lock:
            if not self._needed or root.level != self._set:
                self._without = root.level
            self._needed.append(level)
            self._apply(root)

    def release(self, level: int) -> None:
        root = logging.getLogger()
        with self._lock:
            self._needed.remove(level)
            if root.level == self._set:
                self._apply(root)

    def _apply(self, root: logging.Logger) -> None:
        self._set = min([self._without, *self._needed])
        if root.level != self._set:
            root.setLevel(self._set)


_ROOT_LEVEL = _RootLevel()


class Activity:
    """The one way a process records activity until it closes it."""

    def __init__(self, handler: logging.Handler) -> None:
        """Adds `handler` to the root logger. Use start_activity."""
        self._handler = handler
        # Kept, so that what is released is what was asked for.
        self._level = handler.level
        _ROOT_LEVEL.need(self._level)
        logging.getLogger().addHandler(handler)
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
        logging.getLogger().removeHandler(self._handler)
        _ROOT_LEVEL.release(self._level)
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
    is_default = _is_default_directory(directory)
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


def _is_default_directory(directory: Path) -> bool:
    try:
        return directory == Path(current_locations().log_dir)
    except Failure:
        # With no default folder to be had, a directory that is given is not it.
        return False
