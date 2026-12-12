<!-- insrc:artifact LLD-6c62b823426eff6e-s1 -->

# LLD: STORY-6c62b823426eff6e-s1 — Fix four defects found in the module 1 self-review

## Summary

**Epic:** `fix-four-defects-found-module-1`
**HLD base run:** `wf-1797011484543-7y7inz`
**HLD effective hash:** `3aa3212a4458...`

Four existing checks are corrected without a new public type. A search request accepts any relative path and the module lookup leaves out names no module may hold; a checkpoint behind the stored one is no longer refused; the identifier check refuses what Windows cannot hold as a name, sharing one rule with the path check; and a stored vector stays read-only after a copy or a pickle.

## Contents

1. [Epic impact analysis](#1-epic-impact-analysis)
2. [HLD context](#2-hld-context)
3. [Contract details](#3-contract-details)
4. [Data model changes](#4-data-model-changes)
5. [Error paths](#5-error-paths)
6. [Test strategy](#6-test-strategy)
7. [Migration](#7-migration)
8. [Alternatives considered](#8-alternatives-considered)
9. [References](#9-references)
10. [Open questions](#10-open-questions)

## 1. Epic impact analysis

**Does not apply**: Standalone Story; no other Story of this Epic has an approved BUILD.

## 2. HLD context

**Framework:** Standalone feature — no parent HLD. Design directly against the repo, grounded on the s1 analyze passes. There are no HLD shared contracts to honour.
**Rollout phase:** standalone

## 3. Contract details

**Surface level:** internal

### 3.1 `require_identifier`

```typescript
def require_identifier(field: str, value: object) -> str
```

**Parameters:**
- `field: str` — Names the field in the error
- `value: object` — The text to check

**Returns:** `str` — The value, unchanged

**Errors:**
- `Failure(invalid_input)` when The value is not text, has a '/', backslash or control character, a bidirectional control character, a colon, a reserved Windows name, a trailing dot or space or a leading space, or is '.' or '..'

**Postconditions:**
- An accepted value is one name on Windows, Linux and macOS

### 3.2 `require_relative_path`

```typescript
def require_relative_path(field: str, value: object, *, allow_project_root: bool = False) -> str
```

**Parameters:**
- `field: str` — Names the field in the error
- `value: object` — The path to check
- `allow_project_root: bool` _(optional)_ — Accept the empty text

**Returns:** `str` — The value, unchanged

**Errors:**
- `Failure(invalid_input)` when As before; it uses the same part rule as require_identifier

**Postconditions:**
- Used where a name is stored; unchanged in what it accepts

### 3.3 `PhraseQueryRequest.__post_init__`

```typescript
def __post_init__(self) -> None
```

**Returns:** `None` — Nothing

**Errors:**
- `Failure(invalid_input)` when A path is not text, is absolute, has a backslash, a drive, or a blank, '.' or '..' part

**Postconditions:**
- A path with a reserved name is accepted; modules_containing leaves it out

### 3.4 `Checkpoint.is_at_or_after`

```typescript
def is_at_or_after(self, earlier: Checkpoint) -> bool
```

**Parameters:**
- `earlier: Checkpoint` — The stored checkpoint

**Returns:** `bool` — Removed; no caller compares positions

**Postconditions:**
- UpdateRequest and Change accept a to_checkpoint whose position is below the from_checkpoint's

### 3.5 `StoredVector.__post_init__`

```typescript
def __post_init__(self) -> None
```

**Returns:** `None` — Nothing

**Errors:**
- `Failure(invalid_input)` when Unchanged

**Postconditions:**
- The values array is read-only after copy.deepcopy and a pickle round trip, because both rebuild through the constructor

## 4. Data model changes

### 4.1 `StoredVector` — invariant-change

The values array stays read-only in every copy of the instance; a reduce hook rebuilds from fingerprint and values through the constructor.

**Call sites:**
- `src/agent_pfc/core/common/storage.py:33`

### 4.2 `Checkpoint` — invariant-change

Position order is not checked in common; the docstring says only the history reader orders positions.

**Call sites:**
- `src/agent_pfc/core/common/checkpoints.py:36`
- `src/agent_pfc/core/common/contract_update.py:139`
- `src/agent_pfc/core/common/storage.py:130`

## 5. Error paths

**Error cases**

- **An identifier holds a colon, a reserved Windows name, a trailing dot or space, a leading space or a direction-control character** (recoverable)
  - Detection: require_identifier tests the text against the shared name rule and raises invalid_input naming the field
  - Response: Refuse the value; the message does not repeat it
  - User impact: A caller sending such an agent, session, user, project or entry id is refused, which it was not before
- **A query path is absolute, has a backslash, a drive or a blank, '.' or '..' part** (recoverable)
  - Detection: PhraseQueryRequest.__post_init__ checks the path shape and raises invalid_input
  - Response: Refuse the request
  - User impact: Unchanged from today

**Edge cases**

| Input | Expected |
| :--- | :--- |
| A query with paths ['src/a.py', 'drivers/aux.c'] | Accepted; modules_containing gives ('drivers', 'src', 'src/a.py') |
| A to_checkpoint of the same file with a smaller position than the from_checkpoint | Accepted by UpdateRequest and Change |
| copy.deepcopy or a pickle round trip of a StoredVector | An equal vector whose values array cannot be written |
| An identifier such as 'claude-code', a UUID or 'a b' with an inner space | Accepted, as before |
| A module-scope entry for a folder named aux | Still refused where a name is stored |

**Invariants to preserve**

- What require_relative_path accepts and refuses is unchanged, so stored module paths stay as they were [[c1]]
- modules_containing leaves out a name no module may hold, with all below it [[c1]]
- A checkpoint of a different file is never taken as behind; every checkpoint field is still validated on construction [[c2]]
- An error message never repeats the value it refused [[c3]]
- StoredVector validates its values against the fingerprint on construction and copies them [[c4]]

## 6. Test strategy

**Test framework:** `pytest`

**Test levels**

- **unit** — Each of the four corrected checks, and the existing checks they must not change
  - Subjects: `A query with a reserved-name path is accepted and the module lookup leaves the name out`, `A backward checkpoint of the same file is accepted by UpdateRequest and Change`, `require_identifier refuses colon, reserved names, trailing dot or space, leading space and direction-control characters, and still accepts ordinary ids`, `A StoredVector stays read-only after copy.deepcopy and a pickle round trip`
- **integration** — Nothing else changed: the whole suite, the type check and the line length
  - Subjects: `tests/: the whole test suite passes`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `A query with a reserved-name path is accepted and the module lookup leaves the name out`, `A backward checkpoint of the same file is accepted by UpdateRequest and Change`, `require_identifier refuses colon, reserved names, trailing dot or space, leading space and direction-control characters, and still accepts ordinary ids`, `A StoredVector stays read-only after copy.deepcopy and a pickle round trip`, `tests/: the whole test suite passes` |

## 7. Migration

**State before:** A query refuses a whole request for one reserved-name path; a backward checkpoint is refused; require_identifier accepts names Windows cannot hold; a copied or unpickled StoredVector is writable. Nothing runs these checks yet: there is no server or update sender, and no stored data.

**State after:** A query accepts such paths; a backward checkpoint is accepted; require_identifier refuses unsafe names; every copy of a StoredVector is read-only.

**Zero downtime:** yes — **Data rewrite:** no

**Steps**

1. Change the four checks and their docstrings in place and extend the existing tests — ↩ rollbackable

**Backward compat:** require_identifier refuses more values than before: a colon, a reserved Windows name, a trailing dot or space, a leading space or a direction-control character in an agent, session, user, project or entry id. Query paths and checkpoints are accepted more widely. No stored data exists yet, so no data is rewritten.

## 8. Alternatives considered

### 8.1 a1: Fix each defect where it lives

Four small edits in the four existing modules, no new type or module.

Query paths are checked only for shape (relative, '/' separated, no blank part, no drive) and the module lookup skips what no module may hold; stored names keep the strict rule. The checkpoint comparison and its two callers' refusal are removed and the docstring corrected. require_identifier gains the Windows checks it lacks. StoredVector gets a reduce hook so copies and pickles rebuild through its constructor.

**Rejected because:** Ranked second: same size as a2 but spells the Windows name rule in two functions.

### 8.2 a2: Share one name-safety check — **CHOSEN**

Put the Windows name rules in one helper used by require_identifier and require_relative_path.

Factor the reserved name, trailing dot or space and colon checks into one helper in validation, called by require_identifier for a whole name and by the path check per part, and apply the shape-only check to query paths. The other three fixes are as in a1.

### 8.3 a3: Keep checkpoint order, add a reset

Keep refusing a backward checkpoint but let a request mark that the file was rewritten.

Add a flag to the update request and the change that says the history file was rewritten, and accept a backward position only then.

**Rejected because:** Adds a public field the sender cannot set reliably; the user chose to leave order to the history reader.

## 9. References

- **[[c1]]** `code` `src/agent_pfc/core/common/contract_query.py:37`
- **[[c2]]** `code` `src/agent_pfc/core/common/checkpoints.py:36`
- **[[c3]]** `code` `src/agent_pfc/core/utils/validation.py:59`
- **[[c4]]** `code` `src/agent_pfc/core/common/storage.py:33`

## 10. Open questions

- ts1 partial: the Story has no acceptance criteria; ac1 in the test strategy was made up to hold all the tests.
- alt2 partial: there are no Story criteria, Epic constraints or shared contracts to score the alternatives against.

## Resolved questions

- `q3873faea` — ts1 partial: the Story has no acceptance criteria; ac1 in the test strategy was made up to hold all the tests.
  - **resolved**: Use the four fixes as the criteria: ac1 reserved-name query paths, ac2 backward checkpoint, ac3 identifier check, ac4 read-only vector copies; each proved by its own test, and the whole suite proves nothing else changed. — User chose this on 2026-12-12. _(2026-12-12T04:29:30.177Z)_
- `qd03f2ddc` — alt2 partial: there are no Story criteria, Epic constraints or shared contracts to score the alternatives against.
  - **resolved**: Define a provisional baseline — User chose to score against the four fixes (2026-12-12): a2 satisfies all four with one shared name rule; a1 satisfies all four but spells the rule twice; a3 violates the checkpoint fix by keeping the refusal. _(2026-12-12T04:29:46.595Z)_

## Citations

- **[[c1]]** `code` `src/agent_pfc/core/common/contract_query.py:37`
- **[[c2]]** `code` `src/agent_pfc/core/common/checkpoints.py:36`
- **[[c3]]** `code` `src/agent_pfc/core/utils/validation.py:59`
- **[[c4]]** `code` `src/agent_pfc/core/common/storage.py:33`
