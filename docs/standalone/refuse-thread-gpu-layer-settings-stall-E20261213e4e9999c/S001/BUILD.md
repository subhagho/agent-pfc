<!-- insrc:artifact BUILD-e4e9999c963fc362-s1 -->

# Build (standalone trivial) — Story s1

**Size class:** trivial  ·  **Standalone:** yes  ·  **Created:** 2026-12-13T08:16:04.509Z  ·  **Updated:** 2026-12-13T08:17:42.408Z

**Commit:** c6a1ecc

## Scope

Fix ISSUE-e4e9999c963fc362 (Refuse thread and GPU layer settings that stall or wrap a local model). Refuse, never silently change, a value that cannot work, as invalid input that names the setting and the limit: threads above the number of cores the machine reports is refused when the model is loaded; threads or gpu_layers above 2147483647 is refused when the settings are read. Defaults do not change. The README states the limits and keeps the advice that more threads than the default can be much slower.

## Summary

A threads setting above the cores the machine reports is now refused when the model is loaded, naming the model and the limit; threads or gpu_layers above 2147483647 is refused when the settings are read. Defaults are unchanged and nothing is silently lowered. llama_options takes the model's name so the refusal can name it. The README states the limits. Checked with the real embedding model on a 12-core Mac: 12 threads ran, 13 and 600 were refused. Threads within the cores can still be much slower than the default. Not tested on Linux or Windows.

## Tasks validated

- ✓ `s1`

**Tests:** [TESTS.md](TESTS.md) — what the gate ran for each Task, and what each test case did.

## Changes

- `README.md` — **insrc-build** (2026-12-13T08:17:42.408Z)
- `src/agent_pfc/core/common/settings.py` — **insrc-build** (2026-12-13T08:17:42.408Z)
- `src/agent_pfc/core/runtime/compute.py` — **insrc-build** (2026-12-13T08:17:42.408Z)
- `src/agent_pfc/core/runtime/llama_embedder.py` — **insrc-build** (2026-12-13T08:17:42.408Z)
- `src/agent_pfc/core/runtime/llama_inference.py` — **insrc-build** (2026-12-13T08:17:42.408Z)
- `tests/test_config.py` — **insrc-build** (2026-12-13T08:17:42.408Z)
- `tests/test_runtime_compute.py` — **insrc-build** (2026-12-13T08:17:42.408Z)
- `tests/test_runtime_embedder.py` — **insrc-build** (2026-12-13T08:17:42.408Z)
- `tests/test_runtime_inference.py` — **insrc-build** (2026-12-13T08:17:42.408Z)
- `tests/test_settings.py` — **insrc-build** (2026-12-13T08:17:42.408Z)
