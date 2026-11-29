<!-- insrc:artifact BUILD-48baae126251975e-s1 -->

# Build (plan-driven) — Story s1

**Standalone:** no  ·  **Created:** 2026-11-29T10:42:02.286Z  ·  **Updated:** 2026-11-29T11:02:09.773Z

**Commit:** bef75bc

## Summary

Story s1 adds the relative-path check, makes failures copyable and picklable, gives entries a scope with retirements, and adds registration, project and eligibility definitions. Checkpoints and the import table are unchanged. Verified on macOS only; the gate ran mypy and every test file, and the builder separately ran ruff check, which passed. Test files other than a task's own are listed only so the gate runs the whole suite.

## Tasks validated

- ✓ `t1`
- ✓ `t2`
- ✓ `t3`
- ✓ `t4`

**Tests:** [TESTS.md](TESTS.md) — what the gate ran for each Task, and what each test case did.

## Changes

- `src/agent_pfc/core/utils/validation.py` — **insrc-build** (2026-11-29T11:02:09.773Z)
- `tests/test_validation.py` — **insrc-build** (2026-11-29T11:02:09.773Z)
- `src/agent_pfc/core/common/failures.py` — **insrc-build** (2026-11-29T11:02:09.773Z)
- `tests/test_failures.py` — **insrc-build** (2026-11-29T11:02:09.773Z)
- `src/agent_pfc/core/common/entries.py` — **insrc-build** (2026-11-29T11:02:09.773Z)
- `tests/failure_checks.py` — **insrc-build** (2026-11-29T11:02:09.773Z)
- `tests/test_entries.py` — **insrc-build** (2026-11-29T11:02:09.773Z)
- `tests/test_scopes.py` — **insrc-build** (2026-11-29T11:02:09.773Z)
- `src/agent_pfc/core/common/projects.py` — **insrc-build** (2026-11-29T11:02:09.773Z)
- `tests/test_projects.py` — **insrc-build** (2026-11-29T11:02:09.773Z)
