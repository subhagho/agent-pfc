<!-- insrc:artifact TESTS-690f38931e7d3b57-s1 -->

# Tests: 690f38931e7d3b57 s1

What the build validation gate ran for each Task of this Story, and what each test case did. The gate runs the tests itself; a result here is never a builder's statement unless it says so. `not found` means no test of that title ran in that file.

**Totals:** 45 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

## t1

Run at 2026-11-27T06:01:54.122Z on commit `2b9b216`. Tests check: **passed**. 10 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_architecture.py: judged by its exit code alone: its test cases are not checked individually; tests/test_embedding_cache.py: judged by its exit code alone: its test cases are not checked individually; tests/test_import.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_architecture.py: the real source tree follows the table and has no module cycle**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_real_source_tree_follows_table_and_has_no_module_cycle | `tests/test_architecture.py` |
| pass | test_import | `tests/test_import.py` |
| pass | test_stored_entry_is_reused | `tests/test_embedding_cache.py` |

**unit: tests/test_architecture.py: examples reject core.common importing outside common and utils, an unlisted nested package, a namespace with code, a core package importing outside core and a module cycle**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_examples_reject_forbidden_imports | `tests/test_architecture.py` |
| pass | test_examples_reject_a_namespace_with_code | `tests/test_architecture.py` |
| pass | test_examples_reject_a_core_import_outside_core_even_if_listed | `tests/test_architecture.py` |
| pass | test_examples_give_a_module_to_the_longest_key | `tests/test_architecture.py` |
| pass | test_examples_reject_a_module_cycle_naming_the_modules | `tests/test_architecture.py` |

