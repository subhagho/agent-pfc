<!-- insrc:artifact LLD-1143cac561b79a4b-s1 -->

# LLD: STORY-1143cac561b79a4b-s1 — Fix the 20 module 1 defects of ISSUE-1143cac561b79a4b (third revision of the LLD)

## Summary

**Epic:** `fix-module-1-defects-found-critical`
**HLD base run:** `wf-1796972813926-a4ewp7`
**HLD effective hash:** `59026ef356bb...`

This fixes the 20 defects the critical review found in module 1, in the modules where each lives, and changes a contract rule only where code and requirement disagree. An update may now retire module and personal entries as well as project and global ones, as E8 and C18 say; Entry stops mutating after it is built; model names must be provider/model, so an update that names a model with a bare name such as gemma is no longer valid; the shared failure type moves to utils so that utils depends on nothing in the project and the architecture test can enforce one direction.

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

**Surface level:** public

### 2.1 `Comparison`

```typescript
Comparison(*, outcome: Outcome, duplicate_of: str | None = None, duplicate_of_earlier: int | None = None, replaces: tuple[str, ...] = (), replaces_earlier: tuple[int, ...] = ())
```

**Parameters:**
- `outcome: Outcome` — new, duplicate or replacement
- `duplicate_of: str | None` _(optional)_ — the id of the stored entry that is duplicated
- `duplicate_of_earlier: int | None` _(optional)_ — the position of the earlier candidate that is duplicated
- `replaces: tuple[str, ...]` _(optional)_ — ids of the stored entries that are replaced
- `replaces_earlier: tuple[int, ...]` _(optional)_ — positions of the earlier candidates that are replaced

**Returns:** `Comparison` — A comparison that names each thing at most once and never replaces what it duplicates.

**Errors:**
- `Failure(INVALID_INPUT)` when a repeated id or position in replaces or replaces_earlier; duplicate_of present in replaces; duplicate_of_earlier present in replaces_earlier

**Preconditions:**
- fields have their declared types

**Postconditions:**
- a duplicate names exactly one duplicate and may replace only other entries or candidates
- require_fits is unchanged

### 2.2 `CachedEmbedder.encode`

```typescript
encode(texts: Sequence[str]) -> np.ndarray
```

**Parameters:**
- `texts: Sequence[str]` — the texts to embed

**Returns:** `np.ndarray` — one vector per text, as before

**Errors:**
- `Failure(INVALID_INPUT)` when texts is a bare str or bytes, or an item is blank or not text
- `Failure(BACKEND_FAILED)` when the inner embedder fails or returns a bad vector

**Preconditions:**
- texts is a list or tuple

**Postconditions:**
- a failure to read or write the cache directory (any OSError) never fails the call and never discards computed vectors
- a bad batch still leaves no entry
- encode_query(texts: Sequence[str]) -> np.ndarray follows the same rules

### 2.3 `start_activity`

```typescript
start_activity(process: str, settings: LoggingSettings) -> Activity
```

**Parameters:**
- `process: str` — the name of the process whose records are written
- `settings: LoggingSettings` — where and how to log

**Returns:** `Activity` — the open activity

**Errors:**
- `Failure(INVALID_INPUT)` when process is not a valid name

**Postconditions:**
- an explicit settings.directory needs no temporary folder: when the default folder cannot be worked out, the directory is simply not the default

### 2.4 `Activity`

```typescript
class Activity: record(level: ActivityLevel, event: str, message: str) -> None; close() -> None
```

**Parameters:**
- `level: ActivityLevel` — of record(): the level of the record
- `event: str` — of record(): the kind of event
- `message: str` — of record(): what happened

**Returns:** `None` — a handle whose methods return nothing

**Postconditions:**
- activities may open and close in any order: once the last closes the root logger has the level it had before the first opened, and while any is open it is never above the lowest level an open one needs

### 2.5 `DatedFileHandler`

```typescript
class DatedFileHandler(logging.Handler): emit(record: logging.LogRecord) -> None
```

**Parameters:**
- `record: logging.LogRecord` — of emit(): the record to write

**Returns:** `None` — a record is written or reported

**Postconditions:**
- a file name taken by a link or a file that is not this user's is skipped by moving to the next number, never retried for the rest of the day
- the day never moves backwards: a record dated earlier is written to the current day's file
- files older than keep_days days, today counted as the first, are deleted

### 2.6 `require_texts`

```typescript
require_texts(texts: Sequence[str]) -> None
```

**Parameters:**
- `texts: Sequence[str]` — the texts to check

**Returns:** `None` — nothing

**Errors:**
- `Failure(INVALID_INPUT)` when texts is a str or bytes, or an item is blank or not text

**Postconditions:**
- a bare string is never read as a sequence of characters

### 2.7 `ContractVersion.compatible_with`

```typescript
compatible_with(sender: ContractVersion) -> bool
```

**Parameters:**
- `sender: ContractVersion` — the version of the side that sends

**Returns:** `bool` — true when the majors are equal and the sender's minor is not above this side's

**Postconditions:**
- behaviour is unchanged; the class docstring now says a minor bump adds something that only an upgraded receiver understands, so receivers are upgraded before senders

### 2.8 `StoredVector`

