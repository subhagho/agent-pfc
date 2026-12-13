<!-- insrc:artifact TESTS-8803cf38f3734910-s1 -->

# Tests: 8803cf38f3734910 s1

What the build validation gate ran for each Task of this Story, and what each test case did. The gate runs the tests itself; a result here is never a builder's statement unless it says so. `not found` means no test of that title ran in that file.

**Totals:** 56 pass, 0 fail, 0 skipped, 0 not found; 2 reported by the builder and not run by the gate.

## t1

Run at 2026-12-10T08:22:13.093Z on commit `c4b7961`. Tests check: **passed**. 4 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_config.py: judged by its exit code alone: its test cases are not checked individually; tests/test_settings.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_settings.py: the context sizes default to 8192 and 2048 and a bad value is refused naming its setting**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_the_context_sizes_default_to_8192_and_2048 | `tests/test_settings.py` |
| pass | test_a_bad_context_size_is_refused_naming_its_setting | `tests/test_settings.py` |

**unit: tests/test_config.py: a config file sets either context size alone or with a model, and a bad one names the file and the setting**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_config_file_sets_either_context_size_alone_or_with_a_model | `tests/test_config.py` |
| pass | test_a_bad_context_size_in_the_file_names_the_setting_and_not_the_value | `tests/test_config.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_config.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_settings.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |

## t2

Run at 2026-12-10T04:32:22.792Z on commit `058296a`. Tests check: **passed**. 1 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_dependencies.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_dependencies.py: pyproject.toml declares llama-cpp-python as a required dependency**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_pyproject_declares_llama_cpp_python_as_a_required_dependency | `tests/test_dependencies.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_dependencies.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |

## t3

Run at 2026-12-10T08:24:38.529Z on commit `09dbb60`. Tests check: **passed**. 26 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_architecture.py: judged by its exit code alone: its test cases are not checked individually; tests/test_runtime_context.py: judged by its exit code alone: its test cases are not checked individually; tests/test_runtime_embedder.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_runtime_embedder.py: LlamaEmbedder returns one unit row per text in order**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_llama_embedder_returns_one_unit_row_per_text_in_order | `tests/test_runtime_embedder.py` |
| pass | test_a_row_of_extreme_but_finite_values_is_still_a_unit_row | `tests/test_runtime_embedder.py` |
| pass | test_no_texts_give_no_rows_and_the_model_is_not_called | `tests/test_runtime_embedder.py` |

**unit: tests/test_runtime_embedder.py: a blank text is invalid_input naming its position before the model is called**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_blank_text_is_invalid_input_naming_its_position_before_the_model_is_called | `tests/test_runtime_embedder.py` |
| pass | test_a_text_over_the_limit_is_refused_not_cut_short | `tests/test_runtime_embedder.py` |
| pass | test_the_model_is_told_not_to_cut_a_text_short | `tests/test_runtime_embedder.py` |
| pass | test_a_limit_that_is_not_a_whole_number_is_refused | `tests/test_runtime_embedder.py` |

**unit: tests/test_runtime_embedder.py: encode_query adds the query prefix, encode does not, and the fingerprint names the prefix**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_encode_query_adds_the_prefix_and_the_fingerprint_names_it | `tests/test_runtime_embedder.py` |
| pass | test_a_model_without_a_prefix_gives_the_same_row_for_a_query | `tests/test_runtime_embedder.py` |

**unit: tests/test_runtime_embedder.py: a model error or a bad row gives backend_failed and no rows**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_model_error_or_a_bad_row_gives_backend_failed_and_no_rows | `tests/test_runtime_embedder.py` |
| pass | test_a_tokenizer_error_gives_backend_failed_without_its_text | `tests/test_runtime_embedder.py` |
| pass | test_the_class_of_a_backend_error_is_logged_and_its_text_is_not | `tests/test_runtime_embedder.py` |

**unit: tests/test_runtime_embedder.py: two threads reach the model one at a time**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_two_threads_reach_the_model_one_at_a_time | `tests/test_runtime_embedder.py` |

**unit: tests/test_runtime_embedder.py: the profile table gives Qwen3 its prefix and an unlisted model none**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_the_profile_table_gives_qwen3_its_prefix_and_an_unlisted_model_none | `tests/test_runtime_embedder.py` |

