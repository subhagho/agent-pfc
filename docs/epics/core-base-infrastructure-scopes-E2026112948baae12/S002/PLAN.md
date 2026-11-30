<!-- insrc:artifact PLAN-48baae126251975e-s2 -->

# Plan: STORY-48baae126251975e-s2

## Summary

**Epic:** `core-base-infrastructure-scopes`
**LLD run:** `wf-1796013008563-6h87r0`
**LLD effective hash:** `7346a32a52b3...`

Story s2 is already built, so this plan covers only what its revised design changes. First the home and temporary folders are resolved strictly and the default log folder becomes per user; then logging sends warnings and errors to standard error while files cannot be written, and the text rule is restated for agent-pfc's own records. Settings and their loading do not change and are checked by the whole test suite.

## Contents

1. [Epic impact analysis](#1-epic-impact-analysis)
2. [Tasks](#2-tasks)
3. [Test-strategy coverage](#3-test-strategy-coverage)
4. [References](#4-references)

## 1. Epic impact analysis

**Stories covered:** `s1`

s1's failure type and definition checks are used unchanged. The planned changes touch only this story's location and activity modules, one definition comment and their tests; no s1 file, shared contract signature or import table entry changes, and the s1 tests must keep passing. s1 was verified on macOS only.

**Sources:**
- .insrc/artifacts/BUILD-48baae126251975e-s1.json
- docs/epics/core-base-infrastructure-scopes-E2026112948baae12/S001/TESTS.md
- tests/test_architecture.py

## 2. Tasks

| # | Task | Size | Status | Depends on | Tests | Derived from |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | **`t1`** Resolve the home and temporary folders strictly, with a per-user log folder | M | approved r1 | — | unit: tests/test_locations.py: locations are under the home and temporary folders for POSIX and Windows paths; unit: tests/test_locations.py: a user ID names the temporary subfolder and nothing else; unit: tests/test_locations.py: current locations pass the user ID only where the platform has one; unit: tests/test_locations.py: an undeterminable, empty, relative or root home fails; unit: tests/test_locations.py: the first usable temporary variable is chosen and unusable ones are skipped; unit: tests/test_locations.py: without a usable variable the platform's usual folders are tried in order; unit: tests/test_locations.py: no usable temporary folder fails; unit: tests/test_locations.py: finding the current locations writes and creates nothing; unit: tests/test_activity.py: starting activity fails when the current locations cannot be found; unit: the whole test suite passes | [[c1]] [[c3]] |
| 2 | **`t2`** Send warnings and errors to standard error while logs cannot be written | M | approved r1 | `t1` | unit: tests/test_log_files.py: while files cannot be written warnings and errors go to standard error as JSON lines and lower levels are dropped; unit: tests/test_log_files.py: a failure is reported once and again after a recovery; unit: tests/test_log_files.py: a missing or failing standard error stops nothing; unit: tests/test_activity.py: another library's warning reaches standard error while files fail and nothing reaches standard output; integration: tests/test_activity.py: two processes write records of the same shape that name their process; unit: the whole test suite passes | [[c2]] [[c3]] |

### 2.1 TASK-48baae126251975e-s2-t1 — Resolve the home and temporary folders strictly, with a per-user log folder

Give locate an optional user ID. Make current_locations reject an unreliable home, take the first usable temporary folder from the variables and the platform's usual folders, and pass the effective user ID where there is one. Update the location tests and the activity tests that rely on the old log folder name.

**Acceptance checks:**
- Logs are under .agent-pfc-<user ID>/logs when a user ID is given and under .agent-pfc/logs without one, for POSIX and Windows path types.
- An undeterminable, empty, relative or root home fails with invalid_configuration.
- Unusable temporary candidates are skipped in the designed order, and with none usable the call fails with invalid_configuration.
- Finding the locations creates and writes nothing.
- Starting activity fails when the locations cannot be found, also with another log directory set, and the default folder checks apply to the per-user folder.
- mypy and the whole test suite pass.

### 2.2 TASK-48baae126251975e-s2-t2 — Send warnings and errors to standard error while logs cannot be written

In the dated file handler, write warning and error lines to standard error when a record cannot be written to a file, drop lower levels, and give the notice again at the first failure after a successful write. State in the activity record and record descriptions that the no conversation wording or entry text rule covers agent-pfc's own records.

**Acceptance checks:**
- While files fail, each warning and error appears on standard error as the same JSON line and debug and info records do not.
- The notice appears once per failure and again after a successful write followed by a failure.
- A missing or failing standard error stops nothing and nothing reaches standard output.
- Private permissions, link and owner refusals and partial-line removal behave as before.
- The descriptions limit the text rule to agent-pfc's own records.
- mypy and the whole test suite pass.

## 3. Test-strategy coverage

| LLD strategy item | Covered by |
| :--- | :--- |
| tests/test_locations.py: locations are under the home and temporary folders for POSIX and Windows paths | `t1` |
| tests/test_locations.py: a user ID names the temporary subfolder and nothing else | `t1` |
| tests/test_locations.py: current locations pass the user ID only where the platform has one | `t1` |
| tests/test_locations.py: an undeterminable, empty, relative or root home fails | `t1` |
| tests/test_locations.py: the first usable temporary variable is chosen and unusable ones are skipped | `t1` |
| tests/test_locations.py: without a usable variable the platform's usual folders are tried in order | `t1` |
| tests/test_locations.py: no usable temporary folder fails | `t1` |
| tests/test_locations.py: finding the current locations writes and creates nothing | `t1` |
| Settings defaults, ranges and types | `t1`, `t2` |
| Loading a missing, empty, partial, full, unreadable and malformed settings file | `t1`, `t2` |
| Activity record fields and the JSON line written | `t2` |
| Dated, size-limited, private files and cleanup | `t2` |
| Linked and foreign-owned log folders and files, and partial writes | `t2` |
| tests/test_log_files.py: while files cannot be written warnings and errors go to standard error as JSON lines and lower levels are dropped | `t2` |
| tests/test_log_files.py: a failure is reported once and again after a recovery | `t2` |
| tests/test_log_files.py: a missing or failing standard error stops nothing | `t2` |
| tests/test_activity.py: another library's warning reaches standard error while files fail and nothing reaches standard output | `t2` |
| tests/test_activity.py: starting activity fails when the current locations cannot be found | `t1` |
| Two processes writing at once | `t2` |
| Field names of Locations, the settings definitions and ActivityRecord | `t1`, `t2` |
| The import table over the real source tree | `t1`, `t2` |

## 4. References

- **[[c1]]** `prior-artifact` `LLD s2 contract Locations`
- **[[c2]]** `prior-artifact` `LLD s2 contract ActivityRecord`
- **[[c3]]** `prior-artifact` `LLD s2 data model changes`