```typescript
StoredVector(*, fingerprint: EncoderFingerprint, values: np.ndarray)
```

**Parameters:**
- `fingerprint: EncoderFingerprint` — the identity of the embedder that produced the values
- `values: np.ndarray` — the vector, which must fit the fingerprint

**Returns:** `StoredVector` — a vector that stays valid

**Errors:**
- `Failure(INVALID_INPUT)` when as now

**Postconditions:**
- values is a private read-only copy, so later writes to the source array change nothing

### 2.9 `Entry.retire`

```typescript
retire(retired_at: str, replaced_by: str | None = None) -> None   becomes   with_retirement(retired_at: str, replaced_by: str | None = None) -> Entry
```

**Parameters:**
- `retired_at: str` — ISO 8601 time with offset
- `replaced_by: str | None` _(optional)_ — the id of the replacement

**Returns:** `Entry` — a new retired entry; the receiver is not changed

**Errors:**
- `Failure(INVALID_INPUT)` when the entry is already retired, or the time or replacement is invalid

**Postconditions:**
- Entry is hashable like any frozen dataclass
- the old name retire is removed so that a caller cannot drop the result unnoticed
- src has no caller of retire; its seven callers are in tests/test_entries.py, tests/test_contract_wire.py and tests/test_contract_requests.py and change with it

### 2.10 `Addition`

```typescript
Addition(*, entry: Entry, vector: StoredVector, terms: tuple[Term, ...])
```

**Parameters:**
- `entry: Entry` — the active entry to store
- `vector: StoredVector` — the entry's vector
- `terms: tuple[Term, ...]` _(optional)_ — the related terms, each with its vector; possibly none

**Returns:** `Addition` — as now

**Errors:**
- `Failure(INVALID_INPUT)` when repeated term texts, in addition to the present checks

**Postconditions:**
- as strict as NewAddition

### 2.11 `Change`

```typescript
Change(*, from_checkpoint: Checkpoint | None, to_checkpoint: Checkpoint, additions: tuple[Addition, ...] = (), retirements: tuple[Retirement, ...] = ())
```

**Parameters:**
- `from_checkpoint: Checkpoint | None` — what the store must hold for the session; absent for its first change
- `to_checkpoint: Checkpoint` — where the session leaves off
- `additions: tuple[Addition, ...]` _(optional)_ — the entries to add
- `retirements: tuple[Retirement, ...]` _(optional)_ — the entries to retire

**Returns:** `Change` — as now

**Errors:**
- `Failure(INVALID_INPUT)` when retirements name an entry twice; to_checkpoint is behind from_checkpoint in the same file

**Postconditions:**
- as strict as UpdateRequest

### 2.12 `Checkpoint`

```typescript
Checkpoint(*, agent: str, session_id: str, file: str, position: int, last_message_id: str, last_message_at: str)
```

**Parameters:**
- `agent: str` — the coding agent whose history it is
- `session_id: str` — the session within that agent
- `file: str` — the history file of the session
- `position: int` — the offset in file where the next read starts
- `last_message_id: str` — the last message that was read
- `last_message_at: str` — the time of that message, ISO 8601 with offset

**Returns:** `Checkpoint` — a checkpoint

**Errors:**
- `Failure(INVALID_INPUT)` when as now, with agent and session_id also identifiers

**Postconditions:**
- position is documented as the offset in file where the next read of the session starts, in the unit of that agent's history reader, which alone compares it
- a new method is_at_or_after(earlier: Checkpoint) -> bool is true when the files differ or this position is not below the earlier one

### 2.13 `ScopedRetirement`

```typescript
ScopedRetirement(*, retirement: Retirement, scope: ScopeKey)
```

**Parameters:**
- `retirement: Retirement` — which entry to retire
- `scope: ScopeKey` — the scope of that entry, so that it can be checked

**Returns:** `ScopedRetirement` — a retirement with its scope

**Postconditions:**
- no longer refuses a module or personal scope; UpdateRequest holds retirements to the same rule as additions

### 2.14 `UpdateRequest`

```typescript
UpdateRequest(*, version: ContractVersion, project: ProjectId, from_checkpoint: Checkpoint | None, to_checkpoint: Checkpoint, additions: tuple[NewAddition, ...] = (), retirements: tuple[ScopedRetirement, ...] = ())
```

**Parameters:**
- `version: ContractVersion` — the contract version of the sender
- `project: ProjectId` — the project the update is for
- `from_checkpoint: Checkpoint | None` — where the session was before; absent for a session not processed before
- `to_checkpoint: Checkpoint` — where the session now leaves off
- `additions: tuple[NewAddition, ...]` _(optional)_ — the entries found
- `retirements: tuple[ScopedRetirement, ...]` _(optional)_ — the entries to retire, each with its scope

**Returns:** `UpdateRequest` — a checked request

**Errors:**
- `Failure(INVALID_INPUT)` when a retirement of a scope other than global or of this project; to_checkpoint behind from_checkpoint in the same file; as now otherwise

**Postconditions:**
- an update can retire, and so replace, entries of every scope it may add

### 2.15 `require_text`

```typescript
require_text(field: str, value: object) -> str
```

