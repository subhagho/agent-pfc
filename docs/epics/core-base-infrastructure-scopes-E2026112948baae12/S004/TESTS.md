<!-- insrc:artifact TESTS-48baae126251975e-s4 -->

# Tests: 48baae126251975e s4

What the build validation gate ran for each Task of this Story, and what each test case did. The gate runs the tests itself; a result here is never a builder's statement unless it says so. `not found` means no test of that title ran in that file.

**Totals:** 57 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

## t1

Run at 2026-12-02T09:32:40.362Z on commit `0861878`. Tests check: **passed**. 6 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_contract_failures.py: judged by its exit code alone: its test cases are not checked individually; tests/test_contract_version.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_contract_version.py: versions with different majors are incompatible whichever side is newer**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_different_majors_are_incompatible_whichever_side_is_newer | `tests/test_contract_version.py` |

**unit: tests/test_contract_version.py: a lower minor on the sender is compatible and a higher one is not, and the failure names both versions**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_lower_sender_minor_is_compatible_and_a_higher_one_is_not | `tests/test_contract_version.py` |

**unit: tests/test_contract_failures.py: failure_for_status keeps a named shared kind such as unknown_project and maps anything else to request_failed**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_failure_for_status_keeps_a_named_kind_and_maps_the_rest | `tests/test_contract_failures.py` |

**unit: tests/test_contract_failures.py: failure_for_status never raises for any status or message**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_failure_for_status_never_raises | `tests/test_contract_failures.py` |
| pass | test_failure_for_status_survives_a_status_too_long_to_print | `tests/test_contract_failures.py` |
| pass | test_failure_for_status_survives_values_whose_methods_raise | `tests/test_contract_failures.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_contract_failures.py` | 0 | 0 | 1.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_contract_version.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |

## t2

Run at 2026-12-02T09:41:55.904Z on commit `2c37c86`. Tests check: **passed**. 3 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_contract_requests.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_contract_requests.py: register, remove and overwrite requests carry the path and repository ID unchanged**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_register_remove_and_overwrite_requests_carry_the_path_and_repo_id | `tests/test_contract_requests.py` |

**unit: tests/test_contract_requests.py: the register, remove and overwrite answers carry the outcome, the project, the earlier project and the deleted project, and refuse an answer with both earlier and deleted**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_registry_answers_carry_the_outcome_and_refuse_earlier_with_deleted | `tests/test_contract_requests.py` |

**unit: tests/test_contract_requests.py: an overwrite request without a repository ID is refused as invalid_input**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_an_overwrite_request_without_a_repo_id_is_refused_as_invalid_input | `tests/test_contract_requests.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_contract_requests.py` | 0 | 0 | 1.5 s | judged by its exit code alone: its test cases are not checked individually |

## t3

Run at 2026-12-02T09:43:50.730Z on commit `2e39f1a`. Tests check: **passed**. 5 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_contract_requests.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_contract_requests.py: a query with a project, phrases and no paths is accepted and asks only for global and project entries**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_query_with_no_paths_asks_only_for_global_and_project_entries | `tests/test_contract_requests.py` |

**unit: tests/test_contract_requests.py: a query with no phrases or a blank phrase is refused**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_query_with_no_phrases_or_a_blank_phrase_is_refused | `tests/test_contract_requests.py` |
| pass | test_a_blank_phrase_or_entity_is_refused | `tests/test_contract_requests.py` |

**unit: tests/test_contract_requests.py: a query answer with an entry under two phrases or a retired entry is refused, and a phrase with no matches gives an empty list**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_query_answer_refuses_repeats_and_retired_entries_and_allows_no_match | `tests/test_contract_requests.py` |
| pass | test_names_duplicate_check_and_checkpoint_values_carry_what_they_hold | `tests/test_contract_requests.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_contract_requests.py` | 0 | 0 | 1.2 s | judged by its exit code alone: its test cases are not checked individually |

## t4

Run at 2026-12-02T10:09:35.185Z on commit `0c16c25`. Tests check: **passed**. 4 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_contract_requests.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_contract_requests.py: an update answer of unchanged carries no added or retired ids**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_an_unchanged_or_out_of_sequence_answer_carries_no_ids | `tests/test_contract_requests.py` |

**unit: tests/test_contract_requests.py: an update answer of out_of_sequence carries the stored checkpoint and no ids**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_an_out_of_sequence_answer_carries_the_stored_checkpoint_and_no_ids | `tests/test_contract_requests.py` |

