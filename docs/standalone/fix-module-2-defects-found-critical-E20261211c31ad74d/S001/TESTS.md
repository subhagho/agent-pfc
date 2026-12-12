<!-- insrc:artifact TESTS-c31ad74db5d9b235-s1 -->

# Tests: c31ad74db5d9b235 s1

What the build validation gate ran for each Task of this Story, and what each test case did. The gate runs the tests itself; a result here is never a builder's statement unless it says so. `not found` means no test of that title ran in that file.

**Totals:** 81 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

## t1

Run at 2026-12-12T10:25:30.240Z on commit `3b3136b`. Tests check: **passed**. 3 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_models_manifest.py: judged by its exit code alone: its test cases are not checked individually

**unit: ManifestEntry accepts only a 40 lowercase hexadecimal revision, and the error never repeats it**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_revision_that_is_not_a_full_commit_hash_is_refused | `tests/test_models_manifest.py` |
| pass | test_a_revision_that_is_not_text_is_refused | `tests/test_models_manifest.py` |
| pass | test_parse_manifest_refuses_a_bad_manifest | `tests/test_models_manifest.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_models_manifest.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |

## t2

Run at 2026-12-12T12:50:30.300Z on commit `936e30d`. Tests check: **passed**. 5 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_models_lock.py: judged by its exit code alone: its test cases are not checked individually

**unit: try_lock waits for a holder up to its wait and then yields False; wait 0 tries once**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_with_no_wait_a_held_lock_is_tried_once | `tests/test_models_lock.py` |
| pass | test_try_lock_waits_for_a_holder_and_yields_false_when_the_wait_runs_out | `tests/test_models_lock.py` |
| pass | test_a_lock_let_go_within_the_wait_is_taken | `tests/test_models_lock.py` |

**unit: The Windows lock classifier counts EACCES, EDEADLK and winerror 33 as contention and nothing else**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_contention_is_reported_as_held_by_another | `tests/test_models_lock.py` |
| pass | test_only_lock_contention_errors_are_reported_as_held_by_another | `tests/test_models_lock.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_models_lock.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |

## t3

Run at 2026-12-12T08:40:39.736Z on commit `903f9c3`. Tests check: **passed**. 3 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_models_fetcher.py: judged by its exit code alone: its test cases are not checked individually

**unit: The Retry-After reader accepts whole seconds, caps them, and falls back to the plain wait**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_the_retry_after_of_a_busy_host_is_waited_in_whole_seconds_up_to_a_cap | `tests/test_models_fetcher.py` |
| pass | test_the_cap_on_a_retry_after_can_be_set | `tests/test_models_fetcher.py` |
| pass | test_a_range_answered_busy_is_asked_for_again_and_fails_after_the_retries | `tests/test_models_fetcher.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_models_fetcher.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |

## t4

Run at 2026-12-12T08:42:21.224Z on commit `ac3e0e1`. Tests check: **passed**. 1 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_models_fetcher.py: judged by its exit code alone: its test cases are not checked individually

**unit: ModelFetcher docstring states the continue rule**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_the_model_fetcher_contract_states_the_continue_rule | `tests/test_models_fetcher.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_models_fetcher.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |

## t5

Run at 2026-12-12T12:51:08.821Z on commit `936e30d`. Tests check: **passed**. 13 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_models_resume.py: judged by its exit code alone: its test cases are not checked individually; tests/test_models_store.py: judged by its exit code alone: its test cases are not checked individually

**unit: LocalModelStore keeps a .part, hands it to the fetcher, refetches once from zero when a continued part fails the check, and fails when a fetch from zero fails it**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_killed_download_is_continued_from_the_part_and_not_started_again | `tests/test_models_store.py` |
| pass | test_what_an_interrupted_call_wrote_is_continued_by_the_next | `tests/test_models_store.py` |
| pass | test_a_continued_part_that_fails_the_check_is_fetched_once_from_the_start | `tests/test_models_store.py` |
| pass | test_a_file_that_fails_after_a_fetch_from_zero_is_not_fetched_a_third_time | `tests/test_models_store.py` |
| pass | test_a_failed_download_changes_nothing_under_the_final_name | `tests/test_models_store.py` |
| pass | test_a_whole_part_takes_the_final_name_with_no_fetch | `tests/test_models_store.py` |
| pass | test_a_part_of_another_pin_is_not_continued_and_is_removed | `tests/test_models_store.py` |
| pass | test_a_part_of_another_pin_is_left_while_another_holds_the_lock | `tests/test_models_store.py` |
| pass | test_a_leftover_that_cannot_be_removed_does_not_stop_the_download | `tests/test_models_store.py` |
| pass | test_a_lock_wait_that_is_not_0_or_more_is_refused_when_the_store_is_made | `tests/test_models_store.py` |
| pass | test_a_download_killed_part_way_is_continued_by_the_next_run | `tests/test_models_resume.py` |