**Parameters:**
- `field: str` — the name to give in a failure
- `value: object` — the value to check

**Returns:** `str` — the value

**Errors:**
- `Failure(INVALID_INPUT)` when not text, blank, holding NUL, or not UTF-8

**Postconditions:**
- its docstring no longer claims the text is safe in a path

### 2.16 `require_relative_path`

```typescript
require_relative_path(field: str, value: object, *, allow_project_root: bool = False) -> str
```

**Parameters:**
- `field: str` — the name to give in a failure
- `value: object` — the path to check
- `allow_project_root: bool` _(optional)_ — accept the empty text, the project folder itself

**Returns:** `str` — the value

**Errors:**
- `Failure(INVALID_INPUT)` when a part that is blank, ends in a dot or a space, or is a Windows reserved device name with or without an extension (CON, PRN, AUX, NUL, COM1 to COM9, LPT1 to LPT9); as now otherwise

**Postconditions:**
- PhraseQueryRequest.paths passes allow_project_root=True; Candidate.module_paths does not

### 2.17 `require_identifier`

```typescript
require_identifier(field: str, value: object) -> str
```

**Parameters:**
- `field: str` — the name to give in a failure
- `value: object` — the identifier to check

**Returns:** `str` — the value

**Errors:**
- `Failure(INVALID_INPUT)` when not text, or blank, or holding a control character, '/', a backslash, or equal to '.' or '..'

**Postconditions:**
- used for Entry.id, agent, session_id, user and the parts of ProjectId, which a store may turn into a file or table name

### 2.18 `PhraseQueryRequest`

```typescript
PhraseQueryRequest(*, version: ContractVersion, project: ProjectId, paths: tuple[str, ...], phrases: tuple[QueryPhrase, ...], user: str | None = None, kind: EntryKind | None = None)
```

**Parameters:**
- `version: ContractVersion` — the contract version of the sender
- `project: ProjectId` — the project asked about
- `paths: tuple[str, ...]` — paths relative to the project root; each adds the modules that contain it
- `phrases: tuple[QueryPhrase, ...]` — the phrases to look up
- `user: str | None` _(optional)_ — whose personal entries to include
- `kind: EntryKind | None` _(optional)_ — restricts the answer to one kind of entry

**Returns:** `PhraseQueryRequest` — as now

**Postconditions:**
- paths may hold the empty text for the project folder, as modules_containing treats it

### 2.19 `canonical_path`

```typescript
canonical_path(path: str) -> str
```

**Parameters:**
- `path: str` — an absolute path

**Returns:** `str` — as now

**Postconditions:**
- the directory names of a parent are listed once while that parent is unchanged (same inode and modification time) and not for every path each time

### 2.20 `Provenance`

```typescript
Provenance(*, extraction_model: str, embedding_model: str)
```

**Parameters:**
- `extraction_model: str` — the model that wrote the entry, as provider/model
- `embedding_model: str` — the model that indexes the entry, as provider/model

**Returns:** `Provenance` — as now

**Errors:**
- `Failure(INVALID_INPUT)` when either name is not provider/model

**Postconditions:**
- NewEntry.extraction_model is held to the same form, and the placeholder that stands for the embedding model until the server indexes an entry is also of that form
- a Provenance or NewEntry built with a bare name such as gemma or qwen, which was valid, is refused; no sender of an update exists yet, and the tests that use bare names change

### 2.21 `Candidate`

```typescript
Candidate(*, kind: EntryKind, text: str, entities: tuple[NamedEntity, ...], sources: tuple[Source, ...], scope: Scope, moved_from: ScopeKey | None = None)
```

**Parameters:**
- `kind: EntryKind` — instruction or data point
- `text: str` — the normalized text of the rule or fact
- `entities: tuple[NamedEntity, ...]` — the official names in the text
- `sources: tuple[Source, ...]` — where in the conversation it was found
- `scope: Scope` — the scope it applies to
- `moved_from: ScopeKey | None` _(optional)_ — the scope a moved rule moves from

**Returns:** `Candidate` — as now

**Postconditions:**
- its text, entities and sources are checked by the one function that Entry also uses

### 2.22 `encode_value`

```typescript
encode_value(value: object) -> object
```

**Parameters:**
- `value: object` — the value to turn into plain JSON data

**Returns:** `object` — plain JSON data

**Postconditions:**
- an enumeration member is returned as its plain value, not as the member

### 2.23 `failure_for_status`

```typescript
failure_for_status(status: object, kind_name: object, message: object) -> Failure
```

**Parameters:**
- `status: object` — the HTTP status of the failed answer
- `kind_name: object` — the kind of failure the server named
- `message: object` — the message the server gave

**Returns:** `Failure` — a failure for a failed answer; it never raises

**Postconditions:**
- the message is cut to the same length as an ErrorAnswer message
- the arguments are untrusted and keep being treated as such

### 2.24 `RetryPolicy`

```typescript
RetryPolicy(*, attempts: int = 5, wait_seconds: float = 0.2)
```

**Parameters:**
- `attempts: int` _(optional)_ — how many tries a call gets in all
- `wait_seconds: float` _(optional)_ — the first pause between tries; later pauses double up to the existing longest wait

**Returns:** `RetryPolicy` — the policy

