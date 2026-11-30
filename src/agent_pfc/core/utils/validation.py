"""The checks definitions, settings and requests apply to their values.

Each returns the accepted value unchanged, or raises an invalid_input Failure
naming the field. The message never repeats the value.
"""

from datetime import datetime
from string import ascii_letters

from agent_pfc.core.common.failures import Failure, FailureKind


def require_text(field: str, value: object) -> str:
    """A string, not blank, that can be stored, sent and used in a path.

    So it holds no NUL character and nothing that UTF-8 cannot encode.
    """
    if not isinstance(value, str) or not value.strip():
        raise _invalid(f"{field} must be text that is not blank")
    if "\0" in value:
        raise _invalid(f"{field} must not contain a NUL character")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        # The encoder's own error quotes the value, so it is not chained.
        raise _invalid(f"{field} must be text that UTF-8 can encode") from None
    return value


def require_position(field: str, value: object) -> int:
    """A whole number, zero or more."""
    # bool is a subclass of int.
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise _invalid(f"{field} must be a whole number, zero or more")
    return value


def require_offset_time(field: str, value: object) -> str:
    """An ISO 8601 time that states its offset from UTC."""
    message = f"{field} must be an ISO 8601 time with a UTC offset"
    if not isinstance(value, str):
        raise _invalid(message)
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as error:
        raise _invalid(message) from error
    if parsed.utcoffset() is None:
        raise _invalid(message)
    return value


def require_relative_path(field: str, value: object) -> str:
    """A path inside a project: parts joined by '/', none empty, '.' or '..'."""
    path = require_text(field, value)
    drive = len(path) > 1 and path[0] in ascii_letters and path[1] == ":"
    # A leading or trailing '/' shows up as an empty part.
    parts = path.split("/")
    if drive or "\\" in path or {"", ".", ".."} & set(parts):
        raise _invalid(f"{field} must be a relative path inside the project, using '/'")
    return path


def _invalid(message: str) -> Failure:
    return Failure(FailureKind.INVALID_INPUT, message)
