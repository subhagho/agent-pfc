<!-- insrc:artifact LLD-77eaa1ffde653e78-s1 -->

# LLD: STORY-77eaa1ffde653e78-s1 — Model management: download, pin and verify local models

## Summary

**Epic:** `model-management-download-pin-verify-local`
**HLD base run:** `wf-1796625450665-hou5qa`
**HLD effective hash:** `77eaa1ffde65...`

A local model is chosen by name, and now also by a pinned revision and a SHA-256 checksum, both carried on ModelChoice. A new models package makes sure the file is present and correct: it returns the path when the file's checksum matches, and otherwise downloads the pinned revision into a temporary file, checks it, and moves it into place. A wrong checksum, a failed download or a missing pin is raised as a Failure. No other model is ever tried in its place. Selection by configuration, the defaults and model_dir already exist in the core and are reused; running the model is a later module.

## Contents

1. [HLD context](#1-hld-context)
2. [Contract details](#2-contract-details)
3. [Data model changes](#3-data-model-changes)
4. [Error paths](#4-error-paths)
5. [Test strategy](#5-test-strategy)
6. [Migration](#6-migration)
7. [Alternatives considered](#7-alternatives-considered)
8. [References](#8-references)
9. [Open questions](#9-open-questions)

## 1. HLD context

**Framework:** Standalone feature — no parent HLD. Design directly against the repo, grounded on the s1 analyze passes. There are no HLD shared contracts to honour.
**Rollout phase:** standalone

## 2. Contract details

**Surface level:** internal-shared

### 2.1 `ModelChoice`

```typescript
ModelChoice(*, mode: ModelMode, provider: str, model: str, file: str | None = None, revision: str | None = None, sha256: str | None = None)
```

**Parameters:**
- `revision: str | None` _(optional)_ — The pinned revision of a local model: a commit id at the model host.
- `sha256: str | None` _(optional)_ — The checksum of the model file: 64 lowercase hexadecimal characters.

**Returns:** `ModelChoice` — A checked choice. A local choice has file, revision and sha256; an external one has none of the three.

**Errors:**
- `Failure(invalid_configuration)` when A local choice lacks revision or sha256, revision is blank or holds whitespace, sha256 is not 64 lowercase hexadecimal characters, or an external choice has any of file, revision or sha256.

**Preconditions:**
- mode, provider and model are valid as today

**Postconditions:**
- A ModelChoice that exists names exactly one file at exactly one revision with exactly one checksum if it is local

### 2.2 `ModelFetcher`

```typescript
class ModelFetcher(Protocol): def fetch(self, choice: ModelChoice, destination: PurePath) -> None
```

**Parameters:**
- `choice: ModelChoice` — A local choice, naming provider, model, file and revision.
- `destination: PurePath` — Where to write the bytes: a new temporary file the store owns.

**Returns:** `None` — The whole file at the pinned revision has been written to destination.

**Errors:**
- `Failure(backend_failed)` when The host cannot be reached, answers with an error, or the transfer breaks off.
- `Failure(invalid_configuration)` when The provider is not one the fetcher supports.

**Preconditions:**
- choice.mode is local

**Postconditions:**
- Nothing is read from any other revision or model

### 2.3 `ModelStore`

```typescript
class ModelStore(Protocol): def ensure(self, choice: ModelChoice) -> PurePath
```

**Parameters:**
- `choice: ModelChoice` — The local model to make ready.

**Returns:** `PurePath` — The path of the model file, under model_dir/provider/model/file, whose SHA-256 equals choice.sha256.

**Errors:**
- `Failure(invalid_configuration)` when The choice is external.
- `Failure(backend_failed)` when The download fails, the downloaded file's checksum differs from the pin, or the folder cannot be written. The message names the model and never holds a path outside model_dir.

**Preconditions:**
- choice is local and valid

**Postconditions:**
- The returned file has been checked against the pin in this call
- A file that failed the check is not left in place under its final name
- No other model or revision is used on any failure

### 2.4 `LocalModelStore`

```typescript
class LocalModelStore: def __init__(self, model_dir: PurePath, fetcher: ModelFetcher) -> None
```

**Parameters:**
- `model_dir: PurePath` — Locations.model_dir.
- `fetcher: ModelFetcher` — How bytes are obtained; faked in tests.

**Returns:** `LocalModelStore` — The ModelStore for one model folder.

**Preconditions:**
- model_dir is absolute

**Postconditions:**
- Nothing is read or written until ensure is called

### 2.5 `HttpxFetcher`

```typescript
class HttpxFetcher: def __init__(self, timeout: float = 30.0, chunk_bytes: int = 1_048_576) -> None
```

**Parameters:**
- `timeout: float` _(optional)_ — Seconds without a byte before the transfer fails.

**Returns:** `HttpxFetcher` — A ModelFetcher for the huggingface provider, built on httpx.

**Postconditions:**
- Streams to destination in chunks, so a model never has to fit in memory
- Requests the URL of the pinned revision only

## 3. Data model changes

### 3.1 `ModelChoice` — field-add

Adds revision and sha256, both None by default. Required for a local choice and absent for an external one, so a choice that exists is either fully pinned or not downloaded at all.

```
+ revision: str | None = None
+ sha256: str | None = None
```

**Call sites:**
- `src/agent_pfc/core/common/settings.py:26-46`
- `src/agent_pfc/core/config/loader.py:23-34`
- `src/agent_pfc/core/config/loader.py:126-140`

### 3.2 `DEFAULT_EMBEDDING_MODEL and DEFAULT_INFERENCE_MODEL` — field-modify

Each carries the pinned revision and checksum of its file, fetched from the model host. Without them a default local choice no longer validates.

**Call sites:**
- `src/agent_pfc/core/config/loader.py:23-34`

### 3.3 `models package` — new

New package src/agent_pfc/core/models with the path rule, LocalModelStore and HttpxFetcher; the two protocols sit in src/agent_pfc/core/common/models.py. The package depends on common and utils only; httpx stays inside the fetcher module.

**Call sites:**
- `src/agent_pfc/core/locations/layout.py:26`

## 4. Error paths

**Error cases**

- **The downloaded file's checksum differs from the pin** (recoverable)
  - Detection: LocalModelStore hashes the temporary file with SHA-256 after fetch and compares the hex digest with choice.sha256.
  - Response: Delete the temporary file, raise Failure(backend_failed) naming the model and saying the checksum did not match. Nothing is moved into place and no other model or revision is tried.
  - User impact: The model is not available; the message says why, and the pin or the host must be corrected.
- **The host cannot be reached or the transfer breaks off** (recoverable)
  - Detection: The fetcher catches httpx transport errors, a non-success status and a timeout, and the store sees the Failure.
  - Response: Delete the temporary file and raise Failure(backend_failed) with the model name. There is no retry in this story.
  - User impact: The model is not available until the network is back; a later ensure starts again from nothing.
- **A file is present under the final name but its checksum differs (damaged or edited)** (recoverable)
  - Detection: ensure hashes the present file before returning it.
  - Response: Do not use it. Download the pinned revision to a temporary file, verify it, and replace the present file only after it verifies. If that fails the present file is left untouched and the Failure is raised.
  - User impact: A damaged model is repaired without the user's help, or reported.
- **ensure is given an external choice** (terminal)
  - Detection: choice.mode is checked first.
  - Response: Raise Failure(invalid_configuration) saying an external model is not downloaded.
  - User impact: A mistake in the calling code is named at once.
- **The folder cannot be written (no space, no permission, read-only)** (recoverable)
  - Detection: OSError on creating the folder, writing or moving the temporary file.
  - Response: Delete the temporary file if it exists and raise Failure(backend_failed) naming the model, never the OS error text or a path outside model_dir.
  - User impact: The model is not available; the user frees space or fixes permissions.
- **The provider is not supported by the fetcher** (terminal)
  - Detection: HttpxFetcher checks choice.provider before any request.
  - Response: Raise Failure(invalid_configuration) naming the provider, with no request made.
  - User impact: A config naming another host fails at start, not mid-download.
- **A temporary file from an earlier interrupted download is present** (recoverable)
  - Detection: The temporary name is fixed per model (file plus a .part suffix); ensure finds it.
  - Response: Discard it and start a fresh download, since its bytes cannot be trusted.
  - User impact: None beyond a restart of the download.

**Edge cases**

| Input | Expected |
| :--- | :--- |
| Two ensure calls for the same model at once (two processes) | The temporary file is created exclusively; the second call fails with backend_failed saying a download is in progress, and does not touch the first's file. |
| A sha256 with capital letters or surrounding spaces | ModelChoice refuses it as invalid_configuration; the pin is compared as exact lowercase hex. |
| A revision that is a branch name such as main | It is accepted as text, since the story cannot tell a commit from a branch; the build and the LLD recommend a commit id, and the checksum still guards the bytes. |
| A file of the right checksum that is already present | ensure returns its path after hashing it and makes no request. |
| A model of several gigabytes | Fetch and hash stream in chunks, so memory use does not grow with the file. |

**Invariants to preserve**

- A local ModelChoice names its download place by relative names alone: provider is one folder, no ':' in any name, nothing leads out of the model folder. The store joins model_dir/provider/model/file and must not accept a path that escapes it. [[c2]]
- A failed model is never answered by another model: the InferenceModel contract raises backend_failed and tries no other model; the store keeps to the same rule for downloads. [[c2]]
- model_dir is the one folder for model files, set by locations/layout.py as root/models; the store writes nowhere else. [[c1]]
- The defaults remain Qwen3 Embedding 0.6B for embeddings and Gemma 4 E2B for inference, both from huggingface, chosen by configuration. [[c1]]

## 5. Test strategy

**Test framework:** `pytest, as in tests/ (test_settings.py, test_config.py, test_locations.py, test_model_interfaces.py); mypy over the whole tree. The fetcher is faked behind the ModelFetcher protocol, and HttpxFetcher is tested with httpx.MockTransport, as the HTTP client was in the core epic.`

**Test levels**

- **unit** — Prove the choice rules and the store's decisions with no network.
  - Subjects: `ModelChoice accepts a fully pinned local choice and an external choice with no pin`, `ModelChoice refuses a local choice without revision or sha256, a bad sha256 and an external choice with a pin`, `The config loader reads revision and sha256 and refuses a local table without them`, `LocalModelStore.ensure returns the path without a fetch when the file's checksum matches`, `LocalModelStore.ensure downloads, verifies and moves into place when the file is absent`, `LocalModelStore.ensure replaces a present file with a wrong checksum only after a verified download`, `A checksum mismatch, a failed fetch and an unwritable folder each raise backend_failed and leave no temporary file and no file under the final name`, `An external choice raises invalid_configuration`, `A second ensure while a temporary file is held fails and leaves it alone`
  - Fixtures: `A fake ModelFetcher that writes given bytes or raises`, `tmp_path as model_dir`, `A pinned ModelChoice built from the SHA-256 of the fake bytes`
- **integration** — Prove the HTTP adapter against a mocked host.
  - Subjects: `HttpxFetcher requests only the URL of the pinned revision`, `HttpxFetcher streams a body larger than one chunk to the destination`, `HttpxFetcher turns a connection error, a timeout and a non-success status into backend_failed`, `HttpxFetcher refuses a provider other than huggingface with invalid_configuration and makes no request`
  - Fixtures: `httpx.MockTransport`
- **contract** — Keep the architecture rules: the models package depends on common and utils only, and httpx stays in one module.
  - Subjects: `tests/test_architecture.py covers the new package`
- **live** — Prove the real pins of the two defaults against the real host. Not run by the gate.
  - Subjects: `Each default model's file at its pinned revision hashes to its pinned sha256`
  - Fixtures: `Network access and a large download; reported by the builder, not run by the gate`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_settings.py: a local ModelChoice needs file, revision and sha256, and an external one none of them`, `tests/test_config.py: the loader reads and checks revision and sha256` |
| `ac2` | `tests/test_models_store.py: a model that is absent is downloaded, verified and kept at model_dir/provider/model/file`, `tests/test_models_store.py: a present file with the right checksum is returned with no fetch` |
| `ac3` | `tests/test_models_store.py: a checksum mismatch raises backend_failed and leaves nothing in place`, `tests/test_models_store.py: a present file with a wrong checksum is replaced only after a verified download` |
| `ac4` | `tests/test_models_store.py: a failed fetch raises backend_failed and no other model or revision is requested`, `tests/test_models_fetcher.py: only the URL of the pinned revision is requested` |
| `ac5` | `tests/test_models_fetcher.py: a body larger than one chunk is streamed to the destination`, `tests/test_models_fetcher.py: connection error, timeout and error status become backend_failed` |
| `ac6` | `tests/test_config.py: the defaults are Qwen3 Embedding 0.6B and Gemma 4 E2B, pinned`, `tests/test_architecture.py: the models package depends on common and utils only` |

## 6. Migration

**State before:** A local ModelChoice has mode, provider, model and file, and is valid without a pin (src/agent_pfc/core/common/settings.py:26-46). The loader supplies defaults for Qwen3 Embedding 0.6B and Gemma 4 E2B without a revision or checksum (src/agent_pfc/core/config/loader.py:23-34), and model_dir is root/models (src/agent_pfc/core/locations/layout.py:26). Nothing downloads, verifies or keeps a model file; the existing tests build local choices without a pin (tests/test_settings.py, tests/test_config.py).

**State after:** A local ModelChoice also carries revision and sha256, both required; an external one carries neither. The two defaults are pinned. A models package, with LocalModelStore and HttpxFetcher behind the ModelFetcher and ModelStore protocols, makes a local model present and checked, or raises a Failure. Existing tests that build a local choice supply a pin.

**Zero downtime:** yes — **Data rewrite:** no

**Steps**

1. Fetch the real revision and SHA-256 of the two default files from the model host, and record them in the LLD's build notes. A person with network access does this; nothing is guessed. — ↩ rollbackable
2. Add the nullable fields revision and sha256 to ModelChoice with their checks, and update the tests that build a local choice to carry a pin. — ↩ rollbackable
3. Let the config loader accept the two keys in a model table, and set the pinned values on the two defaults. — ↩ rollbackable
4. Add the ModelFetcher and ModelStore protocols to common, and the models package with the path rule, LocalModelStore and HttpxFetcher, with their tests. — ↩ rollbackable
5. Extend the architecture test to the new package. The live check of the two pins is reported by the builder, not run by the gate. — ↩ rollbackable

**Backward compat:** A config file that names a local model without revision and sha256 stops validating: loading it raises invalid_configuration naming the missing field. A config that names no model, or only the defaults, keeps working because the defaults are pinned. No release or installer has shipped, so no deployed config is known to be affected; the change is recorded as an amendment to the core epic 48baae126251975e.

## 7. Alternatives considered

### 7.1 a1: Pin fields on ModelChoice — **CHOSEN**

ModelChoice gains revision and sha256; the defaults carry real pins; a new package downloads, verifies and keeps the file.

Add two fields to ModelChoice, revision and sha256, both required for a local model and absent for an external one, and read them in the config loader. DEFAULT_EMBEDDING_MODEL and DEFAULT_INFERENCE_MODEL carry the pinned values. A new core package, models, holds a ModelStore that takes a ModelChoice and the model_dir, returns the path of the file when it is present and its checksum matches, and otherwise downloads it through a Fetcher protocol into a temporary file, checks the checksum, and moves it into model_dir/provider/model/file. The HTTP download sits in one adapter behind the protocol. A mismatch, a failed download or a missing pin raises a Failure and removes the temporary file; no other model is tried.

### 7.2 a2: Pins in a bundled manifest

ModelChoice stays as it is; a manifest in the package maps known models to pins, and an unknown model is refused.

Leave ModelChoice and the loader unchanged. A new models package holds a manifest, a table in code that maps (provider, model, file) to a revision and a checksum for each supported model, starting with the two defaults. The ModelStore looks the choice up in the manifest, downloads through the Fetcher protocol, verifies and keeps the file as in a1. A choice not in the manifest fails with an invalid_configuration Failure that names it.

**Rejected because:** Smaller, but it narrows M4 and splits the pin from the choice.

### 7.3 a3: Manifest with config override

A bundled manifest pins the known models, and optional revision and sha256 fields in config pin any other model.

Combine a1 and a2. ModelChoice gains optional revision and sha256; when both are absent the ModelStore takes the pin from the bundled manifest for the known defaults, and when the model is unknown and no pin is given it fails. When one is given without the other it fails. Download, verification and keeping are as in a1.

**Rejected because:** Meets both but adds two sources of a pin and the most code, beyond what the story asks.

## 8. References

- **[[c1]]** `analyze-bundle` `s1 capability-discovery bundle` — "No clear match for download, pinning or checksum. Reusable: ModelChoice, the defaults, model_dir, and the Embedder and InferenceModel protocols."
- **[[c2]]** `code` `src/agent_pfc/core/common/settings.py:26-46` — "ModelChoice is frozen with mode, provider, model and file; a local choice requires file and names its download place by relative names alone."
- **[[c3]]** `code` `tests/test_settings.py` — "Existing tests of ModelChoice, to be extended with the pin fields."
- **[[c4]]** `step-output` `s3 winner a1` — "Chosen by the owner on 2026-12-07."
- **[[c5]]** `doc` `docs/REQUIREMENTS.md#8-models-and-installation` — "M1 to M4 and M9."

## 9. Open questions

- The story has no acceptance criteria; ac1 to ac6 in the test strategy were derived from M1 to M4 and M9 and need the owner's confirmation.
- The real revision and SHA-256 of the two default files are not known and must be fetched from the model host before the build; the owner or a person with network access supplies them.
- Some default models at the host may be gated and need an access token. Keys from the environment are M15, still Proposed, so this story designs no token handling; a gated default would fail to download with backend_failed.
- ensure hashes the present file on every call, which costs seconds for a multi-gigabyte model at each start. Whether to cache a verified result is left to the model runtime module.
- The cited default pins and the dm2 invariant (the defaults stay Qwen3 Embedding 0.6B and Gemma 4 E2B) should be cited at the amendment to the core epic.