**Postconditions:**
- the wait before try n+1 is wait_seconds doubled n-1 times, up to the existing longest wait
- its docstring states the longest a call can take: attempts times the connect time-out plus the waits
- tests/test_client_parts.py, which pins the defaults at 3 and 0.2, changes

### 2.25 `vector_fault`

```typescript
vector_fault(row: np.ndarray, fingerprint: EncoderFingerprint) -> str | None
```

**Parameters:**
- `row: np.ndarray` — the vector to check
- `fingerprint: EncoderFingerprint` — the identity the vector must fit

**Returns:** `str | None` — as now

**Postconditions:**
- it, UNIT_NORM_TOLERANCE and require_texts live in agent_pfc.core.common.vector_checks, not utils; their five importers (cache.py, llama_embedder.py, storage.py, tests/test_embedding.py, tests/fake_embedder.py) change their import

### 2.26 `Failure`

```typescript
Failure(kind: FailureKind, message: str)
```

**Parameters:**
- `kind: FailureKind` — the shared kind of failure
- `message: str` — what went wrong, never the refused value

**Returns:** `Failure` — as now

**Postconditions:**
- defined in agent_pfc.core.utils.failures, and agent_pfc.core.common.failures re-exports Failure and FailureKind unchanged so that the 74 files that import it change nothing

## 3. Data model changes

### 3.1 `Entry` — invariant-change

Immutable after construction: with_retirement() returns a new Entry, there is no in-place change, and the hash is the dataclass hash. Current behaviour kept: a retired entry is never reactivated (E8).

**Call sites:**
- `src/agent_pfc/core/common/entries.py:156-216`
- `tests/test_entries.py:167-242`

### 3.2 `StoredVector.values` — invariant-change

A private, read-only copy of the array that was given. Current behaviour kept: the vector is checked once with vector_fault when built.

**Call sites:**
- `src/agent_pfc/core/common/storage.py:32-49`

### 3.3 `ScopedRetirement.scope` — invariant-change

Any scope key. UpdateRequest requires a global scope or the request's project, as it does for additions. Direction: a request retires entries it may also add, so a replacement of an entry in a module or personal scope is one update. Compatibility: requests that were valid stay valid. Current behaviour kept: a request cannot reach another project.

**Call sites:**
- `src/agent_pfc/core/common/contract_update.py:104-160`
- `tests/test_contract_requests.py:385-410`

### 3.4 `Comparison` — invariant-change

No repeated id or position, and no overlap of what is duplicated and what is replaced. Current behaviour kept: a duplicate may replace entries of the scope the candidate moved from.

**Call sites:**
- `src/agent_pfc/core/common/extraction.py:117-209`

### 3.5 `LoggingSettings.keep_days` — invariant-change

Documented as the number of days of logs kept, today counted as the first. The default stays 7, so a week of logs is kept, one day fewer than the code kept before. Current behaviour kept: files of other users and of other processes are never deleted.

**Call sites:**
- `src/agent_pfc/core/common/settings.py:110-122`
- `src/agent_pfc/core/activity/files.py:148-156`

### 3.6 `RetryPolicy` — field-modify

Default attempts from 3 to 5, with waits growing from wait_seconds. A client that finds the server down for under about 3 seconds still reaches it. Current behaviour kept: only a connection that could not be made is retried.

**Call sites:**
- `src/agent_pfc/core/client/retry.py:12-43`
- `src/agent_pfc/core/client/client.py:128-152`
- `tests/test_client_parts.py:35`

### 3.7 `Provenance` — invariant-change

Both model names must be provider/model, as EncoderFingerprint already requires. An update request that names a model with a bare name, valid until now, becomes invalid. Current behaviour kept: provenance names are non-blank text without NUL.

**Call sites:**
- `src/agent_pfc/core/common/entries.py:128-137`
- `src/agent_pfc/core/common/contract_update.py:29-67`
- `tests/test_entries.py:33`
- `tests/test_contract_wire.py:179`
- `tests/test_contract_requests.py:331`

### 3.8 `Checkpoint.position` — invariant-change

Documented unit and a not-before comparison; no new field. Current behaviour kept: an equal checkpoint stays valid (C10).

**Call sites:**
- `src/agent_pfc/core/common/checkpoints.py:12-29`

## 4. Error paths

**Error cases**

- **A model answers duplicate of a and also replaces a** (recoverable)
  - Detection: Comparison.__post_init__ finds duplicate_of in replaces, or a repeated id or position, and raises
  - Response: invalid_input Failure that names the field and never the value
  - User impact: The parser treats the answer as unusable and the candidate is not stored or dropped on that answer
- **The embedding cache directory cannot be written or read** (recoverable)
  - Detection: CachedEmbedder catches OSError around the read and the write of each entry
  - Response: The computed vectors are returned and the entry is simply not cached
  - User impact: A slower next call, never a failed one
- **No temporary folder is writable and logging.directory is explicit** (recoverable)
  - Detection: start_activity catches the Failure that the default-folder lookup raises
  - Response: The directory is treated as not the default and logging starts
  - User impact: Logs are written where the settings say
