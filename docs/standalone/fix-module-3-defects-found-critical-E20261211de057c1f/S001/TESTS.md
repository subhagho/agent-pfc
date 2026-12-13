<!-- insrc:artifact TESTS-de057c1fc695d768-s1 -->

# Tests: de057c1fc695d768 s1

What the build validation gate ran for each Task of this Story, and what each test case did. The gate runs the tests itself; a result here is never a builder's statement unless it says so. `not found` means no test of that title ran in that file.

**Totals:** 117 pass, 0 fail, 0 skipped, 0 not found; 1 reported by the builder and not run by the gate.

## t1

Run at 2026-12-12T18:30:01.431Z on commit `0c4657f`. Tests check: **passed**. 45 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_activity.py: judged by its exit code alone: its test cases are not checked individually; tests/test_architecture.py: judged by its exit code alone: its test cases are not checked individually; tests/test_checkpoints.py: judged by its exit code alone: its test cases are not checked individually; tests/test_client.py: judged by its exit code alone: its test cases are not checked individually; tests/test_client_httpx.py: judged by its exit code alone: its test cases are not checked individually; tests/test_client_parts.py: judged by its exit code alone: its test cases are not checked individually; tests/test_config.py: judged by its exit code alone: its test cases are not checked individually; tests/test_contract_error.py: judged by its exit code alone: its test cases are not checked individually; tests/test_contract_failures.py: judged by its exit code alone: its test cases are not checked individually; tests/test_contract_requests.py: judged by its exit code alone: its test cases are not checked individually; tests/test_contract_version.py: judged by its exit code alone: its test cases are not checked individually; tests/test_contract_wire.py: judged by its exit code alone: its test cases are not checked individually; tests/test_dependencies.py: judged by its exit code alone: its test cases are not checked individually; tests/test_embedding.py: judged by its exit code alone: its test cases are not checked individually; tests/test_embedding_cache.py: judged by its exit code alone: its test cases are not checked individually; tests/test_entries.py: judged by its exit code alone: its test cases are not checked individually; tests/test_extraction_definitions.py: judged by its exit code alone: its test cases are not checked individually; tests/test_failures.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identifier_sites.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_definitions.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_modules.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_paths.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_rules.py: judged by its exit code alone: its test cases are not checked individually; tests/test_import.py: judged by its exit code alone: its test cases are not checked individually; tests/test_locations.py: judged by its exit code alone: its test cases are not checked individually; tests/test_log_files.py: judged by its exit code alone: its test cases are not checked individually; tests/test_model_interfaces.py: judged by its exit code alone: its test cases are not checked individually; tests/test_models_fetcher.py: judged by its exit code alone: its test cases are not checked individually; tests/test_models_lock.py: judged by its exit code alone: its test cases are not checked individually; tests/test_models_manifest.py: judged by its exit code alone: its test cases are not checked individually; tests/test_models_packaging.py: judged by its exit code alone: its test cases are not checked individually; tests/test_models_resume.py: judged by its exit code alone: its test cases are not checked individually; tests/test_models_store.py: judged by its exit code alone: its test cases are not checked individually; tests/test_projects.py: judged by its exit code alone: its test cases are not checked individually; tests/test_runtime_context.py: judged by its exit code alone: its test cases are not checked individually; tests/test_runtime_embedder.py: judged by its exit code alone: its test cases are not checked individually; tests/test_runtime_factory.py: judged by its exit code alone: its test cases are not checked individually; tests/test_runtime_inference.py: judged by its exit code alone: its test cases are not checked individually; tests/test_scopes.py: judged by its exit code alone: its test cases are not checked individually; tests/test_settings.py: judged by its exit code alone: its test cases are not checked individually; tests/test_storage_definitions.py: judged by its exit code alone: its test cases are not checked individually; tests/test_storage_interfaces.py: judged by its exit code alone: its test cases are not checked individually; tests/test_validation.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_models_store.py: ensure returns the verified file and hashes it once**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_ensure_returns_the_verified_file_and_hashes_it_once | `tests/test_models_store.py` |