**unit: tests/test_contract_requests.py: an update request refuses a retirement of a module or personal entry, an addition for another project and a repeated id**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_an_update_request_refuses_what_the_contract_forbids | `tests/test_contract_requests.py` |

**unit: tests/test_contract_requests.py: a new entry carries the extraction model and a new addition holds one entry and its related terms as text, without repeats**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_new_entry_carries_the_extraction_model_and_an_addition_its_terms | `tests/test_contract_requests.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_contract_requests.py` | 0 | 0 | 0.9 s | judged by its exit code alone: its test cases are not checked individually |

## t5

Run at 2026-12-02T10:11:44.497Z on commit `18354e2`. Tests check: **passed**. 4 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_contract_wire.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_contract_wire.py: every registry request and answer encodes and decodes back to an equal value**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_every_registry_message_encodes_and_decodes_to_an_equal_value | `tests/test_contract_wire.py` |

**unit: tests/test_contract_wire.py: decoding data of the wrong form is refused as invalid_input**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_decoding_data_of_the_wrong_form_is_refused_as_invalid_input | `tests/test_contract_wire.py` |

**unit: tests/test_contract_wire.py: decoding a message of an incompatible version raises incompatible_version**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_an_incompatible_version_raises_incompatible_version | `tests/test_contract_wire.py` |