- **A log file name is taken by a symlink or another user's file** (recoverable)
  - Detection: _file_with_room sees that the path is not a regular file of this user, using lstat
  - Response: Moves to the next number and writes there
  - User impact: Records keep being logged for the rest of the day
- **A retirement names a module or personal entry of another project** (recoverable)
  - Detection: UpdateRequest checks each retirement scope as it checks each addition scope
  - Response: invalid_input Failure naming retirements
  - User impact: The server refuses a request that reaches into another project
- **to_checkpoint is behind from_checkpoint in one file** (recoverable)
  - Detection: Checkpoint.is_at_or_after is false for the pair, in UpdateRequest and in Change
  - Response: invalid_input Failure
  - User impact: A replayed or reordered update is refused instead of moving the session backwards
- **An id holds a separator or a dot segment** (recoverable)
  - Detection: require_identifier sees a control character, '/', a backslash, '.' or '..'
  - Response: invalid_input Failure naming the field
  - User impact: No id can later become a path outside its folder
- **A Windows reserved name or a trailing dot or space appears in a relative path** (recoverable)
  - Detection: require_relative_path checks each part
  - Response: invalid_input Failure naming the field
  - User impact: A path that could not be created or would alias on Windows is refused where it is given, not later
- **An update names a model with a bare name such as gemma instead of provider/model** (recoverable)
  - Detection: Provenance and NewEntry check each model name for the provider/model form
  - Response: invalid_input Failure naming extraction_model or embedding_model, never the value
  - User impact: The sender must give provider/model; no sender exists yet, and the tests that built entries with bare names are changed
- **Moving failures to utils breaks an import** (recoverable)
  - Detection: mypy and the architecture test, which fail on any unresolved or forbidden import
  - Response: common.failures re-exports Failure and FailureKind, so no importer changes
  - User impact: None for callers

**Edge cases**

| Input | Expected |
| :--- | :--- |
| Comparison with outcome duplicate that replaces a different entry of the moved_from scope | Accepted, as the docstring says |
| A bare str or bytes given to require_texts or CachedEmbedder.encode | invalid_input, never one vector per character |
| A list holding the same entry id twice in replaces | invalid_input |
| to_checkpoint equal to from_checkpoint (replay with no new turns) | Accepted: C10 says submitting again changes nothing |
| to_checkpoint in a different file from from_checkpoint | Accepted: a session moves on to its next file |
| Two activities closed in the opposite order of opening | The root logger ends at the level it had before the first opened |
| A record dated yesterday arrives after midnight | Written to today's file; the day does not move back and no files are deleted again |
| keep_days is 1 | Only today's files are kept |
| A project path of the empty text in PhraseQueryRequest.paths | Accepted as the project folder; Candidate.module_paths still refuses it |
| A file called aux.txt or CON in a relative path | invalid_input on every platform, since the project may be used on Windows |
| A StoredVector built from an array that the caller then changes | The vector held is unchanged and read-only |
| An Entry that is retired twice | invalid_input on the second call, from the retired entry |
| A RetryPolicy with wait_seconds 0 | No waiting, as before |
| A model name of the form local/gemma-4-e2b with more than one slash-separated part | Accepted if it is provider/model by the rule EncoderFingerprint already applies |
| A failed answer whose message is 5000 characters | failure_for_status returns a Failure whose message is cut to the length of an ErrorAnswer message |

**Invariants to preserve**

- A retired entry is never reactivated, and retirement records the time (E8). Cited from the bundle 'Requirements the design must keep'. [[c10]]
- An update submitted again without new turns changes nothing (C10), so an equal checkpoint stays valid. Cited from the bundle 'Requirements the design must keep'. [[c10]]
- Messages and failures never repeat the value that was refused. Cited from the bundle 'StoredVector, vector checks and every importer of utils.vectors'. [[c5]]
- Only a connection that could not be made is retried by the client; a time-out or an answer never is. Cited from the bundle 'Client retry, checkpoints and identity paths'. [[c9]]
- Logging never stops the process and never writes through a link, into another user's folder or into anything but this user's file. Cited from the bundle 'Logging: handler, activity and settings'. [[c8]]
- The codec refuses unknown and missing fields and builds every value through its own definition. Cited from the bundle 'Contract version and codec'. [[c7]]
- A request that was valid before the change, does not retire an entry of another project and names its models as provider/model is still valid after it. Cited from the bundle 'Update contract and store-side definitions'. [[c3]]

## 5. Test strategy

**Test framework:** `pytest (tests in tests/, run with .venv/bin/python -m pytest; mypy with uv run --offline mypy .)`

**Test levels**

- **unit** — Each fix has a test that fails on the old code and passes on the new, shown by reverting the fix
  - Subjects: `Comparison and Candidate`, `CachedEmbedder`, `start_activity and Activity`, `DatedFileHandler`, `require_texts, require_text, require_relative_path, require_identifier`, `ContractVersion`, `StoredVector, Entry, Addition, Change, Checkpoint`, `ScopedRetirement and UpdateRequest`, `PhraseQueryRequest`, `canonical_path`, `Provenance and NewEntry`, `encode_value and failure_for_status`, `RetryPolicy and Client._send`
  - Fixtures: `tmp_path with a read-only cache folder`, `monkeypatched temp-folder lookup`, `a symlink planted at today's log file name`, `a recording sleep for the client retry`, `provider/model names in place of gemma and qwen in tests/test_entries.py, tests/test_contract_wire.py and tests/test_contract_requests.py`