**unit: tests/test_models_store.py: a change after ensure gives a different identity**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_change_after_ensure_gives_a_different_identity | `tests/test_models_store.py` |
| pass | test_a_change_made_while_the_file_is_hashed_gives_a_different_identity | `tests/test_models_store.py` |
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
| pass | test_with_no_wait_a_held_lock_is_tried_once | `tests/test_models_lock.py` |
| pass | test_a_valid_manifest_entry_is_accepted_and_frozen | `tests/test_models_manifest.py` |
| pass | test_a_built_wheel_holds_manifest_toml_and_the_manifest_loads_from_it | `tests/test_models_packaging.py` |
| pass | test_a_download_killed_part_way_is_continued_by_the_next_run | `tests/test_models_resume.py` |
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
| `tests/test_activity.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_architecture.py` | 0 | 0 | 0.9 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_checkpoints.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_client.py` | 0 | 0 | 0.3 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_client_httpx.py` | 0 | 0 | 16.1 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_client_parts.py` | 0 | 0 | 0.3 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_config.py` | 0 | 0 | 0.3 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_contract_error.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_contract_failures.py` | 0 | 0 | 0.3 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_contract_requests.py` | 0 | 0 | 0.3 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_contract_version.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_contract_wire.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_dependencies.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_embedding.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_embedding_cache.py` | 0 | 0 | 0.4 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_entries.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_extraction_definitions.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_failures.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identifier_sites.py` | 0 | 0 | 0.3 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_definitions.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_modules.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_paths.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_rules.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_import.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_locations.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_log_files.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_model_interfaces.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_models_fetcher.py` | 0 | 0 | 0.9 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_models_lock.py` | 0 | 0 | 0.3 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_models_manifest.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_models_packaging.py` | 0 | 0 | 0.4 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_models_resume.py` | 0 | 0 | 0.4 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_models_store.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_projects.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_runtime_context.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_runtime_embedder.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_runtime_factory.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_runtime_inference.py` | 0 | 0 | 0.4 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_scopes.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_settings.py` | 0 | 0 | 0.4 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_storage_definitions.py` | 0 | 0 | 0.3 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_storage_interfaces.py` | 0 | 0 | 0.3 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_validation.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |

## t2

Run at 2026-12-12T15:11:46.069Z on commit `91b26af`. Tests check: **passed**. 5 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_runtime_embedder.py: judged by its exit code alone: its test cases are not checked individually; tests/test_runtime_inference.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_runtime_embedder.py: a file changed during the load is refused**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_file_changed_during_the_load_is_refused | `tests/test_runtime_embedder.py` |
| pass | test_load_turns_no_embedding_size_into_backend_failed | `tests/test_runtime_embedder.py` |

**unit: tests/test_runtime_embedder.py: the digest is the store's and the file is not read**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_the_digest_is_the_stores_and_the_file_is_not_read | `tests/test_runtime_embedder.py` |

**unit: tests/test_runtime_inference.py: a file changed during the load is refused**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_file_changed_during_the_load_is_refused | `tests/test_runtime_inference.py` |
| pass | test_a_model_refused_after_it_was_loaded_is_closed | `tests/test_runtime_inference.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_runtime_embedder.py` | 0 | 0 | 1 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_runtime_inference.py` | 0 | 0 | 0.9 s | judged by its exit code alone: its test cases are not checked individually |

## t3

Run at 2026-12-12T18:33:18.411Z on commit `c89ad22`. Tests check: **passed**. 7 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_config.py: judged by its exit code alone: its test cases are not checked individually; tests/test_settings.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_settings.py: compute settings**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_compute_settings | `tests/test_settings.py` |
| pass | test_a_bad_thread_count_is_refused_naming_it | `tests/test_settings.py` |
| pass | test_a_bad_gpu_layer_count_is_refused_naming_it | `tests/test_settings.py` |
| pass | test_settings_refuse_compute_settings_of_another_type | `tests/test_settings.py` |

**unit: tests/test_config.py: threads and gpu_layers of each model**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_threads_and_gpu_layers_of_each_model | `tests/test_config.py` |
| pass | test_a_bad_compute_setting_in_the_file_names_the_key_and_not_the_value | `tests/test_config.py` |
| pass | test_the_readme_describes_threads_and_gpu_layers | `tests/test_config.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_config.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_settings.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |

## t4

Run at 2026-12-13T05:02:16.030Z on commit `c89ad22`. Tests check: **passed**. 4 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_runtime_compute.py: judged by its exit code alone: its test cases are not checked individually; tests/test_runtime_embedder.py: judged by its exit code alone: its test cases are not checked individually; tests/test_runtime_factory.py: judged by its exit code alone: its test cases are not checked individually; tests/test_runtime_inference.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_runtime_compute.py: the llama.cpp options for threads and GPU layers**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_the_llama_cpp_options_for_threads_and_gpu_layers | `tests/test_runtime_compute.py` |

