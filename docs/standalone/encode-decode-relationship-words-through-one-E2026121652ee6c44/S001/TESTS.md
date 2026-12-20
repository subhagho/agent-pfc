<!-- insrc:artifact TESTS-52ee6c44d336b8a9-s1 -->

# Tests: 52ee6c44d336b8a9 s1

What the build validation gate ran for each Task of this Story, and what each test case did. The gate runs the tests itself; a result here is never a builder's statement unless it says so. `not found` means no test of that title ran in that file.

**Totals:** 20 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

## s1

Run at 2026-12-20T07:44:06.822Z on commit `e64a5ef`. Tests check: **passed**. 20 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_architecture.py: judged by its exit code alone: its test cases are not checked individually; tests/test_relations.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_relations.py: build_word, read_word and group_of on the seven types and their combinations**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_read_inverts_build_for_every_combination_of_types | `tests/test_relations.py` |
| pass | test_build_word_puts_groups_in_top_eight_bits_and_types_in_lower_24 | `tests/test_relations.py` |
| pass | test_same_set_gives_same_word_in_any_order | `tests/test_relations.py` |
| pass | test_read_word_returns_groups_and_types | `tests/test_relations.py` |

**unit: tests/test_relations.py: every RelationType member has exactly one group and no two members share a bit**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_every_type_has_one_group | `tests/test_relations.py` |
| pass | test_no_two_types_share_a_bit | `tests/test_relations.py` |
| pass | test_a_table_that_does_not_fit_stops_the_import | `tests/test_relations.py` |
| pass | test_the_import_runs_the_layout_check | `tests/test_relations.py` |

**unit: tests/test_relations.py: the example words 0x02000022, 0x02000028 and 0x06000068**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_exception_refinement_and_competing_words | `tests/test_relations.py` |

**unit: tests/test_relations.py: read_word on words with unknown bits, mismatched groups and the limits 0 and 0xFFFFFFFF**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_read_word_keeps_unknown_bits | `tests/test_relations.py` |
| pass | test_read_word_reads_each_part_as_it_stands | `tests/test_relations.py` |
| pass | test_read_word_accepts_the_limits | `tests/test_relations.py` |

**unit: tests/test_relations.py: build_word and read_word failures, using assert_invalid from tests/failure_checks.py**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_build_word_failures | `tests/test_relations.py` |
| pass | test_read_word_failures | `tests/test_relations.py` |
| pass | test_group_of_failures | `tests/test_relations.py` |

**contract: tests/test_relations.py: encode and decode a built word through core/common/contract_codec.py and compare**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_word_passes_through_the_wire_codec_as_an_int | `tests/test_relations.py` |

**contract: tests/test_relations.py: the layout constants give a 32-bit word with 8 group bits and 24 type bits, and the masks derive from them**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_layout_constants_derive_the_masks | `tests/test_relations.py` |

**unit: tests/test_architecture.py, run unchanged over the new modules**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_real_source_tree_follows_table_and_has_no_module_cycle | `tests/test_architecture.py` |
| pass | test_common_imports_only_utils | `tests/test_architecture.py` |

**unit: tests/test_relations.py: relation_rules imports from relations and relations does not import relation_rules**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_rules_module_is_separate_and_not_imported_by_relations | `tests/test_relations.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_architecture.py` | 0 | 0 | 1 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_relations.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
