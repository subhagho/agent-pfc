<!-- insrc:artifact PLAN-b3bac9ef0125bb29-s1 -->

# Plan: STORY-b3bac9ef0125bb29-s1

## Summary

**Epic:** `model-management-download-pin-verify-local`
**LLD run:** `wf-1796627096098-ti6vyw`
**LLD effective hash:** `b3bac9ef0125...`

The build adds a small models package in eight ordered tasks: the shared pin type and protocols, the manifest parser and shipped pins, the store in two steps against a fake fetcher, and the httpx fetcher against a mocked host. Each task that adds a package or an httpx module changes the architecture test itself; the builder runs the whole suite after each task and reports it in the BUILD record, since the gate runs only a task's own test files. The pins come from the host's response headers and are not verified by hashing the bytes.

## Contents

1. [Tasks](#1-tasks)
2. [Test-strategy coverage](#2-test-strategy-coverage)
3. [References](#3-references)

## 1. Tasks

| # | Task | Size | Status | Depends on | Tests | Derived from |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | **`t1`** Shared types and protocols in common | M | approved r1 | — | unit: tests/test_models_manifest.py: a valid ManifestEntry is accepted; a bad name, a blank or spaced revision and a sha256 that is not 64 lowercase hex each raise invalid_configuration naming the field | [[c1]] [[c2]] |
| 2 | **`t2`** Manifest, parse and packaged loader | M | draft r3 | `t1` | unit: tests/test_models_manifest.py: parse_manifest accepts a valid and an empty manifest and refuses bad TOML, a missing or unknown key, a bad sha256, a blank or spaced revision, a bad name and a repeated entry; unit: tests/test_models_manifest.py: pin_for returns the pin of a listed choice and refuses an unlisted one naming the model; unit: tests/test_models_manifest.py: load_packaged_manifest raises invalid_configuration when the resource is missing or invalid; unit: tests/test_architecture.py: only the packaged manifest module may import package resources | [[c1]] [[c2]] [[c3]] |
| 3 | **`t3`** Ship manifest.toml with the two default pins | S | approved r1 | `t2` | unit: tests/test_models_manifest.py: the shipped manifest loads and pin_for finds DEFAULT_EMBEDDING_MODEL and DEFAULT_INFERENCE_MODEL from config/loader.py | [[c2]] [[c5]] |
| 4 | **`t4`** LocalModelStore: refusals and the present-file path | M | approved r1 | `t1`, `t2` | unit: tests/test_models_store.py: an external choice and an unlisted choice raise invalid_configuration before the fake fetcher is called; unit: tests/test_models_store.py: a present file with the right checksum is returned with no fetch; unit: tests/test_models_store.py: the present file is hashed on every call, so a file changed between two calls is caught | [[c1]] [[c3]] |
| 5 | **`t5`** LocalModelStore: download, verify and replace | M | draft r2 | `t4` | unit: tests/test_models_store.py: a model that is absent is downloaded, verified and kept at model_dir/provider/model/file; unit: tests/test_models_store.py: a present file with a wrong checksum is replaced only after a verified download, and is left untouched when the download fails; unit: tests/test_models_store.py: a checksum mismatch, a failed fetch and an unwritable folder each raise backend_failed and leave no .part and no file under the final name; unit: tests/test_models_store.py: a failed fetch requests no other model or revision; unit: tests/test_models_store.py: a stale .part is discarded and a second ensure while one is held fails and leaves it alone | [[c1]] [[c3]] |
| 6 | **`t6`** HttpxFetcher | M | draft r3 | `t1`, `t2` | integration: tests/test_models_fetcher.py: only the URL of the pinned revision is asked of the host, its HTTPS redirect is followed and no credentials are sent; integration: tests/test_models_fetcher.py: a redirect that is not HTTPS is refused as backend_failed and not requested; integration: tests/test_models_fetcher.py: a body larger than one chunk is streamed to the destination; integration: tests/test_models_fetcher.py: connection error, timeout and an error status become backend_failed; integration: tests/test_models_fetcher.py: a 401 and a 403 become backend_failed saying access was refused; integration: tests/test_models_fetcher.py: a provider other than huggingface raises invalid_configuration and no request is made | [[c1]] [[c2]] [[c3]] |
| 7 | **`t7`** Architecture test for the new package and httpx | S | draft r3 | `t2`, `t5`, `t6` | unit: tests/test_architecture.py: only the transport and the fetcher modules import httpx; unit: tests/test_architecture.py: the models package depends on common and utils only | [[c2]] [[c4]] |
| 8 | **`t8`** Packaging check and live pin report | S | approved r1 | `t3`, `t6` | live: Re-read the host headers of each manifest entry and report whether revision and sha256 equal the manifest; the bytes are not hashed (reported by the builder, not run by the gate) | [[c4]] [[c5]] |

### 1.1 TASK-b3bac9ef0125bb29-s1-t1 — Shared types and protocols in common

Add src/agent_pfc/core/common/models.py with ManifestEntry (frozen, checked: names follow the ModelChoice download rules, revision non-blank with no whitespace, sha256 64 lowercase hex) and the ModelFetcher and ModelStore protocols. ManifestEntry sits in common, not in the models package, so the protocol can name it without common depending on the models package. The LLD left this placement open; the builder reports it in the BUILD record.

**Acceptance checks:**
- A valid ManifestEntry is accepted and a bad name, blank or spaced revision, or sha256 that is not 64 lowercase hex raises Failure(invalid_configuration) naming the field
- ModelFetcher and ModelStore are Protocols with the LLD signatures
- common imports nothing from the new models package; mypy passes

### 1.2 TASK-b3bac9ef0125bb29-s1-t2 — Manifest, parse and packaged loader

Add the package src/agent_pfc/core/models with ModelManifest (refuses repeated entries; pin_for refuses an unlisted or external choice naming the model), the pure parse_manifest over TOML text (tomllib, array of tables models, unknown or missing keys refused, message never repeats the text), and load_packaged_manifest reading manifest.toml through importlib.resources. In the same task change tests/test_architecture.py, which otherwise fails as soon as the package exists: add the core.models row (common and utils only) to the import table and to the expected set of the earlier-stories test, and let only core/models/packaged.py import importlib.resources despite the core's ban on loader modules, with a test of that exception.

**Acceptance checks:**
- parse_manifest accepts a valid and an empty manifest and refuses bad TOML, a missing or unknown key and a repeated entry
- pin_for returns the pin of a listed choice and raises invalid_configuration naming the model for an unlisted one
- load_packaged_manifest raises invalid_configuration when the resource is missing or invalid
- tests/test_architecture.py has the core.models row and allows importlib.resources in core/models/packaged.py only

### 1.3 TASK-b3bac9ef0125bb29-s1-t3 — Ship manifest.toml with the two default pins

Add src/agent_pfc/core/models/manifest.toml listing the two defaults with the revisions and SHA-256 values the owner accepted from the host's response headers: Qwen/Qwen3-Embedding-0.6B-GGUF file Qwen3-Embedding-0.6B-Q8_0.gguf at 370f27d7550e0def9b39c1f16d3fbaa13aa67728, sha256 06507c7b42688469c4e7298b0a1e16deff06caf291cf0a5b278c308249c3e439; google/gemma-4-E2B-it-qat-q4_0-gguf file gemma-4-E2B_q4_0-it.gguf at 675cff42a74c774d6cb76f76d8eacb49b48c9b93, sha256 fa401b55b07ee70a54c6dae3903c783a6e65064312529ea57175cb5f8dec6634. The values are not verified by hashing the bytes; a comment in the file says so.

**Acceptance checks:**
- load_packaged_manifest returns both defaults and pin_for finds DEFAULT_EMBEDDING_MODEL and DEFAULT_INFERENCE_MODEL from config/loader.py

### 1.4 TASK-b3bac9ef0125bb29-s1-t4 — LocalModelStore: refusals and the present-file path

Add LocalModelStore with ensure up to the point of a download: refuse an external or unlisted choice before any request, join model_dir/provider/model/file, hash the present file on every call and return its path when it matches the pin with no fetch. A present file that does not match, or an absent one, goes to the download path of the next Task. No caching.

**Acceptance checks:**
- An external choice and an unlisted choice raise invalid_configuration before the fake fetcher is called
- A present file with the right checksum is returned with no fetch
- The present file is hashed on every call, with nothing remembered between calls

### 1.5 TASK-b3bac9ef0125bb29-s1-t5 — LocalModelStore: download, verify and replace

Complete ensure: fetch to a fixed .part name created exclusively (a second concurrent call fails with backend_failed saying a download is in progress and leaves the first alone; a stale .part is discarded), verify SHA-256 against the pin, and os.replace into the final name. Every failure (checksum mismatch, failed fetch, unwritable folder) deletes the temporary file, leaves no bad file under the final name, leaves a present damaged file untouched when the new download fails, names the model, never shows an OS error or a path outside model_dir, and tries no other model or revision. No retry. The fetcher's refusal of an unsupported provider keeps its kind, invalid_configuration, as the LLD requires.

**Acceptance checks:**
- An absent file is downloaded through a fake fetcher, verified and kept at model_dir/provider/model/file
- A present file with a wrong checksum is replaced only after a verified download
- A checksum mismatch, a failed fetch and an unwritable folder raise backend_failed and leave no .part and no bad file under the final name; the one exception to the kind is a fetcher refusing an unsupported provider, whose invalid_configuration the store keeps, naming the model
- A stale .part is discarded and a held one makes the second call fail without touching it

### 1.6 TASK-b3bac9ef0125bb29-s1-t6 — HttpxFetcher

Add the one new module that imports httpx: a ModelFetcher for the huggingface provider that asks the host for the URL of the pinned revision and for no other, follows the redirect the host answers it with (for both default files, a 302 to its content server) over HTTPS only, sends no credentials, streams to destination in chunks, turns 401 and 403 into backend_failed saying access was refused, other statuses, a redirect that is not HTTPS, transport errors and timeouts into backend_failed, and an unsupported provider into invalid_configuration with no request. The LLD says the URL of the pinned revision only is requested; the redirect is how the host serves that URL, and the builder reports this reading in the BUILD record. In the same task change tests/test_architecture.py, which otherwise fails as soon as the module exists, so that this fetcher module may import httpx as well as the transport, and correct the docstring of core/client/httpx_transport.py, which otherwise says it is the only module that imports httpx.

**Acceptance checks:**
- Against httpx.MockTransport the only URL asked of huggingface.co is that of the pinned revision, the HTTPS redirect it is answered with is followed to the file, and no request carries credentials
- A redirect to a URL that is not HTTPS raises backend_failed and no request is sent to that URL
- A body larger than one chunk is streamed to the destination
- Connection error, timeout, 401, 403 and another error status each become backend_failed with the right message
- A provider other than huggingface raises invalid_configuration with no request
- tests/test_architecture.py allows httpx in the transport and the fetcher modules only
- The only change to core/client/httpx_transport.py is its docstring, which no longer says it is the only module that imports httpx

### 1.7 TASK-b3bac9ef0125bb29-s1-t7 — Architecture test for the new package and httpx

Complete tests/test_architecture.py: after the allowances added in t2 and t6, add the tests that pin that exactly two modules import httpx (the transport and the fetcher) and that the models package depends on common and utils only.

**Acceptance checks:**
- The httpx rule names exactly the transport and the fetcher modules
- The models package importing anything but common and utils fails the test
- mypy passes

### 1.8 TASK-b3bac9ef0125bb29-s1-t8 — Packaging check and live pin report

Build the package offline and confirm manifest.toml is in the wheel. Re-read the host's headers for both files and report whether they still match the manifest. The bytes are not downloaded or hashed unless the owner asks, and the report says so.

**Acceptance checks:**
- The built wheel lists agent_pfc/core/models/manifest.toml
- The report states for each file whether the header revision and sha256 equal the manifest, and says the bytes were not hashed

## 2. Test-strategy coverage

| LLD strategy item | Covered by |
| :--- | :--- |
| parse_manifest accepts a valid manifest and an empty one | `t2` |
| parse_manifest refuses bad TOML, a missing or unknown key, a bad sha256, a blank or spaced revision, a name that breaks the download rules, and a repeated entry | `t1`, `t2` |
| ModelManifest.pin_for returns the pin of a listed choice and refuses an unlisted one naming the model | `t2` |
| The shipped manifest loads and lists the default embedding and inference models | `t3` |
| LocalModelStore.ensure refuses an external choice and an unlisted choice before any request | `t4` |
| LocalModelStore.ensure returns the path without a fetch when the file's checksum matches | `t4` |
| LocalModelStore.ensure downloads, verifies and moves into place when the file is absent | `t5` |
| LocalModelStore.ensure replaces a present file with a wrong checksum only after a verified download | `t5` |
| A checksum mismatch, a failed fetch and an unwritable folder each raise backend_failed and leave no temporary file and no file under the final name | `t5` |
| A stale .part file is discarded, and a second ensure while one is held fails and leaves it alone | `t5` |
| ensure hashes the present file on every call | `t4` |
| HttpxFetcher requests only the URL of the pinned revision and sends no credentials | `t6` |
| HttpxFetcher streams a body larger than one chunk to the destination | `t6` |
| HttpxFetcher turns a connection error, a timeout and a non-success status into backend_failed | `t6` |
| HttpxFetcher turns a 401 and a 403 into backend_failed saying access was refused | `t6` |
| HttpxFetcher refuses a provider other than huggingface with invalid_configuration and makes no request | `t6` |
| tests/test_architecture.py covers the new package and its httpx allowance | `t7` |
| Each manifest entry's file at its pinned revision hashes to its pinned sha256 | `t8` |

## 3. References

- **[[c1]]** `prior-artifact` `LLD s1 contractDetails: the api of ManifestEntry, ModelManifest, parse_manifest, load_packaged_manifest, ModelFetcher, ModelStore, LocalModelStore and HttpxFetcher`
- **[[c2]]** `prior-artifact` `LLD s1 dataModelChanges and invariantsToPreserve: ManifestEntry, manifest.toml and the models package`
- **[[c3]]** `prior-artifact` `LLD s1 errorPaths: the error cases and edge cases of the manifest, the store and the fetcher`
- **[[c4]]** `prior-artifact` `LLD s1 testStrategy: unit, integration, contract and live levels and the acceptance mapping`
- **[[c5]]** `prior-artifact` `LLD s1 migration: the manifest file with the default pins, the packaging check and the live report`