**integration: Two processes call ensure for an absent model and the second waits and gets the file**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_two_processes_call_ensure_and_the_second_waits_and_gets_the_file | `tests/test_models_store.py` |
| pass | test_a_second_ensure_waits_for_the_first_and_returns_its_file | `tests/test_models_store.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_models_resume.py` | 0 | 0 | 1.1 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_models_store.py` | 0 | 0 | 0.9 s | judged by its exit code alone: its test cases are not checked individually |

## t6

Run at 2026-12-12T08:50:43.827Z on commit `d9fd587`. Tests check: **passed**. 7 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_models_fetcher.py: judged by its exit code alone: its test cases are not checked individually

**integration: HttpxFetcher resumes a partial file from its size against a local server that honours ranges**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_fetch_against_a_local_server_continues_from_the_size_of_the_destination | `tests/test_models_fetcher.py` |

**integration: HttpxFetcher retries 429 and 503 and honours Retry-After against a local server**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_local_server_that_is_busy_is_asked_again_after_its_retry_after | `tests/test_models_fetcher.py` |

**integration: HttpxFetcher with a short body, a body compressed against Accept-Encoding identity, and a redirect that carries a Range**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_body_a_local_server_cuts_short_is_asked_for_from_the_byte_it_reached | `tests/test_models_fetcher.py` |
| pass | test_a_body_a_local_server_always_cuts_short_is_a_failure | `tests/test_models_fetcher.py` |
| pass | test_a_body_a_local_server_compresses_though_asked_not_to_is_refused | `tests/test_models_fetcher.py` |
| pass | test_a_compressed_answer_leaves_what_was_on_disk | `tests/test_models_fetcher.py` |
| pass | test_a_redirect_of_a_local_server_carries_the_range | `tests/test_models_fetcher.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_models_fetcher.py` | 0 | 0 | 1 s | judged by its exit code alone: its test cases are not checked individually |

## t7

Run at 2026-12-12T08:52:28.054Z on commit `f5047e2`. Tests check: **passed**. 5 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_models_fetcher.py: judged by its exit code alone: its test cases are not checked individually

**integration: A cookie set while redirecting is not sent back: the test fails when the cookie line is replaced with pass**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_cookie_set_while_redirecting_is_not_sent_back | `tests/test_models_fetcher.py` |

**integration: HttpxFetcher with a short body, a body compressed against Accept-Encoding identity, and a redirect that carries a Range**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_redirect_to_another_https_host_carries_only_range_and_accept_encoding | `tests/test_models_fetcher.py` |
| pass | test_a_redirect_of_a_local_server_carries_the_range | `tests/test_models_fetcher.py` |
| pass | test_a_redirect_to_a_plain_address_is_refused_and_never_connected_to | `tests/test_models_fetcher.py` |
| pass | test_the_module_states_the_redirect_rule | `tests/test_models_fetcher.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_models_fetcher.py` | 0 | 0 | 1.3 s | judged by its exit code alone: its test cases are not checked individually |

## t8

Run at 2026-12-12T12:52:50.314Z on commit `936e30d`. Tests check: **passed**. 44 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_activity.py: judged by its exit code alone: its test cases are not checked individually; tests/test_architecture.py: judged by its exit code alone: its test cases are not checked individually; tests/test_checkpoints.py: judged by its exit code alone: its test cases are not checked individually; tests/test_client.py: judged by its exit code alone: its test cases are not checked individually; tests/test_client_httpx.py: judged by its exit code alone: its test cases are not checked individually; tests/test_client_parts.py: judged by its exit code alone: its test cases are not checked individually; tests/test_config.py: judged by its exit code alone: its test cases are not checked individually; tests/test_contract_error.py: judged by its exit code alone: its test cases are not checked individually; tests/test_contract_failures.py: judged by its exit code alone: its test cases are not checked individually; tests/test_contract_requests.py: judged by its exit code alone: its test cases are not checked individually; tests/test_contract_version.py: judged by its exit code alone: its test cases are not checked individually; tests/test_contract_wire.py: judged by its exit code alone: its test cases are not checked individually; tests/test_dependencies.py: judged by its exit code alone: its test cases are not checked individually; tests/test_embedding.py: judged by its exit code alone: its test cases are not checked individually; tests/test_embedding_cache.py: judged by its exit code alone: its test cases are not checked individually; tests/test_entries.py: judged by its exit code alone: its test cases are not checked individually; tests/test_extraction_definitions.py: judged by its exit code alone: its test cases are not checked individually; tests/test_failures.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identifier_sites.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_definitions.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_modules.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_paths.py: judged by its exit code alone: its test cases are not checked individually; tests/test_identity_rules.py: judged by its exit code alone: its test cases are not checked individually; tests/test_import.py: judged by its exit code alone: its test cases are not checked individually; tests/test_locations.py: judged by its exit code alone: its test cases are not checked individually; tests/test_log_files.py: judged by its exit code alone: its test cases are not checked individually; tests/test_model_interfaces.py: judged by its exit code alone: its test cases are not checked individually; tests/test_models_fetcher.py: judged by its exit code alone: its test cases are not checked individually; tests/test_models_lock.py: judged by its exit code alone: its test cases are not checked individually; tests/test_models_manifest.py: judged by its exit code alone: its test cases are not checked individually; tests/test_models_packaging.py: judged by its exit code alone: its test cases are not checked individually; tests/test_models_resume.py: judged by its exit code alone: its test cases are not checked individually; tests/test_models_store.py: judged by its exit code alone: its test cases are not checked individually; tests/test_projects.py: judged by its exit code alone: its test cases are not checked individually; tests/test_runtime_context.py: judged by its exit code alone: its test cases are not checked individually; tests/test_runtime_embedder.py: judged by its exit code alone: its test cases are not checked individually; tests/test_runtime_factory.py: judged by its exit code alone: its test cases are not checked individually; tests/test_runtime_inference.py: judged by its exit code alone: its test cases are not checked individually; tests/test_scopes.py: judged by its exit code alone: its test cases are not checked individually; tests/test_settings.py: judged by its exit code alone: its test cases are not checked individually; tests/test_storage_definitions.py: judged by its exit code alone: its test cases are not checked individually; tests/test_storage_interfaces.py: judged by its exit code alone: its test cases are not checked individually; tests/test_validation.py: judged by its exit code alone: its test cases are not checked individually

**integration: A built wheel holds manifest.toml and load_packaged_manifest reads it**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_built_wheel_holds_manifest_toml_and_the_manifest_loads_from_it | `tests/test_models_packaging.py` |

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
| pass | test_with_no_wait_a_held_lock_is_tried_once | `tests/test_models_lock.py` |
| pass | test_a_valid_manifest_entry_is_accepted_and_frozen | `tests/test_models_manifest.py` |
| pass | test_a_built_wheel_holds_manifest_toml_and_the_manifest_loads_from_it | `tests/test_models_packaging.py` |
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
| pass | test_a_download_killed_part_way_is_continued_by_the_next_run | `tests/test_models_resume.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_activity.py` | 0 | 0 | 0.9 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_architecture.py` | 0 | 0 | 1.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_checkpoints.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_client.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_client_httpx.py` | 0 | 0 | 16.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_client_parts.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_config.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_contract_error.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_contract_failures.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_contract_requests.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_contract_version.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_contract_wire.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_dependencies.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_embedding.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_embedding_cache.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_entries.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_extraction_definitions.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_failures.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identifier_sites.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_definitions.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_modules.py` | 0 | 0 | 0.4 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_paths.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_identity_rules.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_import.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_locations.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_log_files.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_model_interfaces.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_models_fetcher.py` | 0 | 0 | 1.1 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_models_lock.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_models_manifest.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_models_packaging.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_models_resume.py` | 0 | 0 | 0.9 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_models_store.py` | 0 | 0 | 0.9 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_projects.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_runtime_context.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_runtime_embedder.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_runtime_factory.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_runtime_inference.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_scopes.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_settings.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_storage_definitions.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_storage_interfaces.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_validation.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |
