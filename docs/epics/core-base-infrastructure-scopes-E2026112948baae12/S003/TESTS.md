<!-- insrc:artifact TESTS-48baae126251975e-s3 -->

# Tests: 48baae126251975e s3

What the build validation gate ran for each Task of this Story, and what each test case did. The gate runs the tests itself; a result here is never a builder's statement unless it says so. `not found` means no test of that title ran in that file.

**Totals:** 152 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

## t1

Run at 2026-11-30T14:06:51.081Z on commit `6178139`. Tests check: **passed**. 28 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_activity.py: judged by its exit code alone: its test cases are not checked individually; tests/test_architecture.py: judged by its exit code alone: its test cases are not checked individually; tests/test_checkpoints.py: judged by its exit code alone: its test cases are not checked individually; tests/test_config.py: judged by its exit code alone: its test cases are not checked individually; tests/test_embedding_cache.py: judged by its exit code alone: its test cases are not checked individually; tests/test_entries.py: judged by its exit code alone: its test cases are not checked individually; tests/test_failures.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_definitions.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_modules.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_paths.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_rules.py: judged by its exit code alone: its test cases are not checked individually; tests/test_import.py: judged by its exit code alone: its test cases are not checked individually; tests/test_locations.py: judged by its exit code alone: its test cases are not checked individually; tests/test_log_files.py: judged by its exit code alone: its test cases are not checked individually; tests/test_projects.py: judged by its exit code alone: its test cases are not checked individually; tests/test_scopes.py: judged by its exit code alone: its test cases are not checked individually; tests/test_settings.py: judged by its exit code alone: its test cases are not checked individually; tests/test_validation.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_identity_definitions.py: the result values of core/common/identity**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_outcomes_are_the_agreed_ones | `tests/test_identity_definitions.py` |
| pass | test_results_hold_their_fields_and_are_frozen | `tests/test_identity_definitions.py` |
| pass | test_absent_projects_and_the_project_folder_itself_are_accepted | `tests/test_identity_definitions.py` |
| pass | test_a_value_of_the_wrong_type_is_rejected_naming_the_field | `tests/test_identity_definitions.py` |
| pass | test_an_impossible_result_is_rejected_naming_the_field | `tests/test_identity_definitions.py` |
| pass | test_names_that_only_resemble_leaving_the_folder_are_accepted | `tests/test_identity_definitions.py` |

**unit: tests/test_identity_modules.py: parents and the path itself, repeats, the empty path, unrepresentable names and malformed paths**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_parents_and_the_path_itself_are_listed_shallowest_first | `tests/test_identity_modules.py` |
| pass | test_repeats_are_listed_once_in_order_of_first_appearance | `tests/test_identity_modules.py` |
| pass | test_the_project_folder_and_no_paths_list_nothing | `tests/test_identity_modules.py` |
| pass | test_unrepresentable_names_are_left_out_with_all_below_them | `tests/test_identity_modules.py` |
| pass | test_malformed_paths_are_rejected_naming_the_argument | `tests/test_identity_modules.py` |

**unit: tests/test_identity_modules.py: a nested path lists its directory and parents and no sibling or child**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_nested_path_lists_no_sibling_or_child | `tests/test_identity_modules.py` |

**unit: tests/test_architecture.py: the import table and no-cycle test with core.identity present**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_real_source_tree_follows_table_and_has_no_module_cycle | `tests/test_architecture.py` |
| pass | test_an_own_record_has_exactly_the_contracts_fields | `tests/test_activity.py` |
| pass | test_checkpoint_accepts_position_zero | `tests/test_checkpoints.py` |
| pass | test_a_missing_file_gives_every_default_and_writes_nothing | `tests/test_config.py` |
| pass | test_cache_key_changes_with_fingerprint_and_text | `tests/test_embedding_cache.py` |
| pass | test_entry_kind_and_status_values_equal_the_contract | `tests/test_entries.py` |
| pass | test_failure_kind_values_equal_contract_and_failure_reads_as_message | `tests/test_failures.py` |
| pass | test_links_are_resolved | `tests/test_identity_paths.py` |
| pass | test_the_invariants_hold_through_mixed_sequences | `tests/test_identity_rules.py` |
| pass | test_import | `tests/test_import.py` |
| pass | test_locations_are_under_the_home_and_temporary_folders | `tests/test_locations.py` |
| pass | test_a_file_is_named_by_process_date_and_process_id | `tests/test_log_files.py` |
| pass | test_registration_and_project_keep_valid_values | `tests/test_projects.py` |
| pass | test_key_with_the_parts_its_reach_needs_is_accepted | `tests/test_scopes.py` |
| pass | test_declared_defaults_match_the_design | `tests/test_settings.py` |
| pass | test_each_check_returns_an_accepted_value_unchanged | `tests/test_validation.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_activity.py` | 0 | 0 | 1.4 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_architecture.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_checkpoints.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_config.py` | 0 | 0 | 1 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_embedding_cache.py` | 0 | 0 | 1.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_entries.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_failures.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_definitions.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_modules.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_paths.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_rules.py` | 0 | 0 | 0.9 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_import.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_locations.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_log_files.py` | 0 | 0 | 0.9 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_projects.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_scopes.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_settings.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_validation.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |

