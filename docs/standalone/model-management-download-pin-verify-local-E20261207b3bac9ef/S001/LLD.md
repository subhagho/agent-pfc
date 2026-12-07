<!-- insrc:artifact LLD-b3bac9ef0125bb29-s1 -->

# LLD: STORY-b3bac9ef0125bb29-s1 — Model management: download, pin and verify local models from a repo manifest

## Summary

**Epic:** `model-management-download-pin-verify-local`
**HLD base run:** `wf-1796627096098-ti6vyw`
**HLD effective hash:** `b3bac9ef0125...`

The supported local models, with the revision and SHA-256 of each file, are listed in a manifest file kept in the repo and read at runtime. A new models package looks a chosen model up in that manifest and refuses one that is not listed. It then makes sure the file is present and correct: it returns the path when the file's checksum matches, and otherwise downloads the pinned revision to a temporary file, checks it, and moves it into place. A wrong checksum, a failed or refused download or an unlisted model is raised as a Failure, and no other model is ever tried in its place. ModelChoice and the configuration are unchanged.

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

### 2.1 `ManifestEntry`

```typescript
@dataclass(frozen=True, kw_only=True) class ManifestEntry: provider: str; model: str; file: str; revision: str; sha256: str
```

**Parameters:**
- `provider: str` — Who supplies the model, as in ModelChoice.provider.
- `model: str` — The model name, as in ModelChoice.model.
- `file: str` — The file of the model, as in ModelChoice.file.
- `revision: str` — The pinned revision, a commit id at the host, with no whitespace.
- `sha256: str` — The checksum of the file: 64 lowercase hexadecimal characters.

**Returns:** `ManifestEntry` — A checked pin for one file of one model.

**Errors:**
- `Failure(invalid_configuration)` when A name breaks the ModelChoice rules for a local download, revision is blank or holds whitespace, or sha256 is not 64 lowercase hexadecimal characters.

**Postconditions:**
- An entry that exists is fully checked

### 2.2 `ModelManifest`

```typescript
class ModelManifest: def __init__(self, entries: tuple[ManifestEntry, ...]) -> None; def pin_for(self, choice: ModelChoice) -> ManifestEntry
```

**Parameters:**
- `entries: tuple[ManifestEntry, ...]` — The supported models; none repeats a provider, model and file.
- `choice: ModelChoice` — A local choice to look up by provider, model and file.

**Returns:** `ManifestEntry` — The pin of the listed model.

**Errors:**
- `Failure(invalid_configuration)` when Two entries name the same provider, model and file, or the choice is not listed. The message names the model.

**Preconditions:**
- choice.mode is local

**Postconditions:**
- A choice that is not listed is never given a pin

### 2.3 `parse_manifest`

```typescript
def parse_manifest(text: str) -> ModelManifest
```

**Parameters:**
- `text: str` — The TOML text of a manifest: an array of tables named models with the five ManifestEntry keys.

**Returns:** `ModelManifest` — The checked manifest. Pure: no file is read.

**Errors:**
- `Failure(invalid_configuration)` when The text is not valid TOML, a table has a missing or unknown key, or an entry is invalid.

**Postconditions:**
- The failure message names the entry or key at fault and never repeats the text

### 2.4 `load_packaged_manifest`

```typescript
def load_packaged_manifest() -> ModelManifest
```

**Returns:** `ModelManifest` — The manifest shipped in the repo, read from the package at runtime.

**Errors:**
- `Failure(invalid_configuration)` when The shipped file is missing, unreadable or invalid.

**Postconditions:**
- Reads src/agent_pfc/core/models/manifest.toml through importlib.resources and passes it to parse_manifest

### 2.5 `ModelFetcher`

```typescript
class ModelFetcher(Protocol): def fetch(self, entry: ManifestEntry, destination: PurePath) -> None
```

**Parameters:**
- `entry: ManifestEntry` — The pinned file to obtain.
- `destination: PurePath` — A new temporary file the store owns.

**Returns:** `None` — The whole file at the pinned revision has been written to destination.

**Errors:**
- `Failure(backend_failed)` when The host cannot be reached, refuses access (a gated model), answers with an error, or the transfer breaks off.
- `Failure(invalid_configuration)` when The provider is not one the fetcher supports.

**Postconditions:**
- Nothing is read from any other revision or model

### 2.6 `ModelStore`

```typescript
class ModelStore(Protocol): def ensure(self, choice: ModelChoice) -> PurePath
```

**Parameters:**
- `choice: ModelChoice` — The local model to make ready.

**Returns:** `PurePath` — The path of the model file, under model_dir/provider/model/file, whose SHA-256 equals the manifest pin.

