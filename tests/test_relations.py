"""The relationship word: its layout, building, reading and failures."""

import ast
import itertools
from unittest.mock import Mock
from typing import Any
from enum import IntFlag
from pathlib import Path

import pytest
from failure_checks import assert_invalid

from agent_pfc.core.common import relations
from agent_pfc.core.common.contract_codec import decode_value, encode_value
from agent_pfc.core.common.relations import (
    GROUP_BITS,
    GROUP_MASK,
    TYPE_BITS,
    TYPE_MASK,
    WORD_BITS,
    WORD_MAX,
    ReadWord,
    RelationGroup,
    RelationType,
    build_word,
    group_of,
    read_word,
)

SPECIALIZES_NEGATES = RelationType.SPECIALIZES | RelationType.NEGATES
SAME_NEGATES = RelationType.SAME | RelationType.NEGATES
CHANGED_DECISION = RelationType.REPLACES | RelationType.NEGATES | RelationType.SAME
ALL_TYPES = list(RelationType)
SOURCE = Path(relations.__file__).parent


def _imports(module_file: str) -> set[str]:
    """Dotted names a module of the package imports, as written."""
    imported: set[str] = set()
    for node in ast.walk(ast.parse((SOURCE / module_file).read_text())):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module or "")
            imported.update(f"{node.module}.{alias.name}" for alias in node.names)
    return imported


def _combinations() -> list[RelationType]:
    found: list[RelationType] = []
    for size in range(1, len(ALL_TYPES) + 1):
        for chosen in itertools.combinations(ALL_TYPES, size):
            found.append(RelationType(sum(chosen)))
    return found


def test_build_word_puts_groups_in_top_eight_bits_and_types_in_lower_24() -> None:
    word = build_word(RelationType.SPECIALIZES)

    assert word == 0x02000002
    assert word >> TYPE_BITS == RelationGroup.MEANING
    assert word & TYPE_MASK == RelationType.SPECIALIZES
    assert 1 <= build_word(RelationType.INDEXES) <= WORD_MAX
    assert build_word(RelationType.INDEXES) == 0x01000001


def test_same_set_gives_same_word_in_any_order() -> None:
    forward = RelationType.SAME | RelationType.NEGATES
    backward = RelationType.NEGATES | RelationType.SAME
    repeated = RelationType.SAME | RelationType.NEGATES | RelationType.SAME

    assert build_word(forward) == build_word(backward) == build_word(repeated)


def test_read_word_returns_groups_and_types() -> None:
    read = read_word(0x02000022)

    assert read == ReadWord(
        groups=RelationGroup.MEANING, types=SPECIALIZES_NEGATES, unknown=0
    )


def test_read_inverts_build_for_every_combination_of_types() -> None:
    combinations = _combinations()
    assert len(combinations) == 2 ** len(ALL_TYPES) - 1

    for types in combinations:
        read = read_word(build_word(types))
        assert read.types == types
        assert read.groups == _expected_groups(types)
        assert read.unknown == 0


def _expected_groups(types: RelationType) -> RelationGroup:
    groups = RelationGroup(0)
    for member in ALL_TYPES:
        if types & member:
            groups |= group_of(member)
    return groups


def test_every_type_has_one_group() -> None:
    for member in ALL_TYPES:
        assert isinstance(group_of(member), RelationGroup)
        assert bin(group_of(member)).count("1") == 1
    assert group_of(RelationType.INDEXES) is RelationGroup.INDEX
    assert group_of(RelationType.REPLACES) is RelationGroup.HISTORY
    for member in (
        RelationType.SPECIALIZES,
        RelationType.GENERALIZES,
        RelationType.SAME,
        RelationType.OVERLAPS,
        RelationType.NEGATES,
    ):
        assert group_of(member) is RelationGroup.MEANING


def test_no_two_types_share_a_bit() -> None:
    seen = 0
    for member in ALL_TYPES:
        assert bin(member.value).count("1") == 1
        assert not seen & member.value
        seen |= member.value
    assert seen & ~TYPE_MASK == 0
    assert len(RelationType.__members__) == len(ALL_TYPES)
    # Each group is one bit in the group part of the word, too.
    assert sum(RelationGroup) << TYPE_BITS & ~GROUP_MASK == 0


def test_exception_refinement_and_competing_words() -> None:
    exception = read_word(0x02000022)
    refinement = read_word(0x02000002)
    competing = read_word(0x02000028)

    assert build_word(SPECIALIZES_NEGATES) == 0x02000022
    assert exception.types == RelationType.SPECIALIZES | RelationType.NEGATES
    assert refinement.types == RelationType.SPECIALIZES
    assert build_word(SAME_NEGATES) == 0x02000028
    assert competing.types == RelationType.SAME | RelationType.NEGATES
    assert build_word(CHANGED_DECISION) == 0x06000068
    assert read_word(0x06000068).groups == RelationGroup.MEANING | RelationGroup.HISTORY


