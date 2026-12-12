<!-- insrc:artifact LLD-de057c1fc695d768-s1 -->

# LLD: STORY-de057c1fc695d768-s1 — Fix the module 3 defects found by the critical review (ISSUE-de057c1fc695d768)

## Summary

**Epic:** `fix-module-3-defects-found-critical`
**HLD base run:** `wf-1797085491956-l74gph`
**HLD effective hash:** `8748d28d166d...`

The model store hands each loader what it checked: the path, the SHA-256 and the file's identity, so a start reads each model file once and a file changed before the load ends is refused. Each model gets a thread setting and a GPU layer setting, by default half the cores and every layer on the GPU. A context overflow is reported as invalid input, the header probe is closed, a test holds the stand-ins to the installed llama.cpp, the live check runs on every platform, and what was checked for the Qwen3 query prefix is written down.

## Contents

1. [HLD context](#1-hld-context)
2. [Contract details](#2-contract-details)
3. [Data model changes](#3-data-model-changes)
4. [Error paths](#4-error-paths)
5. [Test strategy](#5-test-strategy)
6. [Migration](#6-migration)
7. [Alternatives considered](#7-alternatives-considered)
8. [References](#8-references)

## 1. HLD context

**Framework:** Standalone feature — no parent HLD. Design directly against the repo, grounded on the s1 analyze passes. There are no HLD shared contracts to honour.
**Rollout phase:** standalone

## 2. Contract details

**Surface level:** internal-shared

### 2.1 `ModelStore.ensure`

```typescript
def ensure(self, choice: ModelChoice) -> VerifiedModel
```

**Parameters:**
- `choice: ModelChoice` — The local model to make present.

**Returns:** `VerifiedModel` — The path of the file, its SHA-256, which equals the pin, and the file's identity, taken before the hash that passed began.

**Errors:**
- `Failure(invalid_configuration)` when The choice is external or not listed.
- `Failure(backend_failed)` when As before: the file cannot be read, downloaded, verified or written.

**Preconditions:**
- As before.

**Postconditions:**
- The file is hashed once by this call when it is already present and right.
- Any change to the file after the identity was taken that alters its device, inode, size or modification time shows as a different identity.

### 2.2 `build_embedder`

```typescript
def build_embedder(settings: Settings, store: ModelStore) -> Embedder
```

**Parameters:**
- `settings: Settings` — The choice, context size and compute settings of the embedding model.
- `store: ModelStore` — Gives the verified file.

**Returns:** `Embedder` — Unchanged.

**Errors:**
- `Failure` when As before.

**Preconditions:**
- As before.

**Postconditions:**
- The signature is unchanged; it passes the verified model and settings.embedding_compute to the loader.

### 2.3 `build_inference_model`

```typescript
def build_inference_model(settings: Settings, store: ModelStore) -> InferenceModel
```

**Parameters:**
- `settings: Settings` — The choice, context size and compute settings of the inference model.
- `store: ModelStore` — Gives the verified file.

**Returns:** `InferenceModel` — Unchanged.

**Errors:**
- `Failure` when As before.

**Preconditions:**
- As before.

**Postconditions:**
- The signature is unchanged; it passes the verified model and settings.inference_compute to the loader.

### 2.4 `LlamaEmbedder.load`

```typescript
@classmethod def load(cls, model_name: str, model: VerifiedModel, context_tokens: int, compute: ComputeSettings) -> LlamaEmbedder
```

**Parameters:**
- `model_name: str` — provider/model.
- `model: VerifiedModel` — The file the store checked.
- `context_tokens: int` — The size the model is loaded for.
- `compute: ComputeSettings` — Threads and GPU layers.

**Returns:** `LlamaEmbedder` — Its fingerprint's model_digest is model.sha256; the file is not read again for it.

**Errors:**
- `Failure(backend_failed)` when llama.cpp is missing or cannot load the file, the model has no embedding size, or the file's identity after the load differs from model.identity.
- `Failure(invalid_configuration)` when The model was trained for fewer tokens than context_tokens.

**Preconditions:**
- model came from ModelStore.ensure.

**Postconditions:**
- llama.cpp is given n_threads and n_threads_batch, both the thread count in effect, and n_gpu_layers.
- A model that is refused after it was loaded is closed.

### 2.5 `LlamaInferenceModel.load`

```typescript
@classmethod def load(cls, model_name: str, model: VerifiedModel, context_tokens: int, compute: ComputeSettings) -> LlamaInferenceModel
```

**Parameters:**
- `model_name: str` — provider/model.
- `model: VerifiedModel` — The file the store checked.
- `context_tokens: int` — The size the model is loaded for.
- `compute: ComputeSettings` — Threads and GPU layers.

**Returns:** `LlamaInferenceModel` — Unchanged. Its complete() raises invalid_input when the context overflows: llama.cpp refuses the prompt as longer than the context, or cuts the answer short of its own token limit so that it is no JSON object.

**Errors:**
- `Failure(backend_failed)` when llama.cpp is missing or cannot load the file, or the file's identity after the load differs from model.identity.
- `Failure(invalid_configuration)` when The model was trained for fewer tokens than context_tokens.

**Preconditions:**
- model came from ModelStore.ensure.

**Postconditions:**
- llama.cpp is given n_threads, n_threads_batch and n_gpu_layers as for the embedder.
- A model that is refused after it was loaded is closed.

### 2.6 `require_loadable_context`

```typescript
def require_loadable_context(llama_cpp: Any, model_name: str, path: PurePath, requested: int) -> None
```

**Parameters:**
- `llama_cpp: Any` — The library, passed in.
- `model_name: str` — For the message.
- `path: PurePath` — The file whose header is read.
- `requested: int` — The context asked for.

**Returns:** `None` — Returns when the file allows the context.

**Errors:**
- `Failure(invalid_configuration)` when The file says the model was trained for fewer tokens.

**Preconditions:**
- As before.

**Postconditions:**
- The header probe is closed before the function returns or raises.

## 3. Data model changes

### 3.1 `VerifiedModel` — new

A frozen value in common: path, sha256, identity. It is what ModelStore.ensure returns and what the loaders take; it replaces the bare path in that protocol, and every implementation and fake of ModelStore changes with it.

**Call sites:**
- `src/agent_pfc/core/common/models.py:84-104`
- `src/agent_pfc/core/models/store.py:41-75`
- `src/agent_pfc/core/runtime/factory.py:31-32`
- `src/agent_pfc/core/runtime/factory.py:49-50`
- `tests/test_runtime_factory.py:48-70`

### 3.2 `FileIdentity` — new

A frozen value in utils with one function that reads it from a path: device, inode, size and modification time in nanoseconds. The store and the runtime both use it; neither depends on the other.

**Call sites:**
- `src/agent_pfc/core/models/store.py:41-75`
- `src/agent_pfc/core/runtime/llama_embedder.py:91-103`
- `src/agent_pfc/core/runtime/llama_inference.py:80-86`

### 3.3 `ComputeSettings` — new

A frozen value in common/settings.py: threads, a whole number of one or more, or none for half the cores and at least one; gpu_layers, a whole number of -1 or more, -1 meaning every layer, default -1. One pure function in the runtime turns it and the core count into llama.cpp's n_threads, n_threads_batch and n_gpu_layers, for both loaders.

**Call sites:**
- `src/agent_pfc/core/common/settings.py:155-203`
- `src/agent_pfc/core/runtime/llama_embedder.py:91-103`
- `src/agent_pfc/core/runtime/llama_inference.py:80-86`

### 3.4 `Settings` — field-add

Settings gains inference_compute and embedding_compute, each a ComputeSettings with the defaults. The settings file takes models.inference.threads, models.inference.gpu_layers, models.embedding.threads and models.embedding.gpu_layers, each of which may be set alone and keeps the default model, as context_tokens does. An unset threads key is how the default is chosen.

**Call sites:**
- `src/agent_pfc/core/common/settings.py:155-203`
- `src/agent_pfc/core/config/loader.py:90-110`

### 3.5 `max_input_tokens` — invariant-change

The budget is unchanged, context - context//4 - 64. It is an estimate of the chat template and no longer assumed to be exact: the pinned gemma file's template adds 10 to 12 tokens, and a model whose template adds more gives invalid_input, not backend_failed.

**Call sites:**
- `src/agent_pfc/core/runtime/llama_inference.py:14-25`
- `src/agent_pfc/core/runtime/llama_inference.py:100-137`

## 4. Error paths

**Error cases**

- **The model file is replaced or rewritten after the store checked it and before the load ended** (recoverable)
  - Detection: After llama_cpp.Llama returns, the loader reads the file's identity again and compares it with the one in the VerifiedModel.
  - Response: The loaded model is closed and backend_failed says the model's file changed while it was loaded; no path is in the message.
  - User impact: The model is not available until it is built again, which checks the new file.
- **The file is gone or cannot be stat'ed after the load** (recoverable)
  - Detection: Reading the identity raises OSError.
  - Response: The same backend_failed as a changed file, with the model closed.
  - User impact: As above.
- **The GPU cannot hold the layers asked for** (recoverable)
  - Detection: llama.cpp raises while loading.
  - Response: backend_failed 'could not be loaded', as any load error; the settings documentation says to set gpu_layers to 0 or a smaller number. Some GPU drivers end the process instead, which no code can turn into a Failure.
  - User impact: The model does not load until gpu_layers is lowered.
- **The prompt, with its chat template, is longer than the context** (recoverable)
  - Detection: create_chat_completion raises ValueError whose message says the requested tokens exceed the context window.
  - Response: invalid_input 'the instructions and text are too long'; nothing of the library's message is repeated.
  - User impact: The caller shortens the text.
- **The prompt leaves too little room and the answer is cut short** (recoverable)
  - Detection: The answer is no JSON object, finish_reason is 'length' and completion_tokens is below the max_tokens asked for.
  - Response: invalid_input with the same message.
  - User impact: The caller shortens the text.
- **The answer reaches its own token limit** (recoverable)
  - Detection: finish_reason is 'length' and completion_tokens equals max_tokens.
  - Response: backend_failed 'gave no answer' when it is no JSON object, as before.
  - User impact: As before.
- **The settings file has a thread count below 1, a GPU layer count below -1, or either of another type** (recoverable)
  - Detection: ComputeSettings checks its values when the settings are built.
  - Response: The loader's invalid_configuration Failure naming the settings file and the key.
  - User impact: The process does not start until the file is corrected.

**Edge cases**

| Input | Expected |
| :--- | :--- |
| A machine with one core, or one that does not report its cores | One thread. |
| gpu_layers 0 | Nothing is offloaded; the models run on the CPU with the thread setting. |
| gpu_layers -1 with a llama.cpp built without GPU support | The setting is ignored by llama.cpp and the model runs on the CPU. |
| A model file that is a symbolic link to a file elsewhere | The identity is that of the file it points to, before and after. |
| An external model choice | Refused before anything is fetched or loaded, as before; its compute settings are unused. |
| tests/live/check_models.py on Windows | It runs; peak memory is printed as not measured. |

**Invariants to preserve**

- A file is used only when its SHA-256 equals the pin; a failure never substitutes another model. [[c3]]
- Errors of the model backends name the model and repeat no path, library text or input text. [[c3]]
- Only llama_embedder.py and llama_inference.py import llama_cpp, and only when a model is loaded; the runtime package depends on common and utils only. [[c6]]
- An external choice is refused before the store is called, and each local model is loaded with its own context size. [[c2]]
- No text is embedded cut short, and input over max_input_tokens is refused before the model is called. [[c3]]

## 5. Test strategy

**Test framework:** `pytest`

**Test levels**

- **unit** — Each rule on its own, with the hand-written fakes and the stand-in llama_cpp module.
  - Subjects: `ComputeSettings accepts its range and refuses the rest, and the settings file reads threads and gpu_layers for each model alone`, `The llama.cpp options give half the cores and at least one when threads is unset, and pass gpu_layers, and both loaders pass them on`, `ensure returns the path, the pinned SHA-256 and the identity, and hashes a present file once`, `Each loader refuses and closes a model whose file changed during the load, and the embedder takes its digest from the store without reading the file`, `A context overflow is invalid_input, both a refused prompt and a cut answer, and other model errors stay backend_failed`, `The header probe is closed whether the context is allowed or refused`, `The live script loads and measures nothing but memory without the Unix-only resource module`, `The Qwen3 prefix record names the prefix the embedder adds`
  - Fixtures: `The existing fakes and stand-in module, extended to record close and the constructor's arguments`
- **contract** — The stand-ins against the installed library.
  - Subjects: `Every argument the loaders pass and every method the fakes stand in for is a named parameter of the installed llama_cpp, and its overflow message is still there`
  - Fixtures: `The installed llama_cpp; skipped with a stated reason when it cannot be imported`
- **live** — The real models on this machine, which the suite does not load.
  - Subjects: `tests/live/check_models.py passes with the pinned files on the GPU default and with gpu_layers 0, and gives the figures of the Qwen3 prefix record`
  - Fixtures: `The two pinned model files and several GB of memory`
- **integration** — Nothing else broke.
  - Subjects: `The whole test suite passes, mypy reports no issues, and the architecture test holds`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_settings.py: compute settings`, `tests/test_config.py: threads and gpu_layers of each model`, `tests/test_runtime_embedder.py: the options passed to llama.cpp`, `tests/test_runtime_inference.py: the options passed to llama.cpp` |
| `ac2` | `tests/test_models_store.py: ensure returns the verified file and hashes it once`, `tests/test_runtime_embedder.py: a file changed during the load is refused`, `tests/test_runtime_inference.py: a file changed during the load is refused` |
| `ac3` | `tests/test_runtime_inference.py: a context overflow is invalid_input` |
| `ac4` | `tests/test_runtime_context.py: the probe is closed` |
| `ac5` | `tests/test_runtime_library.py: the calls match the installed llama_cpp` |
| `ac6` | `tests/test_live_script.py: the live script runs without the resource module` |
| `ac7` | `tests/test_live_script.py: the Qwen3 prefix record names the prefix` |

## 6. Migration

**State before:** The store returns a bare path and the embedder reads the file a second time for its digest, with nothing tying either to the bytes llama.cpp opens. llama.cpp is loaded with no thread or GPU argument, so it runs on the CPU with its own thread counts. An overflow is reported as backend_failed, the header probe is not closed, nothing compares the fakes with the library, the live script imports a Unix-only module, and the prefix check is recorded only in a build summary.

**State after:** The store returns the verified file with its digest and identity; a start reads each file once and refuses a file changed before the load ends. Each model has thread and GPU layer settings, by default half the cores and every layer on the GPU. Overflows are invalid_input, the probe is closed, a test holds the fakes to the installed library, the live script runs everywhere, and the prefix check is written in the repository.

**Zero downtime:** yes — **Data rewrite:** no

**Steps**

1. Add the file identity value and the verified model value, change ModelStore.ensure to return the latter, and update the store, the factories, the loaders and their fakes together. — ↩ rollbackable
2. Add the compute settings, their keys in the settings file and the options both loaders pass to llama.cpp. — ↩ rollbackable
3. Close the header probe and report context overflows as invalid_input. — ↩ rollbackable
4. Add the test against the installed library, make the live script run without the resource module, run it with the real files and record the Qwen3 prefix check. — ↩ rollbackable

**Backward compat:** ModelStore.ensure and both load methods change shape; their only production callers are the two factories, whose signatures do not change. A settings file without the new keys stays valid and now loads models onto the GPU when llama.cpp can, where it used the CPU; gpu_layers = 0 keeps the old behaviour. Stored vectors stay comparable: the fingerprint's fields are unchanged and CPU and GPU vectors of the pinned model have a cosine of at least 0.9996 here.

## 7. Alternatives considered

### 7.1 a1: Ask the store for the digest, keep ensure returning a path

The store gains a method that gives the pinned SHA-256, and the loaders take it beside the path.

ModelStore.ensure is unchanged. ModelStore gains digest(choice) returning the pin's SHA-256; the factories pass it to LlamaEmbedder.load, which no longer reads the file. Each loader stats the file before and after llama_cpp.Llama and fails when it changed. Thread and GPU settings are per model in [models.inference] and [models.embedding]; the other fixes are local changes to context.py, llama_inference.py, the tests and the live script.

**Rejected because:** Leaves open the window between the store's hash and the loader's first check, which is the gap the issue asks to close.

### 7.2 a2: ensure returns the verified file: path, digest and identity — **CHOSEN**

ModelStore.ensure returns what it checked, and the loaders confirm the file is still that one after loading.

ensure returns VerifiedModel(path, sha256, identity), a domain type in common, where identity is the file's device, inode, size and modification time taken around the hash, by a small helper in utils that the store and the runtime both use. The loaders take the VerifiedModel, use its sha256 as the fingerprint digest without reading the file, and after llama_cpp.Llama compare the identity again, failing with backend_failed if the file changed. Thread and GPU settings are per model in [models.inference] and [models.embedding], passed to the loaders as one small value. A context overflow raised by llama.cpp is reported as invalid_input, the probe is closed in a finally block, a test checks what the code passes against the installed library, and the live script runs without the Unix-only module.

### 7.3 a3: The store holds the file's lock while the model loads

ModelStore offers a context manager that verifies the file and keeps its lock until the loader is done.

ModelStore gains verified(choice), a context manager that takes <file>.lock, hashes the file and yields its path and digest; the factories load inside it, so no other agent-pfc process can replace the file between the check and the load. Thread and GPU settings are two shared values in a new [runtime] section. The other fixes are as in a2.

**Rejected because:** Every start would take the lock, so loads wait on each other, for a protection that does not cover anything ignoring the lock; one thread and GPU setting cannot serve the two models differently.

## 8. References

- **[[c1]]** `analyze-bundle` `s1 symbol.locate: the loaders, require_loadable_context, the factories, ModelStore and Settings`
- **[[c2]]** `analyze-bundle` `s1 search.text: the call sites of the factories and the loaders`
- **[[c3]]** `analyze-bundle` `s1 read: what the loaders pass to llama.cpp, the digest and the input budget`
- **[[c4]]** `code` `.venv/lib/python3.12/site-packages/llama_cpp/llama.py:1345-1358`
- **[[c5]]** `step-output` `s1 measurement: timings, template overhead and vector agreement of the pinned models on this machine, and the defaults the user chose`
- **[[c6]]** `code` `tests/test_architecture.py:914`