## t2

Run at 2026-11-30T13:14:20.071Z on commit `3e0ae98`. Tests check: **passed**. 35 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_activity.py: judged by its exit code alone: its test cases are not checked individually; tests/test_architecture.py: judged by its exit code alone: its test cases are not checked individually; tests/test_checkpoints.py: judged by its exit code alone: its test cases are not checked individually; tests/test_config.py: judged by its exit code alone: its test cases are not checked individually; tests/test_embedding_cache.py: judged by its exit code alone: its test cases are not checked individually; tests/test_entries.py: judged by its exit code alone: its test cases are not checked individually; tests/test_failures.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_definitions.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_modules.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_rules.py: judged by its exit code alone: its test cases are not checked individually; tests/test_import.py: judged by its exit code alone: its test cases are not checked individually; tests/test_locations.py: judged by its exit code alone: its test cases are not checked individually; tests/test_log_files.py: judged by its exit code alone: its test cases are not checked individually; tests/test_projects.py: judged by its exit code alone: its test cases are not checked individually; tests/test_scopes.py: judged by its exit code alone: its test cases are not checked individually; tests/test_settings.py: judged by its exit code alone: its test cases are not checked individually; tests/test_validation.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_identity_rules.py: every register branch and refusal, including unchanged, updated, reactivated and created, the choice among inactive holders, and a reused new_id**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_an_unmatched_registration_creates_a_project | `tests/test_identity_rules.py` |
| pass | test_a_folder_already_held_is_unchanged | `tests/test_identity_rules.py` |
| pass | test_an_unused_id_is_attached_to_a_folder_held_by_path_alone | `tests/test_identity_rules.py` |
| pass | test_a_conflicting_registration_is_refused | `tests/test_identity_rules.py` |
| pass | test_an_active_project_using_the_id_gains_the_folder | `tests/test_identity_rules.py` |
| pass | test_an_inactive_project_using_the_id_is_reactivated_with_this_folder_only | `tests/test_identity_rules.py` |
| pass | test_an_unused_id_reactivates_the_path_only_holder_among_inactive_ones | `tests/test_identity_rules.py` |
| pass | test_without_an_id_an_inactive_holder_is_reactivated | `tests/test_identity_rules.py` |
| pass | test_without_an_id_several_inactive_holders_are_refused | `tests/test_identity_rules.py` |
| pass | test_a_reused_new_id_is_refused_only_when_a_project_is_created | `tests/test_identity_rules.py` |
| pass | test_a_repeated_registration_is_unchanged | `tests/test_identity_rules.py` |
| pass | test_a_used_id_takes_the_folder_from_an_inactive_path_only_project | `tests/test_identity_rules.py` |
| pass | test_an_own_record_has_exactly_the_contracts_fields | `tests/test_activity.py` |
| pass | test_real_source_tree_follows_table_and_has_no_module_cycle | `tests/test_architecture.py` |
| pass | test_checkpoint_accepts_position_zero | `tests/test_checkpoints.py` |
| pass | test_a_missing_file_gives_every_default_and_writes_nothing | `tests/test_config.py` |
| pass | test_cache_key_changes_with_fingerprint_and_text | `tests/test_embedding_cache.py` |
| pass | test_entry_kind_and_status_values_equal_the_contract | `tests/test_entries.py` |
| pass | test_failure_kind_values_equal_contract_and_failure_reads_as_message | `tests/test_failures.py` |
| pass | test_outcomes_are_the_agreed_ones | `tests/test_identity_definitions.py` |
| pass | test_a_nested_path_lists_no_sibling_or_child | `tests/test_identity_modules.py` |
| pass | test_import | `tests/test_import.py` |
| pass | test_locations_are_under_the_home_and_temporary_folders | `tests/test_locations.py` |
| pass | test_a_file_is_named_by_process_date_and_process_id | `tests/test_log_files.py` |
| pass | test_registration_and_project_keep_valid_values | `tests/test_projects.py` |
| pass | test_key_with_the_parts_its_reach_needs_is_accepted | `tests/test_scopes.py` |
| pass | test_declared_defaults_match_the_design | `tests/test_settings.py` |
| pass | test_each_check_returns_an_accepted_value_unchanged | `tests/test_validation.py` |

