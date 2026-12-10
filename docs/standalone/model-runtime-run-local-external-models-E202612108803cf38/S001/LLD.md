<!-- insrc:artifact LLD-8803cf38f3734910-s1 -->

# LLD: STORY-8803cf38f3734910-s1 — Model runtime: run local and external models behind the provider-free interfaces

## Summary

**Epic:** `model-runtime-run-local-external-models`
**HLD base run:** `wf-1796875112993-0piipt`
**HLD effective hash:** `8803cf38f373...`

Adds a runtime package that runs the two models on this machine through llama.cpp and hands them out as the existing Embedder and InferenceModel. One factory builds each model from the settings: it checks the choice first, asks the module 2 store for the verified model file of a local choice, and loads it. An external choice, for inference or embedding, is refused with a configuration error that names the model, because the owner decided this story is local only; for inference the message says whether send_history forbids it or no external provider exists. llama.cpp is imported in the two backend modules only, and a model that fails is never replaced by another.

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

### 2.1 `build_inference_model`

```typescript
def build_inference_model(settings: Settings, store: ModelStore) -> InferenceModel
```

**Parameters:**
- `settings: Settings` — The checked settings; settings.inference_model is the choice and settings.send_history the permission for external models.
- `store: ModelStore` — Makes the local file present and checked; faked in tests.

**Returns:** `InferenceModel` — A loaded model that answers an instruction about a text as one JSON object.

**Errors:**
- `Failure(invalid_configuration)` when The choice is external. The message names provider/model and says send_history is false, or, when it is true, that no external provider is supported. The choice is not listed in the manifest (from the store).
- `Failure(backend_failed)` when The store cannot make the file present, or llama.cpp cannot be loaded or cannot load the file. The message names the model and holds no path and no text of an underlying error.

**Preconditions:**
- settings is a checked Settings

**Postconditions:**
- The returned model_name is provider/model of settings.inference_model
- No external model is built and no network call is made
- No other model is tried when this one fails
- The file loaded is the one the store returned in this call, whose checksum matches its pin

### 2.2 `build_embedder`

```typescript
def build_embedder(settings: Settings, store: ModelStore) -> Embedder
```

**Parameters:**
- `settings: Settings` — The checked settings; settings.embedding_model is the choice.
- `store: ModelStore` — Makes the local file present and checked; faked in tests.

**Returns:** `Embedder` — A loaded model whose vectors are unit rows and whose fingerprint identifies the model file.

**Errors:**
- `Failure(invalid_configuration)` when The choice is external; the message names provider/model and says no external embedding provider is supported. The choice is not listed in the manifest (from the store).
- `Failure(backend_failed)` when The store cannot make the file present, or llama.cpp cannot be loaded or cannot load the file, or the model has no embedding size.

**Preconditions:**
- settings is a checked Settings

**Postconditions:**
- The fingerprint's model_name is provider/model of settings.embedding_model, its backend_name is llama.cpp, and its model_digest is the SHA-256 of the file loaded
- No external model is built
- No other model is tried when this one fails

### 2.3 `LlamaInferenceModel`

```typescript
class LlamaInferenceModel: def __init__(self, model_name: str, model: _ChatModel, max_input_tokens: int) -> None; @classmethod def load(cls, model_name: str, path: PurePath, context_tokens: int = 8192) -> LlamaInferenceModel; @property def model_name(self) -> str; def complete(self, instructions: str, text: str, answer_shape: Mapping[str, object]) -> Mapping[str, object]
```

**Parameters:**
- `model_name: str` — provider/model, reported as model_name and named in failures.
- `model: _ChatModel` — The loaded chat model: what llama.cpp's Llama provides (chat completion with a JSON schema, a token count). Tests pass a fake.
- `max_input_tokens: int` — The most tokens of instructions and text together that the model's context allows with room for the answer.
- `path: PurePath` — The verified model file; load imports llama_cpp and loads it.
- `context_tokens: int` _(optional)_ — The context size to load with.

