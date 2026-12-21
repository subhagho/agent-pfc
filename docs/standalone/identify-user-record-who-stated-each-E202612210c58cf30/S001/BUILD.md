<!-- insrc:artifact BUILD-0c58cf30008b04b8-s1 -->

# Build (standalone) — Story s1

**Standalone:** yes  ·  **Created:** 2026-12-21T10:10:01.980Z  ·  **Updated:** 2026-12-21T11:18:45.193Z

**Commit:** e7d7f86

## Summary

Verification only, no new code in this task. Self-review of the Story: UserId (core/common/users.py), UserLink and UserProvider; MachineUserProvider in the new package core.machine_user, reading the account records (never environment variables; root under sudo; unavailable for a uid with no account record); UserId in the four user fields with ScopeKey.is_personal; a required Source.stated_by carried by the unchanged wire codec; `unavailable` added to FailureKind. Checks: architecture tests, mypy over 132 files (also clean for platform win32 on core.machine_user), and the full suite of 2383 passed and 2 skipped. The first named test lists one test from every test file as a case only so that the daemon runs every test file; those cases do not each test the architecture rule. Open, for the user: (1) the Windows call GetUserNameExW has not run on Windows, only its two-call protocol against a fake; (2) UserId accepts text UTF-8 cannot encode, as the approved LLD says, so the store and the wire must handle it; (3) a Source call that leaves out stated_by raises TypeError, while the LLD words it as a Failure, which the wire decode path does give; (4) export_run.py, baseline.py and filter_run.py now pass a fixed speaker and were run only on synthetic sessions, not on real chats.

## Tasks validated

- ✓ `t1`
- ✓ `t2`
- ✓ `t3`
- ✓ `t4`
- ✗ `t5`

**Tests:** [TESTS.md](TESTS.md) — what the gate ran for each Task, and what each test case did.

## Changes

- `src/agent_pfc/core/common/users.py` — **insrc-build** (2026-12-21T11:18:45.193Z)
- `tests/test_users.py` — **insrc-build** (2026-12-21T11:18:45.193Z)
- `src/agent_pfc/core/machine_user/__init__.py` — **insrc-build** (2026-12-21T11:18:45.193Z)
- `src/agent_pfc/core/machine_user/provider.py` — **insrc-build** (2026-12-21T11:18:45.193Z)
- `src/agent_pfc/core/utils/failures.py` — **insrc-build** (2026-12-21T11:18:45.193Z)
- `tests/test_architecture.py` — **insrc-build** (2026-12-21T11:18:45.193Z)
- `tests/test_failures.py` — **insrc-build** (2026-12-21T11:18:45.193Z)
- `tests/test_machine_user.py` — **insrc-build** (2026-12-21T11:18:45.193Z)
- `src/agent_pfc/core/machine_user/system.py` — **insrc-build** (2026-12-21T11:18:45.193Z)
- `src/agent_pfc/core/common/contract_query.py` — **insrc-build** (2026-12-21T11:18:45.193Z)
- `src/agent_pfc/core/common/entries.py` — **insrc-build** (2026-12-21T11:18:45.193Z)
- `src/agent_pfc/core/common/extraction.py` — **insrc-build** (2026-12-21T11:18:45.193Z)
- `src/agent_pfc/core/common/projects.py` — **insrc-build** (2026-12-21T11:18:45.193Z)
- `tests/test_contract_requests.py` — **insrc-build** (2026-12-21T11:18:45.193Z)
- `tests/test_contract_wire.py` — **insrc-build** (2026-12-21T11:18:45.193Z)
- `tests/test_entries.py` — **insrc-build** (2026-12-21T11:18:45.193Z)
- `tests/test_extraction_definitions.py` — **insrc-build** (2026-12-21T11:18:45.193Z)
- `tests/test_identifier_sites.py` — **insrc-build** (2026-12-21T11:18:45.193Z)
- `tests/test_projects.py` — **insrc-build** (2026-12-21T11:18:45.193Z)
- `tests/test_scopes.py` — **insrc-build** (2026-12-21T11:18:45.193Z)
- `tests/test_model_interfaces.py` — **insrc-build** (2026-12-21T11:18:45.193Z)
- `tools/real_conversations/export_run.py` — **insrc-build** (2026-12-21T11:18:45.193Z)
- `tools/real_conversations/baseline.py` — **insrc-build** (2026-12-21T11:18:45.193Z)
- `tools/real_conversations/filter_run.py` — **insrc-build** (2026-12-21T11:18:45.193Z)
