<!-- insrc:artifact PLAN-48baae126251975e-s6 -->

# Plan: STORY-48baae126251975e-s6

## Summary

**Epic:** `core-base-infrastructure-scopes`
**LLD run:** `wf-1796059845512-bot10u`
**LLD effective hash:** `3177b8bb55fc...`

One change replaces the model settings: the definitions, the loader with its defaults, and their tests move together to local or external inference and embedding choices with a history setting that is off by default.

## Contents

1. [Epic impact analysis](#1-epic-impact-analysis)
2. [Tasks](#2-tasks)
3. [Test-strategy coverage](#3-test-strategy-coverage)
4. [References](#4-references)

## 1. Epic impact analysis

**Stories covered:** `s1`, `s2`, `s3`

s2: the plan changes the model settings it built and their tests, keeping its loader rules (invalid_configuration naming file and setting without values, unknown names rejected, whole defaults, no half choice completed). s1: Failure, the text check and the relative path check are used unchanged. s3: nothing consumed; tests/test_architecture.py must keep passing.

**Sources:**
- .insrc/artifacts/BUILD-48baae126251975e-s1.json
- .insrc/artifacts/BUILD-48baae126251975e-s2.json
- .insrc/artifacts/BUILD-48baae126251975e-s3.json
- docs/epics/core-base-infrastructure-scopes-E2026112948baae12/S006/LLD.md

## 2. Tasks

| # | Task | Size | Status | Depends on | Tests | Derived from |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | **`t1`** Replace the model settings with local or external inference and embedding choices | M | — | — | unit: tests/test_settings.py: local and external model choices, a missing or surplus file, unsafe local names, wrong types and the history flag; integration: tests/test_config.py: no model settings give the local defaults and no history; integration: tests/test_config.py: external inference leaves embedding at its default; integration: tests/test_config.py: setting only embedding leaves inference unaffected; integration: tests/test_config.py: sending history is reported when allowed, alone or with a choice; integration: tests/test_config.py: bad, partial and misplaced model settings are refused naming the setting and no value; integration: tests/test_config.py: the earlier extraction table is refused as unknown; unit: tests/test_architecture.py: the import table and no-cycle test | [[c1]] [[c2]] [[c3]] |

### 2.1 TASK-48baae126251975e-s6-t1 — Replace the model settings with local or external inference and embedding choices

Add ModelMode, give ModelChoice mode, provider, model and an optional file, rename the extraction setting to inference, add send_history, and update the loader, its defaults and both test files together, since the rename breaks them at once.

**Acceptance checks:**
- ModelChoice refuses an unknown mode and a blank or non-text provider or model, requires a file for a local choice, refuses one for an external choice, and requires a local model and file to be relative paths; failures start with the field name and repeat no value.
- With no model settings the loader returns both local defaults named by the design and send_history false.
- Each model table is read on its own; a choice stated in part or an empty table is rejected, and a models.inference table holding only send_history keeps the default choice.
- send_history is accepted only in models.inference, in either mode, and only as true or false.
- models.extraction, source and other unknown names are rejected as invalid_configuration naming the file and setting without repeating a value.
- mypy and the whole test suite pass.

## 3. Test-strategy coverage

| LLD strategy item | Covered by |
| :--- | :--- |
| tests/test_settings.py: local and external model choices, a missing or surplus file, unsafe local names, wrong types and the history flag | `t1` |
| tests/test_config.py: no model settings give the local defaults and no history | `t1` |
| tests/test_config.py: external inference leaves embedding at its default | `t1` |
| tests/test_config.py: setting only embedding leaves inference unaffected | `t1` |
| tests/test_config.py: sending history is reported when allowed, alone or with a choice | `t1` |
| tests/test_config.py: bad, partial and misplaced model settings are refused naming the setting and no value | `t1` |
| tests/test_config.py: the earlier extraction table is refused as unknown | `t1` |
| tests/test_architecture.py: the import table and no-cycle test | `t1` |

## 4. References

- **[[c1]]** `prior-artifact` `LLD s6 contractDetails and dataModelChanges`
- **[[c2]]** `prior-artifact` `LLD s6 errorPaths`
- **[[c3]]** `prior-artifact` `LLD s6 testStrategy`