**Returns:** `Mapping[str, object]` — complete returns the answer parsed as a JSON object, produced under the given answer_shape as a schema.

**Errors:**
- `Failure(invalid_input)` when instructions or text is blank, or together they exceed max_input_tokens. The message never repeats them.
- `Failure(backend_failed)` when llama.cpp raises, or the answer is not JSON, or is JSON but not an object. The message names the model only.

**Preconditions:**
- Only this module and llama_embedder import llama_cpp

**Postconditions:**
- Calls are serialised: one at a time reach the loaded model
- Sampling is greedy (temperature 0), so the same input gives the same answer
- A failure is raised, never answered by another model
- No failure message holds the instructions, the text or the answer

### 2.4 `LlamaEmbedder`

```typescript
class LlamaEmbedder: def __init__(self, model_name: str, model: _EmbeddingModel, fingerprint: EncoderFingerprint, query_prefix: str) -> None; @classmethod def load(cls, model_name: str, path: PurePath) -> LlamaEmbedder; @property def fingerprint(self) -> EncoderFingerprint; def encode(self, texts: Sequence[str]) -> np.ndarray; def encode_query(self, texts: Sequence[str]) -> np.ndarray
```

**Parameters:**
- `model: _EmbeddingModel` — The loaded embedding model: what llama.cpp's Llama provides (embed a list of texts, embedding size). Tests pass a fake.
- `fingerprint: EncoderFingerprint` — Identity of this model file; its text_convention names the query prefix.
- `query_prefix: str` — What this model needs before a query text; empty when it needs none.
- `path: PurePath` — The verified model file; load imports llama_cpp, loads it for embedding and hashes it for model_digest.

**Returns:** `np.ndarray` — encode and encode_query return one unit row per text, float32, of the fingerprint's dimension, in input order; no texts give no rows.

**Errors:**
- `Failure(invalid_input)` when A text is blank, naming its position and never the text, before the model is called.
- `Failure(backend_failed)` when llama.cpp raises, or returns a row that is the wrong size, not finite or of zero length. All rows or none.

**Preconditions:**
- texts each have a character that is not whitespace

**Postconditions:**
- Rows are normalised to unit length here, not by the caller
- encode_query adds query_prefix to each text; encode adds nothing
- A change in query_prefix changes fingerprint.text_convention
- Calls are serialised: one at a time reach the loaded model

## 3. Data model changes

### 3.1 `LlamaInferenceModel` — new

Implements InferenceModel with llama.cpp. Holds the loaded model and a lock, and no state about earlier calls.

**Call sites:**
- `src/agent_pfc/core/common/inference.py:11-38`

### 3.2 `LlamaEmbedder` — new