**Errors:**
- `Failure(invalid_configuration)` when The choice is external or is not listed in the manifest.
- `Failure(backend_failed)` when The download fails or is refused, the downloaded file's checksum differs from the pin, or the folder cannot be written. The message names the model and never holds a path outside model_dir.

**Preconditions:**
- choice is valid

**Postconditions:**
- The returned file has been checked against the pin in this call
- A file that failed the check is not left in place under its final name
- No other model or revision is used on any failure
- Nothing about a verified file is cached between calls

### 2.7 `LocalModelStore`

```typescript
class LocalModelStore: def __init__(self, model_dir: PurePath, manifest: ModelManifest, fetcher: ModelFetcher) -> None
```

**Parameters:**
- `model_dir: PurePath` — Locations.model_dir.
- `manifest: ModelManifest` — The supported models and their pins.
- `fetcher: ModelFetcher` — How bytes are obtained; faked in tests.

**Returns:** `LocalModelStore` — The ModelStore for one model folder.

**Preconditions:**
- model_dir is absolute

**Postconditions:**
- Nothing is read or written until ensure is called

### 2.8 `HttpxFetcher`

```typescript
class HttpxFetcher: def __init__(self, timeout: float = 30.0, chunk_bytes: int = 1_048_576) -> None
```

**Parameters:**
- `timeout: float` _(optional)_ — Seconds without a byte before the transfer fails.
- `chunk_bytes: int` _(optional)_ — How many bytes are written at a time.

**Returns:** `HttpxFetcher` — A ModelFetcher for the huggingface provider, built on httpx.

**Postconditions:**
- Streams to destination in chunks, so a model never has to fit in memory
- Requests the URL of the pinned revision only
- Sends no credentials

## 3. Data model changes

### 3.1 `ManifestEntry` — new

One pinned file: provider, model, file, revision and sha256, with the checks above. Keyed by provider, model and file, which are the names ModelChoice already uses to say where a download is kept.

**Call sites:**
- `src/agent_pfc/core/common/settings.py:26-46`

### 3.2 `manifest.toml` — new

A data file in the package at src/agent_pfc/core/models/manifest.toml: an array of tables named models, one per supported local model file, with the five keys of ManifestEntry. It starts with the two defaults, Qwen3 Embedding 0.6B and Gemma 4 E2B. Its real revisions and checksums are put in by a person with network access, not guessed.

**Call sites:**
- `src/agent_pfc/core/config/loader.py:23-34`

### 3.3 `models package` — new

New package src/agent_pfc/core/models with the manifest, the store and the fetcher; the two protocols sit in src/agent_pfc/core/common/models.py. The package depends on common and utils only, and httpx stays inside the fetcher module. ModelChoice, the loader and Locations are unchanged and only read.

**Call sites:**
- `src/agent_pfc/core/locations/layout.py:26`
- `tests/test_architecture.py:741`

## 4. Error paths

**Error cases**

- **The chosen model is not in the manifest** (terminal)
  - Detection: ModelManifest.pin_for looks the choice up by provider, model and file and finds no entry.
  - Response: Raise Failure(invalid_configuration) naming the model, before any request or file is touched.
  - User impact: An unsupported model is refused at start with a message that says so.
- **The manifest file is missing, unreadable, or has a bad entry** (terminal)
  - Detection: load_packaged_manifest fails to read the resource, or parse_manifest meets a TOML error, a missing or unknown key, a bad sha256 or a repeated entry.
  - Response: Raise Failure(invalid_configuration) naming the entry or key, never repeating the file text.
  - User impact: The installation is broken and the message says which part of the manifest.
- **The downloaded file's checksum differs from the pin** (recoverable)
  - Detection: LocalModelStore hashes the temporary file with SHA-256 after fetch and compares the hex digest with entry.sha256.
  - Response: Delete the temporary file and raise Failure(backend_failed) naming the model and saying the checksum did not match. Nothing is moved into place and no other model or revision is tried.
  - User impact: The model is not available; the message says why.
- **The host cannot be reached or the transfer breaks off** (recoverable)
  - Detection: HttpxFetcher catches httpx transport errors, a read timeout and a broken stream.
  - Response: Delete the temporary file and raise Failure(backend_failed) with the model name. There is no retry in this story.
  - User impact: The model is not available until the network is back; a later ensure starts again.
- **The host refuses access, as for a gated model** (terminal)
  - Detection: HttpxFetcher sees a 401 or 403 status before reading the body.
  - Response: Delete the temporary file and raise Failure(backend_failed) saying access to the model was refused. No credentials are sent or asked for.
  - User impact: A gated model cannot be downloaded; the message says access was refused.
