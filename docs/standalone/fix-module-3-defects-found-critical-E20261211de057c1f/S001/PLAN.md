<!-- insrc:artifact PLAN-de057c1fc695d768-s1 -->

# Plan: STORY-de057c1fc695d768-s1

## Summary

**Epic:** `fix-module-3-defects-found-critical`
**LLD run:** `wf-1797085491956-l74gph`
**LLD effective hash:** `8748d28d166d...`

The build first changes what the model store hands over, then makes both loaders check that the file they loaded is that one. It then adds the thread and GPU settings and passes them to llama.cpp, closes the header probe, reports context overflows as invalid input, and checks the stand-ins against the installed library. It ends by running the real models and writing down what was checked for the Qwen3 query prefix.

## Contents

1. [Tasks](#1-tasks)
2. [Test-strategy coverage](#2-test-strategy-coverage)
3. [References](#3-references)

## 1. Tasks

| # | Task | Size | Status | Depends on | Tests | Derived from |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | **`t1`** The store returns the verified file | M | — | — | unit: tests/test_models_store.py: ensure returns the verified file and hashes it once; unit: tests/test_models_store.py: a change after ensure gives a different identity | [[c1]] [[c2]] |
| 2 | **`t2`** The loaders take the verified file and refuse a changed one | M | — | `t1` | unit: tests/test_runtime_embedder.py: a file changed during the load is refused; unit: tests/test_runtime_embedder.py: the digest is the store's and the file is not read; unit: tests/test_runtime_inference.py: a file changed during the load is refused | [[c1]] [[c3]] |
| 3 | **`t3`** Thread and GPU layer settings | M | — | — | unit: tests/test_settings.py: compute settings; unit: tests/test_config.py: threads and gpu_layers of each model | [[c1]] [[c2]] [[c3]] |
| 4 | **`t4`** Pass threads and GPU layers to llama.cpp | M | — | `t2`, `t3` | unit: tests/test_runtime_compute.py: the llama.cpp options for threads and GPU layers; unit: tests/test_runtime_embedder.py: the options passed to llama.cpp; unit: tests/test_runtime_inference.py: the options passed to llama.cpp; unit: tests/test_runtime_factory.py: each loader gets its own compute settings | [[c1]] [[c2]] [[c3]] |
| 5 | **`t5`** Close the header probe | S | — | — | unit: tests/test_runtime_context.py: the probe is closed | [[c1]] |
| 6 | **`t6`** Report a context overflow as invalid input | M | — | `t4` | unit: tests/test_runtime_inference.py: a context overflow is invalid_input | [[c2]] [[c3]] |
| 7 | **`t7`** Hold the stand-ins to the installed llama_cpp | M | — | `t4`, `t5`, `t6` | integration: tests/test_runtime_library.py: the calls match the installed llama_cpp | [[c4]] |
| 8 | **`t8`** The live check runs without the Unix-only module | S | — | — | unit: tests/test_live_script.py: the live script runs without the resource module | [[c3]] [[c4]] |
| 9 | **`t9`** Run the real models and record the Qwen3 prefix check | S | — | `t4`, `t6`, `t8` | unit: tests/test_live_script.py: the Qwen3 prefix record names the prefix; live: tests/live/check_models.py with the pinned models, on the GPU and with gpu_layers 0; integration: the whole suite, mypy and the architecture test | [[c4]] [[c5]] |

### 1.1 TASK-de057c1fc695d768-s1-t1 — The store returns the verified file

Add the file identity value and its reader in core/utils and VerifiedModel in core/common. ModelStore.ensure and LocalModelStore return a VerifiedModel: path, pinned SHA-256 and the identity taken before the hash that passed began. The factories pass its path to the loaders for now, and the one fake store changes with the protocol.

**Acceptance checks:**
- ensure returns the path, the pinned SHA-256 and the identity the file has under its final name, after a download and for a file already present
- A file already present and right is hashed once
- A change of the file made after ensure returns gives a different identity
- The whole suite passes and mypy reports no issues

### 1.2 TASK-de057c1fc695d768-s1-t2 — The loaders take the verified file and refuse a changed one

LlamaEmbedder.load and LlamaInferenceModel.load take a VerifiedModel. The embedder uses its sha256 as the fingerprint digest without reading the file. After llama_cpp.Llama each loader reads the identity again and, when it differs or cannot be read, closes the model and raises backend_failed. A model refused after it was loaded is closed.

**Acceptance checks:**
- The embedder's model_digest is the store's sha256 and no loader code reads the model file's bytes
- A file rewritten or removed during the load gives backend_failed saying the file changed, with the model closed and no path in the message
- An embedder refused for having no embedding size is closed

### 1.3 TASK-de057c1fc695d768-s1-t3 — Thread and GPU layer settings

Add ComputeSettings to common/settings.py, the fields Settings.inference_compute and Settings.embedding_compute, the keys threads and gpu_layers under models.inference and models.embedding in the config loader, and their description in the README, with the advice to lower gpu_layers when the GPU cannot hold the model.

**Acceptance checks:**
- The defaults are threads unset and gpu_layers -1
- A thread count below 1, a GPU layer count below -1 or a value of another type is refused, from a settings file as invalid_configuration naming the file and the key
- Each key can be set alone and keeps the default model, for each model separately
- The README shows both keys and says what to do when the GPU cannot hold a model

### 1.4 TASK-de057c1fc695d768-s1-t4 — Pass threads and GPU layers to llama.cpp

Add one pure function in core/runtime that turns ComputeSettings and the core count into n_threads, n_threads_batch and n_gpu_layers. Both loaders take a ComputeSettings and pass the result to llama_cpp.Llama, and each factory passes its model's settings.

**Acceptance checks:**
- Unset threads gives half the cores, and one thread for one core or an unknown core count; a set value is passed as it is
- Each loader passes n_threads and n_threads_batch as the same number, with threads unset and set, and n_gpu_layers as the setting
- Each factory gives its own model's compute settings to its loader

### 1.5 TASK-de057c1fc695d768-s1-t5 — Close the header probe

require_loadable_context closes the vocab_only Llama it builds, in a finally block.

**Acceptance checks:**
- The probe is closed when the context is allowed and when it is refused

### 1.6 TASK-de057c1fc695d768-s1-t6 — Report a context overflow as invalid input

LlamaInferenceModel.complete raises invalid_input 'the instructions and text are too long' when llama.cpp refuses the prompt as longer than the context, and when the answer is no JSON object, finish_reason is length and completion_tokens is below the max_tokens asked for. The comment on the input budget says it is an estimate of the chat template.

**Acceptance checks:**
- A ValueError saying the requested tokens exceed the context window gives invalid_input, with nothing of its message repeated
- An answer cut short of its own token limit that is no JSON object gives invalid_input
- An answer that reaches its own limit, and every other model error, stays backend_failed

### 1.7 TASK-de057c1fc695d768-s1-t7 — Hold the stand-ins to the installed llama_cpp

A test that reads the installed library. It records, through the stand-in module, what the loaders pass to Llama and requires each to be a named parameter of the installed Llama.__init__, not one taken by its catch-all; it checks the parameters of the methods the fakes stand in for, the finish_reason and completion_tokens of the library's declared response types, and that the overflow message the code looks for is in the library's source. Skipped with a stated reason when llama_cpp cannot be imported.

**Acceptance checks:**
- The argument names come from what the loaders pass, not from a list in the test
- The test fails when a loader passes an argument the installed Llama does not name
- The test runs, and is not skipped, with the installed library on this machine

### 1.8 TASK-de057c1fc695d768-s1-t8 — The live check runs without the Unix-only module

tests/live/check_models.py imports resource only where it exists and prints that peak memory was not measured elsewhere. Its docstring says how to run it, including with gpu_layers 0 through the home folder's settings file.

**Acceptance checks:**
- The script imports and reports memory as not measured when resource cannot be imported
- mypy with the win32 platform reports no issues for the script

### 1.9 TASK-de057c1fc695d768-s1-t9 — Run the real models and record the Qwen3 prefix check

Run tests/live/check_models.py with the pinned files on the GPU default and with gpu_layers 0, and write a document in docs naming the query prefix the embedder adds, what was checked with it, the results of that run and what was not checked.

**Acceptance checks:**
- Both live runs pass all checks
- The record gives the prefix exactly as the embedder adds it, the texts used, the similarity figures measured and what was not checked

## 2. Test-strategy coverage

| LLD strategy item | Covered by |
| :--- | :--- |
| ComputeSettings accepts its range and refuses the rest, and the settings file reads threads and gpu_layers for each model alone | `t3` |
| The llama.cpp options give half the cores and at least one when threads is unset, and pass gpu_layers, and both loaders pass them on | `t4` |
| ensure returns the path, the pinned SHA-256 and the identity, and hashes a present file once | `t1` |
| Each loader refuses and closes a model whose file changed during the load, and the embedder takes its digest from the store without reading the file | `t2` |
| A context overflow is invalid_input, both a refused prompt and a cut answer, and other model errors stay backend_failed | `t6` |
| The header probe is closed whether the context is allowed or refused | `t5` |
| The live script loads and measures nothing but memory without the Unix-only resource module | `t8` |
| The Qwen3 prefix record names the prefix the embedder adds | `t9` |
| Every argument the loaders pass and every method the fakes stand in for is a named parameter of the installed llama_cpp, and its overflow message is still there | `t7` |
| tests/live/check_models.py passes with the pinned files on the GPU default and with gpu_layers 0, and gives the figures of the Qwen3 prefix record | `t9` |
| The whole test suite passes, mypy reports no issues, and the architecture test holds | `t9` |

## 3. References

- **[[c1]]** `prior-artifact` `LLD s1 contract details`
- **[[c2]]** `prior-artifact` `LLD s1 data model changes`
- **[[c3]]** `prior-artifact` `LLD s1 error paths`
- **[[c4]]** `prior-artifact` `LLD s1 test strategy`
- **[[c5]]** `prior-artifact` `LLD s1 migration`
