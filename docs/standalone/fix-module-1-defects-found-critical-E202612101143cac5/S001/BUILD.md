<!-- insrc:artifact BUILD-1143cac561b79a4b-s1 -->

# Build (standalone) — Story s1

**Standalone:** yes  ·  **Created:** 2026-12-11T11:15:15.779Z  ·  **Updated:** 2026-12-11T15:00:22.801Z

**Commit:** 058eacb

## Summary

Commits 41640f3 and 058eacb. The constructed Comparisons' fields are asserted; tests/protocol_checks.py holds each fake to its protocol's members and signatures, with one test showing a differing signature is caught; the client test waits on an event set when the call's thread ends; the polling barrier of the two-process logging test is a handshake over stdin; the process history is gone from the contract_update comments and the hand-checked name-search comment from tests/test_architecture.py; every line in src and tests is at most 88 characters (checked with awk, since ruff cannot run here).

## Tasks validated

- ✓ `t1`
- ✓ `t2`
- ✓ `t3`
- ✓ `t4`
- ✓ `t5`
- ✓ `t6`
- ✓ `t7`
- ✓ `t8`
- ✓ `t9`

**Tests:** [TESTS.md](TESTS.md) — what the gate ran for each Task, and what each test case did.

## Changes

- `src/agent_pfc/core/cache/embedding/cache.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `src/agent_pfc/core/common/failures.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `src/agent_pfc/core/common/storage.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `src/agent_pfc/core/common/vector_checks.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `src/agent_pfc/core/runtime/llama_embedder.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `src/agent_pfc/core/utils/failures.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `src/agent_pfc/core/utils/validation.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `tests/fake_embedder.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `tests/test_architecture.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `tests/test_embedding.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `src/agent_pfc/core/common/checkpoints.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `src/agent_pfc/core/common/contract_query.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `src/agent_pfc/core/common/entries.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `src/agent_pfc/core/common/extraction.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `src/agent_pfc/core/common/projects.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `tests/test_embedding_cache.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `tests/test_identifier_sites.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `tests/test_validation.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `src/agent_pfc/core/common/contract_codec.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `src/agent_pfc/core/common/contract_error.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `src/agent_pfc/core/common/contract_failures.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `tests/test_contract_error.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `tests/test_contract_failures.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `tests/test_extraction_definitions.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `src/agent_pfc/core/common/contract_wire.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `tests/test_checkpoints.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `tests/test_contract_requests.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `tests/test_contract_wire.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `tests/test_entries.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `tests/test_storage_definitions.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `src/agent_pfc/core/common/contract_update.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `src/agent_pfc/core/common/embedding.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `src/agent_pfc/core/common/contract_version.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `tests/test_contract_version.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `src/agent_pfc/core/activity/files.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `src/agent_pfc/core/activity/recorder.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `src/agent_pfc/core/common/settings.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `tests/test_activity.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `tests/test_log_files.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `src/agent_pfc/core/client/client.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `src/agent_pfc/core/client/retry.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `src/agent_pfc/core/identity/paths.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `tests/test_client.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `tests/test_client_httpx.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `tests/test_client_parts.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `tests/test_identity_paths.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `tests/protocol_checks.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `tests/test_model_interfaces.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `tests/test_scopes.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
- `tests/test_storage_interfaces.py` — **insrc-build** (2026-12-11T15:00:22.801Z)