- **The host answers with another error status** (recoverable)
  - Detection: HttpxFetcher checks the status code of the response before streaming.
  - Response: Raise Failure(backend_failed) naming the model and the status code only.
  - User impact: The model is not available; the code helps to tell a wrong pin from an outage.
- **A file is present under the final name but its checksum differs (damaged or edited)** (recoverable)
  - Detection: ensure hashes the present file before returning it.
  - Response: Do not use it. Download the pinned revision to a temporary file, verify it, and replace the present file only after it verifies. If that fails the present file is left untouched and the Failure is raised.
  - User impact: A damaged model is repaired, or reported.
- **ensure is given an external choice** (terminal)
  - Detection: choice.mode is checked first.
  - Response: Raise Failure(invalid_configuration) saying an external model is not downloaded.
  - User impact: A mistake in the calling code is named at once.
- **The folder cannot be written (no space, no permission, read-only)** (recoverable)
  - Detection: OSError on creating the folder, writing or moving the temporary file.
  - Response: Delete the temporary file if it exists and raise Failure(backend_failed) naming the model, never the OS error text or a path outside model_dir.
  - User impact: The model is not available; the user frees space or fixes permissions.
- **The fetcher does not support the provider** (terminal)
  - Detection: HttpxFetcher checks entry.provider before any request.
  - Response: Raise Failure(invalid_configuration) naming the provider, with no request made.
  - User impact: A manifest entry for another host fails at the first ensure, not mid-download.
- **A temporary file from an earlier interrupted download is present** (recoverable)
  - Detection: The temporary name is fixed per model (file plus a .part suffix); ensure finds it.
  - Response: Discard it and start a fresh download, since its bytes cannot be trusted.
  - User impact: None beyond a restart of the download.

**Edge cases**

| Input | Expected |
| :--- | :--- |
| Two ensure calls for the same model at once (two processes) | The temporary file is created exclusively; the second call fails with backend_failed saying a download is in progress, and does not touch the first's file. |
| A sha256 in the manifest with capital letters or surrounding spaces | parse_manifest refuses it as invalid_configuration; the pin is compared as exact lowercase hex. |
| A revision that is a branch name such as main | It is accepted as text, since the manifest check cannot tell a commit from a branch; the manifest should hold commit ids, and the checksum still guards the bytes. |
| A file of the right checksum that is already present | ensure returns its path after hashing it and makes no request. |
| A model of several gigabytes | Fetch and hash stream in chunks, so memory use does not grow with the file. |
| The same model file listed twice in the manifest | ModelManifest refuses it as invalid_configuration, so a pin is never ambiguous. |
| An empty manifest | It is valid; every local choice is then refused as not listed. |

**Invariants to preserve**

- A local ModelChoice names its download place by relative names alone: provider is one folder, no ':' in any name, nothing leads out of the model folder. The store joins model_dir/provider/model/file and ManifestEntry applies the same name rules, so a manifest cannot lead out of it. [[c2]]
- A failed model is never answered by another model: the InferenceModel contract raises backend_failed and tries no other model; the store keeps to the same rule for downloads. [[c2]]
- model_dir is the one folder for model files, set by locations/layout.py as root/models; the store writes nowhere else. [[c1]]
- The defaults stay Qwen3 Embedding 0.6B for embeddings and Gemma 4 E2B for inference, both from huggingface, chosen by configuration; ModelChoice and the loader are not changed. [[c1]]
- Only the httpx transport module may import httpx today; the architecture test is changed to allow the one new fetcher module and no other. [[c3]]

## 5. Test strategy

**Test framework:** `pytest, as in tests/ (test_settings.py, test_config.py, test_locations.py, test_model_interfaces.py, test_architecture.py); mypy over the whole tree. The fetcher is faked behind the ModelFetcher protocol, and HttpxFetcher is tested with httpx.MockTransport, as the HTTP client was in the core epic.`

**Test levels**

