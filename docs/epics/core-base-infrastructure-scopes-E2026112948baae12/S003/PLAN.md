<!-- insrc:artifact PLAN-48baae126251975e-s3 -->

# Plan: STORY-48baae126251975e-s3

## Summary

**Epic:** `core-base-infrastructure-scopes`
**LLD run:** `wf-1796035832267-z7hyqr`
**LLD effective hash:** `9ecf02720d0f...`

The build adds a new identity package in five steps: the result values and the module rule, then register and remove, overwrite, and the location lookup, all working on values alone. The last step adds the one file that reads the file system to make paths canonical. No existing behaviour changes.

## Contents

1. [Epic impact analysis](#1-epic-impact-analysis)
2. [Tasks](#2-tasks)
3. [Test-strategy coverage](#3-test-strategy-coverage)
4. [References](#4-references)

## 1. Epic impact analysis

**Stories covered:** `s1`, `s2`

s1: s3 consumes Registration, Project, ProjectId, the failure kinds and the definition checks and changes none of them; Project needs at least one registration, and a module path must pass require_relative_path. s2: s3 uses none of its contracts and core.identity may not import its packages. The tests of both stories, including the import table and no-cycle test, must keep passing after every task.

**Sources:**
- .insrc/artifacts/BUILD-48baae126251975e-s1.json
- .insrc/artifacts/BUILD-48baae126251975e-s2.json
- docs/epics/core-base-infrastructure-scopes-E2026112948baae12/S003/LLD.md
- tests/test_architecture.py

## 2. Tasks

| # | Task | Size | Status | Depends on | Tests | Derived from |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | **`t1`** Add the identity result definitions and the module rule | S | — | — | unit: tests/test_identity_definitions.py: the result values of core/common/identity; unit: tests/test_identity_modules.py: parents and the path itself, repeats, the empty path, unrepresentable names and malformed paths; unit: tests/test_identity_modules.py: a nested path lists its directory and parents and no sibling or child; unit: tests/test_architecture.py: the import table and no-cycle test with core.identity present | [[c1]] [[c2]] |
| 2 | **`t2`** Register and remove repositories | M | — | `t1` | unit: tests/test_identity_rules.py: every register branch and refusal, including unchanged, updated, reactivated and created, the choice among inactive holders, and a reused new_id; unit: tests/test_identity_rules.py: remove of one of several folders, of the last one, of an unheld folder and with a differing ID; unit: tests/test_identity_rules.py: a removed ID registered from another path is reactivated as the same project; unit: tests/test_identity_rules.py: a removed path-only repository registered again is reactivated as the same project; unit: tests/test_identity_rules.py: removing the last folder marks the project inactive and keeps its registration | [[c1]] [[c3]] |
| 3 | **`t3`** Overwrite a conflicting registration | S | — | `t2` | unit: tests/test_identity_rules.py: overwrite with a refused and a not refused registration, losing one of several folders and the last one, and repetition; unit: tests/test_identity_rules.py: the invariants on known projects hold after each step of a sequence mixing register, overwrite and remove, and arguments are unchanged | [[c1]] [[c3]] |
| 4 | **`t4`** Find the project of a location | S | — | `t3` | unit: tests/test_identity_rules.py: locate with nested, inactive, forgotten and sibling-named folders and bad locations; unit: tests/test_identity_rules.py: two locations in one registered folder locate the same project; unit: tests/test_identity_rules.py: two unrelated repositories become and locate as different projects; unit: tests/test_identity_rules.py: a location in no registered folder is unknown; unit: tests/test_identity_rules.py: a removed inner folder is unknown and does not fall to the outer project | [[c1]] [[c3]] |
| 5 | **`t5`** Make paths canonical on the file system | M | — | `t4` | integration: tests/test_identity_paths.py: links, '..' after a link, trailing separators, missing parts, relative and unusable input; integration: tests/test_identity_paths.py: a differently cased spelling returns the stored names where the volume ignores case, and stays distinct where it does not; integration: tests/test_identity_paths.py: a parent that cannot be listed or examined keeps the spelling given; integration: tests/test_identity_paths.py: a session path and a query path spelled differently locate the same project; unit: tests/test_architecture.py: only the paths module of core/identity imports os | [[c2]] [[c3]] [[c4]] |

### 2.1 TASK-48baae126251975e-s3-t1 — Add the identity result definitions and the module rule

Add core/common/identity with the outcomes and the Registered, Overwritten, Removed and Located values, create the core/identity package, and add modules_containing in its modules file.

**Acceptance checks:**
- The result values are frozen and hold the fields and outcomes the design lists.
- modules_containing lists each path and its parents, shallowest first and without repeats, nothing for an empty path, and no sibling or child.
- A prefix that cannot be a module path is left out with the deeper ones; a path with an empty, '.' or '..' part raises invalid_input.
- mypy and the whole test suite pass.

### 2.2 TASK-48baae126251975e-s3-t2 — Register and remove repositories

Add register and remove to the rules file of core/identity, with every outcome, refusal and the choice among inactive holders.

**Acceptance checks:**
- Each register postcondition of the design gives its outcome and project, including attaching an ID to a folder held by path alone.
- A conflicting registration, an ambiguous registration without an ID and a reused new_id raise invalid_input whose message repeats no path or ID.
- Removing one of several folders keeps the project active; removing the last makes it inactive and keeps that registration; an unheld folder is unchanged; a differing ID is refused.
- No argument is changed.
- mypy and the whole test suite pass.

### 2.3 TASK-48baae126251975e-s3-t3 — Overwrite a conflicting registration

Add overwrite to the rules file, naming the receiving project, the losing project that keeps folders and the project to delete.

**Acceptance checks:**
- Where register would not refuse, overwrite returns its result with neither earlier nor deleted, and repeating an overwrite is unchanged.
- Taking one of several folders returns the losing project without it; taking the only folder names it in deleted and returns no losing project.
- A registration without an ID raises invalid_input.
- The invariants on known projects hold after each step of a sequence mixing register, overwrite and remove.
- mypy and the whole test suite pass.

### 2.4 TASK-48baae126251975e-s3-t4 — Find the project of a location

Add locate to the rules file, deciding by the longest registered folder that contains the location.

**Acceptance checks:**
- The longest containing folder decides, by whole path parts, and the result gives the path below it, empty for the folder itself.
- A location in no folder, or whose longest folder only inactive projects hold, raises unknown_project and does not fall to an outer project.
- A blank or relative location or one holding '..' raises invalid_input.
- mypy and the whole test suite pass.

### 2.5 TASK-48baae126251975e-s3-t5 — Make paths canonical on the file system

Add canonical_path in the paths file of core/identity, the only file of the package that reads the file system, and a boundary test that holds it to that.

**Acceptance checks:**
- Links are resolved before '..', trailing separators dropped and missing parts kept as written.
- On a volume that ignores case any spelling returns the stored names; on one that does not, differently cased folders stay distinct.
- On Windows the drive letter is returned in upper case; the test for it runs only on Windows.
- A parent that cannot be listed or examined keeps the spelling given without failing; relative or unusable input and an unusable result raise invalid_input.
- A session path and a query path spelled differently locate the same project.
- A test fails if any other file of core/identity imports os.
- mypy and the whole test suite pass.

## 3. Test-strategy coverage

| LLD strategy item | Covered by |
| :--- | :--- |
| tests/test_identity_rules.py: every register branch and refusal, including unchanged, updated, reactivated and created, the choice among inactive holders, and a reused new_id | `t2` |
| tests/test_identity_rules.py: overwrite with a refused and a not refused registration, losing one of several folders and the last one, and repetition | `t3` |
| tests/test_identity_rules.py: remove of one of several folders, of the last one, of an unheld folder and with a differing ID | `t2` |
| tests/test_identity_rules.py: locate with nested, inactive, forgotten and sibling-named folders and bad locations | `t4` |
| tests/test_identity_rules.py: the invariants on known projects hold after each step of a sequence mixing register, overwrite and remove, and arguments are unchanged | `t3` |
| tests/test_identity_modules.py: parents and the path itself, repeats, the empty path, unrepresentable names and malformed paths | `t1` |
| tests/test_identity_definitions.py: the result values of core/common/identity | `t1` |
| tests/test_identity_paths.py: links, '..' after a link, trailing separators, missing parts, relative and unusable input | `t5` |
| tests/test_identity_paths.py: a differently cased spelling returns the stored names where the volume ignores case, and stays distinct where it does not | `t5` |
| tests/test_identity_paths.py: a parent that cannot be listed or examined keeps the spelling given | `t5` |
| tests/test_identity_paths.py: a session path and a query path spelled differently locate the same project | `t5` |
| tests/test_architecture.py: the import table and no-cycle test with core.identity present | `t1` |
| tests/test_architecture.py: only the paths module of core/identity imports os | `t5` |

## 4. References

- **[[c1]]** `prior-artifact` `LLD s3 contractDetails`
- **[[c2]]** `prior-artifact` `LLD s3 dataModelChanges`
- **[[c3]]** `prior-artifact` `LLD s3 errorPaths`
- **[[c4]]** `prior-artifact` `LLD s3 testStrategy`
