<!-- insrc:artifact PLAN-8803cf38f3734910-s1 -->

# Plan: STORY-8803cf38f3734910-s1

## Summary

**Epic:** `model-runtime-run-local-external-models`
**LLD run:** `wf-1796875112993-0piipt`
**LLD effective hash:** `8803cf38f373...`

The build first adds a context-size setting for each model to Settings and the loader, declares llama-cpp-python as a required dependency and checks a clean install, then builds the llama.cpp embedder, the llama.cpp inference model and the two factories in that order, each against a fake of llama.cpp so the gate runs without a model file. The architecture test gains the runtime package and a llama_cpp import allowance as the first backend module appears. The last Task runs the two real default models once and reports what they do, which the gate does not run.

## Contents

1. [Tasks](#1-tasks)
2. [Test-strategy coverage](#2-test-strategy-coverage)
3. [References](#3-references)

## 1. Tasks

| # | Task | Size | Status | Depends on | Tests | Derived from |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | **`t1`** Context-size settings for the two models | M | — | — | unit: tests/test_settings.py: the context sizes default to 8192 and 2048 and a bad value is refused naming its setting; unit: tests/test_config.py: a config file sets either context size alone or with a model, and a bad one names the file and the setting | [[c3]] |
| 2 | **`t2`** Declare llama-cpp-python and check a clean install | S | — | — | unit: tests/test_dependencies.py: pyproject.toml declares llama-cpp-python as a required dependency | [[c4]] |
| 3 | **`t3`** LlamaEmbedder with a query-prefix profile table | L | — | `t1` | unit: tests/test_runtime_embedder.py: LlamaEmbedder returns one unit row per text in order; unit: tests/test_runtime_embedder.py: a blank text is invalid_input naming its position before the model is called; unit: tests/test_runtime_embedder.py: encode_query adds the query prefix, encode does not, and the fingerprint names the prefix; unit: tests/test_runtime_embedder.py: a model error or a bad row gives backend_failed and no rows; unit: tests/test_runtime_embedder.py: two threads reach the model one at a time; unit: tests/test_runtime_embedder.py: the profile table gives Qwen3 its prefix and an unlisted model none; unit: tests/test_runtime_embedder.py: load turns a missing llama_cpp, an unloadable file and no embedding size into backend_failed without a path; unit: tests/test_architecture.py: the runtime package depends on common and utils only, and only the backend modules import llama_cpp | [[c1]] [[c2]] [[c5]] |
| 4 | **`t4`** LlamaInferenceModel | M | — | `t1`, `t3` | unit: tests/test_runtime_inference.py: LlamaInferenceModel returns the parsed object under the answer_shape; unit: tests/test_runtime_inference.py: blank input and input over the limit are invalid_input without repeating the input; unit: tests/test_runtime_inference.py: a model error, a non-JSON answer and a non-object answer give backend_failed without the answer; unit: tests/test_runtime_inference.py: model_name is provider/model; unit: tests/test_runtime_inference.py: calls reach the model one at a time; unit: tests/test_runtime_inference.py: load turns a missing llama_cpp and an unloadable file into backend_failed without a path and sets max_input_tokens from the context size | [[c2]] [[c5]] |
| 5 | **`t5`** Factories build_embedder and build_inference_model | M | — | `t3`, `t4` | unit: tests/test_runtime_factory.py: an external inference choice is refused naming it, with send_history false and with it true, before the store is called; unit: tests/test_runtime_factory.py: an external embedding choice is refused naming it; unit: tests/test_runtime_factory.py: a local choice is built from the path the store returned, and the embedding and inference choices are built independently; unit: tests/test_runtime_factory.py: a failed store or load is raised as it is and no other model is tried; unit: tests/test_runtime_factory.py: send_history true with local models changes nothing; unit: tests/test_runtime_factory.py: each model is loaded with the context size of its setting | [[c2]] [[c3]] [[c4]] |
| 6 | **`t6`** Live check of the two default models | S | — | `t5`, `t2` | live: live: the default Qwen3 embedding file gives unit vectors and a query prefix that changes the query vector; live: live: the default Gemma file answers under an answer_shape with a JSON object, and the embedder's model_digest equals the manifest sha256 | [[c1]] [[c4]] |

### 1.1 TASK-8803cf38f3734910-s1-t1 — Context-size settings for the two models

Add context_tokens to Settings for each model: inference_context_tokens (default 8192) and embedding_context_tokens (default 2048), each a whole number (not a bool) of at least 512, checked by Settings and named by dotted setting (models.inference.context_tokens, models.embedding.context_tokens). The loader pops the key from each model table like send_history, so a table holding only that key keeps the default model. ModelChoice is unchanged. Update the tests of Settings and the loader. The BUILD summary names the LLD lines this supersedes ('Settings, ModelChoice and the loader are unchanged' and the Settings dataModelChanges entry), by the owner's resolution of q0d536ea7.

**Acceptance checks:**
- A Settings built without the two fields has 8192 and 2048
- A value below 512, a bool, a float or a string is refused by Settings naming models.inference.context_tokens or models.embedding.context_tokens
- A config file may set either key, alone or with a model choice, and the loader reports a bad value naming the file and the setting
- ModelChoice and every existing settings and config test still pass
- The BUILD summary names the LLD lines superseded

### 1.2 TASK-8803cf38f3734910-s1-t2 — Declare llama-cpp-python and check a clean install

Add llama-cpp-python at the version installed in .venv (0.3.38) to pyproject.toml dependencies and refresh uv.lock if the tooling allows. Run a clean install from pyproject.toml into a throwaway environment with default build settings and report the command, the time and the outcome, and list the tools the native compile needs (compiler, cmake and the like) for module 11. Module 11's installer is not built.

**Acceptance checks:**
- pyproject.toml lists llama-cpp-python as a required dependency
- The BUILD summary reports the clean-install command, time, outcome and the compile prerequisites
- uv.lock is refreshed, or the reason it could not be is reported

### 1.3 TASK-8803cf38f3734910-s1-t3 — LlamaEmbedder with a query-prefix profile table

Create src/agent_pfc/core/runtime with llama_embedder.py: LlamaEmbedder implementing Embedder (unit float32 rows in order, all or none, blank text is invalid_input naming its position, encode_query adds the prefix and encode adds none, calls serialised by a lock, fingerprint with backend llama.cpp, model SHA-256 digest and text_convention naming the prefix) and load(model_name, path, context_tokens), which imports llama_cpp, loads for embedding with that context size (a change from the LLD, which gave embedding load no context size), hashes the file and reads the embedding size. A small profile table in this module maps provider/model to its query prefix (empty for an unlisted model; Qwen3 Embedding gets an 'Instruct: <task>\nQuery: ' wrapper). The same Task adds the runtime package row and the llama_cpp import allowance for this module to tests/test_architecture.py, so the suite stays green. Tests use a fake embedding model.

**Acceptance checks:**
- Rows are unit, float32, in order, and none for no texts
- A blank text is invalid_input naming its position before the model is called
- encode_query adds the prefix, encode does not, and text_convention names it; a different prefix gives a different fingerprint
- A model error or a bad row gives backend_failed and no rows; a missing llama_cpp, an unloadable file or no embedding size gives backend_failed naming the model with no path
- The profile table gives Qwen3 its prefix and an unlisted model none
- tests/test_architecture.py has the runtime row and the llama_cpp allowance, and passes
- Only the backend modules may import llama_cpp and the runtime depends on common and utils only

### 1.4 TASK-8803cf38f3734910-s1-t4 — LlamaInferenceModel

Add llama_inference.py: LlamaInferenceModel implementing InferenceModel with a JSON-schema response format, temperature 0, instructions and text as separate messages, a lock, max_input_tokens derived from the context size with room for the answer, blank or over-long input as invalid_input never repeating it, and a model error, non-JSON or non-object answer as backend_failed naming the model only. load(model_name, path, context_tokens) imports llama_cpp and loads the file. Extend the architecture allowance to this module. Tests use a fake chat model.

**Acceptance checks:**
- complete returns the parsed object under the answer_shape with temperature 0
- Blank input and input over max_input_tokens are invalid_input without repeating the input
- A model error, a non-JSON answer and a non-object answer are backend_failed without the answer
- Calls reach the model one at a time
- max_input_tokens follows from the context_tokens given to load
- The architecture allowance covers this module and the test passes

### 1.5 TASK-8803cf38f3734910-s1-t5 — Factories build_embedder and build_inference_model

Add factory.py: each factory checks the choice first, refuses an external choice with invalid_configuration naming provider/model (for inference saying send_history is false, or with it true that no external provider is supported; for embedding that no external provider is supported), before the store is called; otherwise calls store.ensure(choice) and loads the returned file with the setting's context_tokens. Store failures pass through, no cache, no fallback model.

**Acceptance checks:**
- An external choice is refused naming it before the store is called, with send_history false and true for inference and whatever it is for embedding
- A local choice is built from the path the store returned and the context size of its setting
- The two choices are built independently
- A store or load failure is raised as it is and no other model is tried
- send_history true with local models changes nothing

### 1.6 TASK-8803cf38f3734910-s1-t6 — Live check of the two default models

Run the real default Qwen3 embedding and Gemma inference files through the factories once (made present by the module 2 store; the machine's proxy needs SSL_CERT_FILE) and report: unit vectors of one size, the query prefix changing the query vector and related text nearer than unrelated, tune the Qwen3 task wording if needed, a JSON object answer under a small answer_shape, model_digest equal to the manifest sha256, and the memory and time of both default context sizes. Reported by the builder, not run by the gate.

**Acceptance checks:**
- The embedder's rows are unit and one size, and the prefix changes the query vector
- The inference model answers with a JSON object
- model_digest equals the manifest sha256
- Memory and time of both default context sizes are reported

## 2. Test-strategy coverage

| LLD strategy item | Covered by |
| :--- | :--- |
| LlamaEmbedder returns one unit row per text, in order, float32, of the fingerprint's dimension, and no rows for no texts | `t3` |
| LlamaEmbedder raises invalid_input naming the position of a blank text before the model is called | `t3` |
| LlamaEmbedder.encode_query adds the query prefix and encode adds nothing; text_convention names the prefix, and a different prefix gives a different fingerprint | `t3` |
| LlamaEmbedder gives backend_failed, and no rows, when the model raises or returns a row of the wrong size, a non-finite value or zero norm | `t3` |
| Two threads calling one LlamaEmbedder reach the fake model one at a time | `t3` |
| LlamaInferenceModel returns the parsed object and passes the answer_shape as the JSON schema, with instructions and text as separate messages and temperature 0 | `t4` |
| LlamaInferenceModel raises invalid_input for blank instructions or text and for input over max_input_tokens, without repeating either | `t4` |
| LlamaInferenceModel raises backend_failed for a model error, an answer that is not JSON and JSON that is not an object, naming the model and never the answer | `t4` |
| model_name is provider/model | `t4` |
| Calls reach the fake model one at a time | `t4` |
| build_inference_model refuses an external choice with invalid_configuration naming it and saying send_history is false, and, with send_history true, saying no external provider is supported, before the store is called | `t5` |
| build_embedder refuses an external choice naming it, whatever send_history is, before the store is called | `t5` |
| A local choice is built from the path the store returned for that choice, and the embedding and inference choices are built independently of each other | `t5` |
| A failure of the store, or of a backend load, is raised as it is and no other model is tried | `t5` |
| send_history true with local models changes nothing | `t5` |
| load turns a missing llama_cpp, a file it cannot load and a model with no embedding size into backend_failed that names the model and holds no path | `t3`, `t4` |
| tests/test_architecture.py: the runtime package depends on common and utils only, and only the two backend modules import llama_cpp | `t3`, `t4` |
| The default Qwen3 Embedding file gives unit vectors of one size, a query prefix that changes the query vector, and nearer vectors for a related than an unrelated text | `t6` |
| The default Gemma file answers an instruction under a small answer_shape with a JSON object, and the fingerprint's model_digest equals the manifest sha256 | `t6` |

## 3. References

- **[[c1]]** `analyze-bundle` `s1 runtime-package bundle: no runtime package exists; the new package holds the two backends and the factory` — "No runtime package exists. The new package src/agent_pfc/core/runtime holds llama_embedder.py, llama_inference.py and factory.py"
- **[[c2]]** `code` `src/agent_pfc/core/common/embedding.py:54-86` — "Embedder rows are unit, in input order, all rows or none; InferenceModel: A failure is raised, never answered by another model."
- **[[c3]]** `code` `src/agent_pfc/core/common/settings.py:146-175` — "send_history: bool; embedding_model and inference_model are separate ModelChoice fields."
- **[[c4]]** `code` `src/agent_pfc/core/models/store.py:21-73` — "ensure returns the path of the file whose SHA-256 equals its pin, in the same call."
- **[[c5]]** `code` `src/agent_pfc/core/common/failures.py` — "Failure(kind, message), with messages that name the model and never the text."