**unit: tests/test_identity_rules.py: remove of one of several folders, of the last one, of an unheld folder and with a differing ID**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_removing_one_of_several_folders_keeps_the_project_active | `tests/test_identity_rules.py` |
| pass | test_removing_the_last_folder_marks_the_project_inactive_and_keeps_it | `tests/test_identity_rules.py` |
| pass | test_removing_an_unheld_folder_is_unchanged_whatever_id_is_stated | `tests/test_identity_rules.py` |
| pass | test_removing_with_a_differing_id_is_refused | `tests/test_identity_rules.py` |

**unit: tests/test_identity_rules.py: a removed ID registered from another path is reactivated as the same project**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_removed_id_registered_from_another_path_is_the_same_project | `tests/test_identity_rules.py` |

**unit: tests/test_identity_rules.py: a removed path-only repository registered again is reactivated as the same project**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_removed_path_only_repository_registered_again_is_the_same_project | `tests/test_identity_rules.py` |

**unit: tests/test_identity_rules.py: removing the last folder marks the project inactive and keeps its registration**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_removing_the_last_folder_marks_the_project_inactive_and_keeps_it | `tests/test_identity_rules.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_activity.py` | 0 | 0 | 3.1 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_architecture.py` | 0 | 0 | 0.9 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_checkpoints.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_config.py` | 0 | 0 | 2.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_embedding_cache.py` | 0 | 0 | 1.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_entries.py` | 0 | 0 | 1 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_failures.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_definitions.py` | 0 | 0 | 0.9 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_modules.py` | 0 | 0 | 0.9 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_rules.py` | 0 | 0 | 0.9 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_import.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_locations.py` | 0 | 0 | 1.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_log_files.py` | 0 | 0 | 1.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_projects.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_scopes.py` | 0 | 0 | 0.9 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_settings.py` | 0 | 0 | 0.9 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_validation.py` | 0 | 0 | 1 s | judged by its exit code alone: its test cases are not checked individually |

## t3

Run at 2026-11-30T13:16:34.571Z on commit `711d3aa`. Tests check: **passed**. 24 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_activity.py: judged by its exit code alone: its test cases are not checked individually; tests/test_architecture.py: judged by its exit code alone: its test cases are not checked individually; tests/test_checkpoints.py: judged by its exit code alone: its test cases are not checked individually; tests/test_config.py: judged by its exit code alone: its test cases are not checked individually; tests/test_embedding_cache.py: judged by its exit code alone: its test cases are not checked individually; tests/test_entries.py: judged by its exit code alone: its test cases are not checked individually; tests/test_failures.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_definitions.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_modules.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_rules.py: judged by its exit code alone: its test cases are not checked individually; tests/test_import.py: judged by its exit code alone: its test cases are not checked individually; tests/test_locations.py: judged by its exit code alone: its test cases are not checked individually; tests/test_log_files.py: judged by its exit code alone: its test cases are not checked individually; tests/test_projects.py: judged by its exit code alone: its test cases are not checked individually; tests/test_scopes.py: judged by its exit code alone: its test cases are not checked individually; tests/test_settings.py: judged by its exit code alone: its test cases are not checked individually; tests/test_validation.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_identity_rules.py: overwrite with a refused and a not refused registration, losing one of several folders and the last one, and repetition**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_overwrite_acts_as_register_where_register_would_not_refuse | `tests/test_identity_rules.py` |
| pass | test_overwriting_the_only_folder_names_its_project_to_delete | `tests/test_identity_rules.py` |
| pass | test_overwriting_one_of_several_folders_returns_the_loser_without_it | `tests/test_identity_rules.py` |
| pass | test_overwriting_with_an_unused_id_creates_the_receiving_project | `tests/test_identity_rules.py` |
| pass | test_overwrite_without_an_id_is_refused_first | `tests/test_identity_rules.py` |
| pass | test_overwrite_refuses_a_reused_new_id_when_it_creates | `tests/test_identity_rules.py` |
| pass | test_a_repeated_overwrite_is_unchanged | `tests/test_identity_rules.py` |

