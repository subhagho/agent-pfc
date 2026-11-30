<!-- insrc:artifact PLAN-48baae126251975e-s2 -->

# Plan: STORY-48baae126251975e-s2

## Summary

**Epic:** `core-base-infrastructure-scopes`
**LLD run:** `wf-1796025732344-w8vusd`
**LLD effective hash:** `7346a32a52b3...`

Story s2 is already built, so this plan covers only what its latest revision changes. First Linux and macOS processes look at the usual temporary folders before the variables; then record rejects bad events and messages and the formatter keeps records from loggers with unusable names. Everything else is checked by the whole test suite.

## Contents

1. [Epic impact analysis](#1-epic-impact-analysis)
2. [Tasks](#2-tasks)
3. [Test-strategy coverage](#3-test-strategy-coverage)
4. [References](#4-references)

## 1. Epic impact analysis

**Stories covered:** `s1`

s1's failure type and definition checks are used as they now are, including the approved bug fix that made the text check stricter. The planned changes touch only this story's location and activity modules and their tests; no s1 file, shared contract signature or import table entry changes, and the s1 tests must keep passing. Verified on macOS only so far.

**Sources:**
- .insrc/artifacts/BUILD-48baae126251975e-s1.json
- .insrc/artifacts/BUILD-9bcc3bd977813122-s1.json
- tests/test_architecture.py

## 2. Tasks

| # | Task | Size | Status | Depends on | Tests | Derived from |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | **`t1`** Try the usual temporary folders before the variables on Linux and macOS | S | draft r2 | — | unit: tests/test_locations.py: on Linux and macOS the usual temporary folders come before the variables, and on Windows after them; unit: tests/test_locations.py: unusable temporary folders are skipped and none usable fails; unit: the whole test suite passes | [[c1]] |
| 2 | **`t2`** Reject bad events and messages, and name unusable library loggers | S | draft r2 | `t1` | unit: tests/test_activity.py: record rejects an unusable event and a message that is not text, whatever the level and after close; unit: tests/test_activity.py: a library logger with an unusable name is recorded as unnamed; integration: tests/test_activity.py: two processes write records of the same shape that name their process; unit: the whole test suite passes | [[c2]] |

### 2.1 TASK-48baae126251975e-s2-t1 — Try the usual temporary folders before the variables on Linux and macOS

Change the candidate order in the layout module: /tmp, /var/tmp and /usr/tmp, then TMPDIR, TEMP and TMP, on Linux and macOS; Windows keeps its order. Update the location tests and the activity test that moved the default log folder through TMPDIR.

**Acceptance checks:**
- On Linux and macOS a writable usual folder is chosen even when a variable names another writable folder.
- With no writable usual folder the first usable variable is chosen, and with nothing usable the call fails with invalid_configuration.
- On Windows the variables come first, then its usual folders.
- Finding the locations creates and writes nothing, and no test writes outside its temporary folder.
- mypy and the whole test suite pass.

### 2.2 TASK-48baae126251975e-s2-t2 — Reject bad events and messages, and name unusable library loggers

Make record reject an event the shared text check refuses and a message that is not text, whatever the level and after close, and make the formatter record a library logger whose name the check refuses as unnamed.

**Acceptance checks:**
- A blank, non-text or unusable event and a non-text message each raise invalid_input naming the field and write nothing, below the set level and after close too.
- A blank message is accepted.
- A library record from a logger named blank, with a NUL character or with a lone surrogate is written with the event unnamed and its message.
- mypy and the whole test suite pass.

## 3. Test-strategy coverage

| LLD strategy item | Covered by |
| :--- | :--- |
| tests/test_locations.py: on Linux and macOS the usual temporary folders come before the variables, and on Windows after them | `t1` |
| tests/test_locations.py: unusable temporary folders are skipped and none usable fails | `t1` |
| Location layout, user ID and home folder rules | `t1` |
| Settings defaults, ranges and types | `t1`, `t2` |
| Loading a missing, empty, partial, full, unreadable and malformed settings file | `t1`, `t2` |
| Activity record fields and the JSON line written | `t2` |
| Dated, size-limited, private files and cleanup | `t1`, `t2` |
| Linked and foreign-owned log folders and files, and partial writes | `t1`, `t2` |
| Standard error fallback, notices and the guard against feeding itself | `t2` |
| tests/test_activity.py: record rejects an unusable event and a message that is not text, whatever the level and after close | `t2` |
| tests/test_activity.py: a library logger with an unusable name is recorded as unnamed | `t2` |
| Two processes writing at once | `t2` |
| Field names of Locations, the settings definitions and ActivityRecord | `t1`, `t2` |
| The import table over the real source tree | `t1`, `t2` |

## 4. References

- **[[c1]]** `prior-artifact` `LLD s2 contract Locations`
- **[[c2]]** `prior-artifact` `LLD s2 contract ActivityRecord`