**unit: tests/test_runtime_embedder.py: the options passed to llama.cpp**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_the_options_passed_to_llama_cpp | `tests/test_runtime_embedder.py` |

**unit: tests/test_runtime_inference.py: the options passed to llama.cpp**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_the_options_passed_to_llama_cpp | `tests/test_runtime_inference.py` |

**unit: tests/test_runtime_factory.py: each loader gets its own compute settings**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_each_loader_gets_its_own_compute_settings | `tests/test_runtime_factory.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_runtime_compute.py` | 0 | 0 | 0.3 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_runtime_embedder.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_runtime_factory.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_runtime_inference.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |

## t5

Run at 2026-12-12T15:17:02.608Z on commit `fdc9f76`. Tests check: **passed**. 1 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_runtime_context.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_runtime_context.py: the probe is closed**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_the_probe_is_closed | `tests/test_runtime_context.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_runtime_context.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |

## t6

Run at 2026-12-12T15:18:24.503Z on commit `24c0a1f`. Tests check: **passed**. 3 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_runtime_inference.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_runtime_inference.py: a context overflow is invalid_input**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_context_overflow_is_invalid_input | `tests/test_runtime_inference.py` |
| pass | test_other_errors_and_an_answer_at_its_own_limit_stay_backend_failed | `tests/test_runtime_inference.py` |
| pass | test_a_whole_object_is_returned_however_the_model_stopped | `tests/test_runtime_inference.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_runtime_inference.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |

## t8