- **contract** — The wire form of the update contract still round-trips, and a request that was valid, stays within its project and names its models as provider/model is still valid
  - Subjects: `the codec round trips of UpdateRequest with module and personal retirements in tests/test_contract_wire.py`, `the existing contract tests in tests/test_contract_requests.py`
- **integration** — The architecture test enforces the layering and the httpx confinement on the real source tree
  - Subjects: `tests/test_architecture.py with utils depending on nothing, common depending only on utils, and httpx imported only by the transport and the fetcher`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_extraction_definitions.py: a duplicate that replaces what it duplicates is refused`, `tests/test_extraction_definitions.py: a repeated id or position in replaces is refused` |
| `ac2` | `tests/test_embedding_cache.py: a write that fails still returns the computed vectors`, `tests/test_embedding_cache.py: a read that fails still computes` |
| `ac3` | `tests/test_activity.py: an explicit directory starts when no temporary folder is found` |
| `ac4` | `tests/test_embedding.py: require_texts refuses a bare str and bytes`, `tests/test_embedding_cache.py: encode of a bare str is refused` |
| `ac5` | `tests/test_contract_version.py: an older receiver refuses a newer minor and a newer receiver accepts an older one`, `tests/test_contract_version.py: the class docstring states that receivers are upgraded first` |
| `ac6` | `tests/test_storage_definitions.py: writing to the source array leaves a StoredVector unchanged and read-only` |
| `ac7` | `tests/test_entries.py: with_retirement returns a new Entry and leaves the receiver active`, `tests/test_entries.py: an Entry can be hashed and put in a set`, `tests/test_entries.py: a retired entry cannot be retired again`, `tests/test_contract_wire.py and tests/test_contract_requests.py: the callers of retire use with_retirement` |
| `ac8` | `tests/test_storage_definitions.py: Addition refuses repeated term texts`, `tests/test_storage_definitions.py: Change refuses repeated retirements and a to_checkpoint behind`, `tests/test_checkpoints.py: is_at_or_after in one file and across files` |
| `ac9` | `tests/test_contract_requests.py: a module and a personal retirement of the project are accepted`, `tests/test_contract_requests.py: a retirement of another project is refused`, `tests/test_contract_wire.py: an update with a module retirement round-trips` |
| `ac10` | `tests/test_validation.py: require_identifier refuses separators, dot segments and control characters`, `tests/test_validation.py: the require_text docstring does not claim path safety` |
| `ac11` | `tests/test_contract_requests.py: PhraseQueryRequest.paths accepts the project folder`, `tests/test_extraction_definitions.py: Candidate.module_paths still refuses it` |
| `ac12` | `tests/test_identity_paths.py: the parent listing is read once while the parent is unchanged and again after a rename` |
| `ac13` | `tests/test_entries.py: Provenance refuses a bare model name and accepts provider/model`, `tests/test_contract_requests.py: NewEntry refuses a bare extraction_model and builds with the placeholder embedding model`, `tests/test_contract_wire.py: the wire fixtures use provider/model and a bare name is refused` |
| `ac14` | `tests/test_extraction_definitions.py: Candidate and Entry refuse the same bad text, entities and sources`, `tests/test_contract_error.py: encode_value gives a plain str for an enumeration`, `tests/test_contract_failures.py: failure_for_status cuts a long message` |
| `ac15` | `tests/test_log_files.py: a symlink at today's file name moves to the next number`, `tests/test_log_files.py: an older record does not move the day back`, `tests/test_log_files.py: keep_days 1 keeps only today`, `tests/test_activity.py: closing in the opposite order restores the root level` |
| `ac16` | `tests/test_client.py: waits double up to the cap and the call fails after the last attempt`, `tests/test_client_parts.py: the defaults (5 attempts) and their bounds` |
| `ac17` | `tests/test_checkpoints.py: the docstring states the unit of position (read by the test)` |
| `ac18` | `tests/test_validation.py: CON, aux.txt, a trailing dot, a trailing space and a blank part are refused in a relative path` |
| `ac19` | `tests/test_architecture.py: utils imports nothing of the project`, `tests/test_architecture.py: common imports only utils`, `tests/test_architecture.py: httpx is imported only by the transport and the fetcher`, `uv run --offline mypy . finds no unresolved import after vector_checks.py and failures.py move and their five importers change` |
| `ac20` | `tests/test_extraction_definitions.py: the asserts on a constructed Comparison at lines 82 and 83 are replaced by assertions on its fields`, `tests/test_storage_interfaces.py and tests/test_model_interfaces.py: protocol members and their parameters are read from the protocol, so a changed signature fails`, `tests/test_client_httpx.py: the wait for calls to end uses an event with a time-out` |

## 6. Migration

**State before:** Module 1 has the 20 defects of the approved issue (bundles c1 to c11 of the context): a Comparison that accepts a duplicate that replaces itself, an Entry that mutates, an update contract that cannot retire module or personal entries, model names checked only as text, failures defined in common while utils imports them, a log writer that a planted link can stop, and a client that gives up after about 0.4 seconds. Nothing is stored yet: no store exists, so no data was written under these rules, and no sender of an update exists yet.

