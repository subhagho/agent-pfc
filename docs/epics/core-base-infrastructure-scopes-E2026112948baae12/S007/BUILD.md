<!-- insrc:artifact BUILD-48baae126251975e-s7 -->

# Build (plan-driven) — Story s7

**Standalone:** no  ·  **Created:** 2026-12-02T17:23:14.266Z  ·  **Updated:** 2026-12-06T14:48:44.534Z

**Commit:** a3ba484

## Summary

Epic impact: story s7 (call the memory server through one shared client). Follow-up of the code review: a connect that times out is now server_unreachable and retried; a compressed answer is refused and the raw bytes are read, so the answer limit holds (test_a_compressed_answer_is_refused_before_it_is_expanded, a 50 MB gzip bomb of under 100 KB, fails without the change).

## Tasks validated

- ✓ `t1`
- ✓ `t2`
- ✓ `t3`
- ✓ `t4`
- ✓ `t5`
- ✓ `t6`

**Tests:** [TESTS.md](TESTS.md) — what the gate ran for each Task, and what each test case did.

## Changes

- `src/agent_pfc/core/common/contract_error.py` — **insrc-build** (2026-12-06T14:48:44.534Z)
- `tests/test_architecture.py` — **insrc-build** (2026-12-06T14:48:44.534Z)
- `tests/test_contract_error.py` — **insrc-build** (2026-12-06T14:48:44.534Z)
- `.insrc/artifacts/DEF-48baae126251975e.json` — **insrc-build** (2026-12-06T14:48:44.534Z)
- `README.md` — **insrc-build** (2026-12-06T14:48:44.534Z)
- `src/agent_pfc/core/common/settings.py` — **insrc-build** (2026-12-06T14:48:44.534Z)
- `src/agent_pfc/core/config/loader.py` — **insrc-build** (2026-12-06T14:48:44.534Z)
- `tests/test_config.py` — **insrc-build** (2026-12-06T14:48:44.534Z)
- `tests/test_settings.py` — **insrc-build** (2026-12-06T14:48:44.534Z)
- `src/agent_pfc/core/client/__init__.py` — **insrc-build** (2026-12-06T14:48:44.534Z)
- `src/agent_pfc/core/client/recording.py` — **insrc-build** (2026-12-06T14:48:44.534Z)
- `src/agent_pfc/core/client/retry.py` — **insrc-build** (2026-12-06T14:48:44.534Z)
- `src/agent_pfc/core/client/transport.py` — **insrc-build** (2026-12-06T14:48:44.534Z)
- `tests/test_client_parts.py` — **insrc-build** (2026-12-06T14:48:44.534Z)
- `src/agent_pfc/core/client/client.py` — **insrc-build** (2026-12-06T14:48:44.534Z)
- `tests/test_client.py` — **insrc-build** (2026-12-06T14:48:44.534Z)
- `pyproject.toml` — **insrc-build** (2026-12-06T14:48:44.534Z)
- `src/agent_pfc/core/client/httpx_transport.py` — **insrc-build** (2026-12-06T14:48:44.534Z)
- `tests/test_client_httpx.py` — **insrc-build** (2026-12-06T14:48:44.534Z)
- `uv.lock` — **insrc-build** (2026-12-06T14:48:44.534Z)
- `docs/epics/core-base-infrastructure-scopes-E2026112948baae12/S007/HTTPX.md` — **insrc-build** (2026-12-06T14:48:44.534Z)
