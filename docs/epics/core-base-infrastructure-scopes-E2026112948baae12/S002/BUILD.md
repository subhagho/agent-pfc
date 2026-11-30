<!-- insrc:artifact BUILD-48baae126251975e-s2 -->

# Build (plan-driven) — Story s2

**Standalone:** no  ·  **Created:** 2026-11-29T12:55:20.792Z  ·  **Updated:** 2026-11-30T06:24:26.721Z

**Commit:** 818cf45

## Summary

Epic impact: s1's failure type and definition checks are used unchanged; no s1 file, shared contract signature or import table entry changed, and the s1 tests pass in the whole suite.

Revised s2 (owner decisions of 2026-11-30), on top of the earlier build and its fixes. t1: locate takes an optional user ID; current_locations rejects an undeterminable, empty, relative or root home, takes the first writable temporary folder from the variables and the platform's usual folders, and passes the effective user ID where there is one, so the default log folder is per user. t2: while a record cannot be written to a file, warnings and errors go to standard error and lower levels are dropped, with a notice at each new failure; the conversation text rule is stated for agent-pfc's own records only.

Fixes after the builder's review across s1 and s2: t2 as first built could hang a process whose standard error was sent back into logging while log files failed (fixed); parent folders made for a custom log folder were not private, against the design (fixed).

Open from that review, not changed: processes with different environments can log to different temporary folders; shared checks accept text that cannot be encoded as UTF-8, and a repository path with a NUL; an own record with a blank event, or from a blank-named logger, is lost; the default log folder written through a link is not tightened; a model file name with '..' is accepted; some modules carry several jobs or repeat helpers; requirements and README are behind. Tasks t3 to t5 listed in this record and its test record belong to the earlier plan and are withdrawn.

Limits: verified on macOS only. Windows and Linux are untested; Windows folder choice is simulated and its writability answer ignores access lists; ownership, junction and full-disk cases are simulated. A process whose standard error goes nowhere still loses records while logs fail; standard error handed to logging on another thread is not covered. The builder also ran ruff check and the tests on Python 3.13 and 3.14, which passed. This was checked by the builder, not by an independent review.

## Tasks validated

- ✓ `t1`
- ✓ `t2`
- ✓ `t3`
- ✓ `t4`
- ✓ `t5`

**Tests:** [TESTS.md](TESTS.md) — what the gate ran for each Task, and what each test case did.

## Changes

- `src/agent_pfc/core/common/locations.py` — **insrc-build** (2026-11-30T06:24:26.721Z)
- `src/agent_pfc/core/locations/__init__.py` — **insrc-build** (2026-11-30T06:24:26.721Z)
- `src/agent_pfc/core/locations/layout.py` — **insrc-build** (2026-11-30T06:24:26.721Z)
- `tests/test_locations.py` — **insrc-build** (2026-11-30T06:24:26.721Z)
- `src/agent_pfc/core/common/activity.py` — **insrc-build** (2026-11-30T06:24:26.721Z)
- `src/agent_pfc/core/common/settings.py` — **insrc-build** (2026-11-30T06:24:26.721Z)
- `tests/test_settings.py` — **insrc-build** (2026-11-30T06:24:26.721Z)
- `src/agent_pfc/core/config/__init__.py` — **insrc-build** (2026-11-30T06:24:26.721Z)
- `src/agent_pfc/core/config/loader.py` — **insrc-build** (2026-11-30T06:24:26.721Z)
- `tests/test_config.py` — **insrc-build** (2026-11-30T06:24:26.721Z)
- `src/agent_pfc/core/activity/__init__.py` — **insrc-build** (2026-11-30T06:24:26.721Z)
- `src/agent_pfc/core/activity/files.py` — **insrc-build** (2026-11-30T06:24:26.721Z)
- `tests/test_log_files.py` — **insrc-build** (2026-11-30T06:24:26.721Z)
- `pyproject.toml` — **insrc-build** (2026-11-30T06:24:26.721Z)
- `src/agent_pfc/core/activity/formatting.py` — **insrc-build** (2026-11-30T06:24:26.721Z)
- `src/agent_pfc/core/activity/recorder.py` — **insrc-build** (2026-11-30T06:24:26.721Z)
- `tests/test_activity.py` — **insrc-build** (2026-11-30T06:24:26.721Z)
- `uv.lock` — **insrc-build** (2026-11-30T06:24:26.721Z)