**State after:** The same package with each defect fixed in its own module, Failure defined in agent_pfc.core.utils.failures and re-exported by agent_pfc.core.common.failures, the vector checks in agent_pfc.core.common.vector_checks, utils depending on nothing in the project, with_retirement() in place of retire(), model names held to provider/model, and an architecture test that enforces the layering and the httpx confinement.

**Zero downtime:** yes — **Data rewrite:** no

**Steps**

1. Write a failing test for each of the 20 items on the current code, in the real test files named in the test strategy, and keep the suite otherwise green — ↩ rollbackable
2. Move Failure and FailureKind to utils.failures, leave common.failures as a re-export for its 74 importers, move the vector checks from utils.vectors to common.vector_checks and change its five importers (cache.py, llama_embedder.py, storage.py, tests/test_embedding.py, tests/fake_embedder.py), then update the architecture test's allowed layers so that utils imports nothing — ↩ rollbackable
3. Fix the checks inside common: Comparison, StoredVector, Addition, Change, Checkpoint.is_at_or_after, Provenance and NewEntry model names, Candidate and Entry sharing one content check, the codec's enum branch, failure_for_status, require_texts, require_text, require_relative_path, require_identifier and the ids that use it — ↩ rollbackable
4. Change the update contract: ScopedRetirement accepts any scope, UpdateRequest holds retirements to the rule for additions and to_checkpoint to the at-or-after rule, PhraseQueryRequest.paths accepts the project folder; replace Entry.retire by Entry.with_retirement with the seven test calls that used it; change the test fixtures that use the bare model names gemma and qwen to provider/model — ↩ rollbackable
5. Fix the behaviour outside common: the cache write and read, start_activity, the log handler and Activity nesting, keep_days and its documentation, the client retry with its default of 5 attempts and the test that pinned 3, canonical_path's listing — ↩ rollbackable
6. Replace the tests that assert nothing, make the interface tests read the protocols, replace the busy wait, and run the whole suite, mypy and the line-length check — ↩ rollbackable

**Backward compat:** An update request that was valid becomes invalid in two ways: a retirement is no longer refused for a module or personal scope of the request's project (more is accepted), and a to_checkpoint behind its from_checkpoint in one file, and an extraction_model or embedding_model that is a bare name such as gemma or qwen instead of provider/model, are now refused (less is accepted). No sender of an update exists yet, since the parser is module 9, so nothing in use breaks, but the tests that built entries with bare names (tests/test_entries.py, tests/test_contract_wire.py, tests/test_contract_requests.py) change to provider/model. Entry.retire is removed with no caller in src; its seven test calls change to with_retirement. Importers of agent_pfc.core.utils.vectors change to agent_pfc.core.common.vector_checks; Failure and FailureKind keep their import path from common.failures. keep_days keeps one day fewer than before, and the client retries 5 times instead of 3, which tests/test_client_parts.py pinned; both are documented. No stored data, version or configuration file changes, and the contract version stays at 1.0 because no receiver is in use: a sender of 1.0 that names a model as provider/model, as the contract now requires, is accepted by the new receiver.

## 7. Alternatives considered

### 7.1 a1: Fix in place, no contract change

Fix each defect in its own module and leave every contract rule as it is.

Correct the checks and behaviours inside the existing modules. Keep ScopedRetirement refusing module and personal scopes, keep Provenance as text, keep Entry.retire and the package layering. Items that need a rule change are recorded as open instead of changed.

**Rejected because:** Cheapest, but leaves the requirement conflicts (E8, C18) and the layering unfixed.

### 7.2 a2: Fix in place and align the contract with the requirements — **CHOSEN**

Fix each defect in its own module and change a contract rule only where code and requirement disagree.

Fix each of the 20 items in the module where it lives. Change a contract rule only where the code contradicts a requirement or its own documentation: an update may retire module and personal entries (E8, C18); Entry.with_retirement returns a new entry; Provenance and NewEntry.extraction_model require provider/model; Failure moves to utils with a re-export in common.failures and the vector checks move to common.vector_checks so that utils depends on nothing in the project; the architecture test enforces that direction and the httpx confinement.

### 7.3 a3: Fix and also rebuild the validation layer

As a2, and replace the scattered require_* helpers with one declarative validation layer.

Do everything in a2, and also replace require_text, require_texts, require_relative_path, require_identifier and the per-class checks in Entry, Candidate and the contract with one schema-driven validation module that every definition declares its fields to.

**Rejected because:** Meets the issue but adds a validation layer nobody asked for, at a large risk to the codec.

## 8. References

