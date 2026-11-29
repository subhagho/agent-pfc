<!-- insrc:artifact PLAN-48baae126251975e-s1 -->

# Plan: STORY-48baae126251975e-s1

## Summary

**Epic:** `core-base-infrastructure-scopes`
**LLD run:** `wf-1795948150948-d25ux8`
**LLD effective hash:** `f82108d6a0fa...`

The existing core definitions gain scopes in four small steps: a relative-path check, copyable failures, scoped entries with retirements, and project and eligibility definitions. Each step leaves the whole test suite and type check passing.

## Contents

1. [Epic impact analysis](#1-epic-impact-analysis)
2. [Tasks](#2-tasks)
3. [Test-strategy coverage](#3-test-strategy-coverage)
4. [References](#4-references)

## 1. Epic impact analysis

**Does not apply**: This is the Epic's first Story and no Story of this Epic has an approved build.

## 2. Tasks

| # | Task | Size | Status | Depends on | Tests | Derived from |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | **`t1`** Add the relative-path check | S | approved r1 | — | unit: tests/test_validation.py: the relative-path check accepts relative paths unchanged and rejects every other form without repeating it | [[c1]] |
| 2 | **`t2`** Make failures copyable and picklable | S | approved r1 | — | unit: tests/test_failures.py: a shallow copy, a deep copy and a pickle round trip keep the kind, message, text and an added note; unit: tests/test_failures.py: failure kind values equal the contract | [[c1]] |
| 3 | **`t3`** Give entries a scope and add retirements | M | approved r1 | `t1` | unit: tests/test_scopes.py: a key missing what its reach needs, or carrying what it does not allow, is rejected naming the field; unit: tests/test_scopes.py: a scope with a blank reason is rejected naming reason; unit: tests/test_scopes.py: a module key with a path that is not a relative path within its project is rejected naming module_path; unit: tests/test_scopes.py: keys are equal exactly when every part is equal, and reach values and field names equal the contract; unit: tests/test_scopes.py: a retirement checks its time and replacement; unit: tests/test_entries.py: an entry with an empty kind or scope raises an invalid_input failure naming it, before other faults; unit: tests/test_entries.py: an entry with a personal global, project or module scope keeps its reach and user; unit: tests/test_entries.py: retire changes the same entry and records the time, with and without a replacement, leaving the scope unchanged; unit: tests/test_entries.py: retiring a retired entry fails and leaves it unchanged; unit: tests/test_entries.py: retire with an invalid value fails and leaves the entry active; unit: tests/test_entries.py: a retired entry needs a retirement time and an active entry has none; unit: tests/test_entries.py: assigning a field of an entry directly is rejected; unit: tests/test_entries.py: entry text with a negation, a condition and surrounding spaces is kept exactly; unit: tests/test_entries.py: a source has only agent, session, file, position and time; unit: tests/test_entries.py: text of 501 characters is rejected naming text and text of 500 is accepted; unit: tests/test_entries.py: an entity that differs from the text at its positions is rejected naming entities | [[c1]] |
| 4 | **`t4`** Add project and eligibility definitions | S | approved r1 | `t1`, `t3` | unit: tests/test_projects.py: registrations and projects reject invalid values naming the field, and their field names equal the contract; unit: tests/test_projects.py: eligibility includes global, project and listed module keys only; unit: tests/test_projects.py: eligibility includes a personal key only for its own user; unit: tests/test_architecture.py: the real source tree follows the table and has no module cycle; unit: tests/test_architecture.py: examples reject forbidden imports, a namespace with code, a core import outside core and a module cycle | [[c1]] |

### 2.1 TASK-48baae126251975e-s1-t1 — Add the relative-path check

Add require_relative_path to the validation module beside the three existing checks, which stay unchanged.

**Acceptance checks:**
- Relative paths are returned unchanged and every rejected form raises invalid_input naming the field without repeating the value.
- The whole test suite and type check pass.

### 2.2 TASK-48baae126251975e-s1-t2 — Make failures copyable and picklable

Let a Failure survive a shallow copy, a deep copy and a pickle round trip with its kind, message, text and added attributes.

**Acceptance checks:**
- Each of the three round trips gives an equal kind, message and text and keeps an added note.
- The whole test suite and type check pass.

### 2.3 TASK-48baae126251975e-s1-t3 — Give entries a scope and add retirements

Add Reach, ScopeKey, Scope and Retirement to the entries module, replace the project field of Entry with scope, share the retirement check with retire, and move the entry tests to scopes.

**Acceptance checks:**
- Every reach rule is enforced with a failure naming the field.
- No definition or test still uses a project field on an entry.
- Retirement behaves as before and leaves the scope unchanged.
- The 500-character limit, tag checks, source fields and unhashable value equality still hold.
- The whole test suite and type check pass.

### 2.4 TASK-48baae126251975e-s1-t4 — Add project and eligibility definitions

Add the projects module with Registration, Project and Eligibility, importing the entries module and not imported by it.

**Acceptance checks:**
- Eligibility includes exactly the keys the contract states, including the personal rules.
- The import test passes over the new module with no cycle and no table change.
- The checkpoint tests and the embedding tests pass without change.
- The whole test suite and type check pass.

## 3. Test-strategy coverage

| LLD strategy item | Covered by |
| :--- | :--- |
| require_relative_path with every rejected form and accepted forms | `t1` |
| ScopeKey and Scope for each reach, with and without a user | `t3` |
| Retirement | `t3` |
| Entry creation and retire with a scope | `t3` |
| Registration, Project and Eligibility.includes for global, project, module and personal keys | `t4` |
| Failure shallow copy, deep copy and pickle round trip | `t2` |
| The existing tests of checks, tags, sources, provenance and checkpoints, adjusted only where entries changed | `t3`, `t4` |
| Reach, entry kind, entry status and failure kind values | `t2`, `t3` |
| Field names of ScopeKey, Scope, Source, Entry, Retirement, Registration, Project and Eligibility | `t3`, `t4` |
| The import table over the real source tree and its forbidden and accepted examples | `t4` |

## 4. References

- **[[c1]]** `prior-artifact` `LLD s1 contract details, data model changes, error paths and test strategy`