- **unit** — Prove the manifest rules and the store's decisions with no network.
  - Subjects: `parse_manifest accepts a valid manifest and an empty one`, `parse_manifest refuses bad TOML, a missing or unknown key, a bad sha256, a blank or spaced revision, a name that breaks the download rules, and a repeated entry`, `ModelManifest.pin_for returns the pin of a listed choice and refuses an unlisted one naming the model`, `The shipped manifest loads and lists the default embedding and inference models`, `LocalModelStore.ensure refuses an external choice and an unlisted choice before any request`, `LocalModelStore.ensure returns the path without a fetch when the file's checksum matches`, `LocalModelStore.ensure downloads, verifies and moves into place when the file is absent`, `LocalModelStore.ensure replaces a present file with a wrong checksum only after a verified download`, `A checksum mismatch, a failed fetch and an unwritable folder each raise backend_failed and leave no temporary file and no file under the final name`, `A stale .part file is discarded, and a second ensure while one is held fails and leaves it alone`, `ensure hashes the present file on every call`
  - Fixtures: `A fake ModelFetcher that writes given bytes or raises`, `tmp_path as model_dir`, `A ModelManifest built from the SHA-256 of the fake bytes`
- **integration** — Prove the HTTP adapter against a mocked host.
  - Subjects: `HttpxFetcher requests only the URL of the pinned revision and sends no credentials`, `HttpxFetcher streams a body larger than one chunk to the destination`, `HttpxFetcher turns a connection error, a timeout and a non-success status into backend_failed`, `HttpxFetcher turns a 401 and a 403 into backend_failed saying access was refused`, `HttpxFetcher refuses a provider other than huggingface with invalid_configuration and makes no request`
  - Fixtures: `httpx.MockTransport`
- **contract** — Keep the architecture rules: the models package depends on common and utils only, and only the transport and the fetcher import httpx.
  - Subjects: `tests/test_architecture.py covers the new package and its httpx allowance`
- **live** — Prove the real pins in the shipped manifest against the real host. Not run by the gate.
  - Subjects: `Each manifest entry's file at its pinned revision hashes to its pinned sha256`
  - Fixtures: `Network access and a large download; reported by the builder, not run by the gate`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_models_manifest.py: every local model is a manifest entry with a revision and sha256, and an unlisted choice is refused naming the model`, `tests/test_models_manifest.py: the shipped manifest lists the default models` |
| `ac2` | `tests/test_models_store.py: a model that is absent is downloaded, verified and kept at model_dir/provider/model/file`, `tests/test_models_store.py: a present file with the right checksum is returned with no fetch` |
| `ac3` | `tests/test_models_store.py: a checksum mismatch raises backend_failed and leaves nothing in place`, `tests/test_models_store.py: a present file with a wrong checksum is replaced only after a verified download` |
| `ac4` | `tests/test_models_store.py: a failed fetch raises backend_failed and no other model or revision is requested`, `tests/test_models_fetcher.py: only the URL of the pinned revision is requested` |
| `ac5` | `tests/test_models_fetcher.py: a body larger than one chunk is streamed to the destination`, `tests/test_models_fetcher.py: connection error, timeout, refused access and error status become backend_failed` |
| `ac6` | `tests/test_models_manifest.py: the default embedding and inference models in config/loader.py are both in the shipped manifest`, `tests/test_architecture.py: the models package depends on common and utils only` |

## 6. Migration

**State before:** A local ModelChoice names provider, model and file (src/agent_pfc/core/common/settings.py:26-46). The loader supplies defaults for Qwen3 Embedding 0.6B and Gemma 4 E2B (src/agent_pfc/core/config/loader.py:23-34), and model_dir is root/models (src/agent_pfc/core/locations/layout.py:26). Nothing downloads, verifies or keeps a model file, and nothing lists supported models or their pins. Only src/agent_pfc/core/client/httpx_transport.py may import httpx (tests/test_architecture.py:741).

**State after:** A models package reads a manifest in the repo that lists the supported local models with the revision and SHA-256 of each file. LocalModelStore looks a choice up in it, refuses an unlisted one, and makes the file present and checked, or raises a Failure. ModelChoice, the loader and Locations are unchanged. The architecture test allows the one new fetcher module to import httpx.

**Zero downtime:** yes — **Data rewrite:** no

**Steps**

1. Add the ModelFetcher and ModelStore protocols to common, and ManifestEntry, ModelManifest and parse_manifest to the new models package, with their tests. — ↩ rollbackable
2. Add the manifest data file to the package and load_packaged_manifest, with the entries for the two defaults filled in by a person with network access from the model host. Nothing is guessed. — ↩ rollbackable _(needs: `real revision and SHA-256 of the two default files`)_
3. Add LocalModelStore, with its tests against a fake fetcher. — ↩ rollbackable
4. Add HttpxFetcher, with its tests against a mocked host, and extend the architecture test to allow that one module to import httpx and to cover the new package. — ↩ rollbackable
5. Check that the manifest file is included in the built package. The live check of the shipped pins is reported by the builder, not run by the gate. — ↩ rollbackable

**Backward compat:** No existing public API changes: ModelChoice, the loader and Locations are only read. The new package adds names and nothing is removed. The one rule that changes is the architecture test, which now allows a second module to import httpx. No config file or stored data is affected.

## 7. Alternatives considered

### 7.1 a1: TOML manifest in the package — **CHOSEN**

A models.toml file ships in the repo, is read at runtime, and maps each supported local model to its revision and SHA-256.

A data file src/agent_pfc/core/models/manifest.toml lists each supported local model by provider, model and file with its revision and sha256. A ModelManifest reads it with tomllib through importlib.resources, checks every entry, and answers pin_for(choice). LocalModelStore takes the manifest, the model_dir and a ModelFetcher; ensure looks the choice up first and refuses an unlisted one, then returns the file if its checksum matches, and otherwise downloads the pinned revision to a .part file, verifies it, and moves it into place. ModelChoice and the loader are unchanged. HttpxFetcher is the one new module that imports httpx.

### 7.2 a2: Python table in the code

The manifest is a constant in a Python module beside the store.

A module holds a tuple of frozen ManifestEntry values, one per supported local model, and the store looks the choice up in it. Nothing is read from a file. The rest is as in a1.

**Rejected because:** Smallest, but it hard-codes the pins.

### 7.3 a3: Manifest path in config

The manifest is a file whose path comes from config, with the repo's file as the default.

As in a1, and a new models.manifest setting in config.toml names another file to read. The loader and settings gain that field.

**Rejected because:** Goes beyond the story: it changes the core settings and admits unlisted models.

## 8. References

- **[[c1]]** `analyze-bundle` `s1 capability-discovery bundle` — "No clear match for download, pinning, checksum or a manifest. Reusable: ModelChoice, the defaults, model_dir, and the Embedder and InferenceModel protocols."
- **[[c2]]** `code` `src/agent_pfc/core/common/settings.py:26-46` — "ModelChoice is frozen with mode, provider, model and file; a local choice requires file and names its download place by relative names alone."
- **[[c3]]** `code` `tests/test_architecture.py:741` — "Only the httpx transport module may import httpx; the new fetcher module needs the rule changed."
- **[[c4]]** `step-output` `s3 winner a1` — "Chosen with the owner's answers of 2026-12-07."
- **[[c5]]** `doc` `docs/REQUIREMENTS.md#8-models-and-installation` — "M1 to M4 and M9."

