<!-- insrc:artifact BUILD-52ee6c44d336b8a9-s1 -->

# Build (standalone small) — Story s1

**Size class:** small  ·  **Standalone:** yes  ·  **Created:** 2026-12-20T06:54:17.846Z  ·  **Updated:** 2026-12-20T07:44:06.822Z

**Commit:** e64a5ef

## Summary

Added core/common/relations.py (RelationGroup and RelationType flag enums, layout constants WORD_BITS/GROUP_BITS/TYPE_BITS and derived masks, build_word, read_word, group_of, frozen ReadWord keeping unknown bits as a plain int) and core/common/relation_rules.py, which holds no rule yet and imports relations, never the reverse. The type-to-group table is a read-only mapping. An import-time layout check reads the defined members and the table's keys and values: a zero-valued, aliased, multi-bit or out-of-range member, a type with no group, and a type mapped to none, several or an undefined group are all refused. read_word decides by the object's own type: anything that is not an int, and a bool, gives Failure(INVALID_INPUT); any other int subclass is read as the number it holds (taken with int.__index__, so a subclass that overrides conversion or comparison cannot change the checked value), which means a flag passed as a word is read as that number (a known limit, reported). 23 tests in tests/test_relations.py, including one that runs the module's real source with a group-table row removed and expects the import to fail, one that runs the source with the layout widened to 64 bits as 8 and 56 and checks masks, example words and every round trip, one with an int subclass that lies about its value, and one with an object that only claims to be an int; mutation checks confirmed the import test, the lying-subclass test and the claims-to-be-int test each fail when the code they guard is reverted. The full suite (2330 passed, 2 skipped) and mypy over 126 files are clean. Not tested: Linux and Windows.

## Tasks validated

- ✓ `s1`

**Tests:** [TESTS.md](TESTS.md) — what the gate ran for each Task, and what each test case did.

## Changes

- `src/agent_pfc/core/common/relation_rules.py` — **insrc-build** (2026-12-20T07:44:06.822Z)
- `src/agent_pfc/core/common/relations.py` — **insrc-build** (2026-12-20T07:44:06.822Z)
- `tests/test_relations.py` — **insrc-build** (2026-12-20T07:44:06.822Z)