**unit: tests/test_architecture.py: allowed examples for nested packages are accepted**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_allowed_examples_for_nested_packages_are_accepted | `tests/test_architecture.py` |
| pass | test_allowed_examples_include_namespaces_and_acyclic_modules | `tests/test_architecture.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_architecture.py` | 0 | 0 | 1 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_embedding_cache.py` | 0 | 0 | 1 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_import.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |

## t2

Run at 2026-11-27T06:04:39.492Z on commit `3829f51`. Tests check: **passed**. 5 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_failures.py: judged by its exit code alone: its test cases are not checked individually; tests/test_validation.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_failures.py: failure kind values equal the contract and a failure reads as its message**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_failure_kind_values_equal_contract_and_failure_reads_as_message | `tests/test_failures.py` |

**unit: tests/test_failures.py: a blank message or unknown kind is a programming error**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_blank_message_is_a_programming_error | `tests/test_failures.py` |
| pass | test_unknown_kind_is_a_programming_error | `tests/test_failures.py` |

**unit: tests/test_validation.py: each check returns an accepted value unchanged**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_each_check_returns_an_accepted_value_unchanged | `tests/test_validation.py` |

**unit: tests/test_validation.py: each check rejects an invalid value with an invalid_input failure naming the field**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_each_check_rejects_an_invalid_value_naming_the_field | `tests/test_validation.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_failures.py` | 0 | 0 | 1.1 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_validation.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |

## t3

Run at 2026-11-27T06:06:21.620Z on commit `6ed1d96`. Tests check: **passed**. 22 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_entries.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_entries.py: an entry with an empty kind raises an invalid_input failure naming kind**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_empty_kind_is_rejected_naming_kind | `tests/test_entries.py` |
| pass | test_missing_kind_or_project_is_reported_before_other_faults | `tests/test_entries.py` |

**unit: tests/test_entries.py: an entry with an empty project raises an invalid_input failure naming project**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_empty_project_is_rejected_naming_project | `tests/test_entries.py` |
| pass | test_empty_project_identifier_is_rejected_naming_project | `tests/test_entries.py` |

**unit: tests/test_entries.py: retire changes the same entry and records the time, with and without a replacement**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_retire_changes_the_same_entry_and_records_the_time | `tests/test_entries.py` |

**unit: tests/test_entries.py: retiring a retired entry fails and leaves it unchanged**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_retiring_a_retired_entry_fails_and_changes_nothing | `tests/test_entries.py` |

**unit: tests/test_entries.py: retire with an invalid time fails and leaves the entry active**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_retire_with_an_invalid_value_leaves_the_entry_active | `tests/test_entries.py` |
| pass | test_retire_without_a_time_is_a_programming_error | `tests/test_entries.py` |

**unit: tests/test_entries.py: a retired entry needs a retirement time and an active entry has none**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_retired_entry_needs_a_time_and_active_entry_has_none | `tests/test_entries.py` |

**unit: tests/test_entries.py: assigning a field of an entry directly is rejected**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_assigning_a_field_of_an_entry_directly_is_rejected | `tests/test_entries.py` |

**unit: tests/test_entries.py: entry text with a negation, a scope and surrounding spaces is kept exactly**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_text_with_negation_scope_and_spaces_is_kept_exactly | `tests/test_entries.py` |

**unit: tests/test_entries.py: a source has only agent, session, file, position and time**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_source_has_only_agent_session_file_position_and_time | `tests/test_entries.py` |

**unit: tests/test_entries.py: text of 501 characters raises an invalid_input failure naming text and text of 500 is accepted**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_text_of_501_characters_is_rejected_and_500_accepted | `tests/test_entries.py` |

**unit: tests/test_entries.py: an entity that differs from the text at its positions raises an invalid_input failure naming entities**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_entity_that_differs_from_the_text_is_rejected | `tests/test_entries.py` |

**unit: tests/test_entries.py: tags after non-Latin text or emoji and repeated names are accepted**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_tags_after_non_latin_text_and_repeated_names_are_accepted | `tests/test_entries.py` |

**unit: tests/test_entries.py: wrong types and invalid source, provenance and project values are rejected naming the field**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_wrong_entry_values_are_rejected_naming_the_field | `tests/test_entries.py` |
| pass | test_invalid_source_values_are_rejected_naming_the_field | `tests/test_entries.py` |
| pass | test_invalid_provenance_values_are_rejected_naming_the_field | `tests/test_entries.py` |
| pass | test_invalid_entity_values_are_rejected_naming_the_field | `tests/test_entries.py` |
| pass | test_project_identifiers_compare_by_value_and_are_hashable | `tests/test_entries.py` |

**unit: tests/test_entries.py: entry kind and status values equal the contract**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_entry_kind_and_status_values_equal_the_contract | `tests/test_entries.py` |

**unit: tests/test_entries.py: entries compare by value and are not hashable**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_entries_compare_by_value_and_are_not_hashable | `tests/test_entries.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_entries.py` | 0 | 0 | 1.1 s | judged by its exit code alone: its test cases are not checked individually |

## t4

Run at 2026-11-27T06:07:26.208Z on commit `09e766c`. Tests check: **passed**. 8 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_architecture.py: judged by its exit code alone: its test cases are not checked individually; tests/test_checkpoints.py: judged by its exit code alone: its test cases are not checked individually; tests/test_embedding_cache.py: judged by its exit code alone: its test cases are not checked individually; tests/test_entries.py: judged by its exit code alone: its test cases are not checked individually; tests/test_failures.py: judged by its exit code alone: its test cases are not checked individually; tests/test_import.py: judged by its exit code alone: its test cases are not checked individually; tests/test_validation.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_checkpoints.py: a checkpoint accepts position zero**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_checkpoint_accepts_position_zero | `tests/test_checkpoints.py` |

**unit: tests/test_checkpoints.py: an invalid checkpoint value is rejected naming the field**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_invalid_checkpoint_value_is_rejected_naming_the_field | `tests/test_checkpoints.py` |

**unit: tests/test_architecture.py: the real source tree follows the table and has no module cycle**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_real_source_tree_follows_table_and_has_no_module_cycle | `tests/test_architecture.py` |
| pass | test_import | `tests/test_import.py` |
| pass | test_stored_entry_is_reused | `tests/test_embedding_cache.py` |
| pass | test_failure_kind_values_equal_contract_and_failure_reads_as_message | `tests/test_failures.py` |
| pass | test_each_check_returns_an_accepted_value_unchanged | `tests/test_validation.py` |
| pass | test_entry_kind_and_status_values_equal_the_contract | `tests/test_entries.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_architecture.py` | 0 | 0 | 1 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_checkpoints.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_embedding_cache.py` | 0 | 0 | 1 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_entries.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_failures.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_import.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_validation.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
