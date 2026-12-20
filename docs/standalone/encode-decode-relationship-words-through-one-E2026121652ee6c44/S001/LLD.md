<!-- insrc:artifact LLD-52ee6c44d336b8a9-s1 -->

# LLD: STORY-52ee6c44d336b8a9-s1 — Encode and decode relationship words through one common library

## Summary

**Epic:** `encode-decode-relationship-words-through-one`
**HLD base run:** `wf-1797400175024-uplrdl`
**HLD effective hash:** `52ee6c44d336...`
**Seeded from:** `SPEC-701d0e6227fe808b`

This Story adds one shared definition of the relationship word that links two entries. A module in core/common holds the groups and types as flag enums and two functions: one builds the 32-bit word from a set of types, the other reads a word back into its groups and types. A second module holds the rules for which combinations are valid, kept apart because they will change. Nothing here stores a word or checks combinations at creation; later modules do.

## Contents

1. [Epic impact analysis](#1-epic-impact-analysis)
2. [HLD context](#2-hld-context)
3. [Contract details](#3-contract-details)
4. [Data model changes](#4-data-model-changes)
5. [Error paths](#5-error-paths)
6. [Test strategy](#6-test-strategy)
7. [Migration](#7-migration)
8. [Alternatives considered](#8-alternatives-considered)
9. [References](#9-references)
10. [Open questions](#10-open-questions)

## 1. Epic impact analysis

**Does not apply**: Standalone Story with no other Story's BUILD to analyse.

## 2. HLD context

**Framework:** Standalone feature — no parent HLD. Design directly against the repo, grounded on the s1 analyze passes. There are no HLD shared contracts to honour.
**Rollout phase:** standalone

## 3. Contract details

**Surface level:** internal-shared

### 3.1 `build_word`

```typescript
build_word(types: RelationType) -> int
```

**Parameters:**
- `types: RelationType` — The relationship types the edge holds, combined with the flag operator.

**Returns:** `int` — The 32-bit word: the group bits of the given types in the top 8 bits and the type bits in the lower 24.

**Errors:**
- `Failure(INVALID_INPUT)` when types holds no type, so the word would say nothing.

**Preconditions:**
- types is a RelationType with at least one member.

**Postconditions:**
- The result is between 1 and 2^32 - 1.
- The same types always give the same word.
- read_word(build_word(t)) returns t as its types and the groups of t as its groups.

### 3.2 `read_word`

```typescript
read_word(word: int) -> ReadWord
```

**Parameters:**
- `word: int` — A stored relationship word.

**Returns:** `ReadWord` — The groups and types the word holds, plus any bits that match no defined group or type, kept so nothing is lost.

**Errors:**
- `Failure(INVALID_INPUT)` when word is not an int (a bool counts as not an int), is negative, or does not fit in 32 bits.

**Preconditions:**
- word was produced by build_word or read from storage.

**Postconditions:**
- Group bits and type bits are read separately; the library does not check that a type's group bit is set.
- Bits that match no defined member are returned in ReadWord.unknown and are not dropped or raised on.

### 3.3 `group_of`

```typescript
group_of(relation_type: RelationType) -> RelationGroup
```

**Parameters:**
- `relation_type: RelationType` — One single type.

**Returns:** `RelationGroup` — The one group the type belongs to.

**Errors:**
- `Failure(INVALID_INPUT)` when relation_type holds none or more than one type.

**Preconditions:**
- relation_type is a single member.

**Postconditions:**
- Every defined type has exactly one group.

## 4. Data model changes

### 4.1 `RelationGroup` — new

A flag enum with one bit per group: INDEX 0x01, MEANING 0x02, HISTORY 0x04. In the word the group bits sit in bits 24 to 31, so INDEX is bit 24. Room is left for 8 groups.


### 4.2 `RelationType` — new

A flag enum with one bit per type, unique across all groups: INDEXES 0x01 (index); SPECIALIZES 0x02, GENERALIZES 0x04, SAME 0x08, OVERLAPS 0x10, NEGATES 0x20 (meaning); REPLACES 0x40 (history). Bits 0 to 23 of the word; 17 bits are free. A word of specializes plus negates is 0x02000022, same plus negates 0x02000028, and replaces plus negates plus same 0x06000068.


### 4.3 `ReadWord` — new

A frozen record with groups (RelationGroup), types (RelationType) and unknown (int, the bits that match no defined member, zero when none). Its fields need no checking because read_word builds it from checked input.


### 4.4 `word layout constants` — new

WORD_BITS = 32, GROUP_BITS = 8 and TYPE_BITS = 24 as named constants beside the enums; the group mask and type mask derive from them. Widening to 64 bits as 8 and 56 changes these three and nothing else, because no other module repeats the numbers.


### 4.5 `relation rules module` — new

A separate module, core/common/relation_rules.py, is created empty of rules in this Story apart from its module docstring and the import direction (it may import the enums; the enums module never imports it). Validity rules (L10, Proposed) are written there by a later Story.


## 5. Error paths

**Error cases**

- **build_word is given no type (the empty flag value).** (terminal)
  - Detection: The function compares the argument with the empty flag value before building and finds nothing set.
  - Response: Raise Failure(INVALID_INPUT) with a message that starts with the field name types.
  - User impact: The calling module's own bug is reported at once instead of an edge being stored with a word of zero that says nothing.
- **read_word is given something that is not an int, including a bool.** (terminal)
  - Detection: An explicit type check that rejects bool, as the existing validation helpers do, because bool is a subclass of int.
  - Response: Raise Failure(INVALID_INPUT) with a message that starts with the field name word.
  - User impact: A corrupt record read from storage or the wire is named, not turned into a wrong reading.
- **read_word is given a negative int or one wider than 32 bits.** (terminal)
  - Detection: A range check against zero and the largest 32-bit value, which is derived from WORD_BITS.
  - Response: Raise Failure(INVALID_INPUT) with a message that starts with the field name word.
  - User impact: A word from a wider layout or damaged data is not silently truncated.
- **group_of is given none or more than one type.** (terminal)
  - Detection: The function checks that exactly one bit is set in the argument.
  - Response: Raise Failure(INVALID_INPUT) with a message that starts with the field name relation_type.
  - User impact: A caller asking for the group of a combination is told the question has no single answer.
- **A type is added to RelationType but not to the table of groups, or two types share a bit.** (terminal)
  - Detection: A test, and a check when the module is imported, that every member of RelationType appears in the table once and that no two members share a bit.
  - Response: The module fails to import with a plain error naming the type, so the mistake cannot reach a store.
  - User impact: None for users; it stops a developer's change before it ships.

**Edge cases**

| Input | Expected |
| :--- | :--- |
| A word whose group bits are set but whose type bits are zero, or the reverse. | read_word returns what is there: groups with no types, or types with no groups. It does not decide whether that is valid; the rules module does. |
| A word with a bit set that matches no defined group or type, for example bit 20 or bit 30. | read_word returns the defined members it recognises and puts the unmatched bits in unknown, so nothing is lost. Refusing such a word is requirement L10, which is Proposed and not built here. |
| A word whose type bit belongs to a different group than the group bit set, for example specializes with only the history group bit. | Read as it stands. Checking that groups and types agree is a validity rule, kept in the rules module. |
| The same type given twice, or types given in different order. | A flag value has no order or repeats, so the same set always gives the same word. |
| A word of exactly 0xFFFFFFFF or 0x00000001. | Both are accepted as 32-bit values. The first reads as all known groups and types plus the unknown bits; the second as the index type with no group bit. |

**Invariants to preserve**

- A definition that exists is valid: failures are raised as the shared Failure with a FailureKind, and a message starts with the name of the field at fault. [[c3]]
- core/common depends only on core/utils and the standard library, and the new modules name no backend or product, so tests/test_architecture.py keeps passing. [[c3]]
- A bool is not accepted where an int is expected, as the existing validation helpers already refuse it. [[c3]]
- Enums in core/common are plain classes in their own modules, and the wire codec treats members of int-based enums as scalars, so a word travels as an int. [[c2]]

## 6. Test strategy

**Test framework:** `pytest (declared in pyproject.toml; tests live in tests/ as test_<subject>.py, with shared helpers such as failure_checks.assert_invalid)`

**Test levels**

- **unit** — Prove the layout, the build and read round trip, the failures and the agreed readings, with no files, models or store.
  - Subjects: `tests/test_relations.py: build_word, read_word and group_of on the seven types and their combinations`, `tests/test_relations.py: every RelationType member has exactly one group and no two members share a bit`, `tests/test_relations.py: the example words 0x02000022, 0x02000028 and 0x06000068`, `tests/test_relations.py: read_word on words with unknown bits, mismatched groups and the limits 0 and 0xFFFFFFFF`, `tests/test_relations.py: build_word and read_word failures, using assert_invalid from tests/failure_checks.py`
  - Fixtures: `none; the tests build words directly`
- **contract** — Prove that the word is a plain int the existing wire codec carries unchanged, and that the layout can be widened by changing the named constants.
  - Subjects: `tests/test_relations.py: encode and decode a built word through core/common/contract_codec.py and compare`, `tests/test_relations.py: the layout constants give a 32-bit word with 8 group bits and 24 type bits, and the masks derive from them`
- **unit** — Keep the import direction: the enums module imports nothing from the rules module, and the new modules name no backend or product.
  - Subjects: `tests/test_architecture.py, run unchanged over the new modules`, `tests/test_relations.py: relation_rules imports from relations and relations does not import relation_rules`

**Acceptance criteria**

| Id | Criterion |
| :--- | :--- |
| `ac1` | Building a word from a set of types gives one 32-bit value with the group bits on top and the type bits below, and the same set always gives the same value. |
| `ac2` | Reading a word returns its groups and types, and reading a built word gives back the original set. |
| `ac3` | Every type has one bit that no other type shares, and belongs to exactly one group. |
| `ac4` | Specializes with negates reads as an exception, specializes alone as a refinement, and same with negates as competing entries. |
| `ac5` | The rules for valid combinations live in a separate module, and the word library does not import it. |
| `ac6` | Widening the word to 64 bits (8 + 56) changes the named layout constants only, and a word travels through the existing wire codec as a plain int. |

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_relations.py::test_build_word_puts_groups_in_top_eight_bits_and_types_in_lower_24`, `tests/test_relations.py::test_same_set_gives_same_word_in_any_order` |
| `ac2` | `tests/test_relations.py::test_read_word_returns_groups_and_types`, `tests/test_relations.py::test_read_inverts_build_for_every_combination_of_types` |
| `ac3` | `tests/test_relations.py::test_every_type_has_one_group`, `tests/test_relations.py::test_no_two_types_share_a_bit` |
| `ac4` | `tests/test_relations.py::test_exception_refinement_and_competing_words` |
| `ac5` | `tests/test_relations.py::test_rules_module_is_separate_and_not_imported_by_relations`, `tests/test_architecture.py` |
| `ac6` | `tests/test_relations.py::test_layout_constants_derive_the_masks`, `tests/test_relations.py::test_word_passes_through_the_wire_codec_as_an_int` |

## 7. Migration

**State before:** No relationship word exists. A text search of src found no IntFlag, IntEnum, bitmap or hex-constant code, and no module links two entries; core/common holds 24 files that the new modules would sit beside without changing (the s1 search.text and code bundles).

**State after:** core/common holds a relations module with the group and type flags, the layout constants, build_word, read_word and group_of, and a separate, empty relation_rules module. Nothing stores or reads a word yet, so no data exists in the new layout.

**Zero downtime:** yes — **Data rewrite:** no

**Steps**

1. Add the relations module with the flag enums, the layout constants, the type-to-group table, and the checks that run at import. — ↩ rollbackable
2. Add the build and read functions and the ReadWord record to the same module. — ↩ rollbackable
3. Add the relation_rules module with a docstring and the import direction only. — ↩ rollbackable
4. Add the tests, and run the architecture test over the new modules. — ↩ rollbackable

**Backward compat:** Nothing existing changes. The new modules are added beside the others and no existing type, function or file is edited, so none of the 74 files that import core/common is affected. A later change to widen the word to 64 bits changes the layout constants and re-stores words, which belongs to that later Story.

## 8. Alternatives considered

### 8.1 a1: Two flag enums and two functions in one module — **CHOSEN**

One module in core/common holds the group flags, the type flags, the group of each type, and build and read functions; validity rules go in a second module.

Add core/common/relations.py with two IntFlag enums, RelationGroup (index 0x01, meaning 0x02, history 0x04) and RelationType (indexes 0x01, specializes 0x02, generalizes 0x04, same 0x08, overlaps 0x10, negates 0x20, replaces 0x40), plus one table from each type to its group. build_word(types) returns the 32-bit int with the group bits of the types set in the top 8 bits. read_word(word) returns the RelationGroup and RelationType flags it holds. The word width, the group bit count and the type bit count are named constants in this module, so widening to 64 bits (8 + 56) changes constants only. Validity rules live in core/common/relation_rules.py, which imports the enums and nothing imports it back.

### 8.2 a2: Flags, codec and readings in three modules

Split the type definitions, the build and read functions, and the named readings into separate modules, with validity rules apart from all of them.

relation_flags.py holds the two enums, the type-to-group table and the width constants. relation_word.py holds build_word and read_word and imports only relation_flags. relation_readings.py holds named combinations (exception, refinement, competing entries) as constants built from the types, and a function that names the reading of a word. relation_rules.py holds validity rules and imports the others. Each module has one responsibility and dependencies point one way.

**Rejected because:** Meets the constraints but adds three more modules than the Story needs and fixes a list of readings that will grow.

### 8.3 a3: Types defined as a data table

Define each type once as a row of name, group and bit, and generate the enums from the rows.

One table lists every type with its name, group and bit. The two enums and the type-to-group map are generated from it at import time. Build and read functions work from the table. Adding a type is adding a row.

**Rejected because:** Removes the group-table drift risk but at the cost of generated enums and a new mechanism.

## 9. References

- **[[c1]]** `analyze-bundle` `s1: insrc_analyze_step over src/agent_pfc/core, run as the triage grounding for this request`
- **[[c2]]** `code` `src/agent_pfc/core/common/contract_codec.py` — "a member of a StrEnum or IntEnum is one of those too"
- **[[c3]]** `code` `src/agent_pfc/core/common/entries.py` — "Every definition checks itself when created, so one that exists is valid. Failure messages start with the name of the field at fault."
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index`

## 10. Open questions

- The alternatives were scored against L7, L8, L9 and separation of concerns taken from the requirements, because the Story and Epic constraint lists are empty (checklist alt2).
- The API names are new, because nothing like them exists and there is no HLD contract to take names from (checklist cd1).
