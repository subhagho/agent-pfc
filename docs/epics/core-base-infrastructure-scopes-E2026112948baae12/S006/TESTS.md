<!-- insrc:artifact TESTS-48baae126251975e-s6 -->

# Tests: 48baae126251975e s6

What the build validation gate ran for each Task of this Story, and what each test case did. The gate runs the tests itself; a result here is never a builder's statement unless it says so. `not found` means no test of that title ran in that file.

**Totals:** 32 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

## t1

Run at 2026-11-30T18:50:20.055Z on commit `2d45ac3`. Tests check: **passed**. 32 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_activity.py: judged by its exit code alone: its test cases are not checked individually; tests/test_architecture.py: judged by its exit code alone: its test cases are not checked individually; tests/test_checkpoints.py: judged by its exit code alone: its test cases are not checked individually; tests/test_config.py: judged by its exit code alone: its test cases are not checked individually; tests/test_embedding_cache.py: judged by its exit code alone: its test cases are not checked individually; tests/test_entries.py: judged by its exit code alone: its test cases are not checked individually; tests/test_failures.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_definitions.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_modules.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_paths.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_rules.py: judged by its exit code alone: its test cases are not checked individually; tests/test_import.py: judged by its exit code alone: its test cases are not checked individually; tests/test_locations.py: judged by its exit code alone: its test cases are not checked individually; tests/test_log_files.py: judged by its exit code alone: its test cases are not checked individually; tests/test_projects.py: judged by its exit code alone: its test cases are not checked individually; tests/test_scopes.py: judged by its exit code alone: its test cases are not checked individually; tests/test_settings.py: judged by its exit code alone: its test cases are not checked individually; tests/test_validation.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_settings.py: local and external model choices, a missing or surplus file, unsafe local names, wrong types and the history flag**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_local_and_an_external_model_choice_keep_their_values | `tests/test_settings.py` |
| pass | test_model_modes_are_the_contracts | `tests/test_settings.py` |
| pass | test_a_wrong_model_choice_is_rejected_naming_the_field_and_no_value | `tests/test_settings.py` |
| pass | test_history_may_be_allowed_with_either_kind_of_model | `tests/test_settings.py` |
| pass | test_a_wrong_setting_is_rejected_naming_it | `tests/test_settings.py` |
| pass | test_field_names_match_the_contract | `tests/test_settings.py` |

**integration: tests/test_config.py: no model settings give the local defaults and no history**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_no_model_settings_give_the_local_defaults_and_no_history | `tests/test_config.py` |
| pass | test_a_missing_file_gives_every_default_and_writes_nothing | `tests/test_config.py` |

**integration: tests/test_config.py: external inference leaves embedding at its default**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_external_inference_leaves_embedding_at_its_default | `tests/test_config.py` |

**integration: tests/test_config.py: setting only embedding leaves inference unaffected**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_setting_only_embedding_leaves_inference_unaffected | `tests/test_config.py` |

**integration: tests/test_config.py: sending history is reported when allowed, alone or with a choice**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_sending_history_is_reported_as_set_alone_or_with_a_choice | `tests/test_config.py` |
| pass | test_every_setting_in_the_file_is_returned | `tests/test_config.py` |

**integration: tests/test_config.py: bad, partial and misplaced model settings are refused naming the setting and no value**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_bad_model_setting_is_refused_naming_it_and_no_value | `tests/test_config.py` |
| pass | test_a_partial_model_choice_is_refused_naming_the_missing_setting | `tests/test_config.py` |
| pass | test_a_misplaced_or_old_model_setting_is_refused_as_unknown | `tests/test_config.py` |

**integration: tests/test_config.py: the earlier extraction table is refused as unknown**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_the_earlier_extraction_table_is_refused_as_unknown | `tests/test_config.py` |

**unit: tests/test_architecture.py: the import table and no-cycle test**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_real_source_tree_follows_table_and_has_no_module_cycle | `tests/test_architecture.py` |
| pass | test_an_own_record_has_exactly_the_contracts_fields | `tests/test_activity.py` |
| pass | test_checkpoint_accepts_position_zero | `tests/test_checkpoints.py` |
| pass | test_cache_key_changes_with_fingerprint_and_text | `tests/test_embedding_cache.py` |
| pass | test_entry_kind_and_status_values_equal_the_contract | `tests/test_entries.py` |
| pass | test_failure_kind_values_equal_contract_and_failure_reads_as_message | `tests/test_failures.py` |
| pass | test_outcomes_are_the_agreed_ones | `tests/test_identity_definitions.py` |
| pass | test_parents_and_the_path_itself_are_listed_shallowest_first | `tests/test_identity_modules.py` |
| pass | test_a_stored_spelling_is_returned_unchanged | `tests/test_identity_paths.py` |
| pass | test_an_unmatched_registration_creates_a_project | `tests/test_identity_rules.py` |
| pass | test_import | `tests/test_import.py` |
| pass | test_locations_are_under_the_home_and_temporary_folders | `tests/test_locations.py` |
| pass | test_a_file_is_named_by_process_date_and_process_id | `tests/test_log_files.py` |
| pass | test_registration_and_project_keep_valid_values | `tests/test_projects.py` |
| pass | test_key_with_the_parts_its_reach_needs_is_accepted | `tests/test_scopes.py` |
| pass | test_each_check_returns_an_accepted_value_unchanged | `tests/test_validation.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_activity.py` | 0 | 0 | 0.9 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_architecture.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_checkpoints.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_config.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_embedding_cache.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_entries.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_failures.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_definitions.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_modules.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_paths.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_rules.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_import.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_locations.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_log_files.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_projects.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_scopes.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_settings.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_validation.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