Implements Embedder with llama.cpp. Holds the loaded model, its EncoderFingerprint (backend_name llama.cpp, backend_version from llama_cpp, dimension from the model, dtype float32, model_digest the file's SHA-256) and the query prefix.

**Call sites:**
- `src/agent_pfc/core/common/embedding.py:20-86`

### 3.3 `Settings` — invariant-change

No field changes. models.inference.send_history, a bool defaulting to false, is read for the first time, by build_inference_model.

**Call sites:**
- `src/agent_pfc/core/common/settings.py:146-175`
- `src/agent_pfc/core/config/loader.py:89-102`

## 4. Error paths

**Error cases**

- **The inference choice is external and send_history is false** (terminal)
  - Detection: build_inference_model reads settings.inference_model.mode before the store is called and finds external while settings.send_history is false.
  - Response: Raise Failure(invalid_configuration) naming provider/model and saying that models.inference.send_history is false. Nothing is loaded, no store call is made.
  - User impact: Setting up the model fails at start with a message that names it and the setting, and nothing is indexed.
- **The inference choice is external and send_history is true** (terminal)
  - Detection: As above, with settings.send_history true.
  - Response: Raise Failure(invalid_configuration) naming provider/model and saying that no external provider is supported yet. Nothing is loaded.
  - User impact: The owner knows the history setting is not the cause; an external provider is a later story.
- **The embedding choice is external** (terminal)
  - Detection: build_embedder reads settings.embedding_model.mode and finds external.
  - Response: Raise Failure(invalid_configuration) naming provider/model and saying that no external embedding provider is supported yet, whatever send_history is.
  - User impact: A clear refusal at start.
- **The local choice is not in the manifest, or the file cannot be made present or checked** (recoverable)
  - Detection: store.ensure raises a Failure.
  - Response: Let that Failure out unchanged: invalid_configuration for an unlisted choice, backend_failed for a failed, refused or mismatched download. No other model is tried.
  - User impact: The message of module 2 names the model.
- **llama.cpp cannot be imported or its library cannot be loaded** (terminal)
  - Detection: load catches ImportError and OSError around the import of llama_cpp.
  - Response: Raise Failure(backend_failed) naming the model and saying llama.cpp is not available; chain nothing, so no path or library text is shown.
  - User impact: A broken install is named; module 11 installs it.
- **llama.cpp cannot load the model file (wrong format, too little memory)** (recoverable)
  - Detection: Llama(...) raises ValueError, RuntimeError or OSError in load.
  - Response: Raise Failure(backend_failed) naming the model and saying it could not be loaded, with no path and no library text.
  - User impact: The model is unavailable until the cause is fixed; no other model is used.
- **The embedding model reports no embedding size** (terminal)
  - Detection: load reads the size from the loaded model and finds it missing, zero or not a whole number.
  - Response: Raise Failure(backend_failed) naming the model and saying it gives no embeddings.
  - User impact: A chat-only model chosen as the embedder is named at start, not at the first query.
- **encode or encode_query is given a blank text** (recoverable)
  - Detection: Each text is checked for a non-whitespace character before llama.cpp is called.
  - Response: Raise Failure(invalid_input) naming the position and never the text; no row is computed.
  - User impact: The caller learns which text is blank.
- **llama.cpp raises while embedding, or returns a row of the wrong size, a non-finite value or zero length** (recoverable)
  - Detection: Each call is wrapped; each returned row is checked for length equal to the fingerprint dimension, finite values and a non-zero norm before it is normalised.
  - Response: Raise Failure(backend_failed) naming the model; return no rows at all, even if earlier rows were good.
  - User impact: All rows or none, as the protocol says.
- **complete is given blank instructions or text, or more tokens than the context allows** (recoverable)
  - Detection: Blank check first, then the token count of instructions and text from the loaded model against max_input_tokens.
  - Response: Raise Failure(invalid_input) saying the input is blank or too long; the message holds neither text.
  - User impact: The parser can split a long text and retry.
- **The model's answer is not JSON, or is JSON that is not an object, or llama.cpp raises** (recoverable)
  - Detection: json.loads of the answer, then an isinstance check for a mapping, inside a wrapper around the call.
  - Response: Raise Failure(backend_failed) naming the model only; the answer is not repeated and no second attempt or other model is used.
  - User impact: The parser sees a failed call and decides what to do with that window.
- **Two threads call the same loaded model at once** (recoverable)
  - Detection: Each call takes the model's lock before reaching llama.cpp.
  - Response: The second call waits; calls run one at a time.
  - User impact: No corrupted state; throughput of one model is one call at a time.

**Edge cases**

| Input | Expected |
| :--- | :--- |
| encode or encode_query with no texts | Returns an array of shape (0, dimension) without calling llama.cpp. |
| A query for a model with an empty query_prefix | encode_query and encode give the same row for the same text, and text_convention is raw. |
| A query for a model that needs a prefix | encode_query embeds prefix plus text; encode embeds the text alone; the two rows differ; text_convention names the prefix. |
| The model file changes (a manifest bump) while the model name stays the same | model_digest, the SHA-256 of the file loaded, differs, so the fingerprint differs and vectors stored under the old one are not mixed with the new. |
| complete with an answer_shape that has no properties | The schema is passed as given and any object satisfies it; an answer that is not an object still fails. |
| Both models built in one process | Each is its own loaded model with its own lock, so an embedding call does not wait for an inference call. |
| settings.send_history true with local models | No effect: only an external inference choice looks at it. |
| The same ModelChoice built twice | Two loaded models; the factory keeps no cache, and the caller holds the one it wants. |

**Invariants to preserve**

- Embedder rows are unit, one per text, in order, all or none; a blank text is invalid_input naming its position and raised before the backend; whatever a query needs is added by the implementation; a change in what is added changes text_convention. [[c2]]
- A failed model is never answered by another model, and no failure message repeats the instructions or the text, in InferenceModel as in the factory. [[c2]]
- Settings keeps the embedding and inference choices separate and one send_history flag, false by default; ModelChoice and the loader are not changed. [[c3]]
- A local choice is made present and checked by the module 2 store in the same call that loads it; the runtime never reads a file the store did not return. [[c4]]
- Failure messages name the model and never a path outside the model folder, a key or the text, as the models package already does. [[c5]]
- A lower layer does not depend on a higher one: the runtime depends on common and utils, and llama_cpp is imported only in its two backend modules, the way httpx is kept in two. [[c4]]

## 5. Test strategy

**Test framework:** `pytest, as in tests/ (test_model_interfaces.py, test_embedding.py, test_embedding_cache.py, test_models_store.py, test_architecture.py); mypy over the whole tree. llama.cpp is faked behind the two small protocols the backends take, as the fetcher was faked with httpx.MockTransport and the embedder with tests/fake_embedder.py.`

**Test levels**

- **unit** — Prove the embedder's rules with a fake embedding model and no llama.cpp.
  - Subjects: `LlamaEmbedder returns one unit row per text, in order, float32, of the fingerprint's dimension, and no rows for no texts`, `LlamaEmbedder raises invalid_input naming the position of a blank text before the model is called`, `LlamaEmbedder.encode_query adds the query prefix and encode adds nothing; text_convention names the prefix, and a different prefix gives a different fingerprint`, `LlamaEmbedder gives backend_failed, and no rows, when the model raises or returns a row of the wrong size, a non-finite value or zero norm`, `Two threads calling one LlamaEmbedder reach the fake model one at a time`
  - Fixtures: `A fake embedding model that returns given rows or raises`, `A fake that records overlapping calls`
- **unit** — Prove the inference model's rules with a fake chat model and no llama.cpp.
  - Subjects: `LlamaInferenceModel returns the parsed object and passes the answer_shape as the JSON schema, with instructions and text as separate messages and temperature 0`, `LlamaInferenceModel raises invalid_input for blank instructions or text and for input over max_input_tokens, without repeating either`, `LlamaInferenceModel raises backend_failed for a model error, an answer that is not JSON and JSON that is not an object, naming the model and never the answer`, `model_name is provider/model`, `Calls reach the fake model one at a time`
  - Fixtures: `A fake chat model that returns given answers or raises`, `A fake token counter`
- **unit** — Prove the factory's decisions with a fake store and fake backends.
  - Subjects: `build_inference_model refuses an external choice with invalid_configuration naming it and saying send_history is false, and, with send_history true, saying no external provider is supported, before the store is called`, `build_embedder refuses an external choice naming it, whatever send_history is, before the store is called`, `A local choice is built from the path the store returned for that choice, and the embedding and inference choices are built independently of each other`, `A failure of the store, or of a backend load, is raised as it is and no other model is tried`, `send_history true with local models changes nothing`, `load turns a missing llama_cpp, a file it cannot load and a model with no embedding size into backend_failed that names the model and holds no path`
  - Fixtures: `A fake ModelStore that records ensure calls and returns or raises`, `A monkeypatched load on each backend class`, `A monkeypatched import of llama_cpp that fails`
- **contract** — Keep the architecture rules.
  - Subjects: `tests/test_architecture.py: the runtime package depends on common and utils only, and only the two backend modules import llama_cpp`
- **live** — Prove the backends against the two real default models. Not run by the gate.
  - Subjects: `The default Qwen3 Embedding file gives unit vectors of one size, a query prefix that changes the query vector, and nearer vectors for a related than an unrelated text`, `The default Gemma file answers an instruction under a small answer_shape with a JSON object, and the fingerprint's model_digest equals the manifest sha256`
  - Fixtures: `The two model files, made present by the module 2 store, and some minutes of CPU`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_runtime_factory.py: a local choice is built from the path the store returned, and the embedding and inference choices are built independently`, `tests/test_runtime_embedder.py: LlamaEmbedder returns one unit row per text in order`, `tests/test_runtime_inference.py: LlamaInferenceModel returns the parsed object under the answer_shape` |
| `ac2` | `tests/test_runtime_factory.py: an external inference choice is refused naming it, with send_history false and with it true, before the store is called`, `tests/test_runtime_factory.py: an external embedding choice is refused naming it` |
| `ac3` | `tests/test_runtime_embedder.py: encode_query adds the query prefix, encode does not, and the fingerprint names the prefix`, `tests/test_runtime_embedder.py: a blank text is invalid_input naming its position before the model is called`, `tests/test_runtime_inference.py: blank input and input over the limit are invalid_input without repeating the input` |
| `ac4` | `tests/test_runtime_embedder.py: a model error or a bad row gives backend_failed and no rows`, `tests/test_runtime_inference.py: a model error, a non-JSON answer and a non-object answer give backend_failed without the answer`, `tests/test_runtime_factory.py: a failed store or load is raised as it is and no other model is tried` |
| `ac5` | `tests/test_architecture.py: only the two backend modules import llama_cpp`, `tests/test_architecture.py: the runtime package depends on common and utils only` |
| `ac6` | `live: the default Qwen3 embedding file gives unit vectors and a query prefix that changes the query vector`, `live: the default Gemma file answers under an answer_shape with a JSON object, and the embedder's model_digest equals the manifest sha256` |

## 6. Migration

**State before:** The Embedder and InferenceModel protocols exist (src/agent_pfc/core/common/embedding.py:54-86, src/agent_pfc/core/common/inference.py:11-38) with no implementation and no caller. Settings holds the two ModelChoice values and send_history, which nothing reads (src/agent_pfc/core/common/settings.py:146-175, src/agent_pfc/core/config/loader.py:89-102). The module 2 store returns the checked local file (src/agent_pfc/core/models/store.py:21-73). No code imports llama_cpp or reads an environment key; llama-cpp-python 0.3.38 is installed in .venv but not listed in pyproject.toml (pyproject.toml:10-14).

**State after:** A runtime package src/agent_pfc/core/runtime has LlamaEmbedder, LlamaInferenceModel and the two build functions. llama-cpp-python is a declared, required dependency. The architecture test pins that the runtime depends on common and utils only and that only the two backend modules import llama_cpp. Settings, ModelChoice, the loader and the module 2 package are unchanged.

**Zero downtime:** yes — **Data rewrite:** no

**Steps**

1. Declare llama-cpp-python in pyproject.toml dependencies, at the version in .venv, and refresh the lock file if the project has one. It builds native code on install. — ↩ rollbackable
2. Add the runtime package with LlamaEmbedder and its tests against a fake embedding model, and extend the architecture test to cover the new package and the llama_cpp allowance for that one module. — ↩ rollbackable _(needs: `llama-cpp-python declared`)_
3. Add LlamaInferenceModel with its tests against a fake chat model, and extend the llama_cpp allowance to its module. — ↩ rollbackable
4. Add the two build functions with their tests against a fake store and fake backends, including the send_history rule. — ↩ rollbackable
5. Report the live check of the two real default models: vectors, query prefix, a JSON answer and the model_digest against the manifest. The builder reports it; the gate does not run it. — ↩ rollbackable _(needs: `real model files present through the module 2 store`)_

**Backward compat:** Nothing existing changes: the protocols, Settings, ModelChoice, the loader and the module 2 package are only read, and no caller exists yet. The new names are added and none is removed. The one rule that changes is the architecture test, which gains a package row and a second import allowance, as for httpx. The one visible effect is a new required dependency, which builds native code on install.

## 7. Alternatives considered

### 7.1 a1: Local backends and a router that refuses external — **CHOSEN**

A llama.cpp embedder and inference model, and one factory that builds each from Settings; an external choice is checked and refused clearly.

A new package core/runtime holds a LlamaEmbedder and a LlamaInferenceModel, the only modules that import llama_cpp, and a factory with build_embedder(settings, store) and build_inference_model(settings, store). The factory takes the model mode from the ModelChoice, asks the module 2 LocalModelStore for the checked file of a local choice and loads it, and keeps no model in memory beyond what it returns. For an external inference choice it applies the M14 rule first: when send_history is false it raises invalid_configuration naming the model; when it is true it raises invalid_configuration saying no external provider is supported yet. An external embedding choice is refused the same way. No key is read and no external code is written, so M15 stays unbuilt and the owner's open decisions are not needed. A failed model raises backend_failed and no other model is tried.

### 7.2 a2: Local backends and one external HTTP backend

As a1, plus an external inference and embedding backend over httpx that reads its key from the environment.

As a1, and a second pair of backends in core/runtime for an external provider reached over HTTPS with httpx, which the architecture test already allows in two modules and would allow in a third. The key comes from an environment variable named by the provider, is passed to the request as a header, and is never put in a Failure message, a log record or the settings file. M14 is enforced in the factory before any external call, so history leaves the machine only when send_history is true. A failed external call raises backend_failed and no other model is tried. ModelChoice has no field for an endpoint or a key name, so either the provider name selects a fixed endpoint or ModelChoice and the loader change, which touches the settings contract.

**Rejected because:** Builds on M15, which is Proposed, and on provider choices not made; needs an endpoint per provider or a change to ModelChoice and the loader; the owner chose local only on 2026-12-10.

### 7.3 a3: Local backends and a registry of backends by provider

As a1, with the factory choosing from a table of backends keyed by mode and provider, so a later story adds an entry.

As a1, but the factory looks up (mode, provider) in a registry of backend builders, each a small function that takes a ModelChoice, the settings and the store and returns an Embedder or InferenceModel. The registry starts with the local huggingface entries, which load a file from the store, and has no external entry. An unregistered choice raises invalid_configuration naming the model; an external inference choice still meets the M14 check first, so the failure names whether history is not allowed or no provider is registered. The registry is data built at start and passed in, not a global, so tests register fakes.

**Rejected because:** Scores as a1 but adds a registry for a single kind of backend, a flexibility nobody asked for.

## 8. References

- **[[c1]]** `analyze-bundle` `s1 capability-discovery bundle` — "No clear match: the six partial matches are the two protocols, ModelChoice settings, LocalModelStore and CachedEmbedder; no llama.cpp, no API key and no environment key in src."
- **[[c2]]** `code` `src/agent_pfc/core/common/embedding.py:54-86` — "Embedder rows are unit, in input order, all rows or none; InferenceModel: A failure is raised, never answered by another model."
- **[[c3]]** `code` `src/agent_pfc/core/common/settings.py:146-175` — "Whether conversation history may be sent to an external inference model: send_history: bool."
- **[[c4]]** `code` `src/agent_pfc/core/models/store.py:21-73` — "ensure returns the path of the file whose SHA-256 equals its pin, in the same call."
- **[[c5]]** `code` `src/agent_pfc/core/common/failures.py` — "Failure(kind, message), with messages that name the model and never the text."

## 9. Open questions

- The query prefix text and the end-of-text handling that the Qwen3 Embedding model needs are not known from the code. The builder checks them against the real file in the live test and reports them; the unit tests fix only that a prefix is added by encode_query and named in text_convention.
- The default context size of 8192 tokens for the inference model is a guess for the Gemma 4 E2B file. The live check reports the memory and time it takes and whether the parser's windows fit; max_input_tokens follows from it.
- llama-cpp-python builds native code when installed, and was chosen as a required dependency by the owner on 2026-12-10. The builder checks that a clean install from pyproject.toml works on this machine and reports it; the installer in module 11 is not part of this story.
- When an external embedding provider is added later, whether the embedding model, which also reads conversation text, is covered by send_history or needs its own setting is not decided here; the setting is named models.inference.send_history.

## Resolved questions

- `qb21eb6ad` — The query prefix text and the end-of-text handling that the Qwen3 Embedding model needs are not known from the code. The builder checks them against the real file in the live test and reports them; the unit tests fix only that a prefix is added by encode_query and named in text_convention.
  - **resolved**: Profile table in the embedder module — Owner decision 2026-12-10: a small table inside llama_embedder.py maps provider/model to its query prefix (empty for an unlisted model); Qwen3 Embedding gets an 'Instruct: <task>\nQuery: ' wrapper whose task wording the live check may tune, and the prefix is named in the fingerprint's text_convention. Model knowledge stays in the backend, not the factory or the manifest. _(2026-12-10T04:11:15.281Z)_
- `q0d536ea7` — The default context size of 8192 tokens for the inference model is a guess for the Gemma 4 E2B file. The live check reports the memory and time it takes and whether the parser's windows fit; max_input_tokens follows from it.
  - **resolved**: A setting for each model, not hardcoded — Owner decision 2026-12-10: the context size is a setting, not a constant. Settings gains models.inference.context_tokens (default 8192) and models.embedding.context_tokens (default 2048), each a whole number of at least 512, checked and named by the loader as the other settings are; the config file may set them. This changes the LLD's 'Settings and the loader are unchanged': Settings, its loader and their tests change (a ModelChoice is not changed). build_inference_model and build_embedder pass the setting to load as context_tokens; LlamaInferenceModel derives max_input_tokens from it, leaving room for the answer. The live check reports the memory and time of both defaults on the real files. _(2026-12-10T04:20:03.783Z)_
- `qe084a085` — llama-cpp-python builds native code when installed, and was chosen as a required dependency by the owner on 2026-12-10. The builder checks that a clean install from pyproject.toml works on this machine and reports it; the installer in module 11 is not part of this story.
  - **resolved**: Validate the declared dependency and document its build prerequisites — Owner decision 2026-12-10: llama-cpp-python stays a required dependency. The builder runs a clean install from pyproject.toml into a throwaway environment with default build settings and reports the command, the time and the outcome, and also lists the tools the native compile needs (compiler, cmake and the like) so module 11's installer can provide them. Module 11's installer is not built here. _(2026-12-10T04:21:24.530Z)_
- `q0ca21f76` — When an external embedding provider is added later, whether the embedding model, which also reads conversation text, is covered by send_history or needs its own setting is not decided here; the setting is named models.inference.send_history.
  - **deferred**: deferred for review — Owner decision 2026-12-10: left undecided until external embedding providers are designed in a later story. Nothing here depends on it: an external embedding choice is refused whatever send_history says, and no setting for it is named or shaped now. _(2026-12-10T04:21:39.773Z)_

## Citations

- **[[c1]]** `analyze-bundle` `s1 capability-discovery bundle` — "No clear match: the six partial matches are the two protocols, ModelChoice settings, LocalModelStore and CachedEmbedder; no llama.cpp, no API key and no environment key in src."
- **[[c2]]** `code` `src/agent_pfc/core/common/embedding.py:54-86` — "Embedder rows are unit, in input order, all rows or none; InferenceModel: A failure is raised, never answered by another model."
- **[[c3]]** `code` `src/agent_pfc/core/common/settings.py:146-175` — "Whether conversation history may be sent to an external inference model: send_history: bool."
- **[[c4]]** `code` `src/agent_pfc/core/models/store.py:21-73` — "ensure returns the path of the file whose SHA-256 equals its pin, in the same call."
- **[[c5]]** `code` `src/agent_pfc/core/common/failures.py` — "Failure(kind, message), with messages that name the model and never the text."
