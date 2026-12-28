"""Holding a fake or a backend class to a protocol by reading the protocol itself."""

import inspect
from typing import Any


def assert_matches(fake: type, protocol: type) -> None:
    """`fake` has the protocol's public members, each with the same signature.

    The protocol's members include those of its bases, and `fake` has no other.
    """
    wanted, found = _members(protocol), _members(fake)
    assert wanted, f"{protocol.__name__} has no members to compare"
    assert sorted(found) == sorted(wanted), protocol.__name__
    _assert_same(wanted, found, protocol)


def assert_implements(backend: type, protocol: type) -> None:
    """`backend` has every public member of the protocol, with the same signature.

    The protocol's members include those of its bases. `backend` may have more
    members, such as `close`, that the protocol does not name.
    """
    wanted, found = _members(protocol), _members(backend)
    assert wanted, f"{protocol.__name__} has no members to compare"
    missing = sorted(wanted.keys() - found.keys())
    assert not missing, f"{protocol.__name__} is missing {missing}"
    _assert_same(wanted, found, protocol)


def _assert_same(wanted: dict[str, Any], found: dict[str, Any], protocol: type) -> None:
    for name, member in wanted.items():
        where = f"{protocol.__name__}.{name}"
        assert isinstance(found[name], property) == isinstance(member, property), where
        assert _signature(found[name]) == _signature(member), where


def members_of(kind: type) -> set[str]:
    """The names of the public members of `kind`, those it inherits included."""
    return set(_members(kind))


def _members(kind: type) -> dict[str, Any]:
    """The public members of `kind` and of every class it inherits from."""
    members: dict[str, Any] = {}
    # The most basic class first, so that a class overrides what it inherits.
    for base in reversed(kind.__mro__):
        members |= {
            name: member
            for name, member in vars(base).items()
            if not name.startswith("_")
        }
    return members


def _signature(member: Any) -> inspect.Signature:
    function: Any = member.fget if isinstance(member, property) else member
    return inspect.signature(function)
