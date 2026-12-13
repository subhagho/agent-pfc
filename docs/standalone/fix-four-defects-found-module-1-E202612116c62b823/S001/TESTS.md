<!-- insrc:artifact TESTS-6c62b823426eff6e-s1 -->

# Tests: 6c62b823426eff6e s1

What the build validation gate ran for each Task of this Story, and what each test case did. The gate runs the tests itself; a result here is never a builder's statement unless it says so. `not found` means no test of that title ran in that file.

**Totals:** 54 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

## t1

Run at 2026-12-12T05:09:55.413Z on commit `f325a93`. Tests check: **passed**. 3 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_validation.py: judged by its exit code alone: its test cases are not checked individually

**unit: require_identifier refuses colon, reserved names, trailing dot or space, leading space and direction-control characters, and still accepts ordinary ids**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_require_identifier_refuses_what_is_not_one_name_everywhere | `tests/test_validation.py` |
| pass | test_require_identifier_returns_a_plain_name_unchanged | `tests/test_validation.py` |
| pass | test_the_error_of_require_identifier_does_not_repeat_the_value | `tests/test_validation.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_validation.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |

## t2

Run at 2026-12-12T05:11:20.139Z on commit `6a3487b`. Tests check: **passed**. 4 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_contract_requests.py: judged by its exit code alone: its test cases are not checked individually

**unit: A query with a reserved-name path is accepted and the module lookup leaves the name out**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_query_with_a_reserved_name_path_is_accepted_and_the_lookup_skips_it | `tests/test_contract_requests.py` |
| pass | test_the_lookup_of_a_query_with_a_reserved_name_lists_the_other_modules | `tests/test_contract_requests.py` |
| pass | test_a_query_path_that_is_not_a_relative_path_is_still_refused | `tests/test_contract_requests.py` |
| pass | test_a_module_scope_for_a_folder_with_a_reserved_name_is_still_refused | `tests/test_contract_requests.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_contract_requests.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |

## t3

Run at 2026-12-12T05:12:41.560Z on commit `00d92ad`. Tests check: **passed**. 4 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_checkpoints.py: judged by its exit code alone: its test cases are not checked individually; tests/test_contract_requests.py: judged by its exit code alone: its test cases are not checked individually; tests/test_storage_definitions.py: judged by its exit code alone: its test cases are not checked individually