- **[[c1]]** `analyze-bundle` `Comparison and Candidate: how a duplicate and a replacement name entries` — "src/agent_pfc/core/common/extraction.py:111-209"
- **[[c2]]** `analyze-bundle` `Entry.retire and what depends on it` — "src/agent_pfc/core/common/entries.py:156-216"
- **[[c3]]** `analyze-bundle` `Update contract and store-side definitions` — "src/agent_pfc/core/common/contract_update.py:70-160"
- **[[c4]]** `analyze-bundle` `Provenance and NewEntry model names, and the tests that use bare names` — "src/agent_pfc/core/common/entries.py:128-137"
- **[[c5]]** `analyze-bundle` `StoredVector, vector checks and every importer of utils.vectors` — "src/agent_pfc/core/utils/vectors.py:1-35"
- **[[c6]]** `analyze-bundle` `Importers of common.failures` — "src/agent_pfc/core/common/failures.py:6-34"
- **[[c7]]** `analyze-bundle` `Contract version and codec` — "src/agent_pfc/core/common/contract_version.py:14-57"
- **[[c8]]** `analyze-bundle` `Logging: handler, activity and settings` — "src/agent_pfc/core/activity/files.py:112-156"
- **[[c9]]** `analyze-bundle` `Client retry, checkpoints and identity paths` — "src/agent_pfc/core/client/retry.py:12-43"
- **[[c10]]** `doc` `docs/REQUIREMENTS.md#3-memory-entries`
- **[[c11]]** `analyze-bundle` `Declared fields of the dataclasses the LLD names, read from the code` — "src/agent_pfc/core/common/checkpoints.py:12-29"

## 9. Open questions

- The new names (Entry.with_retirement, require_identifier, Checkpoint.is_at_or_after, allow_project_root, agent_pfc.core.common.vector_checks, agent_pfc.core.utils.failures) were chosen by the author, not given by the user: confirm them or name others.
- Bundles carry no ids of their own, so invariants cite the position cN and name the bundle by its focus title; a reorder of the bundles would need those citations rechecked.
- The Story has no acceptance criteria: ac1 to ac20 are the 20 items of the approved issue as numbered by the author, not ledger criteria.
- The alternatives are scored against four constraints the author derived from the issue and the requirements, since the Story and Epic have none.
- The six migration steps read like a build order; the plan stage decomposes them into tasks with tests.

## Resolved questions

- `qbcb2c3c7` — The new names (Entry.with_retirement, require_identifier, Checkpoint.is_at_or_after, allow_project_root, agent_pfc.core.common.vector_checks, agent_pfc.core.utils.failures) were chosen by the author, not given by the user: confirm them or name others.
  - **resolved**: Confirm all proposed names — User confirmed the six names. _(2026-12-11T07:21:27.780Z)_
- `q40c9052a` — Bundles carry no ids of their own, so invariants cite the position cN and name the bundle by its focus title; a reorder of the bundles would need those citations rechecked.
  - **resolved**: Retain positional citations — User chose to keep positional cN plus focus title. _(2026-12-11T11:06:37.874Z)_
- `qcf9feba6` — The Story has no acceptance criteria: ac1 to ac20 are the 20 items of the approved issue as numbered by the author, not ledger criteria.
  - **resolved**: Use the 20 approved issue items (ac1-ac20, as mapped to tests in the LLD) as the planning criteria; no upstream change — User chose to use the issue items. _(2026-12-11T11:07:40.323Z)_
- `q04547325` — The alternatives are scored against four constraints the author derived from the issue and the requirements, since the Story and Epic have none.
  - **resolved**: Accept the four author-derived constraints as the scoring basis; a2 stands; no upstream change — User accepted them. _(2026-12-11T11:08:35.106Z)_
- `q1eef30f8` — The six migration steps read like a build order; the plan stage decomposes them into tasks with tests.
  - **resolved**: Preserve the six steps as ordered milestones, each split into independently verifiable tasks with tests; each fix lands with its own test — User chose this. _(2026-12-11T11:09:00.310Z)_

## Citations

- **[[c1]]** `analyze-bundle` `Comparison and Candidate: how a duplicate and a replacement name entries` — "src/agent_pfc/core/common/extraction.py:111-209"
- **[[c2]]** `analyze-bundle` `Entry.retire and what depends on it` — "src/agent_pfc/core/common/entries.py:156-216"
- **[[c3]]** `analyze-bundle` `Update contract and store-side definitions` — "src/agent_pfc/core/common/contract_update.py:70-160"
- **[[c4]]** `analyze-bundle` `Provenance and NewEntry model names, and the tests that use bare names` — "src/agent_pfc/core/common/entries.py:128-137"
- **[[c5]]** `analyze-bundle` `StoredVector, vector checks and every importer of utils.vectors` — "src/agent_pfc/core/utils/vectors.py:1-35"
- **[[c6]]** `analyze-bundle` `Importers of common.failures` — "src/agent_pfc/core/common/failures.py:6-34"
- **[[c7]]** `analyze-bundle` `Contract version and codec` — "src/agent_pfc/core/common/contract_version.py:14-57"
- **[[c8]]** `analyze-bundle` `Logging: handler, activity and settings` — "src/agent_pfc/core/activity/files.py:112-156"
- **[[c9]]** `analyze-bundle` `Client retry, checkpoints and identity paths` — "src/agent_pfc/core/client/retry.py:12-43"
- **[[c10]]** `doc` `docs/REQUIREMENTS.md#3-memory-entries`
- **[[c11]]** `analyze-bundle` `Declared fields of the dataclasses the LLD names, read from the code` — "src/agent_pfc/core/common/checkpoints.py:12-29"
