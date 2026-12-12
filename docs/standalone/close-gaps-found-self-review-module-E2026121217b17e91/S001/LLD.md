<!-- insrc:artifact LLD-17b17e912dab987f-s1 -->

# LLD: STORY-17b17e912dab987f-s1 — Close the gaps found in the self-review of the module 1 fixes (ISSUE-17b17e912dab987f)

## Summary

**Epic:** `close-gaps-found-self-review-module`
**HLD base run:** `wf-1797053423972-6tajl0`
**HLD effective hash:** `88ec4759226d...`

The reserved-name set gains the device names it lacked, so require_identifier and require_relative_path refuse them through their one shared helper. Two docstrings are corrected to claim only what was decided, and a test shows that Change refuses a from_checkpoint of another session. Which ids are accepted otherwise does not change.

## Contents

1. [HLD context](#1-hld-context)
2. [Contract details](#2-contract-details)
3. [Data model changes](#3-data-model-changes)
4. [Error paths](#4-error-paths)
5. [Test strategy](#5-test-strategy)
6. [Migration](#6-migration)
7. [Alternatives considered](#7-alternatives-considered)
8. [References](#8-references)
9. [Open questions](#9-open-questions)

## 1. HLD context

**Framework:** Standalone feature — no parent HLD. Design directly against the repo, grounded on the s1 analyze passes. There are no HLD shared contracts to honour.
**Rollout phase:** standalone

## 2. Contract details

**Surface level:** internal

### 2.1 `is_portable_name_part`

```typescript
def is_portable_name_part(part: str) -> bool
```

**Parameters:**
- `part: str` — One name: a file name or one part of a path.

**Returns:** `bool` — False when Windows would drop a trailing dot or space or take the name for a device.

**Preconditions:**
- part is text

**Postconditions:**
- Names CONIN$, CONOUT$ and COM or LPT followed by a superscript 1, 2 or 3 are refused, whatever their case or extension
- Every name refused before is still refused and no name accepted before the change gains a refusal other than these

## 3. Data model changes

### 3.1 `_RESERVED_NAMES` — field-modify

The set gains CONIN$, CONOUT$, COM and LPT each with a superscript 1, 2 and 3. The lookup still takes the part before the first dot, with trailing spaces removed, in upper case.

**Call sites:**
- `src/agent_pfc/core/utils/validation.py:14`
- `src/agent_pfc/core/utils/validation.py:146`

### 3.2 `Checkpoint docstring` — invariant-change

States that nothing compares positions and gives no reason for a lower one.

**Call sites:**
- `src/agent_pfc/core/common/checkpoints.py:15`

### 3.3 `require_identifier docstring` — invariant-change

States that the rule is for names that are one file name on every platform and that no agent's own id format has been checked against it.

**Call sites:**
- `src/agent_pfc/core/utils/validation.py:68`

## 4. Error paths

**Error cases**

- **An id or a path part is a newly listed device name, such as CONIN$ or COM².txt** (recoverable)
  - Detection: is_portable_name_part finds the part before the first dot, in upper case, in the reserved set and returns False
  - Response: require_identifier and require_relative_path raise an invalid_input Failure that names the field and not the value
  - User impact: The caller is told the field is not a name every platform can hold
- **A Change has a from_checkpoint of another session than its to_checkpoint** (recoverable)
  - Detection: Change.__post_init__ compares agent and session_id of the two checkpoints
  - Response: An invalid_input Failure naming from_checkpoint
  - User impact: The change is not built

**Edge cases**

| Input | Expected |
| :--- | :--- |
| A name that holds the new device name only inside it, such as xCONIN$ or COM²x | Accepted: the lookup is of the whole part before the first dot |
| CONIN$ or COM¹ with a trailing space or an extension, as in conin$.log | Refused, as the existing device names are |
| COM1 to COM9 and LPT1 to LPT9 with ASCII digits | Still refused |

**Invariants to preserve**

- A name refused before the change is still refused, and the error message still never repeats the value [[c1]]
- require_relative_path still accepts a colon inside a part and a leading space, and require_identifier does not [[c1]]

## 5. Test strategy

**Test framework:** `pytest`

**Test levels**

- **unit** — Prove the new device names are refused by both callers and the old rules still hold
  - Subjects: `require_identifier`, `require_relative_path`, `is_portable_name_part`, `Change`, `Checkpoint`
- **integration** — Prove nothing else in the suite changed
  - Subjects: `tests/`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_validation.py: require_identifier and require_relative_path refuse CONIN$, CONOUT$ and COM and LPT with a superscript digit, and still accept names that merely contain them` |
| `ac2` | `tests/test_storage_definitions.py: a Change with a from_checkpoint of another session is refused`, `tests/test_checkpoints.py: the Checkpoint docstring says only that nothing compares positions` |
| `ac3` | `tests/test_validation.py: the require_identifier docstring states the reason for the rule and that agents' id formats are not yet checked`, `tests/: the whole test suite passes` |

## 6. Migration

**State before:** The reserved-name set holds CON, PRN, AUX, NUL, COM1-9 and LPT1-9, so CONIN$, CONOUT$ and superscript-digit COM and LPT names pass both require_identifier and require_relative_path (src/agent_pfc/core/utils/validation.py:14). The Checkpoint docstring gives a reason for a lower position that was not decided (src/agent_pfc/core/common/checkpoints.py:15).

**State after:** The set also holds CONIN$, CONOUT$ and COM and LPT with superscript 1, 2 and 3; both callers refuse them. The Checkpoint docstring says only that nothing compares positions. The require_identifier docstring states its reason and the open risk about agents' id formats.

**Zero downtime:** yes — **Data rewrite:** no

**Steps**

1. Add the names to the reserved-name set — ↩ rollbackable
2. Reword the two docstrings — ↩ rollbackable
3. Add the tests for the new names and for a Change of another session — ↩ rollbackable

**Backward compat:** An id or path part that is one of the newly listed names was accepted before and is refused after; nothing is stored under the module 1 rules yet, so no stored value is affected. All other names are judged as before.

## 7. Alternatives considered

### 7.1 a1: Extend the name set — **CHOSEN**

Add the missing device names to the existing set and reword two docstrings.

Add CONIN$, CONOUT$, COM1-3 and LPT1-3 written with superscript digits to the reserved-name set that is_portable_name_part already uses, so both callers refuse them with no change to either. Reword the Checkpoint docstring and state the identifier rule's reason and open risk in the require_identifier docstring. Add tests for the new names and a Change test for another session.

### 7.2 a2: Normalise the name before the lookup

Fold digit variants to ASCII digits before the lookup instead of listing them.

In is_portable_name_part, fold the part with Unicode compatibility normalisation before the upper-case lookup, so any superscript or other digit form of COM and LPT names is caught by the existing COM1-9 and LPT1-9 entries; add CONIN$ and CONOUT$ to the set. Docstrings and tests as in a1.

**Rejected because:** Partial on the device-name fix: it also refuses forms Windows does not treat as devices, and adds behaviour the issue did not ask for.

## 8. References

- **[[c1]]** `code` `src/agent_pfc/core/utils/validation.py:14` — "_RESERVED_NAMES = frozenset("
- **[[c2]]** `code` `src/agent_pfc/core/utils/validation.py:68` — "def require_identifier(field: str, value: object) -> str:"
- **[[c3]]** `code` `src/agent_pfc/core/utils/validation.py:146` — "def is_portable_name_part(part: str) -> bool:"
- **[[c4]]** `code` `src/agent_pfc/core/common/checkpoints.py:15` — "`position` is the offset in `file` where the next read of the session starts,"
- **[[c5]]** `code` `src/agent_pfc/core/common/storage.py:114` — "session; their positions are not compared."

## 9. Open questions

- dm1 partial: call sites come from my own reading of the files; no insrc_analyze_step bundle was run.
- ep3 partial: both invariants cite c1, the same reading, not an analyzer bundle.
- ts1 partial: the Story has no acceptance criteria; ac1 to ac3 are the three fixes of the issue.
- alt2 partial: no Story criteria, Epic constraints or shared contracts exist to score against; s3 scored against the three fixes.
- Should CONIN$ and CONOUT$ be refused whenever the part before the first dot equals them (as the design says, the cautious choice), or only as a whole name?

## Resolved questions

- `q3a14f945` — dm1 partial: call sites come from my own reading of the files; no insrc_analyze_step bundle was run.
  - **resolved**: Complete analysis at plan start — User chose to run the analyzer. It ran (insrc_analyze_step, index of 2026-12-07): it located all six names and the tests; its caller graph listed no callers of require_identifier or is_portable_name_part, which grep contradicts, so the call sites rest on grep. _(2026-12-12T05:38:41.788Z)_
- `q5f74e44c` — ep3 partial: both invariants cite c1, the same reading, not an analyzer bundle.
  - **resolved**: Obtain analyzer evidence — User chose to run the analyzer; the bundle located the symbols and tests but listed no callers, so the invariants still rest partly on grep. _(2026-12-12T05:39:23.481Z)_
- `q0c15fb0f` — ts1 partial: the Story has no acceptance criteria; ac1 to ac3 are the three fixes of the issue.
  - **resolved**: Add Story acceptance criteria — User chose the three fixes as the criteria: ac1 device names, ac2 checkpoint docstring and same-session test, ac3 identifier rule documented; each proved by its own test. _(2026-12-12T05:39:52.945Z)_
- `q8535be43` — alt2 partial: no Story criteria, Epic constraints or shared contracts exist to score against; s3 scored against the three fixes.
  - **resolved**: Score only the three fixes — User chose the three fixes as the criteria; there are no Epic constraints or shared contracts for this standalone story. _(2026-12-12T05:40:14.607Z)_
- `q30d901c8` — Should CONIN$ and CONOUT$ be refused whenever the part before the first dot equals them (as the design says, the cautious choice), or only as a whole name?
  - **resolved**: Refuse before the first dot — User chose the cautious rule: a part whose text before the first dot is CONIN$ or CONOUT$ is refused, as the existing device names are. _(2026-12-12T05:40:27.600Z)_

## Citations

- **[[c1]]** `code` `src/agent_pfc/core/utils/validation.py:14` — "_RESERVED_NAMES = frozenset("
- **[[c2]]** `code` `src/agent_pfc/core/utils/validation.py:68` — "def require_identifier(field: str, value: object) -> str:"
- **[[c3]]** `code` `src/agent_pfc/core/utils/validation.py:146` — "def is_portable_name_part(part: str) -> bool:"
- **[[c4]]** `code` `src/agent_pfc/core/common/checkpoints.py:15` — "`position` is the offset in `file` where the next read of the session starts,"
- **[[c5]]** `code` `src/agent_pfc/core/common/storage.py:114` — "session; their positions are not compared."