## 9. Open questions

- The real revision and SHA-256 of the two default files are not known and must be fetched from the model host before the manifest entries can be written; a person with network access supplies them or the builder reports them.
- The shipped manifest file must be included in the built package by uv_build; this is checked in the last migration step.

## Resolved questions

- `qab3208d3` — The real revision and SHA-256 of the two default files are not known and must be fetched from the model host before the manifest entries can be written; a person with network access supplies them or the builder reports them.
  - **resolved**: Person supplies metadata — Owner decision 2026-12-07: use the revision and SHA-256 read from the host's response headers (Qwen3 Embedding 370f27d7550e0def9b39c1f16d3fbaa13aa67728 / 06507c7b42688469c4e7298b0a1e16deff06caf291cf0a5b278c308249c3e439; Gemma 675cff42a74c774d6cb76f76d8eacb49b48c9b93 / fa401b55b07ee70a54c6dae3903c783a6e65064312529ea57175cb5f8dec6634). The bytes are not hashed; the live check is reported by the builder. _(2026-12-07T12:39:32.606Z)_
- `qc607e8e1` — The shipped manifest file must be included in the built package by uv_build; this is checked in the last migration step.
  - **resolved**: Package-local manifest — manifest.toml already lives inside the package tree at src/agent_pfc/core/models/, so no move is needed; the build task verifies it is in the built wheel. _(2026-12-07T12:39:46.308Z)_

## Citations

- **[[c1]]** `analyze-bundle` `s1 capability-discovery bundle` — "No clear match for download, pinning, checksum or a manifest. Reusable: ModelChoice, the defaults, model_dir, and the Embedder and InferenceModel protocols."
- **[[c2]]** `code` `src/agent_pfc/core/common/settings.py:26-46` — "ModelChoice is frozen with mode, provider, model and file; a local choice requires file and names its download place by relative names alone."
- **[[c3]]** `code` `tests/test_architecture.py:741` — "Only the httpx transport module may import httpx; the new fetcher module needs the rule changed."
- **[[c4]]** `step-output` `s3 winner a1` — "Chosen with the owner's answers of 2026-12-07."
- **[[c5]]** `doc` `docs/REQUIREMENTS.md#8-models-and-installation` — "M1 to M4 and M9."
