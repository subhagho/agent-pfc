<!-- insrc:artifact BUILD-8803cf38f3734910-s1 -->

# Build (standalone) — Story s1

**Standalone:** yes  ·  **Created:** 2026-12-10T04:26:36.241Z  ·  **Updated:** 2026-12-10T08:26:49.869Z

**Commit:** 09dbb60

## Summary

END STATE OF THE BUILD (t1 to t6). t1: Settings gains inference_context_tokens (8192) and embedding_context_tokens (2048), each a whole number of at least 512 (no upper bound; the models' own trained limits apply at load, see t3/t4). LLD LINES SUPERSEDED by the owner's resolution of q0d536ea7 (2026-12-10): 'Settings, ModelChoice and the loader are unchanged' and the Settings dataModelChanges entry 'No field changes'. t2: llama-cpp-python>=0.3.38 is a required dependency; clean install from pyproject.toml checked (uv sync --frozen --no-dev, 52 s); compile prerequisites: a C/C++ compiler and PyPI access. t3: LlamaEmbedder: unit float32 rows in order, all or none; query prefix from a profile table (Qwen3: 'Instruct: <task>\nQuery: '); the fingerprint names the prefix. Found by a live test during a self-review: llama.cpp silently cut each text at its batch size of 512 tokens; fixed by loading with n_batch and n_ubatch equal to the context, counting each text's tokens (prefix included) and refusing a text over the context as invalid_input naming its position, and telling llama.cpp truncate=False. NEW runtime/context.py reads the file's header (vocab_only) and refuses a context beyond what the model was trained for (invalid_configuration naming both sizes) before any load allocates memory; NEW runtime/errors.py builds the one backend_failed Failure (model name only, no chained cause) and logs the class of the error at debug level, never its text. t4: LlamaInferenceModel: JSON object answers under the answer_shape at temperature 0, system and user messages, input over max_input_tokens refused, every model error replaced by a backend_failed that repeats nothing, one call at a time, max_input_tokens = context - context//4 - 64, the same trained-context check and error helper as t3. t5: factories build_embedder and build_inference_model: an external choice is refused before the store is called; a local one is loaded from the path the store returns with its own setting's context size. t6: the live check is kept in the repo as tests/live/check_models.py (run: python tests/live/check_models.py HOME_FOLDER [embed|infer|all]; not collected by pytest). Run with the real default files, contexts 2048 and 8192, it printed 'all checks passed' with: embedder build 1.0 s, model_digest equal to the manifest, rows unit and (4,1024), prefix changes the query vector, related text nearest; texts of about 256, 1024, 1536 and 1948 tokens are read to the end and a longer one is refused; embedder peak 1971 MB. Gemma: build 2.7 s, max_input_tokens 6080, JSON object answer in 0.8 s, an input of 17,390 characters (near the limit) answered in 18.5 s, input over the limit refused, peak 5237 MB. A context of 10,000,000 tokens is refused from the header in 0.55 s (Qwen3) and 0.23 s (Gemma) at 270 MB. Left out, and not checked: Windows, Linux and GPU backends; the module 2 downloader timed out three times on the 3.3 GB Gemma file behind this machine's TLS proxy (the file was fetched with ranged requests and then accepted by the store's hash check); Qwen3 task wording beyond a three-question sample; the file is hashed again at load for the fingerprint (module 2's store returns only a path). Full suite 1858 passed, 2 skipped; mypy clean.

## Tasks validated

- ✓ `t1`
- ✓ `t2`
- ✓ `t3`
- ✓ `t4`
- ✓ `t5`
- ✓ `t6`

**Tests:** [TESTS.md](TESTS.md) — what the gate ran for each Task, and what each test case did.

## Changes

- `src/agent_pfc/core/common/settings.py` — **insrc-build** (2026-12-10T08:26:49.869Z)
- `src/agent_pfc/core/config/loader.py` — **insrc-build** (2026-12-10T08:26:49.869Z)
- `tests/test_config.py` — **insrc-build** (2026-12-10T08:26:49.869Z)
- `tests/test_settings.py` — **insrc-build** (2026-12-10T08:26:49.869Z)
- `pyproject.toml` — **insrc-build** (2026-12-10T08:26:49.869Z)
- `tests/test_dependencies.py` — **insrc-build** (2026-12-10T08:26:49.869Z)
- `uv.lock` — **insrc-build** (2026-12-10T08:26:49.869Z)
- `src/agent_pfc/core/runtime/__init__.py` — **insrc-build** (2026-12-10T08:26:49.869Z)
- `src/agent_pfc/core/runtime/llama_embedder.py` — **insrc-build** (2026-12-10T08:26:49.869Z)
- `tests/test_architecture.py` — **insrc-build** (2026-12-10T08:26:49.869Z)
- `tests/test_runtime_embedder.py` — **insrc-build** (2026-12-10T08:26:49.869Z)
- `src/agent_pfc/core/runtime/errors.py` — **insrc-build** (2026-12-10T08:26:49.869Z)
- `src/agent_pfc/core/runtime/llama_inference.py` — **insrc-build** (2026-12-10T08:26:49.869Z)
- `tests/test_runtime_inference.py` — **insrc-build** (2026-12-10T08:26:49.869Z)
- `src/agent_pfc/core/runtime/factory.py` — **insrc-build** (2026-12-10T08:26:49.869Z)
- `tests/test_runtime_factory.py` — **insrc-build** (2026-12-10T08:26:49.869Z)
- `src/agent_pfc/core/runtime/context.py` — **insrc-build** (2026-12-10T08:26:49.869Z)
- `tests/test_runtime_context.py` — **insrc-build** (2026-12-10T08:26:49.869Z)
- `tests/live/check_models.py` — **insrc-build** (2026-12-10T08:26:49.869Z)
