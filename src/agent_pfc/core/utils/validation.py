"""The checks definitions, settings and requests apply to their values.

Each returns the accepted value unchanged, or raises an invalid_input Failure
naming the field. The message never repeats the value.
"""

import unicodedata
from datetime import datetime
from string import ascii_letters

from agent_pfc.core.utils.failures import Failure, FailureKind

# Windows takes these for devices, whatever their case or extension.
# The console handles and the ports with a superscript number are devices too.
_RESERVED_NAMES = frozenset(
    ("CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$")
    + tuple(
        f"{port}{number}"
        for port in ("COM", "LPT")
        for number in (*"123456789", *"\u00b9\u00b2\u00b3")
    )
)


# Windows refuses these in a name; '/' and ':' also separate paths on other systems.
_RESERVED_CHARACTERS = '/\\:<>"|?*'

# Characters that reorder how a name is shown without being control characters.
_DIRECTION_CONTROLS = frozenset(
    "\u061c\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"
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


def require_count(field: str, value: object) -> int:
    """A whole number, one or more."""
    # bool is a subclass of int.
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise _invalid(f"{field} must be a whole number, one or more")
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
    """Text that stays one name on Windows, Linux and macOS, as a file or table name.

    So it holds no control or direction-control character and none of
    / \\ : < > " | ? *, does not start with a space, and is not '.', '..' or a
    name that `is_portable_name_part` refuses.

    The rule is made for names that are one file name on every platform. No
    agent's own id format has been checked against it: an id that holds one of
    those characters is refused.
    """
    text = require_text(field, value)
    separated = any(character in text for character in _RESERVED_CHARACTERS)
    unprintable = any(
        unicodedata.category(character) == "Cc" or character in _DIRECTION_CONTROLS
        for character in text
    )
    if (
        separated
        or unprintable
        or text.startswith(" ")
        or not is_portable_name_part(text)
    ):
        raise _invalid(
            f"{field} must be a name that is one file name on every platform: it "
            "holds none of / \\ : < > \" | ? * or a control character, does not "
            "start with a space, does not end in a dot or a space, and is not a "
            "reserved name"
        )
    return text


def require_model_name(field: str, value: object) -> str:
    """A model's name as provider/model, neither side blank."""
    provider, _, model = require_text(field, value).partition("/")
    if not provider.strip() or not model.strip():
        raise _invalid(f"{field} must be provider/model")
    return str(value)


def require_path_shape(
    field: str, value: object, *, allow_project_root: bool = False
) -> str:
    """A relative path as text: parts joined by '/', none blank, '.' or '..'.

    It has no drive and no backslash. Whether each name can be held on every
    platform is for `require_relative_path`.
    """
    if allow_project_root and value == "":
        return ""
    path = require_text(field, value)
    drive = len(path) > 1 and path[0] in ascii_letters and path[1] == ":"
    # A leading or trailing '/' shows up as an empty part.
    if drive or "\\" in path or not all(map(_is_path_shape, path.split("/"))):
        raise _invalid(
            f"{field} must be a relative path inside the project, using '/', with no "
            "part that is blank, '.' or '..'"
        )
    return path


def require_relative_path(
    field: str, value: object, *, allow_project_root: bool = False
) -> str:
    """A path inside a project: parts joined by '/' that every platform can hold.

    No part is blank, ends in a dot or a space, or is a Windows device name.
    `allow_project_root` also accepts the empty text, the project folder itself.
    """
    path = require_path_shape(field, value, allow_project_root=allow_project_root)
    if not all(map(is_portable_name_part, path.split("/"))):
        raise _invalid(
            f"{field} must be a relative path inside the project, using '/', with no "
            "part that is blank, ends in a dot or a space, or is a reserved name"
        )
    return path


def _is_path_shape(part: str) -> bool:
    return bool(part.strip()) and part not in (".", "..")


def is_portable_name_part(part: str) -> bool:
    """Whether Windows, Linux and macOS all keep `part` as the name it is.

    Windows drops a trailing dot or space, which also covers '.' and '..', and
    takes a device name for a device whatever its case or extension.
    """
    if part.endswith((".", " ")):
        return False
    return part.split(".")[0].rstrip(" ").upper() not in _RESERVED_NAMES


def _invalid(message: str) -> Failure:
    return Failure(FailureKind.INVALID_INPUT, message)