**unit: tests/test_contract_wire.py: every operation has exactly one path and no two share one**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_every_operation_has_exactly_one_path_and_no_two_share_one | `tests/test_contract_wire.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_contract_wire.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |

## t6

Run at 2026-12-02T10:13:41.916Z on commit `c06ce23`. Tests check: **passed**. 2 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_contract_wire.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_contract_wire.py: every query, names, duplicate-check and checkpoint request and answer encodes and decodes back to an equal value**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_every_query_names_duplicate_and_checkpoint_message_round_trips | `tests/test_contract_wire.py` |

**unit: tests/test_contract_wire.py: query data with a blank phrase or an unknown field is refused as invalid_input**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_query_data_with_a_blank_phrase_or_an_unknown_field_is_refused | `tests/test_contract_wire.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_contract_wire.py` | 0 | 0 | 0.9 s | judged by its exit code alone: its test cases are not checked individually |

## t7

Run at 2026-12-02T10:14:52.908Z on commit `cdbdb73`. Tests check: **passed**. 2 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_contract_wire.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_contract_wire.py: the update request and answer encode and decode back to an equal value, with related terms and a first checkpoint of none**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_the_update_request_and_answer_round_trip | `tests/test_contract_wire.py` |

**unit: tests/test_contract_wire.py: update data of the wrong form is refused as invalid_input**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_update_data_of_the_wrong_form_is_refused_as_invalid_input | `tests/test_contract_wire.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_contract_wire.py` | 0 | 0 | 0.9 s | judged by its exit code alone: its test cases are not checked individually |

## t8

Run at 2026-12-02T10:45:24.859Z on commit `752c280`. Tests check: **passed**. 31 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_activity.py: judged by its exit code alone: its test cases are not checked individually; tests/test_architecture.py: judged by its exit code alone: its test cases are not checked individually; tests/test_checkpoints.py: judged by its exit code alone: its test cases are not checked individually; tests/test_config.py: judged by its exit code alone: its test cases are not checked individually; tests/test_contract_failures.py: judged by its exit code alone: its test cases are not checked individually; tests/test_contract_requests.py: judged by its exit code alone: its test cases are not checked individually; tests/test_contract_version.py: judged by its exit code alone: its test cases are not checked individually; tests/test_contract_wire.py: judged by its exit code alone: its test cases are not checked individually; tests/test_embedding.py: judged by its exit code alone: its test cases are not checked individually; tests/test_embedding_cache.py: judged by its exit code alone: its test cases are not checked individually; tests/test_entries.py: judged by its exit code alone: its test cases are not checked individually; tests/test_extraction_definitions.py: judged by its exit code alone: its test cases are not checked individually; tests/test_failures.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_definitions.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_modules.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_paths.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_rules.py: judged by its exit code alone: its test cases are not checked individually; tests/test_import.py: judged by its exit code alone: its test cases are not checked individually; tests/test_locations.py: judged by its exit code alone: its test cases are not checked individually; tests/test_log_files.py: judged by its exit code alone: its test cases are not checked individually; tests/test_model_interfaces.py: judged by its exit code alone: its test cases are not checked individually; tests/test_projects.py: judged by its exit code alone: its test cases are not checked individually; tests/test_scopes.py: judged by its exit code alone: its test cases are not checked individually; tests/test_settings.py: judged by its exit code alone: its test cases are not checked individually; tests/test_storage_definitions.py: judged by its exit code alone: its test cases are not checked individually; tests/test_storage_interfaces.py: judged by its exit code alone: its test cases are not checked individually; tests/test_validation.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_architecture.py: the contract modules import only core.utils and no HTTP, file or backend library**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_the_contract_modules_import_only_core_utils_no_http_file_or_backend | `tests/test_architecture.py` |
| pass | test_examples_find_an_http_file_process_or_backend_use_in_a_contract | `tests/test_architecture.py` |
| pass | test_examples_accept_what_a_contract_module_may_import | `tests/test_architecture.py` |

**unit: tests/test_architecture.py: the whole suite of the earlier stories still passes with the contract modules in core/common**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_the_earlier_stories_suite_still_passes_with_the_contract_modules | `tests/test_architecture.py` |
| pass | test_an_own_record_has_exactly_the_contracts_fields | `tests/test_activity.py` |
| pass | test_checkpoint_accepts_position_zero | `tests/test_checkpoints.py` |
| pass | test_a_missing_file_gives_every_default_and_writes_nothing | `tests/test_config.py` |
| pass | test_failure_for_status_keeps_a_named_kind_and_maps_the_rest | `tests/test_contract_failures.py` |
| pass | test_register_remove_and_overwrite_requests_carry_the_path_and_repo_id | `tests/test_contract_requests.py` |
| pass | test_a_version_number_is_bounded_so_a_hostile_one_cannot_break_a_message | `tests/test_contract_version.py` |
| pass | test_a_message_that_changed_after_it_was_built_is_not_encoded | `tests/test_contract_wire.py` |
| pass | test_a_hostile_version_number_is_refused_not_a_crash | `tests/test_contract_wire.py` |
| pass | test_identity_is_valid_with_and_without_digest_and_quantization | `tests/test_embedding.py` |
| pass | test_cache_key_changes_with_fingerprint_and_text | `tests/test_embedding_cache.py` |
| pass | test_entry_kind_and_status_values_equal_the_contract | `tests/test_entries.py` |
| pass | test_valid_messages_contexts_candidates_and_comparisons_are_accepted | `tests/test_extraction_definitions.py` |
| pass | test_failure_kind_values_equal_contract_and_failure_reads_as_message | `tests/test_failures.py` |
| pass | test_outcomes_are_the_agreed_ones | `tests/test_identity_definitions.py` |
| pass | test_parents_and_the_path_itself_are_listed_shallowest_first | `tests/test_identity_modules.py` |
| pass | test_a_stored_spelling_is_returned_unchanged | `tests/test_identity_paths.py` |
| pass | test_an_unmatched_registration_creates_a_project | `tests/test_identity_rules.py` |
| pass | test_import | `tests/test_import.py` |
| pass | test_locations_are_under_the_home_and_temporary_folders | `tests/test_locations.py` |
| pass | test_a_file_is_named_by_process_date_and_process_id | `tests/test_log_files.py` |
| pass | test_fakes_are_accepted_as_the_four_model_protocols_and_work | `tests/test_model_interfaces.py` |
| pass | test_registration_and_project_keep_valid_values | `tests/test_projects.py` |
| pass | test_key_with_the_parts_its_reach_needs_is_accepted | `tests/test_scopes.py` |
| pass | test_declared_defaults_match_the_design | `tests/test_settings.py` |
| pass | test_a_stored_vector_accepts_a_vector_that_fits_its_identity | `tests/test_storage_definitions.py` |
| pass | test_fakes_are_accepted_as_the_two_storage_protocols_and_work | `tests/test_storage_interfaces.py` |
| pass | test_each_check_returns_an_accepted_value_unchanged | `tests/test_validation.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_activity.py` | 0 | 0 | 1.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_architecture.py` | 0 | 0 | 0.9 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_checkpoints.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_config.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_contract_failures.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_contract_requests.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_contract_version.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_contract_wire.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_embedding.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_embedding_cache.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_entries.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_extraction_definitions.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_failures.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_definitions.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_modules.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_paths.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_rules.py` | 0 | 0 | 0.9 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_import.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_locations.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_log_files.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_model_interfaces.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_projects.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_scopes.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_settings.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_storage_definitions.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_storage_interfaces.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_validation.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
