<!-- insrc:artifact TESTS-0c58cf30008b04b8-s1 -->

# Tests: 0c58cf30008b04b8 s1

What the build validation gate ran for each Task of this Story, and what each test case did. The gate runs the tests itself; a result here is never a builder's statement unless it says so. `not found` means no test of that title ran in that file.

**Totals:** 75 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

## t1

Run at 2026-12-21T10:12:45.594Z on commit `7825d30`. Tests check: **passed**. 8 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_users.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_users.py::test_user_id_keeps_text_as_detected_including_a_namespace**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_user_id_keeps_text_as_detected_including_a_namespace | `tests/test_users.py` |

**unit: tests/test_users.py::test_user_id_refuses_empty_non_text_and_control_characters_naming_user**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_user_id_refuses_empty_non_text_and_control_characters_naming_user | `tests/test_users.py` |

**unit: tests/test_users.py::test_user_ids_differing_only_in_case_are_equal_and_hash_alike**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_user_ids_differing_only_in_case_are_equal_and_hash_alike | `tests/test_users.py` |

**unit: tests/test_users.py::test_user_id_keeps_the_original_text_when_compared_in_lower_case**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_user_id_keeps_the_original_text_when_compared_in_lower_case | `tests/test_users.py` |

**unit: tests/test_users.py::test_user_link_user_is_the_external_user_when_linked_else_the_machine_user**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_user_link_user_is_the_external_user_when_linked_else_the_machine_user | `tests/test_users.py` |

**unit: tests/test_users.py::test_user_link_refuses_an_external_user_without_a_provider_and_the_reverse**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_user_link_refuses_an_external_user_without_a_provider_and_the_reverse | `tests/test_users.py` |

**unit: tests/test_users.py::test_a_provider_that_links_users_can_stand_in_for_the_default**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_provider_that_links_users_can_stand_in_for_the_default | `tests/test_users.py` |

