<!-- insrc:artifact PLAN-48baae126251975e-s2 -->

# Plan: STORY-48baae126251975e-s2

## Summary

**Epic:** `core-base-infrastructure-scopes`
**LLD run:** `wf-1795952224178-utt981`
**LLD effective hash:** `7346a32a52b3...`

The build adds file locations and the settings and activity definitions, then the settings loader, then logging as a dated, size-limited file handler with the record format and start-up on top. Each of the five tasks leaves the whole test suite and type check passing; only the last adds a dependency, python-json-logger.

## Contents

1. [Epic impact analysis](#1-epic-impact-analysis)
2. [Tasks](#2-tasks)
3. [Test-strategy coverage](#3-test-strategy-coverage)
4. [References](#4-references)

## 1. Epic impact analysis

**Stories covered:** `s1`

s1 gives the shared failure type and definition checks, reused unchanged. Its import test already allows the imports of the new packages. s2 changes none of s1's definitions, and its tests must keep passing. s1 was verified on macOS only.

**Sources:**
- .insrc/artifacts/BUILD-48baae126251975e-s1.json
- docs/epics/core-base-infrastructure-scopes-E2026112948baae12/S001/TESTS.md
- tests/test_architecture.py
- pyproject.toml

## 2. Tasks

| # | Task | Size | Status | Depends on | Tests | Derived from |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | **`t1`** Define and work out file locations | S | — | — | unit: tests/test_locations.py: locations are under the home and temporary folders for POSIX and Windows paths; unit: tests/test_locations.py: current locations use this platform's home and temporary folders; unit: tests/test_locations.py: an unknown home or a relative folder fails and nothing is created; unit: The whole existing test suite, including the import table over the real source tree, still passes | [[c1]] |
| 2 | **`t2`** Define activity records and settings | M | — | — | unit: tests/test_settings.py: declared defaults and field names match the contract; unit: tests/test_settings.py: each setting rejects a wrong type or range naming the setting; unit: tests/test_settings.py: an activity record has the contract's fields and rejects invalid values; unit: The whole existing test suite, including the import table over the real source tree, still passes | [[c1]] |
| 3 | **`t3`** Load settings from the TOML file | M | — | `t1`, `t2` | unit: tests/test_config.py: a missing or empty file gives every default and writes nothing; unit: tests/test_config.py: model choices in the file are returned, and the defaults when it names none; unit: tests/test_config.py: an unknown table or key fails naming the file and the setting; unit: tests/test_config.py: a malformed file or value fails naming the file and the setting without the value; unit: tests/test_config.py: a file mentioning neither archiving nor purging leaves both off; unit: tests/test_config.py: a count limit and a score threshold in the file are returned, with 20 and none by default; unit: The whole existing test suite, including the import table over the real source tree, still passes | [[c1]] |
| 4 | **`t4`** Add dated, size-limited log files | M | — | `t1`, `t2` | unit: tests/test_log_files.py: files are named by date and process and split by size; unit: tests/test_log_files.py: a new date starts a new file and removes only old files of the same process; unit: tests/test_log_files.py: an unwritable, linked or foreign-owned directory is reported once and nothing raises; unit: The whole existing test suite, including the import table over the real source tree, still passes | [[c1]] |
| 5 | **`t5`** Start activity and write records | M | — | `t4` | unit: tests/test_activity.py: each line has exactly the contract's fields; unit: tests/test_activity.py: library messages and exceptions take the same shape without exception text; unit: tests/test_activity.py: names, levels, bad messages, standard output and closing behave as designed; integration: tests/test_activity.py: two processes write records of the same shape that name their process; unit: The whole existing test suite, including the import table over the real source tree, still passes | [[c1]] |

### 2.1 TASK-48baae126251975e-s2-t1 — Define and work out file locations

Add the Locations definition to common and the locations package with locate and current_locations.

**Acceptance checks:**
- Config, data, model and log locations are as designed for POSIX and Windows path types, with the contract's field names.
- An undeterminable home folder or a folder that is not absolute fails as designed, and nothing is created or read.
- Existing definitions, tests and the import table are unchanged; the whole test suite and type check pass.

### 2.2 TASK-48baae126251975e-s2-t2 — Define activity records and settings

Add ActivityLevel and ActivityRecord, then the settings definitions with their declared defaults and checks, to common.

**Acceptance checks:**
- Server, retrieval, compaction and logging defaults declared on the definitions equal the design, and field names match the contracts.
- Each setting rejects a wrong type or range naming its dotted name without repeating the value; a boolean is not a number, and a relative or ~ log directory is rejected.
- Existing definitions, tests and the import table are unchanged; the whole test suite and type check pass.

### 2.3 TASK-48baae126251975e-s2-t3 — Load settings from the TOML file

Add the config package that reads the file, rejects unknown names, applies every default including both model choices and the log directory, and reports failures with the file and setting.

**Acceptance checks:**
- A missing or empty file gives all defaults, including both designed models and the log directory of the locations, and writes nothing.
- A model table without both source and file fails naming the missing setting.
- Every loading error case in the design raises invalid_configuration naming the file and, where there is one, the setting, and no invalid value is replaced by a default.
- Model choices, retrieval limits and the off defaults of archiving and purging are returned as the acceptance criteria say.
- Existing definitions, tests and the import table are unchanged; the whole test suite and type check pass.

### 2.4 TASK-48baae126251975e-s2-t4 — Add dated, size-limited log files

Add the activity package's file handler: file names, a new file by date and size, cleanup by age, and the link and ownership checks, reporting failures once on standard error.

**Acceptance checks:**
- Files are named by process, date and process ID; the size limit starts a numbered file and an oversized record is written whole.
- A new date starts a new file and cleans up; cleanup deletes only old files of the same process name and carries on past one it cannot delete.
- An unwritable, linked or foreign-owned directory is reported once on standard error and nothing raises; a removed directory is recreated at the next file opening.
- Existing definitions, tests and the import table are unchanged; the whole test suite and type check pass.

### 2.5 TASK-48baae126251975e-s2-t5 — Start activity and write records

Add python-json-logger as a dependency, the record format and start_activity with the Activity object.

**Acceptance checks:**
- Each line has exactly the contract's fields, for own records, other libraries' messages and attached exceptions without their text, with line breaks and non-Latin text on one line.
- A process name of the wrong form fails, records below the set level are left out, and a message that cannot be formatted does not stop the process.
- Two processes writing into one directory each name themselves and produce the same shape.
- Nothing is written to standard output, and close removes only what start_activity added.
- The dependency is declared in the project file; existing definitions, tests and the import table are unchanged; the whole test suite and type check pass.

## 3. Test-strategy coverage

| LLD strategy item | Covered by |
| :--- | :--- |
| Location layout for POSIX and Windows path types | `t1` |
| Settings defaults, ranges and types | `t2`, `t3` |
| Loading a missing, empty, partial, full, unreadable and malformed settings file | `t3` |
| Activity record fields and the JSON line written | `t2`, `t5` |
| Dated and size-limited files and cleanup | `t4` |
| Unwritable, linked and foreign-owned log directories | `t4` |
| Two processes writing at once | `t5` |
| Field names of Locations, the settings definitions and ActivityRecord | `t1`, `t2` |
| The import table over the real source tree | `t1`, `t2`, `t3`, `t4`, `t5` |

## 4. References

- **[[c1]]** `prior-artifact` `LLD s2 contractDetails, dataModelChanges, errorPaths and testStrategy`
