<!-- insrc:artifact BUILD-6c62b823426eff6e-s1 -->

# Build (standalone) — Story s1

**Standalone:** yes  ·  **Created:** 2026-12-12T04:41:43.821Z  ·  **Updated:** 2026-12-12T05:15:15.001Z

**Commit:** 8c5458a

## Summary

Four small corrections to existing checks: require_identifier refuses what Windows cannot hold as a name and shares one name rule with the path check; a search request accepts reserved-name paths and the module lookup leaves them out; a checkpoint behind the stored one is accepted; a StoredVector stays read-only after copy and pickle.

## Tasks validated

- ✓ `t1`
- ✓ `t2`
- ✓ `t3`
- ✓ `t4`

**Tests:** [TESTS.md](TESTS.md) — what the gate ran for each Task, and what each test case did.

## Changes

- `src/agent_pfc/core/utils/validation.py` — **insrc-build** (2026-12-12T05:15:15.001Z)
- `tests/test_validation.py` — **insrc-build** (2026-12-12T05:15:15.001Z)
- `src/agent_pfc/core/common/contract_query.py` — **insrc-build** (2026-12-12T05:15:15.001Z)
- `tests/test_contract_requests.py` — **insrc-build** (2026-12-12T05:15:15.001Z)
- `src/agent_pfc/core/common/checkpoints.py` — **insrc-build** (2026-12-12T05:15:15.001Z)
- `src/agent_pfc/core/common/contract_update.py` — **insrc-build** (2026-12-12T05:15:15.001Z)
- `src/agent_pfc/core/common/storage.py` — **insrc-build** (2026-12-12T05:15:15.001Z)
- `tests/test_checkpoints.py` — **insrc-build** (2026-12-12T05:15:15.001Z)
- `tests/test_storage_definitions.py` — **insrc-build** (2026-12-12T05:15:15.001Z)