**unit: tests/test_users.py::test_the_users_module_imports_only_core_utils_and_names_no_product**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_the_users_module_imports_only_core_utils_and_names_no_product | `tests/test_users.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_users.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |

## t2

Run at 2026-12-21T11:17:21.126Z on commit `e7d7f86`. Tests check: **passed**. 7 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_architecture.py: judged by its exit code alone: its test cases are not checked individually; tests/test_machine_user.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_machine_user.py::test_machine_user_provider_returns_the_system_user_as_detected_with_no_link**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_machine_user_provider_returns_the_system_user_as_detected_with_no_link | `tests/test_machine_user.py` |

**unit: tests/test_machine_user.py::test_machine_user_provider_keeps_a_domain_qualified_name**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_machine_user_provider_keeps_a_domain_qualified_name | `tests/test_machine_user.py` |
| pass | test_the_windows_account_is_asked_for_in_the_domain_name_form_in_two_calls | `tests/test_machine_user.py` |

**unit: tests/test_machine_user.py::test_machine_user_provider_gives_equal_ids_for_one_account_in_any_case**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_machine_user_provider_gives_equal_ids_for_one_account_in_any_case | `tests/test_machine_user.py` |

**unit: tests/test_machine_user.py::test_machine_user_provider_raises_unavailable_without_a_user_name**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_machine_user_provider_raises_unavailable_without_a_user_name | `tests/test_machine_user.py` |
| pass | test_a_windows_call_that_gives_no_name_is_an_error_not_a_guess | `tests/test_machine_user.py` |

**unit: tests/test_architecture.py::test_real_source_tree_follows_table_and_has_no_module_cycle**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_real_source_tree_follows_table_and_has_no_module_cycle | `tests/test_architecture.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_architecture.py` | 0 | 0 | 0.9 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_machine_user.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |

## t3

Run at 2026-12-21T10:52:41.505Z on commit `2686b9d`. Tests check: **passed**. 6 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_contract_requests.py: judged by its exit code alone: its test cases are not checked individually; tests/test_extraction_definitions.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identifier_sites.py: judged by its exit code alone: its test cases are not checked individually; tests/test_projects.py: judged by its exit code alone: its test cases are not checked individually; tests/test_scopes.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_scopes.py::test_scope_key_takes_a_user_id_and_refuses_a_plain_string**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_scope_key_takes_a_user_id_and_refuses_a_plain_string | `tests/test_scopes.py` |

**unit: tests/test_scopes.py::test_scope_key_is_personal_exactly_when_it_has_a_user**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_scope_key_is_personal_exactly_when_it_has_a_user | `tests/test_scopes.py` |

**unit: tests/test_projects.py::test_eligibility_returns_a_personal_entry_only_to_the_same_user_in_any_case**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_eligibility_returns_a_personal_entry_only_to_the_same_user_in_any_case | `tests/test_projects.py` |

**unit: tests/test_contract_requests.py::test_phrase_query_request_takes_a_user_id_and_refuses_a_plain_string**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_phrase_query_request_takes_a_user_id_and_refuses_a_plain_string | `tests/test_contract_requests.py` |

**unit: tests/test_extraction_definitions.py::test_scope_context_takes_a_user_id_and_refuses_a_plain_string**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_scope_context_takes_a_user_id_and_refuses_a_plain_string | `tests/test_extraction_definitions.py` |

**unit: tests/test_identifier_sites.py::test_every_user_site_refuses_a_plain_string_and_a_control_character**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_every_user_site_refuses_a_plain_string_and_a_control_character | `tests/test_identifier_sites.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_contract_requests.py` | 0 | 0 | 0.3 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_extraction_definitions.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identifier_sites.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_projects.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_scopes.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |

## t4

Run at 2026-12-21T10:57:35.397Z on commit `9e2cc1a`. Tests check: **passed**. 4 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_contract_wire.py: judged by its exit code alone: its test cases are not checked individually; tests/test_entries.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_entries.py::test_source_refuses_a_missing_or_plain_string_stated_by**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_source_refuses_a_missing_or_plain_string_stated_by | `tests/test_entries.py` |

**unit: tests/test_entries.py::test_an_entry_keeps_the_stated_by_of_each_of_its_sources**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_an_entry_keeps_the_stated_by_of_each_of_its_sources | `tests/test_entries.py` |

**unit: tests/test_contract_wire.py::test_an_update_keeps_stated_by_through_the_wire_codec**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_an_update_keeps_stated_by_through_the_wire_codec | `tests/test_contract_wire.py` |

**unit: tests/test_contract_wire.py::test_an_update_request_still_takes_only_global_or_project_entries_whoever_stated_them**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_an_update_request_still_takes_only_global_or_project_entries_whoever_stated_them | `tests/test_contract_wire.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_contract_wire.py` | 0 | 0 | 0.3 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_entries.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |

## t5

Run at 2026-12-21T11:18:45.193Z on commit `e7d7f86`. Tests check: **passed**. 50 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_activity.py: judged by its exit code alone: its test cases are not checked individually; tests/test_architecture.py: judged by its exit code alone: its test cases are not checked individually; tests/test_checkpoints.py: judged by its exit code alone: its test cases are not checked individually; tests/test_client.py: judged by its exit code alone: its test cases are not checked individually; tests/test_client_httpx.py: judged by its exit code alone: its test cases are not checked individually; tests/test_client_parts.py: judged by its exit code alone: its test cases are not checked individually; tests/test_config.py: judged by its exit code alone: its test cases are not checked individually; tests/test_contract_error.py: judged by its exit code alone: its test cases are not checked individually; tests/test_contract_failures.py: judged by its exit code alone: its test cases are not checked individually; tests/test_contract_requests.py: judged by its exit code alone: its test cases are not checked individually; tests/test_contract_version.py: judged by its exit code alone: its test cases are not checked individually; tests/test_contract_wire.py: judged by its exit code alone: its test cases are not checked individually; tests/test_dependencies.py: judged by its exit code alone: its test cases are not checked individually; tests/test_embedding.py: judged by its exit code alone: its test cases are not checked individually; tests/test_embedding_cache.py: judged by its exit code alone: its test cases are not checked individually; tests/test_entries.py: judged by its exit code alone: its test cases are not checked individually; tests/test_extraction_definitions.py: judged by its exit code alone: its test cases are not checked individually; tests/test_failures.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identifier_sites.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_definitions.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_modules.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_paths.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_rules.py: judged by its exit code alone: its test cases are not checked individually; tests/test_import.py: judged by its exit code alone: its test cases are not checked individually; tests/test_live_script.py: judged by its exit code alone: its test cases are not checked individually; tests/test_locations.py: judged by its exit code alone: its test cases are not checked individually; tests/test_log_files.py: judged by its exit code alone: its test cases are not checked individually; tests/test_machine_user.py: judged by its exit code alone: its test cases are not checked individually; tests/test_model_interfaces.py: judged by its exit code alone: its test cases are not checked individually; tests/test_models_fetcher.py: judged by its exit code alone: its test cases are not checked individually; tests/test_models_lock.py: judged by its exit code alone: its test cases are not checked individually; tests/test_models_manifest.py: judged by its exit code alone: its test cases are not checked individually; tests/test_models_packaging.py: judged by its exit code alone: its test cases are not checked individually; tests/test_models_resume.py: judged by its exit code alone: its test cases are not checked individually; tests/test_models_store.py: judged by its exit code alone: its test cases are not checked individually; tests/test_projects.py: judged by its exit code alone: its test cases are not checked individually; tests/test_relations.py: judged by its exit code alone: its test cases are not checked individually; tests/test_runtime_compute.py: judged by its exit code alone: its test cases are not checked individually; tests/test_runtime_context.py: judged by its exit code alone: its test cases are not checked individually; tests/test_runtime_embedder.py: judged by its exit code alone: its test cases are not checked individually; tests/test_runtime_factory.py: judged by its exit code alone: its test cases are not checked individually; tests/test_runtime_inference.py: judged by its exit code alone: its test cases are not checked individually; tests/test_runtime_library.py: judged by its exit code alone: its test cases are not checked individually; tests/test_scopes.py: judged by its exit code alone: its test cases are not checked individually; tests/test_settings.py: judged by its exit code alone: its test cases are not checked individually; tests/test_storage_definitions.py: judged by its exit code alone: its test cases are not checked individually; tests/test_storage_interfaces.py: judged by its exit code alone: its test cases are not checked individually; tests/test_users.py: judged by its exit code alone: its test cases are not checked individually; tests/test_validation.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_architecture.py::test_common_imports_only_utils**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_an_own_record_has_exactly_the_contracts_fields | `tests/test_activity.py` |
| pass | test_common_imports_only_utils | `tests/test_architecture.py` |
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
| pass | test_the_live_script_runs_without_the_resource_module | `tests/test_live_script.py` |
| pass | test_locations_are_under_the_home_and_temporary_folders | `tests/test_locations.py` |
| pass | test_a_file_is_named_by_process_date_and_process_id | `tests/test_log_files.py` |
| pass | test_machine_user_provider_returns_the_system_user_as_detected_with_no_link | `tests/test_machine_user.py` |
| pass | test_fakes_are_accepted_as_the_four_model_protocols_and_work | `tests/test_model_interfaces.py` |
| pass | test_only_the_url_of_the_pinned_revision_is_requested_without_credentials | `tests/test_models_fetcher.py` |
| pass | test_with_no_wait_a_held_lock_is_tried_once | `tests/test_models_lock.py` |
| pass | test_a_valid_manifest_entry_is_accepted_and_frozen | `tests/test_models_manifest.py` |
| pass | test_a_built_wheel_holds_manifest_toml_and_the_manifest_loads_from_it | `tests/test_models_packaging.py` |
| pass | test_a_download_killed_part_way_is_continued_by_the_next_run | `tests/test_models_resume.py` |
| pass | test_an_external_or_unlisted_choice_is_refused_before_any_request | `tests/test_models_store.py` |
| pass | test_registration_and_project_keep_valid_values | `tests/test_projects.py` |
| pass | test_build_word_puts_groups_in_top_eight_bits_and_types_in_lower_24 | `tests/test_relations.py` |
| pass | test_the_llama_cpp_options_for_threads_and_gpu_layers | `tests/test_runtime_compute.py` |
| pass | test_the_trained_context_is_read_from_the_architectures_key | `tests/test_runtime_context.py` |
| pass | test_llama_embedder_returns_one_unit_row_per_text_in_order | `tests/test_runtime_embedder.py` |
| pass | test_an_external_inference_choice_is_refused_naming_it_before_the_store_is_called | `tests/test_runtime_factory.py` |
| pass | test_llama_inference_model_returns_the_parsed_object_under_the_answer_shape | `tests/test_runtime_inference.py` |
| pass | test_the_calls_match_the_installed_llama_cpp | `tests/test_runtime_library.py` |
| pass | test_key_with_the_parts_its_reach_needs_is_accepted | `tests/test_scopes.py` |
| pass | test_declared_defaults_match_the_design | `tests/test_settings.py` |
| pass | test_a_stored_vector_accepts_a_vector_that_fits_its_identity | `tests/test_storage_definitions.py` |
| pass | test_fakes_are_accepted_as_the_two_storage_protocols_and_work | `tests/test_storage_interfaces.py` |
| pass | test_user_id_keeps_text_as_detected_including_a_namespace | `tests/test_users.py` |
| pass | test_each_check_returns_an_accepted_value_unchanged | `tests/test_validation.py` |

**unit: tests/test_architecture.py::test_no_module_of_the_core_imports_a_model_runtime_or_store_library**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_no_module_of_the_core_imports_a_model_runtime_or_store_library | `tests/test_architecture.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_activity.py` | 0 | 0 | 0.4 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_architecture.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_checkpoints.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_client.py` | 0 | 0 | 0.3 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_client_httpx.py` | 0 | 0 | 16 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_client_parts.py` | 0 | 0 | 0.3 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_config.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_contract_error.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_contract_failures.py` | 0 | 0 | 0.3 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_contract_requests.py` | 0 | 0 | 0.3 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_contract_version.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_contract_wire.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_dependencies.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_embedding.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_embedding_cache.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_entries.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_extraction_definitions.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_failures.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identifier_sites.py` | 0 | 0 | 0.3 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_definitions.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_modules.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_paths.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_rules.py` | 0 | 0 | 0.4 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_import.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_live_script.py` | 0 | 0 | 0.4 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_locations.py` | 0 | 0 | 0.3 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_log_files.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_machine_user.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_model_interfaces.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_models_fetcher.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_models_lock.py` | 0 | 0 | 0.3 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_models_manifest.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_models_packaging.py` | 0 | 0 | 0.4 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_models_resume.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_models_store.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_projects.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_relations.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_runtime_compute.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_runtime_context.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_runtime_embedder.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_runtime_factory.py` | 0 | 0 | 0.3 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_runtime_inference.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_runtime_library.py` | 0 | 0 | 0.4 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_scopes.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_settings.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_storage_definitions.py` | 0 | 0 | 0.3 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_storage_interfaces.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_users.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_validation.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
