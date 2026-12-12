<!-- insrc:artifact PLAN-6c62b823426eff6e-s1 -->

# Plan: STORY-6c62b823426eff6e-s1

## Summary

**Epic:** `fix-four-defects-found-module-1`
**LLD run:** `wf-1797011484543-7y7inz`
**LLD effective hash:** `3aa3212a4458...`

Four small corrections to existing checks, built one task each: a shared Windows name rule behind the identifier check, a search request that accepts any relative path, a checkpoint that may be behind the stored one, and a vector that stays read-only when copied. Each task extends the tests beside the code it changes, and the last task shows the whole suite still passes.

## Contents

1. [Epic impact analysis](#1-epic-impact-analysis)
2. [Tasks](#2-tasks)
3. [Test-strategy coverage](#3-test-strategy-coverage)
4. [References](#4-references)

## 1. Epic impact analysis

**Does not apply**: Standalone Story; no other Story of this Epic has an approved BUILD.

## 2. Tasks

| # | Task | Size | Status | Depends on | Tests | Derived from |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | **`t1`** Share one name rule and make require_identifier refuse what Windows cannot hold | M | approved r1 | — | unit: require_identifier refuses colon, reserved names, trailing dot or space, leading space and direction-control characters, and still accepts ordinary ids | [[c3]] |
| 2 | **`t2`** Accept reserved-name paths in a search request | S | approved r1 | `t1` | unit: A query with a reserved-name path is accepted and the module lookup leaves the name out | [[c1]] |
| 3 | **`t3`** Stop refusing a checkpoint that is behind the stored one | S | approved r1 | — | unit: A backward checkpoint of the same file is accepted by UpdateRequest and Change | [[c2]] |
| 4 | **`t4`** Keep a stored vector read-only after copy and pickle | S | approved r1 | — | unit: A StoredVector stays read-only after copy.deepcopy and a pickle round trip; integration: tests/: the whole test suite passes | [[c4]] |

### 2.1 TASK-6c62b823426eff6e-s1-t1 — Share one name rule and make require_identifier refuse what Windows cannot hold

In validation, put the reserved device names and the trailing dot or space rule in one helper that require_identifier and the path-part check both use. require_identifier keeps the rest of its rule to itself: it also refuses the characters / \ : < > " | ? *, control and bidirectional control characters and a leading space, so its docstring matches what it does. The colon rule stays out of the shared helper because require_relative_path must accept and refuse what it did before.

**Acceptance checks:**
- require_identifier refuses a colon, a reserved Windows name such as CON, a trailing dot or space, a leading space, a direction-control character and each of < > " | ? *, and still accepts claude-code, a UUID and an id with an inner space
- What require_relative_path accepts and refuses is unchanged, including a colon inside a part
- The error message never repeats the refused value
- The docstring of require_identifier says only what the check does
- Existing tests of the old identifier rule are updated to the new one, not deleted

### 2.2 TASK-6c62b823426eff6e-s1-t2 — Accept reserved-name paths in a search request

A function in validation checks a path's shape only (relative, '/' separated, no backslash or drive, no blank, '.' or '..' part); require_relative_path also uses it, so both share one definition of shape. PhraseQueryRequest uses the shape check, so one reserved-name path no longer refuses the request; modules_containing keeps leaving such names out, and stored module paths keep the strict rule.

**Acceptance checks:**
- A request with paths src/a.py and drivers/aux.c is accepted and modules_containing gives drivers, src and src/a.py
- A request with an absolute path, a backslash, a drive or a blank, '.' or '..' part is still refused
- A module-scope entry for a folder named aux is still refused

### 2.3 TASK-6c62b823426eff6e-s1-t3 — Stop refusing a checkpoint that is behind the stored one

Remove Checkpoint.is_at_or_after and the refusal that UpdateRequest and Change base on it, so a to_checkpoint of the same file with a smaller position is accepted and order is left to the history reader; correct the Checkpoint docstring.

**Acceptance checks:**
- UpdateRequest and Change accept a to_checkpoint of the same file whose position is below the from_checkpoint's
- Every checkpoint field is still validated on construction
- The Checkpoint docstring no longer says positions are compared elsewhere than by the history reader, and no code compares them

### 2.4 TASK-6c62b823426eff6e-s1-t4 — Keep a stored vector read-only after copy and pickle

Make copy.deepcopy and a pickle round trip of a StoredVector rebuild it through its constructor, so the values array stays read-only and still fits its fingerprint.

**Acceptance checks:**
- After copy.deepcopy and after a pickle round trip the vector equals the original in fingerprint and values and its values array cannot be written
- A StoredVector that does not fit its fingerprint is still refused on construction

## 3. Test-strategy coverage

| LLD strategy item | Covered by |
| :--- | :--- |
| A query with a reserved-name path is accepted and the module lookup leaves the name out | `t2` |
| A backward checkpoint of the same file is accepted by UpdateRequest and Change | `t3` |
| require_identifier refuses colon, reserved names, trailing dot or space, leading space and direction-control characters, and still accepts ordinary ids | `t1` |
| A StoredVector stays read-only after copy.deepcopy and a pickle round trip | `t4` |
| tests/: the whole test suite passes | `t4` |

## 4. References

- **[[c1]]** `prior-artifact` `LLD s1 PhraseQueryRequest.__post_init__ accepts a reserved-name path`
- **[[c2]]** `prior-artifact` `LLD s1 Checkpoint.is_at_or_after removed`
- **[[c3]]** `prior-artifact` `LLD s1 require_identifier refuses what Windows cannot hold`
- **[[c4]]** `prior-artifact` `LLD s1 StoredVector stays read-only after copy and pickle`