**unit: tests/test_identity_rules.py: the invariants on known projects hold after each step of a sequence mixing register, overwrite and remove, and arguments are unchanged**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_the_invariants_hold_through_mixed_sequences | `tests/test_identity_rules.py` |
| pass | test_an_own_record_has_exactly_the_contracts_fields | `tests/test_activity.py` |
| pass | test_real_source_tree_follows_table_and_has_no_module_cycle | `tests/test_architecture.py` |
| pass | test_checkpoint_accepts_position_zero | `tests/test_checkpoints.py` |
| pass | test_a_missing_file_gives_every_default_and_writes_nothing | `tests/test_config.py` |
| pass | test_cache_key_changes_with_fingerprint_and_text | `tests/test_embedding_cache.py` |
| pass | test_entry_kind_and_status_values_equal_the_contract | `tests/test_entries.py` |
| pass | test_failure_kind_values_equal_contract_and_failure_reads_as_message | `tests/test_failures.py` |
| pass | test_outcomes_are_the_agreed_ones | `tests/test_identity_definitions.py` |
| pass | test_a_nested_path_lists_no_sibling_or_child | `tests/test_identity_modules.py` |
| pass | test_import | `tests/test_import.py` |
| pass | test_locations_are_under_the_home_and_temporary_folders | `tests/test_locations.py` |
| pass | test_a_file_is_named_by_process_date_and_process_id | `tests/test_log_files.py` |
| pass | test_registration_and_project_keep_valid_values | `tests/test_projects.py` |
| pass | test_key_with_the_parts_its_reach_needs_is_accepted | `tests/test_scopes.py` |
| pass | test_declared_defaults_match_the_design | `tests/test_settings.py` |
| pass | test_each_check_returns_an_accepted_value_unchanged | `tests/test_validation.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_activity.py` | 0 | 0 | 3.9 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_architecture.py` | 0 | 0 | 1.1 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_checkpoints.py` | 0 | 0 | 0.9 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_config.py` | 0 | 0 | 1.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_embedding_cache.py` | 0 | 0 | 1.3 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_entries.py` | 0 | 0 | 0.9 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_failures.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_definitions.py` | 0 | 0 | 0.9 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_modules.py` | 0 | 0 | 1 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_rules.py` | 0 | 0 | 1.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_import.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_locations.py` | 0 | 0 | 1.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_log_files.py` | 0 | 0 | 2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_projects.py` | 0 | 0 | 0.9 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_scopes.py` | 0 | 0 | 1 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_settings.py` | 0 | 0 | 1.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_validation.py` | 0 | 0 | 1.3 s | judged by its exit code alone: its test cases are not checked individually |

## t4

Run at 2026-11-30T13:18:38.876Z on commit `831052d`. Tests check: **passed**. 27 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_activity.py: judged by its exit code alone: its test cases are not checked individually; tests/test_architecture.py: judged by its exit code alone: its test cases are not checked individually; tests/test_checkpoints.py: judged by its exit code alone: its test cases are not checked individually; tests/test_config.py: judged by its exit code alone: its test cases are not checked individually; tests/test_embedding_cache.py: judged by its exit code alone: its test cases are not checked individually; tests/test_entries.py: judged by its exit code alone: its test cases are not checked individually; tests/test_failures.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_definitions.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_modules.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_rules.py: judged by its exit code alone: its test cases are not checked individually; tests/test_import.py: judged by its exit code alone: its test cases are not checked individually; tests/test_locations.py: judged by its exit code alone: its test cases are not checked individually; tests/test_log_files.py: judged by its exit code alone: its test cases are not checked individually; tests/test_projects.py: judged by its exit code alone: its test cases are not checked individually; tests/test_scopes.py: judged by its exit code alone: its test cases are not checked individually; tests/test_settings.py: judged by its exit code alone: its test cases are not checked individually; tests/test_validation.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_identity_rules.py: locate with nested, inactive, forgotten and sibling-named folders and bad locations**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_the_longest_containing_folder_decides | `tests/test_identity_rules.py` |
| pass | test_a_trailing_separator_does_not_change_the_answer | `tests/test_identity_rules.py` |
| pass | test_an_inactive_longest_folder_is_unknown_and_the_outer_one_resolves | `tests/test_identity_rules.py` |
| pass | test_an_active_inner_folder_resolves_inside_an_inactive_outer_one | `tests/test_identity_rules.py` |
| pass | test_the_active_holder_of_a_folder_is_found_among_inactive_ones | `tests/test_identity_rules.py` |
| pass | test_a_folder_a_project_forgot_falls_to_the_outer_project | `tests/test_identity_rules.py` |
| pass | test_a_bad_location_is_refused | `tests/test_identity_rules.py` |

