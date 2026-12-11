<!-- insrc:artifact PLAN-1143cac561b79a4b-s1 -->

# Plan: STORY-1143cac561b79a4b-s1

## Summary

**Epic:** `fix-module-1-defects-found-critical`
**LLD run:** `wf-1796972813926-a4ewp7`
**LLD effective hash:** `59026ef356bb...`

Building this fixes the 20 module 1 defects in nine tasks: first the two module moves and the layering rule, then the checks in common, the update contract, the behaviour in logging, caching, the client and path listing, and last the weak tests and two leftover comments. t1 to t8 are as in the earlier plan; t9 gains the two comment fixes the issue asks for and a named whole-suite test.

## Contents

1. [Epic impact analysis](#1-epic-impact-analysis)
2. [Tasks](#2-tasks)
3. [Test-strategy coverage](#3-test-strategy-coverage)
4. [References](#4-references)

## 1. Epic impact analysis

**Does not apply**: Standalone Story with no other built Story in its Epic.

## 2. Tasks

| # | Task | Size | Status | Depends on | Tests | Derived from |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | **`t1`** Move the failure type to utils and the vector checks to common, and enforce the layering | M | approved r1 | — | integration: tests/test_architecture.py: utils imports nothing of the project; integration: tests/test_architecture.py: common imports only utils; integration: tests/test_architecture.py: httpx is imported only by the transport and the fetcher | [[c1]] |
| 2 | **`t2`** Tighten the text, identifier and path checks | M | approved r1 | `t1` | unit: tests/test_embedding.py: require_texts refuses a bare str and bytes; unit: tests/test_embedding_cache.py: encode of a bare str is refused; unit: tests/test_validation.py: require_identifier refuses separators, dot segments and control characters; unit: tests/test_validation.py: the require_text docstring does not claim path safety; unit: tests/test_validation.py: CON, aux.txt, a trailing dot, a trailing space and a blank part are refused in a relative path | [[c2]] |
| 3 | **`t3`** Fix Comparison, the shared content check, the codec enum branch and long failure messages | S | approved r1 | `t1` | unit: tests/test_extraction_definitions.py: a duplicate that replaces what it duplicates is refused; unit: tests/test_extraction_definitions.py: a repeated id or position in replaces is refused; unit: tests/test_extraction_definitions.py: Candidate and Entry refuse the same bad text, entities and sources; unit: tests/test_contract_error.py: encode_value gives a plain str for an enumeration; unit: tests/test_contract_failures.py: failure_for_status cuts a long message | [[c2]] |
| 4 | **`t4`** Make stored vectors and entries immutable and the store-side change as strict as the request | M | approved r1 | `t2`, `t3` | unit: tests/test_storage_definitions.py: writing to the source array leaves a StoredVector unchanged and read-only; unit: tests/test_entries.py: with_retirement returns a new Entry and leaves the receiver active; unit: tests/test_entries.py: an Entry can be hashed and put in a set; unit: tests/test_entries.py: a retired entry cannot be retired again; unit: tests/test_storage_definitions.py: Addition refuses repeated term texts; unit: tests/test_storage_definitions.py: Change refuses repeated retirements and a to_checkpoint behind; unit: tests/test_checkpoints.py: is_at_or_after in one file and across files; unit: tests/test_checkpoints.py: the docstring states the unit of position | [[c2]] |
| 5 | **`t5`** Require provider/model names in Provenance and NewEntry | S | approved r1 | `t4` | unit: tests/test_entries.py: Provenance refuses a bare model name and accepts provider/model; unit: tests/test_contract_requests.py: NewEntry refuses a bare extraction_model and builds with the placeholder embedding model; unit: tests/test_contract_wire.py: the wire fixtures use provider/model and a bare name is refused | [[c2]] [[c3]] |
| 6 | **`t6`** Align the update and query contracts with the requirements | M | approved r1 | `t2`, `t4`, `t5` | unit: tests/test_contract_requests.py: a module and a personal retirement of the project are accepted; unit: tests/test_contract_requests.py: a retirement of another project is refused; unit: tests/test_contract_requests.py: a to_checkpoint behind from_checkpoint is refused; unit: tests/test_contract_wire.py: an update with a module retirement round-trips; unit: tests/test_contract_requests.py: PhraseQueryRequest.paths accepts the project folder; unit: tests/test_extraction_definitions.py: Candidate.module_paths still refuses the project folder; unit: tests/test_contract_version.py: an older receiver refuses a newer minor and a newer receiver accepts an older one; unit: tests/test_contract_version.py: the class docstring states that receivers are upgraded first | [[c3]] |
| 7 | **`t7`** Fix logging start-up, activity nesting, the dated log handler and keep_days | M | approved r1 | `t1` | unit: tests/test_activity.py: an explicit directory starts when no temporary folder is found; unit: tests/test_activity.py: closing in the opposite order restores the root level; unit: tests/test_log_files.py: a symlink at today's file name moves to the next number; unit: tests/test_log_files.py: an older record does not move the day back; unit: tests/test_log_files.py: keep_days 1 keeps only today | [[c4]] |
| 8 | **`t8`** Fix the embedding cache, the client retry and the path listing | M | approved r1 | `t1`, `t2` | unit: tests/test_embedding_cache.py: a write that fails still returns the computed vectors; unit: tests/test_embedding_cache.py: a read that fails still computes; unit: tests/test_identity_paths.py: the parent listing is read once while the parent is unchanged and again after a rename; unit: tests/test_client.py: waits double up to the cap and the call fails after the last attempt; unit: tests/test_client_parts.py: the defaults are 5 attempts, with their bounds | [[c4]] |
| 9 | **`t9`** Replace the tests that assert nothing and drop the leftover comments | S | approved r1 | `t6`, `t7`, `t8` | unit: tests/test_extraction_definitions.py: the constructed Comparison's fields are asserted; unit: tests/test_storage_interfaces.py: protocol members and parameters are read from the protocol; unit: tests/test_model_interfaces.py: protocol members and parameters are read from the protocol; unit: tests/test_client_httpx.py: the wait for calls to end uses an event with a time-out; integration: tests/: the whole test suite passes | [[c5]] |

### 2.1 TASK-1143cac561b79a4b-s1-t1 — Move the failure type to utils and the vector checks to common, and enforce the layering

Define Failure and FailureKind in core/utils/failures.py with a re-export in core/common/failures.py; move the vector checks to core/common/vector_checks.py and change the five importers; make the architecture test require that utils imports nothing of the project, common imports only utils, and httpx is imported only by the transport and the fetcher (ac19).

**Acceptance checks:**
- utils imports nothing of the project and the architecture test fails if it does
- common/failures re-exports Failure and FailureKind and its importers are unchanged
- httpx imports are confined to the two named files
- no module imports core.utils.vectors any more
- suite and mypy pass

### 2.2 TASK-1143cac561b79a4b-s1-t2 — Tighten the text, identifier and path checks

require_texts refuses a bare str or bytes; require_text no longer claims path safety; add require_identifier and use it for Entry.id, agent and session_id in entries.py, checkpoints.py and contract_query.py, user in entries.py, extraction.py, projects.py and contract_query.py, and the ProjectId value, leaving Registration.repo_id and file paths as text; require_relative_path refuses blank parts, trailing dots and spaces and Windows reserved names, and takes allow_project_root (ac4, ac10, ac18).

**Acceptance checks:**
- a bare string is refused as a batch
- ids with separators, dot segments or control characters are refused at every named site
- reserved and aliasing path parts are refused
- allow_project_root accepts the empty path and only when asked

### 2.3 TASK-1143cac561b79a4b-s1-t3 — Fix Comparison, the shared content check, the codec enum branch and long failure messages

Comparison refuses repeated ids or positions and replacing what it duplicates; Candidate and Entry check text, entities and sources through one function; encode_value returns a plain value for an enumeration; failure_for_status cuts a long message (ac1, ac14).

**Acceptance checks:**
- a self-contradicting comparison is refused
- Candidate and Entry refuse the same bad content
- an enumeration encodes as a plain value
- a long message is cut to the ErrorAnswer length

### 2.4 TASK-1143cac561b79a4b-s1-t4 — Make stored vectors and entries immutable and the store-side change as strict as the request

StoredVector keeps a read-only copy; Entry.retire becomes with_retirement and its seven test calls change; Addition refuses repeated terms; add Checkpoint.is_at_or_after and document position; Change refuses repeated retirements and a checkpoint behind (ac6, ac7, ac8, ac17).

**Acceptance checks:**
- a write to the source array does not change a StoredVector
- Entry is hashable and retiring returns a new entry
- Addition and Change refuse the repeated and backward cases
- an equal checkpoint is accepted

### 2.5 TASK-1143cac561b79a4b-s1-t5 — Require provider/model names in Provenance and NewEntry

Both model names must be provider/model, the placeholder embedding model of NewEntry takes that form, and the fixtures that use bare names change (ac13).

**Acceptance checks:**
- a bare model name is refused in Provenance and NewEntry
- NewEntry still builds with its placeholder
- no fixture uses a bare model name for a case meant to be valid

### 2.6 TASK-1143cac561b79a4b-s1-t6 — Align the update and query contracts with the requirements

ScopedRetirement accepts any scope and UpdateRequest holds retirements to the additions' rule and checks checkpoint order; PhraseQueryRequest.paths accepts the project folder; the ContractVersion docstring states that receivers upgrade first (ac5, ac9, ac11).

**Acceptance checks:**
- module and personal retirements of the project round-trip through the codec
- a retirement of another project and a checkpoint behind are refused
- the empty path is accepted in a query and still refused in Candidate.module_paths
- the docstring states the upgrade order

### 2.7 TASK-1143cac561b79a4b-s1-t7 — Fix logging start-up, activity nesting, the dated log handler and keep_days

start_activity works with no temporary folder when a directory is given; activities close in any order; a planted link moves the handler to the next number; the day never moves back; keep_days counts today and is documented (ac3, ac15).

**Acceptance checks:**
- each of the logging cases has a test that fails on the old code
- the root level is restored in either closing order

### 2.8 TASK-1143cac561b79a4b-s1-t8 — Fix the embedding cache, the client retry and the path listing

A cache read or write failure never fails a call; the client tries 5 times with doubling waits and the old pin changes; canonical_path lists an unchanged parent once (ac2, ac12, ac16).

**Acceptance checks:**
- computed vectors are returned when the cache cannot be written
- waits double up to the cap and the defaults are 5 attempts
- a rename in the parent is still seen

### 2.9 TASK-1143cac561b79a4b-s1-t9 — Replace the tests that assert nothing and drop the leftover comments

Assert the fields of the constructed Comparison, read protocol members and parameters from the protocols, and replace the busy wait with an event and a time-out (ac20); remove the process history from the contract_update comments (ac14) and the hand-checked name-search comment from tests/test_architecture.py (ac19), both comment-only; finish with the whole suite, mypy and the line-length check.

**Acceptance checks:**
- a changed protocol signature fails a test
- no busy wait remains
- contract_update comments name no Story, plan or decision date
- tests/test_architecture.py claims no name search done by hand
- whole suite and mypy pass and no line is over 88 characters

## 3. Test-strategy coverage

| LLD strategy item | Covered by |
| :--- | :--- |
| Comparison and Candidate | `t3`, `t9` |
| CachedEmbedder | `t2`, `t8` |
| start_activity and Activity | `t7` |
| DatedFileHandler | `t7` |
| require_texts, require_text, require_relative_path, require_identifier | `t2` |
| ContractVersion | `t6` |
| StoredVector, Entry, Addition, Change, Checkpoint | `t4` |
| ScopedRetirement and UpdateRequest | `t6` |
| PhraseQueryRequest | `t6` |
| canonical_path | `t8` |
| Provenance and NewEntry | `t5` |
| encode_value and failure_for_status | `t3` |
| RetryPolicy and Client._send | `t8` |
| the codec round trips of UpdateRequest with module and personal retirements in tests/test_contract_wire.py | `t6` |
| the existing contract tests in tests/test_contract_requests.py | `t4`, `t5`, `t6` |
| tests/test_architecture.py with utils depending on nothing, common depending only on utils, and httpx imported only by the transport and the fetcher | `t1` |

## 4. References

- **[[c1]]** `prior-artifact` `LLD s1 migrationSteps 2: Failure to utils, vector checks to common, architecture test layering`
- **[[c2]]** `prior-artifact` `LLD s1 contractDetails and migrationSteps 3: the checks inside common`
- **[[c3]]** `prior-artifact` `LLD s1 migrationSteps 4: the update and query contracts`
- **[[c4]]** `prior-artifact` `LLD s1 migrationSteps 5: cache, logging, client retry and path listing`
- **[[c5]]** `prior-artifact` `LLD s1 migrationSteps 6 and testStrategy ac20: tests that assert nothing, protocol checks, busy wait, whole suite`
