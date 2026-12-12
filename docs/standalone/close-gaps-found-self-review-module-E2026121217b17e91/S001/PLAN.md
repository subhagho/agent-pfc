<!-- insrc:artifact PLAN-17b17e912dab987f-s1 -->

# Plan: STORY-17b17e912dab987f-s1

## Summary

**Epic:** `close-gaps-found-self-review-module`
**LLD run:** `wf-1797053423972-6tajl0`
**LLD effective hash:** `88ec4759226d...`

Two small tasks. The first adds the missing Windows device names to the one reserved-name set, so both name checks refuse them. The second corrects two docstrings to say only what was decided and adds a test that a Change of another session is refused.

## Contents

1. [Tasks](#1-tasks)
2. [Test-strategy coverage](#2-test-strategy-coverage)
3. [References](#3-references)

## 1. Tasks

| # | Task | Size | Status | Depends on | Tests | Derived from |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | **`t1`** Refuse the missing Windows device names | S | — | — | unit: require_identifier and require_relative_path refuse the added device names and still accept names that merely contain them | [[c1]] [[c3]] |
| 2 | **`t2`** Say only what was decided in two docstrings and test the session check | S | — | — | unit: A Change with a from_checkpoint of another session is refused, and the two docstrings say what was decided; integration: tests/: the whole test suite passes | [[c2]] [[c4]] [[c5]] |

### 1.1 TASK-17b17e912dab987f-s1-t1 — Refuse the missing Windows device names

Add CONIN$, CONOUT$ and COM and LPT with a superscript 1, 2 and 3 to the reserved-name set that is_portable_name_part reads, so require_identifier and require_relative_path both refuse them. Nothing else about either check changes.

**Acceptance checks:**
- require_identifier and require_relative_path refuse CONIN$, CONOUT$, COM¹, COM², COM³, LPT¹, LPT² and LPT³, in any case and with an extension such as conin$.log
- A name that only holds one of them inside it, such as xCONIN$ or COM²x, is still accepted
- COM1 to COM9 and LPT1 to LPT9 with ASCII digits are still refused, and every other name is judged as before
- The error message still never repeats the value

### 1.2 TASK-17b17e912dab987f-s1-t2 — Say only what was decided in two docstrings and test the session check

Reword the Checkpoint docstring to say only that nothing compares positions, without a reason for a lower one. State in the require_identifier docstring that the rule is for names that are one file name on every platform and that no agent's own id format has been checked against it; the accepted ids do not change. Add a test that Change refuses a from_checkpoint of another session, and leave the existing UpdateRequest session test as it is.

**Acceptance checks:**
- The Checkpoint docstring says that nothing compares positions and gives no reason for a lower one
- The require_identifier docstring states the reason for the rule and that no agent's own id format has been checked against it
- A Change whose from_checkpoint is of another session than its to_checkpoint is refused with an invalid_input Failure naming from_checkpoint
- Which ids require_identifier accepts is unchanged by this task

## 2. Test-strategy coverage

| LLD strategy item | Covered by |
| :--- | :--- |
| require_identifier | `t1`, `t2` |
| require_relative_path | `t1` |
| is_portable_name_part | `t1` |
| Change | `t2` |
| Checkpoint | `t2` |
| tests/ | `t2` |

## 3. References

- **[[c1]]** `code` `src/agent_pfc/core/utils/validation.py:14` — "_RESERVED_NAMES = frozenset("
- **[[c2]]** `code` `src/agent_pfc/core/utils/validation.py:68` — "def require_identifier(field: str, value: object) -> str:"
- **[[c3]]** `code` `src/agent_pfc/core/utils/validation.py:146` — "def is_portable_name_part(part: str) -> bool:"
- **[[c4]]** `code` `src/agent_pfc/core/common/checkpoints.py:15` — "`position` is the offset in `file` where the next read of the session starts,"
- **[[c5]]** `code` `src/agent_pfc/core/common/storage.py:114` — "session; their positions are not compared."
