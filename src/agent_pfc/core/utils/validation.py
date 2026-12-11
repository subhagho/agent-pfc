"""The checks definitions, settings and requests apply to their values.

Each returns the accepted value unchanged, or raises an invalid_input Failure
naming the field. The message never repeats the value.
"""

import unicodedata
from datetime import datetime
from string import ascii_letters

from agent_pfc.core.utils.failures import Failure, FailureKind

# Windows takes these for devices, whatever their case or extension.
_RESERVED_NAMES = frozenset(
    ("CON", "PRN", "AUX", "NUL")
    + tuple(f"{port}{number}" for port in ("COM", "LPT") for number in range(1, 10))
)


def require_text(field: str, value: object) -> str:
    """A string, not blank, that can be stored and sent.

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


def require_identifier(field: str, value: object) -> str:
    """Text that stays one name wherever it is used, such as a file or table name.

    So it holds no control character and no '/' or backslash, and is not '.' or
    '..'.
    """
    text = require_text(field, value)
    separated = "/" in text or "\\" in text
    control = any(unicodedata.category(character) == "Cc" for character in text)
    if separated or control or text in (".", ".."):
        raise _invalid(
            f"{field} must be a name with no '/', backslash or control character, "
            "and not '.' or '..'"
        )
    return text


def require_model_name(field: str, value: object) -> str:
    """A model's name as provider/model, neither side blank."""
    provider, _, model = require_text(field, value).partition("/")
    if not provider.strip() or not model.strip():
        raise _invalid(f"{field} must be provider/model")
    return str(value)


def require_relative_path(
    field: str, value: object, *, allow_project_root: bool = False
) -> str:
    """A path inside a project: parts joined by '/' that every platform can hold.

    No part is blank, ends in a dot or a space, or is a Windows device name.
    `allow_project_root` also accepts the empty text, the project folder itself.
    """
    if allow_project_root and value == "":
        return ""
    path = require_text(field, value)
    drive = len(path) > 1 and path[0] in ascii_letters and path[1] == ":"
    # A leading or trailing '/' shows up as an empty part.
    if drive or "\\" in path or not all(map(_is_path_part, path.split("/"))):
        raise _invalid(
            f"{field} must be a relative path inside the project, using '/', with no "
            "part that is blank, ends in a dot or a space, or is a reserved name"
        )
    return path


def _is_path_part(part: str) -> bool:
    # A trailing dot or space is dropped by Windows; this covers '.' and '..'.
    if not part.strip() or part.endswith((".", " ")):
        return False
    return part.split(".")[0].rstrip(" ").upper() not in _RESERVED_NAMES


def _invalid(message: str) -> Failure:
    return Failure(FailureKind.INVALID_INPUT, message)