def test_read_word_keeps_unknown_bits() -> None:
    bit_20 = 1 << 20
    bit_30 = 1 << 30

    assert read_word(bit_20 | 0x02000022).unknown == bit_20
    assert read_word(bit_30).unknown == bit_30
    assert read_word(bit_30).groups == RelationGroup(0)
    assert read_word(bit_30).types == RelationType(0)


def test_read_word_reads_each_part_as_it_stands() -> None:
    only_groups = read_word(0x02000000)
    only_types = read_word(0x00000022)
    mismatched = read_word(0x04000002)

    assert (only_groups.groups, only_groups.types) == (RelationGroup.MEANING, 0)
    assert (only_types.groups, only_types.types) == (0, SPECIALIZES_NEGATES)
    assert mismatched.groups == RelationGroup.HISTORY
    assert mismatched.types == RelationType.SPECIALIZES


class _Lying(int):
    """An int that answers conversions and comparisons with other numbers."""

    def __int__(self) -> int:
        return 1

    def __index__(self) -> int:
        return 1

    def __lt__(self, other: object) -> bool:
        return False

    def __ge__(self, other: object) -> bool:
        return True

    def __le__(self, other: object) -> bool:
        return True

    def __gt__(self, other: object) -> bool:
        return False


def test_an_int_subclass_is_checked_and_read_as_the_number_it_holds() -> None:
    reading: Any = read_word
    assert_invalid("word", lambda: reading(_Lying(-1)))
    assert_invalid("word", lambda: reading(_Lying(WORD_MAX + 1)))
    assert reading(_Lying(0x22)) == read_word(0x22)


def test_an_object_that_claims_to_be_an_int_is_refused() -> None:
    reading: Any = read_word
    assert_invalid("word", lambda: reading(Mock(spec=int)))


def test_the_unknown_bits_of_a_word_are_a_plain_int() -> None:
    assert type(read_word(0x00800000).unknown) is int
    assert type(read_word(0).unknown) is int
    # Whatever int subclass came in, no flag comes out in the place of a number.
    assert type(read_word(RelationType.NEGATES).unknown) is int
    assert type(read_word(RelationGroup.MEANING).unknown) is int


def test_the_group_table_cannot_be_changed_after_import() -> None:
    table: Any = relations._GROUP_OF
    with pytest.raises(TypeError):
        table[RelationType.SAME] = RelationGroup.HISTORY
    assert group_of(RelationType.SAME) is RelationGroup.MEANING


def test_read_word_accepts_the_limits() -> None:
    assert read_word(0) == ReadWord(RelationGroup(0), RelationType(0), 0)
    everything = read_word(WORD_MAX)
    assert everything.groups == RelationGroup(sum(RelationGroup))
    assert everything.types == RelationType(sum(RelationType))
    assert everything.unknown == WORD_MAX & ~(
        sum(RelationType) | sum(RelationGroup) << TYPE_BITS
    )
    assert read_word(1) == ReadWord(RelationGroup(0), RelationType.INDEXES, 0)


def test_read_word_failures() -> None:
    reading: Any = read_word
    bad_words: list[object] = [-1, WORD_MAX + 1, 1 << 40, True, False, "2", 2.0, None]
    for bad in bad_words:
        assert_invalid("word", lambda bad=bad: reading(bad))  # type: ignore[misc]


def test_build_word_failures() -> None:
    assert_invalid("types", lambda: build_word(RelationType(0)))
    building: Any = build_word
    assert_invalid("types", lambda: building(2))
    assert_invalid("types", lambda: building(None))
    # A bit that no type owns is not a type.
    assert_invalid("types", lambda: build_word(RelationType(1 << 10)))
    mixed = RelationType.NEGATES | RelationType(1 << 10)
    assert_invalid("types", lambda: build_word(mixed))


def test_group_of_failures() -> None:
    assert_invalid("relation_type", lambda: group_of(RelationType(0)))
    assert_invalid("relation_type", lambda: group_of(SPECIALIZES_NEGATES))
    assert_invalid("relation_type", lambda: group_of(RelationType(1 << 10)))
    grouping: Any = group_of
    assert_invalid("relation_type", lambda: grouping(2))


