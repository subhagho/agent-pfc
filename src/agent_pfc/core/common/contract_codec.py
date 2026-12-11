"""Turning definitions into JSON-compatible values and back, by their types.

One mechanism serves every definition of the contract, so a definition and its
wire form cannot drift apart: a dataclass becomes an object with all its
fields, a tuple a list, an enumeration its value. Decoding builds each value
through its own definition, so a value that could not be built in code cannot
arrive from the wire. Nothing is repaired: an unknown or missing field, a
wrong type or a refused value is an invalid_input Failure naming where.
"""

import dataclasses
import types
from enum import Enum
from typing import Any, Union, get_args, get_origin, get_type_hints

from agent_pfc.core.common.failures import Failure, FailureKind


def encode_value(value: object) -> object:
    """The JSON-compatible form of a definition or of one of its parts."""
    # Before the scalars: a member of a StrEnum or IntEnum is one of those too.
    if isinstance(value, Enum):
        return value.value
    if value is None or isinstance(value, bool | int | float | str):
        return value
    if isinstance(value, tuple):
        return [encode_value(item) for item in value]
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {
            field.name: encode_value(getattr(value, field.name))
            for field in dataclasses.fields(value)
        }
    raise _invalid("the value cannot be sent")


def decode_value(kind: Any, data: object, path: str) -> Any:
    """The value of type `kind` that `data` holds; `path` names it in failures."""
    origin = get_origin(kind)
    if origin in (Union, types.UnionType):
        return _decode_optional(kind, data, path)
    if origin is tuple:
        return _decode_tuple(kind, data, path)
    if kind is Any or not isinstance(kind, type):
        raise _invalid(f"{path} has a type that cannot be received")
    if issubclass(kind, Enum):
        return _decode_enum(kind, data, path)
    if dataclasses.is_dataclass(kind):
        return _decode_dataclass(kind, data, path)
    return _decode_scalar(kind, data, path)


def _decode_optional(kind: Any, data: object, path: str) -> Any:
    options = [arg for arg in get_args(kind) if arg is not type(None)]
    if len(options) != 1 or len(options) == len(get_args(kind)):
        raise _invalid(f"{path} has a type that cannot be received")
    return None if data is None else decode_value(options[0], data, path)


def _decode_tuple(kind: Any, data: object, path: str) -> tuple[Any, ...]:
    args = get_args(kind)
    if len(args) != 2 or args[1] is not Ellipsis:
        raise _invalid(f"{path} has a type that cannot be received")
    if not isinstance(data, list):
        raise _invalid(f"{path} must be a list")
    return tuple(
        decode_value(args[0], item, f"{path}[{index}]")
        for index, item in enumerate(data)
    )


def _decode_enum(kind: type[Enum], data: object, path: str) -> Enum:
    # The value is not quoted, as it came from outside.
    if not isinstance(data, str) or data not in [member.value for member in kind]:
        raise _invalid(f"{path} must be one of the values of {kind.__name__}")
    return kind(data)


def _decode_dataclass(kind: type, data: object, path: str) -> Any:
    if not isinstance(data, dict):
        raise _invalid(f"{path} must be an object")
    fields = dataclasses.fields(kind)
    names = {field.name for field in fields}
    for name in data:
        if name not in names:
            where = _join(path, str(name))
            raise _invalid(f"{where} is not a field of {kind.__name__}")
    hints = get_type_hints(kind)
    values: dict[str, Any] = {}
    for field in fields:
        if field.name not in data:
            raise _invalid(f"{_join(path, field.name)} is missing")
        values[field.name] = decode_value(
            hints[field.name], data[field.name], _join(path, field.name)
        )
    try:
        return kind(**values)
    except Failure as failure:
        where = path or kind.__name__
        raise _invalid(f"{where} is refused: {failure.message}") from None
    except Exception:
        raise _invalid(f"{path or kind.__name__} cannot be built") from None


def _decode_scalar(kind: type, data: object, path: str) -> Any:
    # bool is a subclass of int, so a flag never passes for a number.
    accepted: dict[type, tuple[type, ...]] = {
        str: (str,),
        int: (int,),
        float: (int, float),
        bool: (bool,),
    }
    if kind not in accepted:
        raise _invalid(f"{path} has a type that cannot be received")
    is_flag = isinstance(data, bool)
    if not isinstance(data, accepted[kind]) or (is_flag and kind is not bool):
        raise _invalid(f"{path} must be of type {kind.__name__}")
    return data


def _join(path: str, name: str) -> str:
    return f"{path}.{name}" if path else name


def _invalid(message: str) -> Failure:
    return Failure(FailureKind.INVALID_INPUT, message)
