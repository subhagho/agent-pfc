<!-- insrc:artifact LLD-5579d26c8d62e65f-s9 -->

# LLD: STORY-5579d26c8d62e65f-s9 — Serve every deployment mode with one store design

## Summary

**Epic:** `keep-memory-durable-searchable-store`
**HLD base run:** `wf-1797861148076-xr2ig4`
**HLD effective hash:** `1f56ef3cc616...`
**Tracker:** [subhagho/agent-pfc#50](https://github.com/subhagho/agent-pfc/issues/50)

This story makes one store serve local, server and server-plus-local use. The mode is a store section of the settings and changes only whether personal entries are accepted. open_store holds an operating-system lock on the folder until the store is closed, so a second process cannot write it, and close waits for the write lock so it cannot release the folder under a running write or compaction batch. A small start-up function brings the search index up to date, a pinned snapshot of the stored shape and a rehearsal of the later sync, server and quality work through the ports hold the design to its phasing, and a written statement says what is built first and what each later mode needs. The file lock is moved from core/models to core/utils so the model download and the store share one copy.

## Contents

1. [Epic impact analysis](#1-epic-impact-analysis)
2. [HLD context](#2-hld-context)
3. [Contract details](#3-contract-details)
4. [Data model changes](#4-data-model-changes)
5. [Interaction with shared contracts](#5-interaction-with-shared-contracts)
6. [Error paths](#6-error-paths)
7. [Test strategy](#7-test-strategy)
8. [Alternatives considered](#8-alternatives-considered)
9. [References](#9-references)
10. [Open questions](#10-open-questions)

## 1. Epic impact analysis

**Does not apply**: No other Story of this Epic has an approved BUILD yet; nothing is built, so there is no built state to analyse.

## 2. HLD context

> See **HLD-5579d26c8d62e65f** § 2. Framework summary

**Rollout phase:** Phase E — All three modes, stated and checked
**Consumes:** `sc1` (Entry write contract), `sc2` (Store mode and visibility rule)

**Adjacent scope (owned by other stories — do NOT implement here):**
- `s1`: The new backend package core/store_lancedb with its entries and history tables, the checkpoint and project tables, atomic application of a change and the single-writer precondition. The safe-name encoding of user ids and the SQL-free filter construction used by every query. The embedding identity pin. The in-memory implementation and the shared contract test that both implementations run. Also the architecture-table rows for core/store_lancedb, core/retrieval and core/maintenance, and the lancedb and Arrow dependencies. Because this is the XL story, the LLD should split its work into the reopened definitions, the backend skeleton and the contract test, without changing the Epic's graph. — owns `sc1`, `sc2`
- `s2`: The phrases and edges tables, keying of phrases by normalized text, storing an entry's phrases and links in the same atomic change as the entry, the rebuild from stored entries, and the way the edge table leaves room for a provenance table later. — owns `sc3`
- `s3`: Vector search over entries and phrases, keyword search over tagged names with loose matching and exact-first ranking, the fetch limits, the result limit, the optional threshold and the cut counts. The pure core/retrieval package begins here with the limits, ranking and cut rules. — owns `sc4`
- `s4`: In core/retrieval: the walk over meaning edges with best-path score, per-hop factor and depth, the return of an exception with the rule it limits, and the preferred-only filter for competing entries (asking user's own entry first, then the latest stated). The filter is a pure function that module 6 also calls on merged results. Defaults for depth and factor are settings values, replaced after the quality story.
- `s5`: Proving every read goes through the visibility rule, including reads through shared phrase edges, the case-insensitive treatment of user ids, and the refusal of personal entries by a store whose mode does not accept them.
- `s6`: Refusal of vectors of another embedding identity on write and on search, and the replace-all step with its all-or-nothing behaviour. — owns `sc6`
- `s7`: The pure maintenance rules in core/maintenance, the move of retired entries to history without vectors and phrase links, purging, removal of old table versions, and the scheduled call to compact through the indexer thread. — owns `sc5`
- `s8`: Deleting a project's entries, history and search data in the order the maintenance rules set, removing phrases left without entries, leaving global entries and other projects untouched, and completing after a failure.

## 3. Contract details

**Surface level:** internal-shared

### 3.1 `open_store`

```typescript
def open_store(directory: str, settings: StoreSettings) -> LanceStore
```

**Parameters:**
- `directory: str` — The store folder, from store_directory of the locations; created when absent.
- `settings: StoreSettings` — The mode and the write wait limit of this store, taken from Settings.store.

**Returns:** `LanceStore` — The opened store, holding the process lock on store.lock until its close; the same store and the same tables for every mode.

**Errors:**
- `Failure(backend_failed)` when The folder cannot be opened or its lock file cannot be made, another process or another open in this one holds the lock, locking is not available on the file system, or the stored format is not known
- `Failure(invalid_configuration)` when The folder holds personal entries and the mode does not accept them (from require_mode_fits of s5)

**Preconditions:**
- Called once for a folder in a process, before prepare_index and before the indexer thread and the compaction worker start.

**Postconditions:**
- The process lock is taken, without waiting, before anything in the folder is read, and is released again when the open is refused for any reason.
- No read or write is served by a store that was refused.
- Creates the one WriteLock of the store from settings.write_wait_seconds, as s1 defines.
- Opens no network connection and holds no credentials.
- Local, server and server-plus-local open the same tables; only accepts_personal differs.

### 3.2 `LanceStore.close`

```typescript
def close(self) -> None
```

**Returns:** `None` — The store has taken the write lock, marked itself closed and released the process lock.

**Errors:**
- `Failure(backend_failed)` when The write lock was not obtained within write_wait_seconds because a write or a compaction batch still holds it; the store stays open and the process lock stays held, so a later close can finish

**Preconditions:**
- The caller has stopped the CompactionWorker (stop returned true) and the indexer thread has ended or will make no further call, so at most the batch in progress remains to be waited for.

**Postconditions:**
- Takes the same WriteLock as every write method, so no apply, compact, tidy_versions, record_compaction, rebuild_from_entries, replace_vectors or delete_project pass is running when the folder is released.
- Idempotent: closing a closed store does nothing.
- After a close, another open of the folder, in this or another process, can take the process lock.
- Any call on a closed store, a read or a write, raises Failure(backend_failed) 'the store is closed', and a write that was queued behind close finds the flag inside its own hold and writes nothing.
- A read that began before the close finishes on the table version it started with; reads never take the write lock.

### 3.3 `try_lock`

```typescript
def try_lock(path: Path, wait: float = 0.0, poll: float = 0.1) -> ContextManager[bool]
```

**Parameters:**
- `path: Path` — The lock file; created when absent and left in place after the lock is released.
- `wait: float` _(optional)_ — How long to keep trying, in seconds; 0 tries once.
- `poll: float` _(optional)_ — The pause between tries, in seconds.

**Returns:** `ContextManager[bool]` — True while this holder has the exclusive lock; false when another holder still has it after the wait. Leaving the context releases it.

**Errors:**
- `Failure(invalid_configuration)` when wait or poll is below 0 or not a number; the message says so
- `OSError` when The file cannot be opened or the locking call fails for a reason other than another holder; the caller wraps it

**Postconditions:**
- Moved from core/models/lock.py to core/utils/file_lock.py with its behaviour unchanged; only the import of Failure changes, from core/common to core/utils, which core/common already re-exports.
- The operating system frees the lock when the holder exits, even when killed.
- The only module that names fcntl or msvcrt.

### 3.4 `prepare_index`

```typescript
def prepare_index(reader: GraphReader) -> IndexPreparation
```

**Parameters:**
- `reader: GraphReader` — A store's graph port, in either implementation.

**Returns:** `IndexPreparation` — rebuilt is true when the index was not current and rebuild_from_entries ran, false when it was current.

**Errors:**
- `Failure(backend_failed)` when The store cannot be read, the write lock was not obtained within write_wait_seconds, or the rebuild fails; the index stays not current and a repeat tries again

**Preconditions:**
- Called after open_store and before the indexer thread and the compaction worker start, because a rebuild is one hold of the write lock for its whole run and would make their writes wait past write_wait_seconds.

**Postconditions:**
- On return the index is current, or the call raised.
- A current index is not rewritten.
- Works over the GraphReader port alone, so it names no backend.

### 3.5 `store_directory`

```typescript
def store_directory(locations: Locations) -> PurePath
```

**Parameters:**
- `locations: Locations` — Where agent-pfc keeps its files.

**Returns:** `PurePath` — The folder data_dir/store that holds the store.

**Postconditions:**
- Pure; creates nothing; the same for every mode.

### 3.6 `Settings.store`

```typescript
store: StoreSettings = StoreSettings(mode=StoreMode.LOCAL)
```

**Parameters:**
- `mode: StoreMode` _(optional)_ — Key mode of the [store] section: local, server or server_plus_local.
- `write_wait_seconds: int` _(optional)_ — Key write_wait_seconds of the [store] section: how long a write waits for the write lock, a whole number of at least 1, 60 by default.

**Returns:** `StoreSettings` — The checked store settings; accepts_personal follows from the mode.

**Errors:**
- `Failure(invalid_configuration)` when The mode is not one of the three, write_wait_seconds is not a whole number of at least 1, or the section has a key the loader does not know; the message names the setting and never repeats the value

**Postconditions:**
- An absent section gives local mode and 60 seconds, so an existing configuration file keeps working.
- The mode is the only difference between the three deployment modes in the store.

## 4. Data model changes

### 4.1 `core/utils/file_lock.py` — new

The file lock moved from core/models/lock.py: try_lock, require_seconds and take_unless_held, with the fcntl and msvcrt calls chosen by sys.platform. It imports Failure from core/utils/failures, so core/utils still imports nothing outside itself. core/models/lock.py is removed; the store uses the one copy through try_lock, and no platform lock call remains anywhere else.

**Call sites:**
- `src/agent_pfc/core/models/lock.py:1-95`
- `src/agent_pfc/core/common/failures.py`
- `src/agent_pfc/core/utils/failures.py`
- `tests/test_architecture.py:218-222`

### 4.2 `core/models/store.py lock import` — invariant-change

The model download lock keeps its behaviour, a try_lock on <model>.lock with a wait; only the import path changes from agent_pfc.core.models.lock to agent_pfc.core.utils.file_lock. The tests of the old module move with it: tests/test_models_lock.py becomes the tests of the new module and tests/test_models_store.py imports it from there.

**Call sites:**
- `src/agent_pfc/core/models/store.py:24`
- `src/agent_pfc/core/models/store.py:67`
- `tests/test_models_lock.py:10-11`
- `tests/test_models_store.py:20`

### 4.3 `Settings.store` — field-add

A field store of type StoreSettings (s1) with a default of local mode and 60 seconds, added to Settings and checked in __post_init__ with the other sections; 'store' is added to _TOP_NAMES of the loader, which reads a store section with the keys mode and write_wait_seconds through _section and _require_known like the others. Existing callers that build Settings without it keep working.

```
+ Settings.store: StoreSettings = StoreSettings(mode=StoreMode.LOCAL)
+ [store] mode = 'local' | 'server' | 'server_plus_local'; write_wait_seconds = 60
~ _TOP_NAMES: + 'store'
```

**Call sites:**
- `src/agent_pfc/core/common/settings.py:179-209`
- `src/agent_pfc/core/config/loader.py:39-47`
- `src/agent_pfc/core/config/loader.py:89`

### 4.4 `BACKEND_LIBRARIES` — field-modify

The tuple of libraries only a backend may import gains pyarrow beside lancedb, so the Arrow types the store builds its tables from stay inside core/store_lancedb. The pinned import tables gain the rows for core/store_lancedb, core/maintenance and the new utils module, each with an 'Added by' comment, and a rule that fcntl and msvcrt appear only in core/utils/file_lock.py.

```
~ BACKEND_LIBRARIES = ('llama_cpp', 'lancedb')  =>  ('llama_cpp', 'lancedb', 'pyarrow')
```

**Call sites:**
- `tests/test_architecture.py:514`
- `tests/test_architecture.py:539-569`
- `tests/test_architecture.py:674-700`

### 4.5 `store_directory` — new

A pure function beside Locations that gives data_dir/store. Locations itself gains no field, so its constructors and tests do not change.

**Call sites:**
- `src/agent_pfc/core/common/locations.py`
- `src/agent_pfc/core/locations/layout.py`

### 4.6 `store.lock file` — new

One empty file in the store folder, the target of the process lock. It is not a table, the library does not list it among the tables, it is the only addition to the stored shape, holds no data and is not part of the format number. It is never removed, since removing it would let two holders lock two files of the same name.

**Call sites:**
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`

### 4.7 `core/maintenance/startup.py` — new

prepare_index and the frozen IndexPreparation(rebuilt: bool). It imports only the GraphReader port of core/common, so it serves both stores and names no backend.

**Call sites:**
- `tests/test_architecture.py`
- `tests/protocol_checks.py`

### 4.8 `LanceStore.close` — new

A close member of the LanceDB store: it takes the write lock for write_wait_seconds, marks the store closed, and leaves the context that holds the process lock. The store keeps an ExitStack that owns the try_lock context from open_store to close. It is not part of the shared ports, so the in-memory store needs no such member; the tests of s1, s6, s7 and s8 that close and reopen use it.

**Call sites:**
- `src/agent_pfc/core/store_lancedb`
- `tests/test_store_lancedb.py`

### 4.9 `open_store` — invariant-change

s1 says open_store opens the folder, checks the format and creates the write lock, and s5 adds the mode check. It now takes the process lock first and releases it on every refusal. The earlier postconditions, that no read or write is served by a refused store and that the directory is the only path the caller supplies, are kept.

**Call sites:**
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md:361-380`
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S005/LLD.md:47-90`

### 4.10 `docs/store-deployment-modes.md` — new

A written statement of the deployment modes: local is built first and server and server-plus-local open through the same code from the first build; what each later mode needs outside the store (the server process of module 6 with its authentication and TLS settings for server; the sync module for server-plus-local, with its own record of what it sent and a filter that drops personal entries); that the quality work needs settings only; and the two open points for the sync design. A small test keeps it naming each mode and each later piece.

**Call sites:**
- `docs/REQUIREMENTS.md#16-deployment`

### 4.11 `stored-shape snapshot` — new

tests/test_store_shape.py holds the table names, column names and types and the format number that a freshly opened store has, and fails on any difference; a change to the shape must change the snapshot and the format number together, on purpose.

**Call sites:**
- `tests/test_store_contract.py`
- `tests/test_storage_interfaces.py`

## 5. Interaction with shared contracts

| Contract | Role | How |
| :--- | :--- | :--- |
| `sc1` | consumes | Uses open_store, apply and the checkpoints as they are. open_store gains the process lock and LanceStore.close is added, both of which s1 handed to this story; close takes the WriteLock of s1 as every write method does and creates no new lock. The rehearsal applies batches under another agent's checkpoint with the same change key twice and finds them stored once; no member is added to the write ports and no result changes. The sc1 text that apply is called only by the indexer thread is replaced by requirements 0.16 V3. |
| `sc2` | consumes | StoreSettings and require_mode_fits are used as they are; the only addition is that Settings holds a StoreSettings and the configuration names the mode and the write wait. The store has no code path that differs by mode. |
| `sc3` | consumes | prepare_index calls index_is_current and rebuild_from_entries of GraphReader as s2 defines them. The HLD lists s9 as depending on sc1 and sc2 only; a storyBoundary.addConsumer of sc3 for s9 is proposed in step s5. |

## 6. Error paths

**Error cases**

- **A second process opens the store folder while the first holds it** (recoverable)
  - Detection: try_lock on store.lock with no wait yields False because the operating system refuses the non-blocking exclusive lock (BlockingIOError on POSIX, a lock violation on Windows)
  - Response: open_store raises Failure(backend_failed) 'the store is in use' before it reads anything in the folder; the first process is not disturbed
  - User impact: The second process, for example a second memory server, does not start; the first keeps serving
- **The same process opens the same folder twice without closing the first** (recoverable)
  - Detection: The second open file description of store.lock is refused by the lock held on the first, so try_lock yields False
  - Response: Failure(backend_failed) 'the store is in use'; the first store is unaffected
  - User impact: A caller bug is reported at once instead of two stores racing
- **The lock file cannot be created or opened, for example the folder is read-only or the disk is full** (recoverable)
  - Detection: os.open on store.lock inside try_lock raises OSError, which open_store catches
  - Response: Failure(backend_failed) 'the store cannot be locked'; nothing else in the folder is read or written
  - User impact: The store does not open until the folder is writable
- **The file system does not support locks, for example some network shares** (terminal)
  - Detection: The locking call raises an OSError that is not a would-block refusal; take_unless_held on Windows and the POSIX branch let it through as a fault, and open_store catches it
  - Response: Failure(backend_failed) 'locking is not available'; the store is not opened without a lock
  - User impact: The store must be kept on a local disk; opening it elsewhere is refused and not risked
- **The mode check of s5 or the format check of s1 refuses the folder after the process lock was taken** (recoverable)
  - Detection: require_mode_fits or the format check raises inside open_store, which holds the ExitStack that owns the lock
  - Response: The ExitStack is closed before the Failure leaves open_store, which releases the lock, so a retry with another mode can take it
  - User impact: A server store is refused for a folder that holds personal entries, and the folder stays usable in a mode that accepts them
- **A previous process was killed while it held the lock** (recoverable)
  - Detection: Not an error: the operating system freed the lock at exit, so try_lock yields True
  - Response: The store opens; prepare_index and the repeatable writes of s1 to s8 finish what was cut short
  - User impact: None beyond the restart
- **close is called while a compaction batch or a write still holds the write lock** (recoverable)
  - Detection: WriteLock.hold inside close waits for the lock and leaves the queue when write_wait_seconds passes
  - Response: Failure(backend_failed) 'the store is busy'; the store stays open and the process lock stays held, so a later close can finish; when the batch ends first, close goes ahead in its turn
  - User impact: Shutdown waits for at most the batch in progress, since stop has set the stop event so no further batch starts; past the limit the caller sees the failure and may retry
- **close is called before the CompactionWorker was stopped** (recoverable)
  - Detection: Nothing in the store knows the worker; close takes the write lock in its turn, between two batches, and marks the store closed
  - Response: The worker's next batch finds the closed flag inside its own hold and fails with Failure(backend_failed) 'the store is closed', which the worker hands to on_failure and then ends or waits; nothing is written
  - User impact: A noisy shutdown and one failure in the log, but no write after the close and no damage; the documented order is stop, then close
- **A call is made on a store after it was closed** (recoverable)
  - Detection: Every public member of LanceStore checks its closed flag first, and every write method checks it again inside its hold of the write lock
  - Response: Failure(backend_failed) 'the store is closed'
  - User impact: A use-after-close is a clear failure, not a read of a released folder or a write made without the process lock
- **The search index is not current at start-up and the rebuild fails** (recoverable)
  - Detection: rebuild_from_entries raises inside prepare_index, for example on a full disk or because the write lock was not obtained in write_wait_seconds
  - Response: prepare_index raises Failure(backend_failed); the store stays open, the index stays not current, and neighbours and phrases keep raising 'the search index is not current' as s2 defines
  - User impact: The server cannot serve graph searches until a repeat of prepare_index succeeds; no wrong result is returned
- **The process stops during a rebuild at start-up** (recoverable)
  - Detection: On the next start index_is_current finds the derived tables or the stored index format not current, as s2 defines
  - Response: prepare_index rebuilds again; the entries are the record, so nothing is lost
  - User impact: Start-up takes longer once
- **prepare_index is called after the indexer thread or the compaction worker has started** (recoverable)
  - Detection: The rebuild waits for the write lock in its turn and then holds it for its whole run, so a write queued behind it waits; one that waits past write_wait_seconds times out in its own WriteLock.hold
  - Response: Those writes fail with Failure(backend_failed) naming store.writer and are repeated by their callers; the rebuild completes
  - User impact: A burst of failed writes at start-up; the documented order, prepare_index before the threads start, avoids it
- **The configuration names a mode that does not exist, a write_wait_seconds that is not a whole number of at least 1, or a store section with an unknown key** (recoverable)
  - Detection: The loader builds StoreMode from the text, StoreSettings checks the number, and _require_known compares the keys
  - Response: Failure(invalid_configuration) naming store.mode, store.write_wait_seconds or the key, never repeating the value
  - User impact: The memory server does not start until the configuration is corrected
- **A folder that held personal entries is opened in server mode after a configuration change** (recoverable)
  - Detection: require_mode_fits of s5 finds holds_personal true for a mode that does not accept it
  - Response: Failure(invalid_configuration) naming the setting 'mode'; the lock is released; nothing is deleted
  - User impact: The mode cannot be switched to server on a store that holds personal entries; the user keeps their entries
- **The stored shape is changed by a later story without a new snapshot and format number** (recoverable)
  - Detection: tests/test_store_shape.py compares the tables, columns, types and format number of a fresh store with the pinned snapshot
  - Response: The test fails and names the difference; the change needs the snapshot and the format number updated on purpose
  - User impact: A silent change of the stored shape cannot reach a release
- **The model download and the store both use try_lock after the move, and a lock file name collides** (recoverable)
  - Detection: The model lock file is named <model>.lock beside the model file and the store lock is store.lock inside the store folder, in different folders; the architecture test lists every try_lock call site
  - Response: No collision is possible by construction; a new call site would have to be added to the test on purpose
  - User impact: None

**Edge cases**

| Input | Expected |
| :--- | :--- |
| An empty or absent folder opened in each of the three modes | It is created and opens in every mode with the same tables; the index is current and prepare_index does not rebuild |
| A folder written in local mode opened later in server_plus_local mode | It opens, since both accept personal entries, and nothing is rewritten |
| A folder written in server_plus_local mode that holds personal entries opened in server mode | It is refused by s5 and left as it was |
| A configuration file with no store section | The mode is local and the write wait is 60 seconds, the same as before the section existed |
| A store folder on a path with spaces or non-ASCII characters | The lock file is made there and the store opens; the path is the only caller-supplied name |
| close called twice, or before any read | The second call does nothing; the lock was released at the first |
| A folder reopened after a clean close in the same process | It opens at once, since the process lock was released at the close |
| close called while the write lock is free and a reader is mid-search | close completes at once; the reader finishes on the table version it started with, and its next call fails with 'the store is closed' |
| prepare_index on an index that is already current | Nothing is written and rebuilt is false |
| prepare_index on an empty store | The index is current already; rebuilt is false |
| A batch applied twice under the checkpoint of an agent such as the server | It is stored once, as for any agent, so a later sync needs no new store member |
| A personal entry in a store opened for server_plus_local | It is kept beside the cached shared entries in the same tables and is returned only to its user |
| The store.lock file is left in the folder after a clean close | It stays as an empty file, is not a table and does not change the format number |
| The model download lock used after the move | It behaves as before: a lock on <model>.lock with a wait, False when another process downloads the same file |

**Invariants to preserve**

- Two threads write, the indexer thread and the compaction thread, one at a time, and the store accepts no external writes; a second process is kept out by the process lock. [[c1]]
- Every module is designed for all three deployment modes, building is phased, and a phase may leave a mode unbuilt but never makes its later addition a redesign. [[c5]]
- The search index only indexes entries and can be rebuilt from them, because the entries are the record. [[c4]]
- Every writing method of the store holds the write lock for one pass of its work, never takes it twice at once, and reads never take it. [[c11]]
- The lock on a file is held by the operating system, is released if the holder dies, and the file stays after the lock is released, since removing it would let two holders lock two files of the same name. [[c9]]

## 7. Test strategy

**Test framework:** `pytest, with mypy for the type check, as in the existing tests folder; test files named test_*.py under tests/, shared builders and fakes in plain modules beside them (protocol_checks.py, project_builders.py, fake_embedder.py), and the store contract module run against both stores through one fixture`

**Test levels**

- **unit** — Prove the moved file lock, the settings section, the start-up function and the architecture rows without a store or a model.
  - Subjects: `tests/test_file_lock.py: the tests of tests/test_models_lock.py moved with the module and unchanged in what they assert: try_lock yields True when free and False while another holder has it, retries until the wait ends, refuses a wait or poll below 0 or NaN, treats the Windows lock-violation errors as held and any other OSError as a fault, and releases at the end of the context`, `tests/test_models_store.py: the model download lock behaves as before through the new import path`, `tests/test_config.py: the store section gives local and 60 by default, an unknown mode is refused naming store.mode, a write_wait_seconds of 0, a fraction, a negative number or a boolean is refused naming store.write_wait_seconds, an unknown key is refused by name, 'store' is accepted at the top of the file, and accepts_personal follows the mode`, `tests/test_runtime_factory.py: Settings built without a store still works`, `tests/test_store_startup.py: prepare_index with a fake GraphReader rebuilds once when the index is not current, does nothing when it is current, and lets a failure of the rebuild propagate`, `tests/test_architecture.py: core/utils/file_lock.py imports nothing of the project outside core/utils; fcntl and msvcrt are named only in core/utils/file_lock.py; try_lock is called only from core/models/store.py and core/store_lancedb; core/maintenance/startup.py imports only core/common and core/utils; pyarrow and lancedb are imported only inside core/store_lancedb; the pinned sets gain the new rows with an 'Added by' comment`, `tests/test_store_directory.py: store_directory is data_dir/store, pure, the same for every mode`
  - Fixtures: `A fake GraphReader that counts rebuild calls`, `Locations built from absolute PurePaths`
- **contract** — Show that one design opens and behaves the same in all three modes, in both stores, and that the later work can be rehearsed through the ports alone.
  - Subjects: `tests/test_store_contract.py opening section, run for the in-memory store and the LanceDB store in each of local, server and server_plus_local: the same tables open, personal entries are accepted in local and server_plus_local and refused in server, and a directory that holds personal entries is refused by server`, `tests/test_later_work_rehearsal.py sync-in: the same batch applied twice under another agent's checkpoint is stored once while local personal entries coexist`, `tests/test_later_work_rehearsal.py sync-out: a pure filter keeps only the changes whose entries have no user in their ScopeKey from an outbox of Change objects, with no store read`, `tests/test_later_work_rehearsal.py server-style use: many eligibilities read one store opened in server mode with no write by a reader`, `tests/test_later_work_rehearsal.py quality-style use: changing the retrieval depth and factor settings needs no change to a stored table`, `tests/protocol_checks.py and tests/test_storage_interfaces.py: the ports gain no member for this story, and every fake still matches them`
  - Fixtures: `The in-memory store and a LanceDB store in a temporary folder`, `A batch of Change objects with shared and personal entries`
- **integration** — Prove the process lock, close against the write lock, the start-up rebuild and the pinned stored shape against real LanceDB and real processes.
  - Subjects: `tests/test_store_lancedb.py process lock: a second process is refused while the first holds the lock, is granted it after close, and is granted it after the holder was killed`, `tests/test_store_lancedb.py the same process opening the folder twice is refused until the first is closed`, `tests/test_store_lancedb.py store.lock sits beside the tables and is not listed as a table`, `tests/test_store_lancedb.py close takes the write lock: while a compaction batch is held inside a wrapped table call by an event, close waits and completes once the batch ends, and the batch's own writes are all stored`, `tests/test_store_lancedb.py close fails with a backend_failed Failure 'the store is busy' when a write holds the lock past write_wait_seconds, leaves the store open and the process lock held, and a later close succeeds`, `tests/test_store_lancedb.py a write queued behind close finds the closed flag inside its own hold, writes nothing and fails with 'the store is closed'; after close every read and write fails the same way`, `tests/test_store_lancedb.py close twice is allowed, and a read that began before the close finishes on its own table version`, `tests/test_store_lancedb.py a CompactionWorker stopped before close ends its thread, and close then completes at once`, `tests/test_store_lancedb.py a refused open (mode, format) releases the lock so a retry in another mode succeeds`, `tests/test_store_lancedb.py a stale index is rebuilt by prepare_index after a restart, and prepare_index run before the threads start leaves no write waiting`, `tests/test_store_shape.py: the table names, column names and types and the format number of a fresh store equal the pinned snapshot`, `tests/test_store_phasing_doc.py: docs/store-deployment-modes.md names local, server and server_plus_local, says which is built first, and names the sync, server and quality work with what each needs`
  - Fixtures: `A temporary folder per test`, `A subprocess helper that opens the store and waits`, `Events that hold a compaction batch or a write inside a wrapped table call, so every overlap is certain and no test depends on timing`, `A short write_wait_seconds set by the test`, `The pinned snapshot file held in the tests folder`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_store_contract.py::test_the_same_tables_open_in_each_mode[memory]`, `tests/test_store_contract.py::test_the_same_tables_open_in_each_mode[lancedb]`, `tests/test_store_contract.py::test_personal_entries_follow_the_mode[memory]`, `tests/test_store_contract.py::test_personal_entries_follow_the_mode[lancedb]`, `tests/test_config.py::test_the_store_section_defaults_and_refusals`, `tests/test_store_lancedb.py::test_a_refused_open_releases_the_lock_and_a_retry_in_another_mode_succeeds`, `tests/test_store_lancedb.py::test_a_second_process_is_refused_until_close` |
| `ac2` | `tests/test_store_shape.py::test_a_fresh_store_has_the_pinned_tables_columns_and_format`, `tests/test_later_work_rehearsal.py::test_sync_in_stores_a_repeated_batch_once`, `tests/test_later_work_rehearsal.py::test_sync_out_filter_drops_personal_changes`, `tests/test_later_work_rehearsal.py::test_server_style_reads_need_no_write`, `tests/test_later_work_rehearsal.py::test_quality_style_settings_change_no_table`, `tests/test_storage_interfaces.py::test_the_ports_gain_no_member_for_this_story` |
| `ac3` | `tests/test_store_phasing_doc.py::test_the_statement_names_the_modes_the_first_built_and_what_each_later_one_needs` |

## 8. Alternatives considered

### 8.1 a1: One open path, the shared file lock moved to core/utils, a close that takes the write lock, a start-up step and a pinned stored shape — **CHOSEN**

The mode is a store section of Settings; open_store holds a process lock from the moved file lock until close; close takes the write lock; prepare_index rebuilds a stale index; a snapshot test and a written statement hold the design to its phasing.

Move try_lock, require_seconds and take_unless_held from core/models/lock.py to core/utils/file_lock.py unchanged except that Failure comes from core/utils/failures, and point core/models/store.py and the tests at the new path. Add a store section to Settings and the loader (mode and write_wait_seconds, default local and 60, 'store' added to _TOP_NAMES). open_store (s1, s5) then takes the process lock on store.lock in the folder through try_lock with no wait, kept open in an ExitStack the store owns, and releases it on every refusal. A new LanceStore.close takes s1's WriteLock for write_wait_seconds, so a write in progress ends first, marks the store closed and releases the process lock; module 6 stops the CompactionWorker before it calls close. prepare_index(reader: GraphReader) in core/maintenance/startup.py calls index_is_current and, when false, rebuild_from_entries; it is called after open_store and before the indexer thread and the compaction worker start, since the rebuild is one hold of the write lock. A pinned snapshot test holds the table names, columns and format number; a rehearsal test drives the ports as the sync, server and quality work would; docs/store-deployment-modes.md states the phasing and what each later mode needs. pyarrow joins BACKEND_LIBRARIES. No new protocol and no new stored table.

### 8.2 a2: Settings and the written statement only

Add the store section and the statement; leave locking, close, start-up and shape checks to the memory server module.

Add the store section to Settings and the loader and state the phasing and later needs in a document. open_store stays as s1 and s5 define it, the write lock stays inside one process, and module 6 is told to run one store process, to call index_is_current and rebuild_from_entries and to stop the worker before closing. No lock move, no snapshot and no rehearsal test; ac2 rests on the written argument.

**Rejected because:** Smallest, but ac2 rests on a written claim, a second process can write the folder, and close and the rebuild order stay undefined; partial on sc1, ac2 and k2.

### 8.3 a3: A store class for each mode behind a factory

A LocalStore, a ServerStore and a CacheStore each implement the ports and a factory picks one by mode.

Define three store classes sharing a base, each with its own open rules, personal-entry handling and, for the cache, a sync-state table so that unsent changes can be found, and a factory in the runtime package that returns one by StoreSettings.mode. A read-only open for a second process is added for the server.

**Rejected because:** Makes the mode a class and puts a mode-specific table into the stored shape; violates ac1, sc2 and k10 because the differences sit in classes, not settings.

### 8.4 a4: A second platform lock inside the backend package

Keep the model lock in core/models and write a store lock of the same kind in core/store_lancedb.

Leave core/models/lock.py where it is and add core/store_lancedb/lock.py with its own acquire_store_lock that calls fcntl.flock or msvcrt.locking by platform; the rest is as in a1. The earlier draft of this story took this shape.

**Rejected because:** Meets the criteria but keeps two copies of the platform locking code, against the guideline that shared code goes in utils, and leaves the move that s1 handed to this story undone; partial on k11.

## 9. References

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-service-and-storage`
- **[[c2]]** `doc` `docs/REQUIREMENTS.md#3-memory-entries`
- **[[c3]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S007/LLD.md`
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index`
- **[[c5]]** `doc` `docs/REQUIREMENTS.md#16-deployment`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c7]]** `code` `src/agent_pfc/core/common/users.py`
- **[[c8]]** `doc` `docs/REQUIREMENTS.md#6-projects-and-registration`
- **[[c9]]** `code` `src/agent_pfc/core/models/lock.py:1-95`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c11]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- **[[c12]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- **[[c13]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S005/LLD.md`

## 10. Open questions

- HLD amendments: AMD for sc3 addConsumer s9 is filed in step s5; the HLD still says the indexer thread is the only writer (k2, the sc1 and sc3 sketches), which requirements 0.16 replaced, and that goes to the HLD clean-up with the k6 wording and the sketches. The s8 audit marked the design as partial on sbdry3 for these departures from the HLD text.
- ac2 is only partly met by the design alone: the D9 alias table cannot be added without a change, since s2 keys phrases by normalized text; whether it is wanted belongs to the sync design and to the user.
- The record of what a sync sent (the outbox) is kept by the sync module and not by the store; the store gains no member for it, and this is stated in docs/store-deployment-modes.md as an open point for the sync design.
- The process lock was measured on macOS only; Linux and Windows testing of try_lock and the store lock is for another machine and is not covered by this design's tests here.
- The full-text index is not checked at open; only index_is_current of s2 is used, so a damaged full-text index shows at the first keyword search.
- Who calls prepare_index and close, and on which thread, belongs to module 6; a rebuild is one long hold of the write lock, so serving cannot begin until prepare_index returns, and this order is a precondition and not enforced by the store.
- The folder name 'store' under data_dir and the location of docs/store-deployment-modes.md are provisional until module 6 and the installer design settle them.
- The process lock keeps out only processes that honour it; a tool that edits the folder directly is not stopped.
- pyarrow ownership is split between s1, which adds the dependencies, and s9, which adds it to the architecture set BACKEND_LIBRARIES; if s1 is built first the row is added here, otherwise s1 adds it, and the build must settle which.
- Audit partials: cd1 and dm1 (new names and files have no call site yet and cite their nearest neighbours) and ep3 (invariants cite documents more than analyze bundles).

## Citations

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-service-and-storage`
- **[[c2]]** `doc` `docs/REQUIREMENTS.md#3-memory-entries`
- **[[c3]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S007/LLD.md`
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index`
- **[[c5]]** `doc` `docs/REQUIREMENTS.md#16-deployment`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c7]]** `code` `src/agent_pfc/core/common/users.py`
- **[[c8]]** `doc` `docs/REQUIREMENTS.md#6-projects-and-registration`
- **[[c9]]** `code` `src/agent_pfc/core/models/lock.py:1-95`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c11]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- **[[c12]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- **[[c13]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S005/LLD.md`
