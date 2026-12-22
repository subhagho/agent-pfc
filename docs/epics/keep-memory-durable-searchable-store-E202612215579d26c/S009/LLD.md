<!-- insrc:artifact LLD-5579d26c8d62e65f-s9 -->

# LLD: STORY-5579d26c8d62e65f-s9 — Serve every deployment mode with one store design

## Summary

**Epic:** `keep-memory-durable-searchable-store`
**HLD base run:** `wf-1797861148076-xr2ig4`
**HLD effective hash:** `1f56ef3cc616...`
**Tracker:** [subhagho/agent-pfc#50](https://github.com/subhagho/agent-pfc/issues/50)

This story makes one store serve local, server and server-plus-local use. The mode is a store section in the settings and changes only whether personal entries are accepted; open_store now also takes a process lock, so a second process cannot write the same folder, and a close releases it. A small start-up function brings the search index up to date from the entries when it is not current. A pinned snapshot of the stored shape, a rehearsal of the later sync, server and quality work through the existing ports, and a written statement of what is built first and what each later mode needs hold the design to its phasing.

## Contents

1. [HLD context](#1-hld-context)
2. [Contract details](#2-contract-details)
3. [Data model changes](#3-data-model-changes)
4. [Interaction with shared contracts](#4-interaction-with-shared-contracts)
5. [Error paths](#5-error-paths)
6. [Test strategy](#6-test-strategy)
7. [Alternatives considered](#7-alternatives-considered)
8. [References](#8-references)
9. [Open questions](#9-open-questions)

## 1. HLD context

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

## 2. Contract details

**Surface level:** internal-shared

### 2.1 `open_store`

```typescript
def open_store(directory: str, settings: StoreSettings) -> LanceStore
```

**Parameters:**
- `directory: str` — The store folder, from store_directory of the locations; created when absent.
- `settings: StoreSettings` — The mode of this store, taken from Settings.store.

**Returns:** `LanceStore` — The opened store, holding the process lock until its close; the same store and the same tables for every mode.

**Errors:**
- `Failure(backend_failed)` when The folder cannot be opened or its lock file cannot be made, another process or another open in this one holds the lock, locking is not available on the file system, or the stored format is not known.
- `Failure(invalid_configuration)` when The folder holds personal entries and the mode does not accept them (from require_mode_fits of s5).

**Preconditions:**
- Called once for a folder in a process, before the indexer thread starts.

**Postconditions:**
- The lock is taken before anything in the folder is read, and is released again when the open is refused for any reason.
- No read or write is served by a store that was refused.
- Opens no network connection and holds no credentials.
- Local, server and server-plus-local open the same tables; only accepts_personal differs.

### 2.2 `LanceStore.close`

```typescript
def close(self) -> None
```

**Returns:** `None` — The store releases its lock and refuses further calls.

**Preconditions:**
- No apply, compact, delete_project or replace_vectors is running.

**Postconditions:**
- Idempotent: closing twice is allowed.
- After a close another open of the folder, in this or another process, can take the lock.
- Any call on a closed store raises Failure(backend_failed) 'the store is closed'.

### 2.3 `acquire_store_lock`

```typescript
def acquire_store_lock(directory: str) -> StoreLock
```

**Parameters:**
- `directory: str` — The store folder that holds the lock file store.lock.

**Returns:** `StoreLock` — An exclusive operating-system lock on store.lock, with a release method.

**Errors:**
- `Failure(backend_failed)` when The file cannot be created or opened, the lock is held by another process or another open file, or the file system does not support locks; the message says 'the store is in use' or 'locking is not available' and never names a path of another user.

**Postconditions:**
- Non-blocking: it never waits for a holder.
- Held by the operating system, so it is freed when the holder exits, even when killed.
- Internal to core/store_lancedb; no other package imports it.

### 2.4 `prepare_index`

```typescript
def prepare_index(reader: GraphReader) -> IndexPreparation
```

**Parameters:**
- `reader: GraphReader` — A store's graph port, in either implementation.

**Returns:** `IndexPreparation` — rebuilt is true when the index was not current and rebuild_from_entries ran, false when it was current.

**Errors:**
- `Failure(backend_failed)` when The store cannot be read, another write is in progress, or the rebuild fails; the index stays not current and a repeat tries again.

**Preconditions:**
- Called on the indexer thread, because a rebuild is a write.
- Called after open_store and before the store serves reads.

**Postconditions:**
- On return the index is current, or the call raised.
- A current index is not rewritten.
- Works over the port alone, so it names no backend.

### 2.5 `store_directory`

```typescript
def store_directory(locations: Locations) -> PurePath
```

**Parameters:**
- `locations: Locations` — Where agent-pfc keeps its files.

**Returns:** `PurePath` — The folder data_dir/store that holds the store.

**Postconditions:**
- Pure; creates nothing; the same for every mode.

### 2.6 `Settings.store`

```typescript
store: StoreSettings = StoreSettings(mode=StoreMode.LOCAL)
```

**Parameters:**
- `mode: StoreMode` — The store section of the configuration file: local, server or server_plus_local.

**Returns:** `StoreSettings` — The checked store settings; accepts_personal follows from the mode.

**Errors:**
- `Failure(invalid_configuration)` when The mode is not one of the three, or the section has a key the loader does not know; the message names store.mode or the key and never repeats the value.

**Postconditions:**
- An absent section gives local mode, as an existing configuration file has no such section.
- The mode is the only difference between the three deployment modes in the store.

## 3. Data model changes

### 3.1 `Settings.store` — field-add

A field store of type StoreSettings with a default of local mode, added to Settings and checked in __post_init__ with the other sections; the loader reads a store section with the key mode through _section and _require_known, like the others. Existing callers that build Settings without it keep working.

```
+ Settings.store: StoreSettings = StoreSettings(mode=StoreMode.LOCAL)
+ [store] mode = 'local' | 'server' | 'server_plus_local'
```

**Call sites:**
- `src/agent_pfc/core/common/settings.py`
- `src/agent_pfc/core/config/loader.py`
- `tests/test_config.py`
- `tests/test_runtime_factory.py`

### 3.2 `store_directory` — new

A pure function beside Locations that gives data_dir/store. Locations itself gains no field, so its constructors and tests do not change.

**Call sites:**
- `src/agent_pfc/core/common/locations.py`
- `src/agent_pfc/core/locations/layout.py`

### 3.3 `core/store_lancedb/lock.py` — new

StoreLock and acquire_store_lock: an exclusive non-blocking lock on the file store.lock, fcntl.flock on POSIX and msvcrt.locking on Windows, chosen by sys.platform. It stays inside the backend package, so no other package names the platform calls.

**Call sites:**
- `tests/test_architecture.py`

### 3.4 `store.lock file` — new

One empty file in the store folder. It is not a table, the library does not list it among the tables, and it is the only addition to the stored shape; it holds no data and is not part of the format number.

**Call sites:**
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`

### 3.5 `core/maintenance/startup.py` — new

prepare_index and the frozen IndexPreparation(rebuilt: bool). It imports only the GraphReader port of core/common, so it serves both stores and names no backend.

**Call sites:**
- `tests/test_architecture.py`
- `tests/protocol_checks.py`

### 3.6 `LanceStore.close` — new

A close member of the LanceDB store that releases the lock and marks the store closed. The tests of s1 and s6 close and reopen the store without a defined close; this defines it. It is not part of the shared ports, so the in-memory store needs no such member.

**Call sites:**
- `src/agent_pfc/core/store_lancedb`
- `tests/test_store_lancedb.py`

### 3.7 `open_store` — invariant-change

s1 says open_store opens the folder and checks the format, and s5 adds the mode check. It now takes the lock first, and releases it on every refusal. The earlier postcondition that no read or write is served by a refused store is kept.

**Call sites:**
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S005/LLD.md`

### 3.8 `docs/store-deployment-modes.md` — new

A written statement of the deployment modes: local is built first and server and server-plus-local open through the same code from the first build; what each later mode needs outside the store (the server process, authentication and TLS settings for server; the sync module for server-plus-local, with its own record of what it sent and a filter that drops personal entries); that quality work needs settings only; and the two open points for the sync design. A small test keeps it naming each mode and each later piece.

**Call sites:**
- `docs/REQUIREMENTS.md#16-deployment`

### 3.9 `stored-shape snapshot` — new

tests/test_store_shape.py holds the table names, column names and types and the format number that a freshly opened store has, and fails on any difference; a change to the shape must change the snapshot and the format number together, on purpose.

**Call sites:**
- `tests/test_store_contract.py`
- `tests/test_storage_interfaces.py`

## 4. Interaction with shared contracts

| Contract | Role | How |
| :--- | :--- | :--- |
| `sc1` | consumes | Uses open_store, apply and the checkpoints as they are. The rehearsal applies batches under another agent's checkpoint with the same change key twice and finds them stored once; no member is added to the write ports and no result changes. |
| `sc2` | consumes | StoreSettings and require_mode_fits are used as they are; the only addition is that Settings holds a StoreSettings and the configuration names the mode. The store has no code path that differs by mode. |
| `sc3` | consumes | prepare_index calls index_is_current and rebuild_from_entries of GraphReader as s2 defines them. The HLD lists s9 as depending on sc1 and sc2 only, so this use is recorded as an open question. |

## 5. Error paths

**Error cases**

- **A second process opens the store folder while the first holds it** (recoverable)
  - Detection: The non-blocking exclusive lock on store.lock is refused by the operating system (BlockingIOError on POSIX, an OSError of the same kind on Windows).
  - Response: open_store raises Failure(backend_failed) 'the store is in use' before it reads anything in the folder; the first process is not disturbed.
  - User impact: The second process, for example a second memory server, does not start; the first keeps serving.
- **The same process opens the same folder twice without closing the first** (recoverable)
  - Detection: A second open file description of store.lock is refused by the lock held on the first.
  - Response: Failure(backend_failed) 'the store is in use'; the first store is unaffected.
  - User impact: A caller bug is reported at once instead of two writers racing.
- **The lock file cannot be created or opened, for example the folder is read-only or the disk is full** (recoverable)
  - Detection: os.open on store.lock raises.
  - Response: Failure(backend_failed) 'the store cannot be locked'; nothing else in the folder is read or written.
  - User impact: The store does not open until the folder is writable.
- **The file system does not support locks, for example some network shares** (terminal)
  - Detection: The lock call raises an OSError that is not a would-block refusal.
  - Response: Failure(backend_failed) 'locking is not available'; the store is not opened without a lock.
  - User impact: The store must be kept on a local disk; opening it elsewhere is refused and not risked.
- **The mode check of s5 or the format check of s1 refuses the folder after the lock was taken** (recoverable)
  - Detection: require_mode_fits or the format check raises inside open_store.
  - Response: The lock is released before the Failure leaves open_store, so a retry with another mode can take it.
  - User impact: A server store is refused for a folder that holds personal entries, and the folder stays usable in a mode that accepts them.
- **A previous process was killed while it held the lock** (recoverable)
  - Detection: Not an error: the operating system freed the lock at exit, so the lock call succeeds.
  - Response: The store opens; the next prepare_index and the repeatable writes of s1 to s8 finish what was cut short.
  - User impact: None beyond the restart.
- **A call is made on a store after it was closed** (recoverable)
  - Detection: Every public member of LanceStore checks its closed flag first.
  - Response: Failure(backend_failed) 'the store is closed'.
  - User impact: A use-after-close is a clear failure, not a read of a released folder.
- **The search index is not current at start-up and the rebuild fails** (recoverable)
  - Detection: rebuild_from_entries raises inside prepare_index, for example on a full disk or because another write holds the guard.
  - Response: prepare_index raises Failure(backend_failed); the store stays open, the index stays not current, and neighbours and phrases keep raising 'the search index is not current' as s2 defines.
  - User impact: The server cannot serve graph searches until a repeat of prepare_index succeeds; no wrong result is returned.
- **The process stops during a rebuild at start-up** (recoverable)
  - Detection: On the next start index_is_current finds the derived tables or the stored index format not current, as s2 defines.
  - Response: prepare_index rebuilds again; the entries are the record, so nothing is lost.
  - User impact: Start-up takes longer once.
- **The configuration names a mode that does not exist, or the store section has an unknown key** (recoverable)
  - Detection: The loader builds StoreMode from the text and _require_known compares the keys.
  - Response: Failure(invalid_configuration) naming store.mode or the key, never repeating the value.
  - User impact: The memory server does not start until the configuration is corrected.
- **A folder that held personal entries is opened in server mode after a configuration change** (recoverable)
  - Detection: require_mode_fits of s5 finds holds_personal true for a mode that does not accept it.
  - Response: Failure(invalid_configuration) naming the setting 'mode'; the lock is released; nothing is deleted.
  - User impact: The mode cannot be switched to server on a store that holds personal entries; the user keeps their entries.
- **The stored shape is changed by a later story without a new snapshot and format number** (recoverable)
  - Detection: tests/test_store_shape.py compares the tables, columns, types and format number of a fresh store with the pinned snapshot.
  - Response: The test fails and names the difference; the change needs the snapshot and the format number updated on purpose.
  - User impact: A silent change of the stored shape cannot reach a release.

**Edge cases**

| Input | Expected |
| :--- | :--- |
| An empty or absent folder opened in each of the three modes | It is created and opens in every mode with the same tables; the index is current and prepare_index does not rebuild. |
| A folder written in local mode opened later in server_plus_local mode | It opens, since both accept personal entries, and nothing is rewritten. |
| A folder written in server_plus_local mode that holds personal entries opened in server mode | It is refused by s5 and left as it was. |
| A configuration file with no store section | The mode is local, the same as before the section existed. |
| A store folder on a path with spaces or non-ASCII characters | The lock file is made there and the store opens; the path is the only caller-supplied name. |
| close called twice, or before any read | The second call does nothing; the lock is released at the first. |
| A folder reopened after a clean close in the same process | It opens at once, since the lock was released at the close. |
| prepare_index on an index that is already current | Nothing is written and rebuilt is false. |
| prepare_index on an empty store | The index is current already; rebuilt is false. |
| A batch applied twice under the checkpoint of an agent such as the server | It is stored once, as for any agent, so a later sync needs no new store member. |
| A personal entry in a store opened for server_plus_local | It is kept beside the cached shared entries in the same tables and is returned only to its user. |
| The store.lock file is left in the folder after a clean close | It stays as an empty file, is not a table and does not change the format number. |

**Invariants to preserve**

- One indexer thread is the only writer, and the store accepts no external writes. [[c1]]
- Every module is designed for all three deployment modes, building is phased, and a phase may leave a mode unbuilt but never makes its later addition a redesign. [[c5]]
- The search index only indexes entries and can be rebuilt from them, because the entries are the record. [[c4]]

## 6. Test strategy

**Test framework:** `pytest, with mypy for the type check, as in the existing tests folder`

**Test levels**

- **unit** — Prove the settings section, the start-up function and the architecture rows without a store or a model.
  - Subjects: `tests/test_config.py: the store section gives local by default, an unknown mode is refused naming store.mode, an unknown key is refused by name, and accepts_personal follows the mode`, `tests/test_runtime_factory.py: Settings built without a store still works`, `tests/test_store_startup.py: prepare_index with a fake GraphReader rebuilds once when the index is not current, does nothing when it is current, and lets a failure of the rebuild propagate`, `tests/test_architecture.py: core/maintenance/startup.py imports only core/common and core/utils; platform lock imports (fcntl, msvcrt) appear only in core/store_lancedb/lock.py; the pinned sets gain the new rows with an 'Added by' comment`, `tests/test_store_directory.py: store_directory is data_dir/store, pure, the same for every mode`
  - Fixtures: `A fake GraphReader that counts rebuild calls`, `Locations built from absolute PurePaths`
- **contract** — Show that one design opens and behaves the same in all three modes, in both stores, and that the later work can be rehearsed through the ports alone.
  - Subjects: `tests/test_store_contract.py opening section, run for the in-memory store and the LanceDB store in each of local, server and server_plus_local: the same tables open, personal entries are accepted in local and server_plus_local and refused in server, and a directory that holds personal entries is refused by server`, `tests/test_later_work_rehearsal.py sync-in: the same batch applied twice under another agent's checkpoint is stored once while local personal entries coexist`, `tests/test_later_work_rehearsal.py sync-out: a pure filter keeps only entries whose ScopeKey has no user from an outbox of Change objects, with no store read`, `tests/test_later_work_rehearsal.py server-style use: many eligibilities read one store opened in server mode with no write by a reader`, `tests/test_later_work_rehearsal.py quality-style use: changing the retrieval depth and factor settings needs no change to a stored table`, `tests/protocol_checks.py and tests/test_storage_interfaces.py: the ports gain no member for this story, and every fake still matches them`
  - Fixtures: `The in-memory store and a LanceDB store in a temporary folder`, `A batch of Change objects with shared and personal entries`
- **integration** — Prove the process lock, close, the start-up rebuild and the pinned stored shape against real LanceDB and real processes.
  - Subjects: `tests/test_store_lancedb.py lock: a second process is refused while the first holds the lock, is granted it after close, and is granted it after the holder was killed`, `tests/test_store_lancedb.py the same process opening the folder twice is refused until the first is closed`, `tests/test_store_lancedb.py store.lock sits beside the tables and is not listed as a table`, `tests/test_store_lancedb.py close twice is allowed and a call on a closed store raises backend_failed`, `tests/test_store_lancedb.py a refused open (mode, format) releases the lock so a retry in another mode succeeds`, `tests/test_store_lancedb.py a stale index is rebuilt by prepare_index after a restart`, `tests/test_store_shape.py: the table names, column names and types and the format number of a fresh store equal the pinned snapshot`, `tests/test_store_phasing_doc.py: docs/store-deployment-modes.md names local, server and server_plus_local, says which is built first, and names the sync, server and quality work with what each needs`
  - Fixtures: `A temporary folder per test`, `A subprocess helper that opens the store and waits`, `The pinned snapshot file held in the tests folder`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_store_contract.py opening section in each of the three modes for both stores`, `tests/test_config.py store section default, unknown mode and unknown key`, `tests/test_store_lancedb.py a refused open releases the lock and a retry in another mode succeeds` |
| `ac2` | `tests/test_store_shape.py pinned table names, column names and types and format number`, `tests/test_later_work_rehearsal.py sync-in, sync-out, server-style and quality-style cases through the ports alone`, `tests/protocol_checks.py and tests/test_storage_interfaces.py the ports gain no member` |
| `ac3` | `tests/test_store_phasing_doc.py the statement names the three modes, the one built first and what each later one needs` |

## 7. Alternatives considered

### 7.1 a1: One open path, a process lock, a start-up step and a pinned stored shape — **CHOSEN**

The mode is a store section of Settings; open_store takes a process lock; a small port-level function prepares the index; a pinned snapshot and a written statement hold the design to its phasing.

Add a store section (mode) to Settings and the loader, defaulting to local, and derive the folder from Locations.data_dir. open_store (s1, s5) first takes an exclusive non-blocking operating-system lock on a store.lock file in the folder, kept in core/store_lancedb, refuses a second holder with backend_failed, and releases the lock on a refusal and in a new LanceStore.close. A function prepare_index(reader: GraphReader) in core/maintenance/startup.py calls index_is_current and, when it is false, rebuild_from_entries on the indexer thread, and returns whether it rebuilt. Differences between the modes stay in StoreSettings only. A pinned snapshot test holds the table names, columns and format number, and a rehearsal test drives the ports as the sync, server and quality work would, so a later change that needs a new column or a changed member fails a test and must be decided. A written statement in docs/store-deployment-modes.md says which mode is built first and what each later one needs, and a small test keeps it naming every mode and every later piece. No new protocol is added.

### 7.2 a2: Settings and the written statement only

Add the store section and the statement, leave locking, start-up and shape checks to the memory server module.

Add the store section to Settings and the loader and state the phasing and the later needs in the LLD and in a document. open_store stays as s1 and s5 define it, the single-writer guard stays inside one process, and the server module is told to call index_is_current and rebuild_from_entries and to run one store process. No snapshot or rehearsal test is added; ac2 rests on the written argument.

**Rejected because:** Smallest, but partial on ac2, sc1, k2 and k8: a second process can write the folder until module 6 adds a guard, ac2 rests on a written claim with nothing to fail on a drift, and the two questions handed down by s1 and s2 stay open.

### 7.3 a3: A store class for each mode behind a factory

A LocalStore, a ServerStore and a CacheStore each implement the ports and a factory picks one by mode.

Define three store classes sharing a base, each with its own open rules, personal-entry handling and, for the cache, a table of what has been synchronised, and a factory in the runtime package that returns one by StoreSettings.mode. The cache class adds a sync-state table so that unsent changes can be found, and a read-only open for a second process is added for the server.

**Rejected because:** Violates ac1, sc2 and k10 by making the mode a class, and puts mode-specific state (a sync-state table) into the stored shape.

## 8. References

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-the-entry-and-its-scope`
- **[[c2]]** `doc` `docs/REQUIREMENTS.md#3-memory-entries`
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index`
- **[[c5]]** `doc` `docs/REQUIREMENTS.md#16-deployment`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c7]]** `code` `src/agent_pfc/core/common/users.py`
- **[[c8]]** `doc` `docs/REQUIREMENTS.md#6-projects-and-registration`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c11]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- **[[c12]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- **[[c13]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S005/LLD.md`

## 9. Open questions

- HLD amendment not filed: the HLD lists s9 as depending on sc1 and sc2 only, but prepare_index uses GraphReader of sc3, and this story adds a store section to Settings, a LanceStore.close and a process lock inside s1's package. Decide whether to file a storyBoundary.addConsumer amendment and a record of the added members, or leave them as recorded here.
- D9's merge of phrases whose embeddings are very close is not addable by the store as it stands: s2 keys a phrase by normalized text only. It needs a way to say that two phrase keys are one (for example an additive alias table) and a change to the graph derivation rule. This is the one point where ac2 is only partly met; the decision belongs to the sync design and to the user.
- Sending only unsent shared changes needs the sync module to keep its own outbox of Change objects, since no entry carries a sent mark and the store adds none. The statement document records this.
- The process lock was measured on macOS only (a second process refused, granted after close and after a killed holder). Linux, Windows (msvcrt.locking), a second open in the same process, network file systems and unusual path characters are not measured; testing on Linux and Windows is for another machine.
- The full-text index on names_text (s3) is not checked at open; a missing index stays a backend_failed on search as s3 defines. Whether open should check it is left to the build.
- Who calls prepare_index and close, and on which thread, belongs to the memory server of module 6; this story gives it the functions only. A rebuild at start-up can be long and blocks serving until it ends.
- The store folder name 'store' under data_dir and the statement document's place at docs/store-deployment-modes.md are provisional and may be changed at build.
- The lock holds against a second process, not against a process that ignores the lock file and writes the tables directly; the single-writer rule (k2) remains a convention for such a process.

## Citations

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-the-entry-and-its-scope`
- **[[c2]]** `doc` `docs/REQUIREMENTS.md#3-memory-entries`
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index`
- **[[c5]]** `doc` `docs/REQUIREMENTS.md#16-deployment`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c7]]** `code` `src/agent_pfc/core/common/users.py`
- **[[c8]]** `doc` `docs/REQUIREMENTS.md#6-projects-and-registration`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c11]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- **[[c12]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- **[[c13]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S005/LLD.md`
