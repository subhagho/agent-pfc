<!-- insrc:artifact TESTS-b3bac9ef0125bb29-s1 -->

# Tests: b3bac9ef0125bb29 s1

What the build validation gate ran for each Task of this Story, and what each test case did. The gate runs the tests itself; a result here is never a builder's statement unless it says so. `not found` means no test of that title ran in that file.

**Totals:** 41 pass, 0 fail, 0 skipped, 0 not found; 1 reported by the builder and not run by the gate.

## t1

Run at 2026-12-08T05:29:32.010Z on commit `52f56c0`. Tests check: **passed**. 4 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_models_manifest.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_models_manifest.py: a valid ManifestEntry is accepted; a bad name, a blank or spaced revision and a sha256 that is not 64 lowercase hex each raise invalid_configuration naming the field**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_valid_manifest_entry_is_accepted_and_frozen | `tests/test_models_manifest.py` |
| pass | test_a_name_that_breaks_the_download_rules_is_refused | `tests/test_models_manifest.py` |
| pass | test_a_blank_or_spaced_revision_is_refused | `tests/test_models_manifest.py` |
| pass | test_a_sha256_that_is_not_64_lowercase_hex_is_refused | `tests/test_models_manifest.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_models_manifest.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |

## t2

Run at 2026-12-08T12:08:47.361Z on commit `cc3e92a`. Tests check: **passed**. 8 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_architecture.py: judged by its exit code alone: its test cases are not checked individually; tests/test_models_manifest.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_models_manifest.py: parse_manifest accepts a valid and an empty manifest and refuses bad TOML, a missing or unknown key, a bad sha256, a blank or spaced revision, a bad name and a repeated entry**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_parse_manifest_accepts_a_valid_manifest | `tests/test_models_manifest.py` |
| pass | test_parse_manifest_accepts_an_empty_manifest | `tests/test_models_manifest.py` |
| pass | test_parse_manifest_refuses_a_bad_manifest | `tests/test_models_manifest.py` |
| pass | test_a_name_that_breaks_the_download_rules_is_refused | `tests/test_models_manifest.py` |

**unit: tests/test_models_manifest.py: pin_for returns the pin of a listed choice and refuses an unlisted one naming the model**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_parse_manifest_accepts_a_valid_manifest | `tests/test_models_manifest.py` |
| pass | test_pin_for_refuses_an_unlisted_choice_naming_the_model | `tests/test_models_manifest.py` |

**unit: tests/test_models_manifest.py: load_packaged_manifest raises invalid_configuration when the resource is missing or invalid**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_load_packaged_manifest_refuses_a_missing_or_invalid_resource | `tests/test_models_manifest.py` |

**unit: tests/test_architecture.py: only the packaged manifest module may import package resources**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_only_the_packaged_manifest_module_may_import_package_resources | `tests/test_architecture.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_architecture.py` | 0 | 0 | 1.2 s | judged by its exit code alone: its test cases are not checked individually |
| `tests/test_models_manifest.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |

## t3

Run at 2026-12-08T10:00:49.930Z on commit `65bdd89`. Tests check: **passed**. 1 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_models_manifest.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_models_manifest.py: the shipped manifest loads and pin_for finds DEFAULT_EMBEDDING_MODEL and DEFAULT_INFERENCE_MODEL from config/loader.py**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_the_shipped_manifest_lists_a_default_model | `tests/test_models_manifest.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_models_manifest.py` | 0 | 0 | 0.6 s | judged by its exit code alone: its test cases are not checked individually |

## t4

Run at 2026-12-08T10:02:16.040Z on commit `092f5dd`. Tests check: **passed**. 4 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_models_store.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_models_store.py: an external choice and an unlisted choice raise invalid_configuration before the fake fetcher is called**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_an_external_or_unlisted_choice_is_refused_before_any_request | `tests/test_models_store.py` |

**unit: tests/test_models_store.py: a present file with the right checksum is returned with no fetch**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_present_file_with_the_right_checksum_is_returned_with_no_fetch | `tests/test_models_store.py` |

**unit: tests/test_models_store.py: the present file is hashed on every call, so a file changed between two calls is caught**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_the_present_file_is_hashed_on_every_call | `tests/test_models_store.py` |
| pass | test_a_file_changed_between_two_calls_is_caught | `tests/test_models_store.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_models_store.py` | 0 | 0 | 0.5 s | judged by its exit code alone: its test cases are not checked individually |

## t5

Run at 2026-12-09T14:47:18.055Z on commit `730c305`. Tests check: **passed**. 10 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_models_store.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_models_store.py: a model that is absent is downloaded, verified and kept at model_dir/provider/model/file**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_an_absent_model_is_downloaded_verified_and_kept | `tests/test_models_store.py` |

**unit: tests/test_models_store.py: a present file with a wrong checksum is replaced only after a verified download, and is left untouched when the download fails**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_damaged_file_is_replaced_by_a_verified_download | `tests/test_models_store.py` |
| pass | test_a_failed_download_changes_nothing_under_the_final_name | `tests/test_models_store.py` |
| pass | test_a_file_finished_by_another_process_before_the_lock_is_not_fetched_again | `tests/test_models_store.py` |

