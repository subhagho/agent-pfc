<!-- insrc:artifact TESTS-48baae126251975e-s1 -->

# Tests: 48baae126251975e s1

What the build validation gate ran for each Task of this Story, and what each test case did. The gate runs the tests itself; a result here is never a builder's statement unless it says so. `not found` means no test of that title ran in that file.

**Totals:** 62 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

## t1

Run at 2026-11-29T10:58:16.543Z on commit `e29ddd8`. Tests check: **passed**. 8 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_architecture.py: judged by its exit code alone: its test cases are not checked individually; tests/test_checkpoints.py: judged by its exit code alone: its test cases are not checked individually; tests/test_embedding_cache.py: judged by its exit code alone: its test cases are not checked individually; tests/test_entries.py: judged by its exit code alone: its test cases are not checked individually; tests/test_failures.py: judged by its exit code alone: its test cases are not checked individually; tests/test_import.py: judged by its exit code alone: its test cases are not checked individually; tests/test_validation.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_validation.py: the relative-path check accepts relative paths unchanged and rejects every other form without repeating it**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_relative_path_is_accepted_unchanged | `tests/test_validation.py` |
| pass | test_other_path_is_rejected_naming_the_field_without_repeating_it | `tests/test_validation.py` |
| pass | test_real_source_tree_follows_table_and_has_no_module_cycle | `tests/test_architecture.py` |
| pass | test_checkpoint_accepts_position_zero | `tests/test_checkpoints.py` |
| pass | test_cache_key_changes_with_fingerprint_and_text | `tests/test_embedding_cache.py` |
| pass | test_entry_kind_and_status_values_equal_the_contract | `tests/test_entries.py` |
| pass | test_failure_kind_values_equal_contract_and_failure_reads_as_message | `tests/test_failures.py` |
| pass | test_import | `tests/test_import.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_architecture.py` | 0 | 0 | 1.1 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_checkpoints.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_embedding_cache.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_entries.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_failures.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_import.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_validation.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |

## t2

Run at 2026-11-29T10:59:18.488Z on commit `77df87f`. Tests check: **passed**. 8 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_architecture.py: judged by its exit code alone: its test cases are not checked individually; tests/test_checkpoints.py: judged by its exit code alone: its test cases are not checked individually; tests/test_embedding_cache.py: judged by its exit code alone: its test cases are not checked individually; tests/test_entries.py: judged by its exit code alone: its test cases are not checked individually; tests/test_failures.py: judged by its exit code alone: its test cases are not checked individually; tests/test_import.py: judged by its exit code alone: its test cases are not checked individually; tests/test_validation.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_failures.py: a shallow copy, a deep copy and a pickle round trip keep the kind, message, text and an added note**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_copy_keeps_kind_message_text_and_added_note | `tests/test_failures.py` |
| pass | test_real_source_tree_follows_table_and_has_no_module_cycle | `tests/test_architecture.py` |
| pass | test_checkpoint_accepts_position_zero | `tests/test_checkpoints.py` |
| pass | test_cache_key_changes_with_fingerprint_and_text | `tests/test_embedding_cache.py` |
| pass | test_entry_kind_and_status_values_equal_the_contract | `tests/test_entries.py` |
| pass | test_relative_path_is_accepted_unchanged | `tests/test_validation.py` |
| pass | test_import | `tests/test_import.py` |

