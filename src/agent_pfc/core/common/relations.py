"""The relationship word that links two entries.

One word of 32 bits says how two entries relate. The top 8 bits are flags for
the groups the relationship belongs to; the lower 24 are flags for its types.
Each type has one bit that no other type shares and belongs to one group. The
word is a plain int, so any store and the wire carry it unchanged.

This module builds a word from types and reads one back. Which combinations
are valid is not decided here: those rules change, so they live in
`relation_rules`, which may import this module but is never imported by it.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import IntFlag
from types import MappingProxyType

from agent_pfc.core.common.failures import Failure, FailureKind

# The layout. Widening the word to 64 bits as 8 and 56 changes these three and
# nothing else: no other code repeats the numbers.
WORD_BITS = 32
GROUP_BITS = 8
TYPE_BITS = 24

TYPE_MASK = (1 << TYPE_BITS) - 1
GROUP_MASK = ((1 << GROUP_BITS) - 1) << TYPE_BITS
WORD_MAX = (1 << WORD_BITS) - 1


class RelationGroup(IntFlag):
    """What kind of relationship a word holds. Bit 0 here is bit 24 of the word."""

    INDEX = 0x01
    MEANING = 0x02
    HISTORY = 0x04


class RelationType(IntFlag):
    """One way two entries relate. Bits 0 to 23 of the word."""

    INDEXES = 0x01
    SPECIALIZES = 0x02
    GENERALIZES = 0x04
    SAME = 0x08
    OVERLAPS = 0x10
    NEGATES = 0x20
    REPLACES = 0x40


# Read only: the import check is the only proof the table fits the enums.
_GROUP_OF: Mapping[RelationType, RelationGroup] = MappingProxyType({
    RelationType.INDEXES: RelationGroup.INDEX,
    RelationType.SPECIALIZES: RelationGroup.MEANING,
    RelationType.GENERALIZES: RelationGroup.MEANING,
    RelationType.SAME: RelationGroup.MEANING,
    RelationType.OVERLAPS: RelationGroup.MEANING,
    RelationType.NEGATES: RelationGroup.MEANING,
    RelationType.REPLACES: RelationGroup.HISTORY,
})

_ALL_TYPES = RelationType(sum(RelationType))
_ALL_GROUPS = RelationGroup(sum(RelationGroup))


@dataclass(frozen=True)
class ReadWord:
    """What a word holds.

    `unknown` is the bits of the word, in place, that match no defined group or
    type; zero when there are none. They are kept so nothing is lost.
    """

    groups: RelationGroup
    types: RelationType
    unknown: int


def _check_layout(
    types: type[IntFlag],
    groups: type[IntFlag],
    table: Mapping[RelationType, RelationGroup],
) -> None:
    """Fail the import when the types and groups do not fit the layout."""
    if GROUP_BITS + TYPE_BITS != WORD_BITS:
        raise ValueError("GROUP_BITS and TYPE_BITS must add up to WORD_BITS")
    for flags, width in ((types, TYPE_BITS), (groups, GROUP_BITS)):
        # Not iterating the flags: that skips a member of value zero and aliases.
        defined = flags.__members__
        for name, member in defined.items():
            value = member.value
            if not value or value & (value - 1) or value >> width:
                raise ValueError(
                    f"{flags.__name__}.{name} must be one bit of the lower {width}"
                )
        seen: dict[int, str] = {}
        for name, member in defined.items():
            if member.value in seen:
                raise ValueError(
                    f"{flags.__name__}.{name} shares a bit with "
                    f"{flags.__name__}.{seen[member.value]}"
                )
            seen[member.value] = name
    for name, member in types.__members__.items():
        if member not in table:
            raise ValueError(f"{types.__name__}.{name} has no group")
    if set(table) - set(types.__members__.values()):
        raise ValueError("the group table names a type that is not defined")
    defined_groups = set(groups.__members__.values())
    for member, group in table.items():
        if group not in defined_groups:
            raise ValueError(
                f"{types.__name__}.{member.name} must have exactly one defined group"
            )


_check_layout(RelationType, RelationGroup, _GROUP_OF)


def build_word(types: RelationType) -> int:
    """The word for a relationship of these types.

    The group bits of the types sit in the top bits. The same set of types
    always gives the same word.
    """
    if not isinstance(types, RelationType) or not types:
        raise _invalid("types must hold at least one relationship type")
    if int(types) & ~int(_ALL_TYPES):
        raise _invalid("types must hold only defined relationship types")
    groups = RelationGroup(0)
    for member in RelationType:
        if types & member:
            groups |= _GROUP_OF[member]
    return (int(groups) << TYPE_BITS) | int(types)


def read_word(word: int) -> ReadWord:
    """The groups and types a word holds.

    Group bits and type bits are read separately: whether a type's group is set
    is a validity rule, not checked here.
    """
    # The type itself, not isinstance: an object can claim to be an int. bool is
    # a subclass of int.
    kind = type(word)
    if not issubclass(kind, int) or issubclass(kind, bool):
        raise _invalid("word must be a whole number")
    # A flag or another int subclass is read as the number it holds, whatever
    # its own methods say, and that number is the one checked.
    word = int.__index__(word)
    if not 0 <= word <= WORD_MAX:
        raise _invalid(f"word must fit in {WORD_BITS} bits")
    types = RelationType(word & TYPE_MASK & int(_ALL_TYPES))
    groups = RelationGroup((word & GROUP_MASK) >> TYPE_BITS & int(_ALL_GROUPS))
    known = int(types) | (int(groups) << TYPE_BITS)
    return ReadWord(groups=groups, types=types, unknown=word & ~known)


def group_of(relation_type: RelationType) -> RelationGroup:
    """The one group a single type belongs to."""
    group = None
    if isinstance(relation_type, RelationType):
        group = _GROUP_OF.get(relation_type)
    if group is None:
        raise _invalid("relation_type must be exactly one defined relationship type")
    return group


def _invalid(message: str) -> Failure:
    return Failure(FailureKind.INVALID_INPUT, message)
