"""Writing a standard logging record as one line of the shared activity shape."""

import logging
import traceback
from dataclasses import asdict
from datetime import datetime
from types import TracebackType
from typing import Any

from pythonjsonlogger.json import JsonFormatter

from agent_pfc.core.common.activity import ActivityLevel, ActivityRecord
from agent_pfc.core.common.failures import Failure
from agent_pfc.core.utils.validation import require_text

# The event of a record whose logger's name cannot be one.
_UNNAMED = "unnamed"

# The attribute of a logging record that carries the event of our own records.
EVENT_ATTRIBUTE = "activity_event"

LEVEL_NUMBERS = {
    ActivityLevel.DEBUG: logging.DEBUG,
    ActivityLevel.INFO: logging.INFO,
    ActivityLevel.WARNING: logging.WARNING,
    ActivityLevel.ERROR: logging.ERROR,
}


class ActivityFormatter(JsonFormatter):
    """One JSON object with the fields of an ActivityRecord, and no others.

    Our own records name their event; another library's record takes its logger's
    name, or `unnamed` when that cannot be an event. A level between two of ours
    is recorded as the lower one.
    """

    def __init__(self, process: str) -> None:
        super().__init__()
        self._process = process

    def add_fields(
        self,
        log_data: dict[str, Any],
        record: logging.LogRecord,
        message_dict: dict[str, Any],
    ) -> None:
        # The base class is not called: it would add whatever else the record has.
        entry = ActivityRecord(
            at=datetime.fromtimestamp(record.created).astimezone().isoformat(),
            process=self._process,
            level=_level(record.levelno),
            event=_event(record),
            message=_message(record),
        )
        log_data.update(asdict(entry))


def _level(number: int) -> ActivityLevel:
    for level in reversed(ActivityLevel):
        if number >= LEVEL_NUMBERS[level]:
            return level
    return ActivityLevel.DEBUG


def _event(record: logging.LogRecord) -> str:
    event = getattr(record, EVENT_ATTRIBUTE, record.name)
    try:
        return require_text("event", event)
    except Failure:
        return _UNNAMED


def _message(record: logging.LogRecord) -> str:
    message = record.getMessage()
    if not record.exc_info or record.exc_info[0] is None:
        return message
    kind, _, trace = record.exc_info
    return f"{message} [{_describe(kind, trace)}]"


def _describe(kind: type[BaseException], trace: TracebackType | None) -> str:
    """An exception's type and where it passed. Never its text, or any source."""
    name = kind.__qualname__
    if kind.__module__ != "builtins":
        name = f"{kind.__module__}.{name}"
    places = ", ".join(
        f"{frame.f_code.co_filename}:{line} in {frame.f_code.co_name}"
        for frame, line in traceback.walk_tb(trace)
    )
    return f"{name} at {places}" if places else name