**unit: tests/test_failures.py: failure kind values equal the contract**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_failure_kind_values_equal_contract_and_failure_reads_as_message | `tests/test_failures.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_architecture.py` | 0 | 0 | 1 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_checkpoints.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_embedding_cache.py` | 0 | 0 | 0.9 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_entries.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_failures.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_import.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_validation.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |

## t3

Run at 2026-11-29T11:00:50.869Z on commit `12e526e`. Tests check: **passed**. 27 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_architecture.py: judged by its exit code alone: its test cases are not checked individually; tests/test_checkpoints.py: judged by its exit code alone: its test cases are not checked individually; tests/test_embedding_cache.py: judged by its exit code alone: its test cases are not checked individually; tests/test_entries.py: judged by its exit code alone: its test cases are not checked individually; tests/test_failures.py: judged by its exit code alone: its test cases are not checked individually; tests/test_import.py: judged by its exit code alone: its test cases are not checked individually; tests/test_scopes.py: judged by its exit code alone: its test cases are not checked individually; tests/test_validation.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_scopes.py: a key missing what its reach needs, or carrying what it does not allow, is rejected naming the field**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_key_that_does_not_fit_its_reach_is_rejected_naming_the_field | `tests/test_scopes.py` |
| pass | test_key_with_the_parts_its_reach_needs_is_accepted | `tests/test_scopes.py` |
| pass | test_real_source_tree_follows_table_and_has_no_module_cycle | `tests/test_architecture.py` |
| pass | test_checkpoint_accepts_position_zero | `tests/test_checkpoints.py` |
| pass | test_cache_key_changes_with_fingerprint_and_text | `tests/test_embedding_cache.py` |
| pass | test_failure_kind_values_equal_contract_and_failure_reads_as_message | `tests/test_failures.py` |
| pass | test_relative_path_is_accepted_unchanged | `tests/test_validation.py` |
| pass | test_import | `tests/test_import.py` |

**unit: tests/test_scopes.py: a scope with a blank reason is rejected naming reason**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_scope_with_a_blank_reason_is_rejected_naming_reason | `tests/test_scopes.py` |

**unit: tests/test_scopes.py: a module key with a path that is not a relative path within its project is rejected naming module_path**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_module_key_with_a_path_outside_its_project_is_rejected | `tests/test_scopes.py` |

**unit: tests/test_scopes.py: keys are equal exactly when every part is equal, and reach values and field names equal the contract**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_keys_are_equal_exactly_when_every_part_is_equal | `tests/test_scopes.py` |
| pass | test_reach_values_and_field_names_equal_the_contract | `tests/test_scopes.py` |

**unit: tests/test_scopes.py: a retirement checks its time and replacement**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_retirement_accepts_a_time_with_or_without_a_replacement | `tests/test_scopes.py` |
| pass | test_retirement_with_an_invalid_value_is_rejected_naming_the_field | `tests/test_scopes.py` |

**unit: tests/test_entries.py: an entry with an empty kind or scope raises an invalid_input failure naming it, before other faults**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_empty_kind_is_rejected_naming_kind | `tests/test_entries.py` |
| pass | test_empty_scope_is_rejected_naming_scope | `tests/test_entries.py` |
| pass | test_missing_kind_or_scope_is_reported_before_other_faults | `tests/test_entries.py` |

**unit: tests/test_entries.py: an entry with a personal global, project or module scope keeps its reach and user**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_entry_keeps_a_personal_scope_of_every_reach | `tests/test_entries.py` |

**unit: tests/test_entries.py: retire changes the same entry and records the time, with and without a replacement, leaving the scope unchanged**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_retire_changes_the_same_entry_and_records_the_time | `tests/test_entries.py` |

**unit: tests/test_entries.py: retiring a retired entry fails and leaves it unchanged**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_retiring_a_retired_entry_fails_and_changes_nothing | `tests/test_entries.py` |

**unit: tests/test_entries.py: retire with an invalid value fails and leaves the entry active**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_retire_with_an_invalid_value_leaves_the_entry_active | `tests/test_entries.py` |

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

**unit: tests/test_entries.py: entry text with a negation, a condition and surrounding spaces is kept exactly**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_text_with_negation_condition_and_spaces_is_kept_exactly | `tests/test_entries.py` |

**unit: tests/test_entries.py: a source has only agent, session, file, position and time**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_source_has_only_agent_session_file_position_and_time | `tests/test_entries.py` |

**unit: tests/test_entries.py: text of 501 characters is rejected naming text and text of 500 is accepted**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_text_of_501_characters_is_rejected_and_500_accepted | `tests/test_entries.py` |

**unit: tests/test_entries.py: an entity that differs from the text at its positions is rejected naming entities**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_entity_that_differs_from_the_text_is_rejected | `tests/test_entries.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_architecture.py` | 0 | 0 | 1.1 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_checkpoints.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_embedding_cache.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_entries.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_failures.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_import.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_scopes.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_validation.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |

## t4

Run at 2026-11-29T11:02:09.773Z on commit `bef75bc`. Tests check: **passed**. 19 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_architecture.py: judged by its exit code alone: its test cases are not checked individually; tests/test_checkpoints.py: judged by its exit code alone: its test cases are not checked individually; tests/test_embedding_cache.py: judged by its exit code alone: its test cases are not checked individually; tests/test_entries.py: judged by its exit code alone: its test cases are not checked individually; tests/test_failures.py: judged by its exit code alone: its test cases are not checked individually; tests/test_import.py: judged by its exit code alone: its test cases are not checked individually; tests/test_projects.py: judged by its exit code alone: its test cases are not checked individually; tests/test_scopes.py: judged by its exit code alone: its test cases are not checked individually; tests/test_validation.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_projects.py: registrations and projects reject invalid values naming the field, and their field names equal the contract**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_invalid_registration_is_rejected_naming_the_field | `tests/test_projects.py` |
| pass | test_invalid_project_is_rejected_naming_the_field | `tests/test_projects.py` |
| pass | test_invalid_eligibility_is_rejected_naming_the_field | `tests/test_projects.py` |
| pass | test_registration_and_project_keep_valid_values | `tests/test_projects.py` |
| pass | test_project_definition_field_names_equal_the_contract | `tests/test_projects.py` |

**unit: tests/test_projects.py: eligibility includes global, project and listed module keys only**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_eligibility_includes_global_project_and_listed_module_keys_only | `tests/test_projects.py` |

**unit: tests/test_projects.py: eligibility includes a personal key only for its own user**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_eligibility_includes_a_personal_key_only_for_its_own_user | `tests/test_projects.py` |

**unit: tests/test_architecture.py: the real source tree follows the table and has no module cycle**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_real_source_tree_follows_table_and_has_no_module_cycle | `tests/test_architecture.py` |
| pass | test_checkpoint_accepts_position_zero | `tests/test_checkpoints.py` |
| pass | test_cache_key_changes_with_fingerprint_and_text | `tests/test_embedding_cache.py` |
| pass | test_entry_kind_and_status_values_equal_the_contract | `tests/test_entries.py` |
| pass | test_failure_kind_values_equal_contract_and_failure_reads_as_message | `tests/test_failures.py` |
| pass | test_reach_values_and_field_names_equal_the_contract | `tests/test_scopes.py` |
| pass | test_relative_path_is_accepted_unchanged | `tests/test_validation.py` |
| pass | test_import | `tests/test_import.py` |

**unit: tests/test_architecture.py: examples reject forbidden imports, a namespace with code, a core import outside core and a module cycle**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_examples_reject_forbidden_imports | `tests/test_architecture.py` |
| pass | test_examples_reject_a_namespace_with_code | `tests/test_architecture.py` |
| pass | test_examples_reject_a_core_import_outside_core_even_if_listed | `tests/test_architecture.py` |
| pass | test_examples_reject_a_module_cycle_naming_the_modules | `tests/test_architecture.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_architecture.py` | 0 | 0 | 1 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_checkpoints.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_embedding_cache.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_entries.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_failures.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_import.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_projects.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_scopes.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_validation.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