**unit: tests/test_identity_rules.py: two locations in one registered folder locate the same project**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_two_locations_in_one_registered_folder_locate_the_same_project | `tests/test_identity_rules.py` |

**unit: tests/test_identity_rules.py: two unrelated repositories become and locate as different projects**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_two_unrelated_repositories_are_and_locate_as_different_projects | `tests/test_identity_rules.py` |

**unit: tests/test_identity_rules.py: a location in no registered folder is unknown**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_location_in_no_registered_folder_is_unknown | `tests/test_identity_rules.py` |
| pass | test_an_own_record_has_exactly_the_contracts_fields | `tests/test_activity.py` |
| pass | test_real_source_tree_follows_table_and_has_no_module_cycle | `tests/test_architecture.py` |
| pass | test_checkpoint_accepts_position_zero | `tests/test_checkpoints.py` |
| pass | test_a_missing_file_gives_every_default_and_writes_nothing | `tests/test_config.py` |
| pass | test_cache_key_changes_with_fingerprint_and_text | `tests/test_embedding_cache.py` |
| pass | test_entry_kind_and_status_values_equal_the_contract | `tests/test_entries.py` |
| pass | test_failure_kind_values_equal_contract_and_failure_reads_as_message | `tests/test_failures.py` |
| pass | test_outcomes_are_the_agreed_ones | `tests/test_identity_definitions.py` |
| pass | test_a_nested_path_lists_no_sibling_or_child | `tests/test_identity_modules.py` |
| pass | test_import | `tests/test_import.py` |
| pass | test_locations_are_under_the_home_and_temporary_folders | `tests/test_locations.py` |
| pass | test_a_file_is_named_by_process_date_and_process_id | `tests/test_log_files.py` |
| pass | test_registration_and_project_keep_valid_values | `tests/test_projects.py` |
| pass | test_key_with_the_parts_its_reach_needs_is_accepted | `tests/test_scopes.py` |
| pass | test_declared_defaults_match_the_design | `tests/test_settings.py` |
| pass | test_each_check_returns_an_accepted_value_unchanged | `tests/test_validation.py` |

