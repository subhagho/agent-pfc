<!-- insrc:artifact BUILD-48baae126251975e-s2 -->

# Build (plan-driven) — Story s2

**Standalone:** no  ·  **Created:** 2026-11-29T12:55:20.792Z  ·  **Updated:** 2026-11-30T09:01:50.532Z

**Commit:** 5ea1410

## Summary

Epic impact: s1's failure type and definition checks are used as they now are, including the approved bug fix that made the text check stricter; no s1 file, shared contract signature or import table entry changed by this story, and the s1 tests pass in the whole suite.

Tasks t3, t4 and t5 listed in this record and its test record belong to an earlier plan of this story and are withdrawn; their runs are history. The current plan has t1 and t2 only.

Story s2 as now built, on its latest approved design: file locations with a strict home folder and the first writable temporary folder, usual folders before the variables on Linux and macOS, and a per-user log folder there; one checked set of settings from an optional TOML file; JSON activity logs in private, dated, size-limited files, with warnings and errors on standard error while files cannot be written, without feeding itself; record rejects an unusable event or message, and a library logger with an unusable name is recorded as unnamed.

Open from the builder's review across s1 and s2, not changed: the default log folder written through a link in settings is not tightened; a model file name with '..' is accepted; some modules carry several jobs or repeat helpers; the README does not describe settings or file locations; uncaught exceptions and Python warnings are not recorded.

Limits: verified on macOS only, with Python 3.12 for this last change. Windows and Linux are untested; Windows folder choice is simulated and its writability answer ignores access lists; ownership, junction and full-disk cases are simulated. A process whose standard error goes nowhere loses records while logs fail; standard error handed to logging on another thread is not covered. The builder ran ruff check, which passed. This was checked by the builder, not by an independent review.

## Tasks validated

- ✓ `t1`
- ✓ `t2`
- ✓ `t3`
- ✓ `t4`
- ✓ `t5`

**Tests:** [TESTS.md](TESTS.md) — what the gate ran for each Task, and what each test case did.

## Changes

- `src/agent_pfc/core/common/locations.py` — **insrc-build** (2026-11-30T09:01:50.532Z)
- `src/agent_pfc/core/locations/__init__.py` — **insrc-build** (2026-11-30T09:01:50.532Z)
- `src/agent_pfc/core/locations/layout.py` — **insrc-build** (2026-11-30T09:01:50.532Z)
- `tests/test_locations.py` — **insrc-build** (2026-11-30T09:01:50.532Z)
- `src/agent_pfc/core/common/activity.py` — **insrc-build** (2026-11-30T09:01:50.532Z)
- `src/agent_pfc/core/common/settings.py` — **insrc-build** (2026-11-30T09:01:50.532Z)
- `tests/test_settings.py` — **insrc-build** (2026-11-30T09:01:50.532Z)
- `src/agent_pfc/core/config/__init__.py` — **insrc-build** (2026-11-30T09:01:50.532Z)
- `src/agent_pfc/core/config/loader.py` — **insrc-build** (2026-11-30T09:01:50.532Z)
- `tests/test_config.py` — **insrc-build** (2026-11-30T09:01:50.532Z)
- `src/agent_pfc/core/activity/__init__.py` — **insrc-build** (2026-11-30T09:01:50.532Z)
- `src/agent_pfc/core/activity/files.py` — **insrc-build** (2026-11-30T09:01:50.532Z)
- `tests/test_log_files.py` — **insrc-build** (2026-11-30T09:01:50.532Z)
- `pyproject.toml` — **insrc-build** (2026-11-30T09:01:50.532Z)
- `src/agent_pfc/core/activity/formatting.py` — **insrc-build** (2026-11-30T09:01:50.532Z)
- `src/agent_pfc/core/activity/recorder.py` — **insrc-build** (2026-11-30T09:01:50.532Z)
- `tests/test_activity.py` — **insrc-build** (2026-11-30T09:01:50.532Z)
- `uv.lock` — **insrc-build** (2026-11-30T09:01:50.532Z)
