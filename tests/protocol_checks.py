"""Holding a fake to a protocol by reading the protocol itself."""

import inspect
from typing import Any


def assert_matches(fake: type, protocol: type) -> None:
    """`fake` has the protocol's public members, each with the same signature."""
    wanted, found = _members(protocol), _members(fake)
    assert wanted, f"{protocol.__name__} has no members to compare"
    assert sorted(found) == sorted(wanted), protocol.__name__
    for name, member in wanted.items():
        where = f"{protocol.__name__}.{name}"
        assert isinstance(found[name], property) == isinstance(member, property), where
        assert _signature(found[name]) == _signature(member), where


def _members(kind: type) -> dict[str, Any]:
    return {
        name: member
        for name, member in vars(kind).items()
        if not name.startswith("_")
    }


def _signature(member: Any) -> inspect.Signature:
    function: Any = member.fget if isinstance(member, property) else member
    return inspect.signature(function)