**unit: tests/test_runtime_embedder.py: load turns a missing llama_cpp, an unloadable file and no embedding size into backend_failed without a path**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_load_gives_a_fingerprint_of_the_file_and_loads_it_for_embedding | `tests/test_runtime_embedder.py` |
| pass | test_load_turns_no_embedding_size_into_backend_failed | `tests/test_runtime_embedder.py` |
| pass | test_load_turns_a_file_llama_cpp_cannot_load_into_backend_failed_without_a_path | `tests/test_runtime_embedder.py` |
| pass | test_load_turns_a_missing_llama_cpp_into_backend_failed_without_a_path | `tests/test_runtime_embedder.py` |
| pass | test_load_turns_an_unreadable_file_into_backend_failed_without_a_path | `tests/test_runtime_embedder.py` |
| pass | test_load_refuses_a_context_beyond_what_the_model_was_trained_for | `tests/test_runtime_embedder.py` |
| pass | test_load_goes_on_when_the_model_does_not_state_its_trained_context | `tests/test_runtime_embedder.py` |
| pass | test_the_trained_context_is_read_from_the_architectures_key | `tests/test_runtime_context.py` |
| pass | test_a_model_that_does_not_say_what_it_was_trained_for_is_taken_as_it_is | `tests/test_runtime_context.py` |
| pass | test_a_context_beyond_the_trained_one_is_refused_naming_both | `tests/test_runtime_context.py` |

**unit: tests/test_architecture.py: the runtime package depends on common and utils only, and only the backend modules import llama_cpp**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_the_runtime_package_depends_on_common_and_utils_only | `tests/test_architecture.py` |
| pass | test_only_the_backend_modules_import_llama_cpp | `tests/test_architecture.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_architecture.py` | 0 | 0 | 1.1 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_runtime_context.py` | 0 | 0 | 0.4 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_runtime_embedder.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |

## t4

Run at 2026-12-10T08:25:42.797Z on commit `09dbb60`. Tests check: **passed**. 16 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_architecture.py: judged by its exit code alone: its test cases are not checked individually; tests/test_runtime_inference.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_runtime_inference.py: LlamaInferenceModel returns the parsed object under the answer_shape**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_llama_inference_model_returns_the_parsed_object_under_the_answer_shape | `tests/test_runtime_inference.py` |

**unit: tests/test_runtime_inference.py: blank input and input over the limit are invalid_input without repeating the input**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_blank_input_is_invalid_input_without_repeating_it_or_calling_the_model | `tests/test_runtime_inference.py` |
| pass | test_input_over_the_limit_is_invalid_input_without_repeating_it | `tests/test_runtime_inference.py` |

**unit: tests/test_runtime_inference.py: a model error, a non-JSON answer and a non-object answer give backend_failed without the answer**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_model_error_or_a_bad_answer_gives_backend_failed_without_the_answer | `tests/test_runtime_inference.py` |
| pass | test_a_tokenizer_error_gives_backend_failed | `tests/test_runtime_inference.py` |
| pass | test_a_failure_raised_by_the_model_is_replaced_not_passed_on | `tests/test_runtime_inference.py` |
| pass | test_the_class_of_a_backend_error_is_logged_and_its_text_is_not | `tests/test_runtime_inference.py` |

**unit: tests/test_runtime_inference.py: model_name is provider/model**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_model_name_is_provider_and_model | `tests/test_runtime_inference.py` |

**unit: tests/test_runtime_inference.py: calls reach the model one at a time**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_calls_reach_the_model_one_at_a_time | `tests/test_runtime_inference.py` |

**unit: tests/test_runtime_inference.py: load turns a missing llama_cpp and an unloadable file into backend_failed without a path and sets max_input_tokens from the context size**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_load_sets_max_input_tokens_from_the_context_size | `tests/test_runtime_inference.py` |
| pass | test_load_turns_a_file_llama_cpp_cannot_load_into_backend_failed_without_a_path | `tests/test_runtime_inference.py` |
| pass | test_load_turns_a_missing_llama_cpp_into_backend_failed_without_a_path | `tests/test_runtime_inference.py` |
| pass | test_load_refuses_a_context_beyond_what_the_model_was_trained_for | `tests/test_runtime_inference.py` |
| pass | test_load_goes_on_when_the_model_does_not_state_its_trained_context | `tests/test_runtime_inference.py` |
| pass | test_the_runtime_package_depends_on_common_and_utils_only | `tests/test_architecture.py` |
| pass | test_only_the_backend_modules_import_llama_cpp | `tests/test_architecture.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_architecture.py` | 0 | 0 | 1.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_runtime_inference.py` | 0 | 0 | 0.8 s | judged by its exit code alone: its test cases are not checked individually |