**unit: tests/test_identity_rules.py: a removed inner folder is unknown and does not fall to the outer project**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_removed_inner_folder_is_unknown_and_does_not_fall_to_the_outer | `tests/test_identity_rules.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_activity.py` | 0 | 0 | 4.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_architecture.py` | 0 | 0 | 1 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_checkpoints.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_config.py` | 0 | 0 | 2.9 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_embedding_cache.py` | 0 | 0 | 2.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_entries.py` | 0 | 0 | 1.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_failures.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_definitions.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_modules.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_rules.py` | 0 | 0 | 1.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_import.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_locations.py` | 0 | 0 | 1.1 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_log_files.py` | 0 | 0 | 1.3 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_projects.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_scopes.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_settings.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_validation.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |

## t5

Run at 2026-11-30T14:08:17.941Z on commit `6178139`. Tests check: **passed**. 38 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_activity.py: judged by its exit code alone: its test cases are not checked individually; tests/test_architecture.py: judged by its exit code alone: its test cases are not checked individually; tests/test_checkpoints.py: judged by its exit code alone: its test cases are not checked individually; tests/test_config.py: judged by its exit code alone: its test cases are not checked individually; tests/test_embedding_cache.py: judged by its exit code alone: its test cases are not checked individually; tests/test_entries.py: judged by its exit code alone: its test cases are not checked individually; tests/test_failures.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_definitions.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_modules.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_paths.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_rules.py: judged by its exit code alone: its test cases are not checked individually; tests/test_import.py: judged by its exit code alone: its test cases are not checked individually; tests/test_locations.py: judged by its exit code alone: its test cases are not checked individually; tests/test_log_files.py: judged by its exit code alone: its test cases are not checked individually; tests/test_projects.py: judged by its exit code alone: its test cases are not checked individually; tests/test_scopes.py: judged by its exit code alone: its test cases are not checked individually; tests/test_settings.py: judged by its exit code alone: its test cases are not checked individually; tests/test_validation.py: judged by its exit code alone: its test cases are not checked individually

**integration: tests/test_identity_paths.py: links, '..' after a link, trailing separators, missing parts, relative and unusable input**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_links_are_resolved | `tests/test_identity_paths.py` |
| pass | test_dot_dot_after_a_link_applies_to_its_target | `tests/test_identity_paths.py` |
| pass | test_trailing_separators_and_dots_are_dropped | `tests/test_identity_paths.py` |
| pass | test_missing_parts_are_kept_as_written | `tests/test_identity_paths.py` |
| pass | test_a_link_to_nothing_gives_its_target | `tests/test_identity_paths.py` |
| pass | test_relative_and_unusable_input_is_refused | `tests/test_identity_paths.py` |
| pass | test_a_result_that_is_not_usable_text_is_refused | `tests/test_identity_paths.py` |
| pass | test_too_long_a_chain_of_links_is_refused | `tests/test_identity_paths.py` |

**integration: tests/test_identity_paths.py: a differently cased spelling returns the stored names where the volume ignores case, and stays distinct where it does not**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_stored_spelling_is_returned_unchanged | `tests/test_identity_paths.py` |
| pass | test_another_case_returns_the_stored_names_where_case_is_ignored | `tests/test_identity_paths.py` |
| pass | test_differently_cased_folders_stay_distinct_where_case_matters | `tests/test_identity_paths.py` |
| pass | test_an_exact_name_is_kept_among_names_differing_only_in_case | `tests/test_identity_paths.py` |

**integration: tests/test_identity_paths.py: a parent that cannot be listed or examined keeps the spelling given**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_parent_that_cannot_be_listed_keeps_the_spelling_given | `tests/test_identity_paths.py` |
| pass | test_a_part_that_cannot_be_examined_keeps_it_and_the_rest_as_given | `tests/test_identity_paths.py` |
| pass | test_an_entry_that_cannot_be_examined_is_passed_over | `tests/test_identity_paths.py` |
| pass | test_a_link_that_cannot_be_read_leaves_the_path_as_given | `tests/test_identity_paths.py` |

**integration: tests/test_identity_paths.py: a session path and a query path spelled differently locate the same project**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_session_path_and_a_query_path_locate_the_same_project | `tests/test_identity_paths.py` |

**unit: tests/test_architecture.py: only the paths module of core/identity imports os**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_only_the_paths_module_of_core_identity_imports_os | `tests/test_architecture.py` |
| pass | test_examples_find_an_import_of_os | `tests/test_architecture.py` |
| pass | test_only_the_paths_module_of_core_identity_can_read_the_file_system | `tests/test_architecture.py` |
| pass | test_examples_find_file_system_access | `tests/test_architecture.py` |
| pass | test_examples_accept_the_pure_imports | `tests/test_architecture.py` |
| pass | test_an_own_record_has_exactly_the_contracts_fields | `tests/test_activity.py` |
| pass | test_checkpoint_accepts_position_zero | `tests/test_checkpoints.py` |
| pass | test_a_missing_file_gives_every_default_and_writes_nothing | `tests/test_config.py` |
| pass | test_cache_key_changes_with_fingerprint_and_text | `tests/test_embedding_cache.py` |
| pass | test_entry_kind_and_status_values_equal_the_contract | `tests/test_entries.py` |
| pass | test_failure_kind_values_equal_contract_and_failure_reads_as_message | `tests/test_failures.py` |
| pass | test_outcomes_are_the_agreed_ones | `tests/test_identity_definitions.py` |
| pass | test_a_nested_path_lists_no_sibling_or_child | `tests/test_identity_modules.py` |
| pass | test_the_invariants_hold_through_mixed_sequences | `tests/test_identity_rules.py` |
| pass | test_import | `tests/test_import.py` |
| pass | test_locations_are_under_the_home_and_temporary_folders | `tests/test_locations.py` |
| pass | test_a_file_is_named_by_process_date_and_process_id | `tests/test_log_files.py` |
| pass | test_registration_and_project_keep_valid_values | `tests/test_projects.py` |
| pass | test_key_with_the_parts_its_reach_needs_is_accepted | `tests/test_scopes.py` |
| pass | test_declared_defaults_match_the_design | `tests/test_settings.py` |
| pass | test_each_check_returns_an_accepted_value_unchanged | `tests/test_validation.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_activity.py` | 0 | 0 | 2.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_architecture.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_checkpoints.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_config.py` | 0 | 0 | 0.9 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_embedding_cache.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_entries.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_failures.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_definitions.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_modules.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_paths.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_rules.py` | 0 | 0 | 1 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_import.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_locations.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_log_files.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_projects.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_scopes.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_settings.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_validation.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
