<!-- insrc:artifact BUILD-48baae126251975e-s3 -->

# Build (plan-driven) — Story s3

**Standalone:** no  ·  **Created:** 2026-11-30T13:10:31.318Z  ·  **Updated:** 2026-11-30T14:08:17.941Z

**Commit:** 6178139

## Summary

Epic impact: s1's ProjectId, Registration, Project, Failure kinds and definition checks are used unchanged; s2's contracts are not used. No s1 or s2 source file, shared contract signature or import table entry changed; tests/test_architecture.py, whose import table s1 set, gains the rules that only core/identity/paths imports os and that the rest of core/identity cannot read files; the whole suite of both stories passes.

Story s3 adds the project identity rules (register, overwrite, remove, locate, modules_containing) over values only, their result definitions in core/common/identity, which refuse impossible results, and canonical_path, the one module of core/identity that reads the file system. As the approved design states, modules_containing lists each given path as well as its parents, which differs from the shared contract's sketch.

A '..' after a link applies to the link's target on every platform, as the design states. Python's realpath on Windows removes '..' as text first, so canonical_path resolves the prefix before each '..' itself; on Windows its answer can therefore differ from the file Windows would open for the same text. If reading a link fails, canonical_path leaves every link in that path unresolved: locate refuses such a path only when it holds '..', and otherwise answers for the path as written, which may be another registered folder than the links lead to. A chain of links too long for realpath is invalid_input.

Known limits from the builder's self-review, left to later designs. Because paths are made canonical before the rules run, remove or overwrite of a folder since replaced by a link acts on the link's target, and overwrite can then name that project for deletion; a registration whose folder was renamed in case only, or moved leaving a link, is not removed by its canonical path. The project owner chose to handle this in s4: the server tries remove with the path as given, then the canonical one, and refuses overwrite when the two point to different registered projects. A case-only rename also makes the folder unknown, and registering it again creates a new project unless a repo ID is given. Module paths in stored entries are not yet required to be spelled as on disk, so an entry's module can fail to match. core.client may not import core.identity, so the server must make paths canonical.

Verified on macOS only, whose volume ignores case: the gate ran mypy and every test file. The case-sensitive test is skipped on that volume; the builder ran the path tests on a temporary case-sensitive disk image with this code (23 passed, 4 skipped as not applicable there), and a test that simulates such a folder runs everywhere. The builder also ran ruff check, which passed. The Windows drive-letter test and all behaviour on Windows and Linux have not been run; the Windows realpath behaviour comes from reading the standard library source and is imitated in one test. Test files other than the task's own are listed under the boundary test only so the gate runs the whole suite.

## Tasks validated

- ✓ `t1`
- ✓ `t2`
- ✓ `t3`
- ✓ `t4`
- ✗ `t5`

**Tests:** [TESTS.md](TESTS.md) — what the gate ran for each Task, and what each test case did.

## Changes

- `src/agent_pfc/core/common/identity.py` — **insrc-build** (2026-11-30T14:08:17.941Z)
- `src/agent_pfc/core/identity/__init__.py` — **insrc-build** (2026-11-30T14:08:17.941Z)
- `src/agent_pfc/core/identity/modules.py` — **insrc-build** (2026-11-30T14:08:17.941Z)
- `tests/test_identity_definitions.py` — **insrc-build** (2026-11-30T14:08:17.941Z)
- `tests/test_identity_modules.py` — **insrc-build** (2026-11-30T14:08:17.941Z)
- `src/agent_pfc/core/identity/rules.py` — **insrc-build** (2026-11-30T14:08:17.941Z)
- `tests/project_builders.py` — **insrc-build** (2026-11-30T14:08:17.941Z)
- `tests/test_identity_rules.py` — **insrc-build** (2026-11-30T14:08:17.941Z)
- `src/agent_pfc/core/identity/paths.py` — **insrc-build** (2026-11-30T14:08:17.941Z)
- `tests/test_architecture.py` — **insrc-build** (2026-11-30T14:08:17.941Z)
- `tests/test_identity_paths.py` — **insrc-build** (2026-11-30T14:08:17.941Z)