## t5

Run at 2026-12-10T04:45:28.450Z on commit `567ce71`. Tests check: **passed**. 9 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_runtime_factory.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_runtime_factory.py: an external inference choice is refused naming it, with send_history false and with it true, before the store is called**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_an_external_inference_choice_is_refused_naming_it_before_the_store_is_called | `tests/test_runtime_factory.py` |

**unit: tests/test_runtime_factory.py: an external embedding choice is refused naming it**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_an_external_embedding_choice_is_refused_naming_it | `tests/test_runtime_factory.py` |

**unit: tests/test_runtime_factory.py: a local choice is built from the path the store returned, and the embedding and inference choices are built independently**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_local_choice_is_built_from_the_path_the_store_returned | `tests/test_runtime_factory.py` |
| pass | test_the_two_choices_are_built_independently | `tests/test_runtime_factory.py` |
| pass | test_two_builds_of_one_choice_load_two_models_and_keep_none | `tests/test_runtime_factory.py` |

**unit: tests/test_runtime_factory.py: a failed store or load is raised as it is and no other model is tried**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_failed_store_is_raised_as_it_is_and_no_other_model_is_tried | `tests/test_runtime_factory.py` |
| pass | test_a_failed_load_is_raised_as_it_is_and_no_other_model_is_tried | `tests/test_runtime_factory.py` |

**unit: tests/test_runtime_factory.py: send_history true with local models changes nothing**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_send_history_true_with_local_models_changes_nothing | `tests/test_runtime_factory.py` |

**unit: tests/test_runtime_factory.py: each model is loaded with the context size of its setting**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_each_model_is_loaded_with_the_context_size_of_its_setting | `tests/test_runtime_factory.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_runtime_factory.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |

## t6

Run at 2026-12-10T08:26:49.869Z on commit `09dbb60`. Tests check: **passed**. 0 pass, 0 fail, 0 skipped, 0 not found; 2 reported by the builder and not run by the gate.

the gate ran no test: every named test of this Task was reported by the builder

**live: live: the default Qwen3 embedding file gives unit vectors and a query prefix that changes the query vector**

Reported by the builder, not run by the gate: **pass**. Evidence: tests/live/check_models.py HOME embed, run on the real Qwen3-Embedding-0.6B-Q8_0.gguf at context 2048 after the fixes (commit a922f47 and later): 'ok one row each, one size', 'ok unit rows', 'ok the prefix changes the query vector', 'ok related is nearest', 'ok model_digest equals the manifest', texts of about 256/1024/1536/1948 tokens each 'read to the end' and 'a text over the limit is refused', 'all checks passed'; build 1.0 s, encode of 4 texts 0.16 s, peak memory 1971 MB.

**live: live: the default Gemma file answers under an answer_shape with a JSON object, and the embedder's model_digest equals the manifest sha256**

Reported by the builder, not run by the gate: **pass**. Evidence: tests/live/check_models.py HOME all on the real files: 'ok model_digest equals the manifest' (06507c7b...e439); Gemma gemma-4-E2B_q4_0-it.gguf (SHA-256 fa401b55...6634 equal to its pin) at context 8192: max_input_tokens 6080, 'ok a JSON object under the answer_shape' ({'count': 3}, 0.8 s), 'ok an answer near the limit' (17,390 characters, 18.5 s), 'ok input over the limit is refused', peak 5237 MB, 'all checks passed'. Also a context of 10,000,000 refused from the file header in 0.23 s at 270 MB.
