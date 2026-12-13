<!-- insrc:artifact BUILD-de057c1fc695d768-s1 -->

# Build (standalone) — Story s1

**Standalone:** yes  ·  **Created:** 2026-12-12T15:07:47.835Z  ·  **Updated:** 2026-12-13T05:02:16.030Z

**Commit:** c89ad22

## Summary

Module 3 defects fixed: the loaders use the store's verified file and refuse one that changed; threads and gpu_layers settings, defaulting to half the cores and every layer on the GPU; the header probe is closed; a context overflow is invalid_input; the calls are held to the installed llama_cpp; the live check runs without the resource module; the Qwen3 prefix check is written in docs/qwen3-query-prefix.md. A self-review then added a test for a change of file size alone, fixed 16 type errors in the llama.cpp calls that only a mypy which sees llama_cpp reports, added mypy to the development dependencies so the win32 check of the live script runs, and documented that many CPU threads are slow. Open: the thread count has no upper limit, and very large threads or gpu_layers values wrap around in llama.cpp. The gate's commands were changed on the user's approval to the project environment: tests run with .venv/bin/python -m pytest and the type check with .venv/bin/mypy ., which sees llama_cpp's types; tasks validated before the type check change were checked by the system mypy at the gate. Not tested on Linux or Windows.

## Tasks validated

- ✓ `t1`
- ✓ `t2`
- ✓ `t3`
- ✓ `t4`
- ✓ `t5`
- ✓ `t6`
- ✓ `t8`
- ✓ `t7`
- ✓ `t9`

**Tests:** [TESTS.md](TESTS.md) — what the gate ran for each Task, and what each test case did.

## Changes

- `src/agent_pfc/core/common/models.py` — **insrc-build** (2026-12-13T05:02:16.030Z)
- `src/agent_pfc/core/models/store.py` — **insrc-build** (2026-12-13T05:02:16.030Z)
- `src/agent_pfc/core/runtime/factory.py` — **insrc-build** (2026-12-13T05:02:16.030Z)
- `src/agent_pfc/core/utils/files.py` — **insrc-build** (2026-12-13T05:02:16.030Z)
- `tests/test_models_store.py` — **insrc-build** (2026-12-13T05:02:16.030Z)
- `tests/test_runtime_factory.py` — **insrc-build** (2026-12-13T05:02:16.030Z)
- `src/agent_pfc/core/runtime/llama_embedder.py` — **insrc-build** (2026-12-13T05:02:16.030Z)
- `src/agent_pfc/core/runtime/llama_inference.py` — **insrc-build** (2026-12-13T05:02:16.030Z)
- `src/agent_pfc/core/runtime/loading.py` — **insrc-build** (2026-12-13T05:02:16.030Z)
- `tests/test_runtime_embedder.py` — **insrc-build** (2026-12-13T05:02:16.030Z)
- `tests/test_runtime_inference.py` — **insrc-build** (2026-12-13T05:02:16.030Z)
- `tests/verified_files.py` — **insrc-build** (2026-12-13T05:02:16.030Z)
- `README.md` — **insrc-build** (2026-12-13T05:02:16.030Z)
- `src/agent_pfc/core/common/settings.py` — **insrc-build** (2026-12-13T05:02:16.030Z)
- `src/agent_pfc/core/config/loader.py` — **insrc-build** (2026-12-13T05:02:16.030Z)
- `tests/test_config.py` — **insrc-build** (2026-12-13T05:02:16.030Z)
- `tests/test_settings.py` — **insrc-build** (2026-12-13T05:02:16.030Z)
- `src/agent_pfc/core/runtime/compute.py` — **insrc-build** (2026-12-13T05:02:16.030Z)
- `tests/test_runtime_compute.py` — **insrc-build** (2026-12-13T05:02:16.030Z)
- `src/agent_pfc/core/runtime/context.py` — **insrc-build** (2026-12-13T05:02:16.030Z)
- `tests/test_runtime_context.py` — **insrc-build** (2026-12-13T05:02:16.030Z)
- `tests/test_runtime_library.py` — **insrc-build** (2026-12-13T05:02:16.030Z)
- `tests/live/check_models.py` — **insrc-build** (2026-12-13T05:02:16.030Z)
- `tests/test_live_script.py` — **insrc-build** (2026-12-13T05:02:16.030Z)
- `docs/qwen3-query-prefix.md` — **insrc-build** (2026-12-13T05:02:16.030Z)
- `pyproject.toml` — **insrc-build** (2026-12-13T05:02:16.030Z)
- `uv.lock` — **insrc-build** (2026-12-13T05:02:16.030Z)