**unit: tests/test_models_store.py: a checksum mismatch, a failed fetch and an unwritable folder each raise backend_failed and leave no .part and no file under the final name**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_failed_download_changes_nothing_under_the_final_name | `tests/test_models_store.py` |
| pass | test_an_unwritable_folder_is_a_backend_failure | `tests/test_models_store.py` |
| pass | test_a_fetch_failure_keeps_its_kind_and_reason_and_names_the_model | `tests/test_models_store.py` |

**unit: tests/test_models_store.py: a failed fetch requests no other model or revision**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_failed_download_changes_nothing_under_the_final_name | `tests/test_models_store.py` |

**unit: tests/test_models_store.py: a stale .part is discarded and a second ensure while one is held fails and leaves it alone**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_stale_part_file_is_discarded | `tests/test_models_store.py` |
| pass | test_a_second_ensure_during_a_download_fails_and_leaves_it_alone | `tests/test_models_store.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_models_store.py` | 0 | 0 | 0.9 s | judged by its exit code alone: its test cases are not checked individually |

## t6

Run at 2026-12-09T14:50:42.876Z on commit `0d8d7f7`. Tests check: **passed**. 12 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_models_fetcher.py: judged by its exit code alone: its test cases are not checked individually

**integration: tests/test_models_fetcher.py: only the URL of the pinned revision is asked of the host, its HTTPS redirect is followed and no credentials are sent**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_only_the_url_of_the_pinned_revision_is_requested_without_credentials | `tests/test_models_fetcher.py` |
| pass | test_a_redirect_of_the_host_is_followed | `tests/test_models_fetcher.py` |
| pass | test_a_redirect_carries_no_credentials | `tests/test_models_fetcher.py` |

**integration: tests/test_models_fetcher.py: a redirect that is not HTTPS is refused as backend_failed and not requested**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_redirect_that_is_not_https_is_refused_and_not_requested | `tests/test_models_fetcher.py` |

**integration: tests/test_models_fetcher.py: a body larger than one chunk is streamed to the destination**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_body_larger_than_one_chunk_is_streamed_to_the_destination | `tests/test_models_fetcher.py` |

**integration: tests/test_models_fetcher.py: connection error, timeout and an error status become backend_failed**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_a_connection_error_or_timeout_is_a_backend_failure | `tests/test_models_fetcher.py` |
| pass | test_a_transfer_that_breaks_off_is_a_backend_failure | `tests/test_models_fetcher.py` |
| pass | test_an_error_status_is_a_backend_failure_naming_the_code | `tests/test_models_fetcher.py` |
| pass | test_a_setting_of_the_environment_that_cannot_be_used_is_a_backend_failure | `tests/test_models_fetcher.py` |
| pass | test_a_proxy_that_needs_a_missing_package_is_a_backend_failure | `tests/test_models_fetcher.py` |

**integration: tests/test_models_fetcher.py: a 401 and a 403 become backend_failed saying access was refused**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_refused_access_is_a_backend_failure_saying_so | `tests/test_models_fetcher.py` |

**integration: tests/test_models_fetcher.py: a provider other than huggingface raises invalid_configuration and no request is made**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_another_provider_is_refused_with_no_request | `tests/test_models_fetcher.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_models_fetcher.py` | 0 | 0 | 0.7 s | judged by its exit code alone: its test cases are not checked individually |

## t7

Run at 2026-12-08T14:26:38.197Z on commit `9aaf987`. Tests check: **passed**. 2 pass, 0 fail, 0 skipped, 0 not found; 0 reported by the builder and not run by the gate.

tests/test_architecture.py: judged by its exit code alone: its test cases are not checked individually

**unit: tests/test_architecture.py: only the transport and the fetcher modules import httpx**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_only_the_transport_and_the_fetcher_modules_import_httpx | `tests/test_architecture.py` |

**unit: tests/test_architecture.py: the models package depends on common and utils only**

_Not checked per case: each case below takes the exit code of its file as its result._

| Result | Test | File |
| :--- | :--- | :--- |
| pass | test_the_models_package_depends_on_common_and_utils_only | `tests/test_architecture.py` |

**Files run**

| File | Exit code | Titles | Time | Note |
| :--- | :--- | :--- | :--- | :--- |
| `tests/test_architecture.py` | 0 | 0 | 1 s | judged by its exit code alone: its test cases are not checked individually |

## t8

Run at 2026-12-09T14:54:24.602Z on commit `0d8d7f7`. Tests check: **passed**. 0 pass, 0 fail, 0 skipped, 0 not found; 1 reported by the builder and not run by the gate.

the gate ran no test: every named test of this Task was reported by the builder

**live: Re-read the host headers of each manifest entry and report whether revision and sha256 equal the manifest; the bytes are not hashed (reported by the builder, not run by the gate)**

Reported by the builder, not run by the gate: **pass**. Evidence: BUILD.md summary, PIN REPORT: header revision and sha256 equal the manifest for both files, no bytes hashed for that comparison; the owner-authorised extra Qwen download is reported separately there