Run at 2026-12-12T18:32:52.768Z on commit `c89ad22`. Tests check: **passed**. 3 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_live_script.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_live_script.py: the live script runs without the resource module**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_the_live_script_runs_without_the_resource_module | `tests/test_live_script.py` |
| pass | test_the_live_script_measures_memory_where_it_can | `tests/test_live_script.py` |
| pass | test_mypy_reports_nothing_for_the_live_script_as_on_windows | `tests/test_live_script.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_live_script.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |

## t7

Run at 2026-12-12T15:55:19.880Z on commit `ccef55a`. Tests check: **passed**. 2 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_runtime_library.py: judged by its exit code alone: its test cases are not checked individually

**integration: tests/test_runtime_library.py: the calls match the installed llama_cpp**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_the_calls_match_the_installed_llama_cpp | `tests/test_runtime_library.py` |
| pass | test_an_argument_the_installed_library_does_not_name_is_found | `tests/test_runtime_library.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_runtime_library.py` | 0 | 0 | 0.4 s | judged by its exit code alone: its test cases are not checked individually |

## t9

Run at 2026-12-12T15:57:07.780Z on commit `ccef55a`. Tests check: **passed**. 47 pass, 0 fail, 0 skipped, 0 not found; 1 reported by the builder and not run by the gate.

tests/test_activity.py: judged by its exit code alone: its test cases are not checked individually; tests/test_architecture.py: judged by its exit code alone: its test cases are not checked individually; tests/test_checkpoints.py: judged by its exit code alone: its test cases are not checked individually; tests/test_client.py: judged by its exit code alone: its test cases are not checked individually; tests/test_client_httpx.py: judged by its exit code alone: its test cases are not checked individually; tests/test_client_parts.py: judged by its exit code alone: its test cases are not checked individually; tests/test_config.py: judged by its exit code alone: its test cases are not checked individually; tests/test_contract_error.py: judged by its exit code alone: its test cases are not checked individually; tests/test_contract_failures.py: judged by its exit code alone: its test cases are not checked individually; tests/test_contract_requests.py: judged by its exit code alone: its test cases are not checked individually; tests/test_contract_version.py: judged by its exit code alone: its test cases are not checked individually; tests/test_contract_wire.py: judged by its exit code alone: its test cases are not checked individually; tests/test_dependencies.py: judged by its exit code alone: its test cases are not checked individually; tests/test_embedding.py: judged by its exit code alone: its test cases are not checked individually; tests/test_embedding_cache.py: judged by its exit code alone: its test cases are not checked individually; tests/test_entries.py: judged by its exit code alone: its test cases are not checked individually; tests/test_extraction_definitions.py: judged by its exit code alone: its test cases are not checked individually; tests/test_failures.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identifier_sites.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_definitions.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_modules.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_paths.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_rules.py: judged by its exit code alone: its test cases are not checked individually; tests/test_import.py: judged by its exit code alone: its test cases are not checked individually; tests/test_live_script.py: judged by its exit code alone: its test cases are not checked individually; tests/test_locations.py: judged by its exit code alone: its test cases are not checked individually; tests/test_log_files.py: judged by its exit code alone: its test cases are not checked individually; tests/test_model_interfaces.py: judged by its exit code alone: its test cases are not checked individually; tests/test_models_fetcher.py: judged by its exit code alone: its test cases are not checked individually; tests/test_models_lock.py: judged by its exit code alone: its test cases are not checked individually; tests/test_models_manifest.py: judged by its exit code alone: its test cases are not checked individually; tests/test_models_packaging.py: judged by its exit code alone: its test cases are not checked individually; tests/test_models_resume.py: judged by its exit code alone: its test cases are not checked individually; tests/test_models_store.py: judged by its exit code alone: its test cases are not checked individually; tests/test_projects.py: judged by its exit code alone: its test cases are not checked individually; tests/test_runtime_compute.py: judged by its exit code alone: its test cases are not checked individually; tests/test_runtime_context.py: judged by its exit code alone: its test cases are not checked individually; tests/test_runtime_embedder.py: judged by its exit code alone: its test cases are not checked individually; tests/test_runtime_factory.py: judged by its exit code alone: its test cases are not checked individually; tests/test_runtime_inference.py: judged by its exit code alone: its test cases are not checked individually; tests/test_runtime_library.py: judged by its exit code alone: its test cases are not checked individually; tests/test_scopes.py: judged by its exit code alone: its test cases are not checked individually; tests/test_settings.py: judged by its exit code alone: its test cases are not checked individually; tests/test_storage_definitions.py: judged by its exit code alone: its test cases are not checked individually; tests/test_storage_interfaces.py: judged by its exit code alone: its test cases are not checked individually; tests/test_validation.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_live_script.py: the Qwen3 prefix record names the prefix**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_the_qwen3_prefix_record_names_the_prefix | `tests/test_live_script.py` |

**live: tests/live/check_models.py with the pinned models, on the GPU and with gpu_layers 0**

Reported by the builder, not run by the gate: **pass**. Evidence: Run by the builder on 2026-12-12 on an Apple M3 Pro with llama_cpp 0.3.38 and the pinned files: once on the GPU default and once with gpu_layers = 0 for both models; both runs ended 'all checks passed'. The similarity figures of both runs are in docs/qwen3-query-prefix.md.

**integration: the whole suite, mypy and the architecture test**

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
| pass | test_with_no_wait_a_held_lock_is_tried_once | `tests/test_models_lock.py` |
| pass | test_a_valid_manifest_entry_is_accepted_and_frozen | `tests/test_models_manifest.py` |
| pass | test_a_built_wheel_holds_manifest_toml_and_the_manifest_loads_from_it | `tests/test_models_packaging.py` |
| pass | test_a_download_killed_part_way_is_continued_by_the_next_run | `tests/test_models_resume.py` |
| pass | test_an_external_or_unlisted_choice_is_refused_before_any_request | `tests/test_models_store.py` |
| pass | test_registration_and_project_keep_valid_values | `tests/test_projects.py` |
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
| pass | test_each_check_returns_an_accepted_value_unchanged | `tests/test_validation.py` |
| pass | test_the_live_script_runs_without_the_resource_module | `tests/test_live_script.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_activity.py` | 0 | 0 | 0.4 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_architecture.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_checkpoints.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_client.py` | 0 | 0 | 0.3 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_client_httpx.py` | 0 | 0 | 16 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_client_parts.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_config.py` | 0 | 0 | 0.3 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_contract_error.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_contract_failures.py` | 0 | 0 | 0.3 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_contract_requests.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_contract_version.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_contract_wire.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_dependencies.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_embedding.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_embedding_cache.py` | 0 | 0 | 0.3 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_entries.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_extraction_definitions.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_failures.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identifier_sites.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_definitions.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_modules.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_paths.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_rules.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_import.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_live_script.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_locations.py` | 0 | 0 | 0.3 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_log_files.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_model_interfaces.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_models_fetcher.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_models_lock.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_models_manifest.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_models_packaging.py` | 0 | 0 | 0.4 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_models_resume.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_models_store.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_projects.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_runtime_compute.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_runtime_context.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_runtime_embedder.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_runtime_factory.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_runtime_inference.py` | 0 | 0 | 0.4 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_runtime_library.py` | 0 | 0 | 0.3 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_scopes.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_settings.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_storage_definitions.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_storage_interfaces.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_validation.py` | 0 | 0 | 0.2 s | judged by its exit code alone: its test cases are not checked individually |