**unit: A backward checkpoint of the same file is accepted by UpdateRequest and Change**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_backward_checkpoint_of_the_same_file_is_accepted_by_an_update | `tests/test_contract_requests.py` |
| pass | test_an_update_still_refuses_a_checkpoint_of_another_session | `tests/test_contract_requests.py` |
| pass | test_a_backward_checkpoint_of_the_same_file_is_accepted_by_a_change | `tests/test_storage_definitions.py` |
| pass | test_a_checkpoint_no_longer_compares_positions | `tests/test_checkpoints.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_checkpoints.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_contract_requests.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_storage_definitions.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |

## t4

Run at 2026-12-12T05:15:15.001Z on commit `8c5458a`. Tests check: **passed**. 43 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_activity.py: judged by its exit code alone: its test cases are not checked individually; tests/test_architecture.py: judged by its exit code alone: its test cases are not checked individually; tests/test_checkpoints.py: judged by its exit code alone: its test cases are not checked individually; tests/test_client.py: judged by its exit code alone: its test cases are not checked individually; tests/test_client_httpx.py: judged by its exit code alone: its test cases are not checked individually; tests/test_client_parts.py: judged by its exit code alone: its test cases are not checked individually; tests/test_config.py: judged by its exit code alone: its test cases are not checked individually; tests/test_contract_error.py: judged by its exit code alone: its test cases are not checked individually; tests/test_contract_failures.py: judged by its exit code alone: its test cases are not checked individually; tests/test_contract_requests.py: judged by its exit code alone: its test cases are not checked individually; tests/test_contract_version.py: judged by its exit code alone: its test cases are not checked individually; tests/test_contract_wire.py: judged by its exit code alone: its test cases are not checked individually; tests/test_dependencies.py: judged by its exit code alone: its test cases are not checked individually; tests/test_embedding.py: judged by its exit code alone: its test cases are not checked individually; tests/test_embedding_cache.py: judged by its exit code alone: its test cases are not checked individually; tests/test_entries.py: judged by its exit code alone: its test cases are not checked individually; tests/test_extraction_definitions.py: judged by its exit code alone: its test cases are not checked individually; tests/test_failures.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identifier_sites.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_definitions.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_modules.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_paths.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_rules.py: judged by its exit code alone: its test cases are not checked individually; tests/test_import.py: judged by its exit code alone: its test cases are not checked individually; tests/test_locations.py: judged by its exit code alone: its test cases are not checked individually; tests/test_log_files.py: judged by its exit code alone: its test cases are not checked individually; tests/test_model_interfaces.py: judged by its exit code alone: its test cases are not checked individually; tests/test_models_fetcher.py: judged by its exit code alone: its test cases are not checked individually; tests/test_models_manifest.py: judged by its exit code alone: its test cases are not checked individually; tests/test_models_store.py: judged by its exit code alone: its test cases are not checked individually; tests/test_projects.py: judged by its exit code alone: its test cases are not checked individually; tests/test_runtime_context.py: judged by its exit code alone: its test cases are not checked individually; tests/test_runtime_embedder.py: judged by its exit code alone: its test cases are not checked individually; tests/test_runtime_factory.py: judged by its exit code alone: its test cases are not checked individually; tests/test_runtime_inference.py: judged by its exit code alone: its test cases are not checked individually; tests/test_scopes.py: judged by its exit code alone: its test cases are not checked individually; tests/test_settings.py: judged by its exit code alone: its test cases are not checked individually; tests/test_storage_definitions.py: judged by its exit code alone: its test cases are not checked individually; tests/test_storage_interfaces.py: judged by its exit code alone: its test cases are not checked individually; tests/test_validation.py: judged by its exit code alone: its test cases are not checked individually

**unit: A StoredVector stays read-only after copy.deepcopy and a pickle round trip**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_stored_vector_stays_read_only_after_copy_deepcopy_and_pickle | `tests/test_storage_definitions.py` |
| pass | test_a_copy_of_a_stored_vector_owns_its_values | `tests/test_storage_definitions.py` |
| pass | test_a_stored_vector_that_does_not_fit_is_still_refused_after_rebuilding | `tests/test_storage_definitions.py` |

**integration: tests/: the whole test suite passes**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_an_own_record_has_exactly_the_contracts_fields | `tests/test_activity.py` |
| pass | test_real_source_tree_follows_table_and_has_no_module_cycle | `tests/test_architecture.py` |
| pass | test_checkpoint_accepts_position_zero | `tests/test_checkpoints.py` |
| pass | test_every_operation_sends_its_request_to_its_path_and_returns_its_answer | `tests/test_client.py` |
| pass | test_pyproject_toml_and_uv_lock_both_name_httpx | `tests/test_client_httpx.py` |
| pass | test_transport_answer_refuses_a_bad_status | `tests/test_client_parts.py` |
| pass | test_a_missing_file_gives_every_default_and_writes_nothing | `tests/test_config.py` |
| pass | test_error_answer_rejects_a_bad_version_a_bad_kind_and_a_blank_message | `tests/test_contract_error.py` |
| pass | test_failure_for_status_keeps_a_named_kind_and_maps_the_rest | `tests/test_contract_failures.py` |
| pass | test_register_remove_and_overwrite_requests_carry_the_path_and_repo_id | `tests/test_contract_requests.py` |
| pass | test_different_majors_are_incompatible_whichever_side_is_newer | `tests/test_contract_version.py` |
| pass | test_every_registry_message_encodes_and_decodes_to_an_equal_value | `tests/test_contract_wire.py` |
| pass | test_pyproject_declares_llama_cpp_python_as_a_required_dependency | `tests/test_dependencies.py` |
| pass | test_identity_is_valid_with_and_without_digest_and_quantization | `tests/test_embedding.py` |
| pass | test_cache_key_changes_with_fingerprint_and_text | `tests/test_embedding_cache.py` |
| pass | test_entry_kind_and_status_values_equal_the_contract | `tests/test_entries.py` |
| pass | test_valid_messages_contexts_candidates_and_comparisons_are_accepted | `tests/test_extraction_definitions.py` |
| pass | test_failure_kind_values_equal_contract_and_failure_reads_as_message | `tests/test_failures.py` |
| pass | test_an_id_that_could_become_a_path_is_refused | `tests/test_identifier_sites.py` |
| pass | test_outcomes_are_the_agreed_ones | `tests/test_identity_definitions.py` |
| pass | test_parents_and_the_path_itself_are_listed_shallowest_first | `tests/test_identity_modules.py` |
| pass | test_a_stored_spelling_is_returned_unchanged | `tests/test_identity_paths.py` |
| pass | test_an_unmatched_registration_creates_a_project | `tests/test_identity_rules.py` |
| pass | test_import | `tests/test_import.py` |
| pass | test_locations_are_under_the_home_and_temporary_folders | `tests/test_locations.py` |
| pass | test_a_file_is_named_by_process_date_and_process_id | `tests/test_log_files.py` |
| pass | test_fakes_are_accepted_as_the_four_model_protocols_and_work | `tests/test_model_interfaces.py` |
| pass | test_only_the_url_of_the_pinned_revision_is_requested_without_credentials | `tests/test_models_fetcher.py` |
| pass | test_a_valid_manifest_entry_is_accepted_and_frozen | `tests/test_models_manifest.py` |
| pass | test_an_external_or_unlisted_choice_is_refused_before_any_request | `tests/test_models_store.py` |
| pass | test_registration_and_project_keep_valid_values | `tests/test_projects.py` |
| pass | test_the_trained_context_is_read_from_the_architectures_key | `tests/test_runtime_context.py` |
| pass | test_llama_embedder_returns_one_unit_row_per_text_in_order | `tests/test_runtime_embedder.py` |
| pass | test_an_external_inference_choice_is_refused_naming_it_before_the_store_is_called | `tests/test_runtime_factory.py` |
| pass | test_llama_inference_model_returns_the_parsed_object_under_the_answer_shape | `tests/test_runtime_inference.py` |
| pass | test_key_with_the_parts_its_reach_needs_is_accepted | `tests/test_scopes.py` |
| pass | test_declared_defaults_match_the_design | `tests/test_settings.py` |
| pass | test_a_stored_vector_accepts_a_vector_that_fits_its_identity | `tests/test_storage_definitions.py` |
| pass | test_fakes_are_accepted_as_the_two_storage_protocols_and_work | `tests/test_storage_interfaces.py` |
| pass | test_each_check_returns_an_accepted_value_unchanged | `tests/test_validation.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_activity.py` | 0 | 0 | 0.9 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_architecture.py` | 0 | 0 | 1.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_checkpoints.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_client.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_client_httpx.py` | 0 | 0 | 16.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_client_parts.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_config.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_contract_error.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_contract_failures.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_contract_requests.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_contract_version.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_contract_wire.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_dependencies.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_embedding.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_embedding_cache.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_entries.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_extraction_definitions.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_failures.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identifier_sites.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_definitions.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_modules.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_paths.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_rules.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_import.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_locations.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_log_files.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_model_interfaces.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_models_fetcher.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_models_manifest.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_models_store.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_projects.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_runtime_context.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_runtime_embedder.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_runtime_factory.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_runtime_inference.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_scopes.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_settings.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_storage_definitions.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_storage_interfaces.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_validation.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