def test_a_table_that_does_not_fit_stops_the_import() -> None:
    check: Any = relations._check_layout

    class Types(IntFlag):
        A = 0x01
        B = 0x02

    class Groups(IntFlag):
        G = 0x01
        H = 0x02

    class Shared(IntFlag):
        A = 0x01
        B = 0x01

    class Wide(IntFlag):
        A = 0x01
        B = 1 << TYPE_BITS

    class Two(IntFlag):
        A = 0x03

    class Nothing(IntFlag):
        A = 0

    table = {Types.A: Groups.G, Types.B: Groups.G}
    check(Types, Groups, table)
    with pytest.raises(ValueError, match="B has no group"):
        check(Types, Groups, {Types.A: Groups.G})
    with pytest.raises(ValueError, match="Shared.B shares a bit with Shared.A"):
        check(Shared, Groups, {})
    with pytest.raises(ValueError, match="Nothing.A must be one bit"):
        check(Nothing, Groups, {})
    with pytest.raises(ValueError, match="Nothing.A must be one bit"):
        check(Nothing, Groups, {Types.A: Groups.G})
    with pytest.raises(ValueError, match="Wide.B must be one bit"):
        check(Wide, Groups, {})
    with pytest.raises(ValueError, match="Two.A must be one bit"):
        check(Two, Groups, {})
    with pytest.raises(ValueError, match="Types.A must have exactly one defined group"):
        check(Types, Groups, {Types.A: Groups.G | Groups.H, Types.B: Groups.G})
    with pytest.raises(ValueError, match="Types.B must have exactly one defined group"):
        check(Types, Groups, {Types.A: Groups.G, Types.B: Groups(0)})
    with pytest.raises(ValueError, match="Types.B must have exactly one defined group"):
        check(Types, Groups, {Types.A: Groups.G, Types.B: Groups(0x40)})
    with pytest.raises(ValueError, match="not defined"):
        check(Types, Groups, dict(table) | {RelationType.NEGATES: Groups.G})


def test_the_import_runs_the_layout_check() -> None:
    source = (SOURCE / "relations.py").read_text()
    row = "    RelationType.NEGATES: RelationGroup.MEANING,\n"
    assert source.count(row) == 1
    # The same module with one type missing from the group table.
    broken = compile(source.replace(row, ""), "relations_without_a_row", "exec")

    with pytest.raises(ValueError, match="NEGATES has no group"):
        exec(broken, {"__name__": "relations_without_a_row"})


def test_rules_module_is_separate_and_not_imported_by_relations() -> None:
    rules = SOURCE / "relation_rules.py"
    assert rules.is_file()
    assert (SOURCE / "relations.py").is_file()

    assert not [name for name in _imports("relations.py") if "relation_rules" in name]
    assert "agent_pfc.core.common.relations" in _imports("relation_rules.py")


def test_layout_constants_derive_the_masks() -> None:
    assert (WORD_BITS, GROUP_BITS, TYPE_BITS) == (32, 8, 24)
    assert GROUP_BITS + TYPE_BITS == WORD_BITS
    assert TYPE_MASK == 0x00FFFFFF
    assert GROUP_MASK == 0xFF000000
    assert WORD_MAX == 0xFFFFFFFF
    assert TYPE_MASK | GROUP_MASK == WORD_MAX
    assert TYPE_MASK & GROUP_MASK == 0
    # The masks are computed from the three constants, as widening needs.
    assert TYPE_MASK == (1 << TYPE_BITS) - 1
    assert GROUP_MASK == ((1 << GROUP_BITS) - 1) << TYPE_BITS
    assert WORD_MAX == (1 << WORD_BITS) - 1


def test_widening_to_64_bits_changes_the_three_constants_only() -> None:
    source = (SOURCE / "relations.py").read_text()
    for old, new in (("WORD_BITS = 32", "WORD_BITS = 64"), ("TYPE_BITS = 24", "TYPE_BITS = 56")):
        assert source.count(old) == 1
        source = source.replace(old, new)
    wide: dict[str, Any] = {"__name__": "relations_64_bits"}
    exec(compile(source, "relations_64_bits", "exec"), wide)

    assert wide["WORD_MAX"] == 2**64 - 1
    assert wide["TYPE_MASK"] == 2**56 - 1
    assert wide["GROUP_MASK"] == 0xFF << 56
    wide_type, wide_group = wide["RelationType"], wide["RelationGroup"]
    word = wide["build_word"](wide_type.SPECIALIZES | wide_type.NEGATES)
    assert word == 0x0200000000000022
    read = wide["read_word"](word)
    assert read.types == wide_type.SPECIALIZES | wide_type.NEGATES
    assert read.groups == wide_group.MEANING
    assert read.unknown == 0
    # A word that is too wide for 32 bits is a word here, and still too wide at 65.
    assert wide["read_word"](1 << 40).unknown == 1 << 40
    assert_invalid("word", lambda: wide["read_word"](1 << 64))
    # Every combination still round trips.
    for types in _combinations():
        again = wide_type(int(types))
        assert wide["read_word"](wide["build_word"](again)).types == again


def test_word_passes_through_the_wire_codec_as_an_int() -> None:
    for types in (SPECIALIZES_NEGATES, SAME_NEGATES, CHANGED_DECISION):
        word = build_word(types)
        sent = encode_value(word)
        assert sent == word
        assert type(sent) is int
        received = decode_value(int, sent, "word")
        assert received == word
        assert read_word(received).types == types
