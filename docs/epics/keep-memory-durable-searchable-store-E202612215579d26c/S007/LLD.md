<!-- insrc:artifact LLD-5579d26c8d62e65f-s7 -->

# LLD: STORY-5579d26c8d62e65f-s7 — Compact the store on a schedule

## Summary

**Epic:** `keep-memory-durable-searchable-store`
**HLD base run:** `wf-1797861148076-xr2ig4`
**HLD effective hash:** `1f56ef3cc616...`
**Tracker:** [subhagho/agent-pfc#48](https://github.com/subhagho/agent-pfc/issues/48)

This story makes the store tidy itself without holding up writes. A worker thread of its own wakes when a compaction is due and runs a job that works in short batches: each batch takes the store's write lock once, copies a few retired entries to history, removes their search data (vector, keyword text, terms, links, and the edges and phrases only they supported) and deletes the ones whose purge is due. Between batches the lock goes to whoever has waited longest, so the indexer thread's queued writes go ahead; readers never wait. After the batches the job removes old table versions one table at a time and records the run. What moves, what is due and when to wake are pure functions in core/maintenance, the loop and the thread are in core/compaction, and every step can be repeated, so a stop or failure part-way is finished by the next run. A retired entry stays as a blank row in the active store for 7 days by default before it is purged; history is never removed. The store takes no recorder: the job returns counts and module 6 records them.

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

**Rollout phase:** Phase C — Search, scope, models and compaction
**Owns:** `sc5` (Maintenance and deletion contract)
**Consumes:** `sc1` (Entry write contract), `sc3` (Phrase graph contract)

**Adjacent scope (owned by other stories — do NOT implement here):**
- `s1`: The new backend package core/store_lancedb with its entries and history tables, the checkpoint and project tables, atomic application of a change and the single-writer precondition. The safe-name encoding of user ids and the SQL-free filter construction used by every query. The embedding identity pin. The in-memory implementation and the shared contract test that both implementations run. Also the architecture-table rows for core/store_lancedb, core/retrieval and core/maintenance, and the lancedb and Arrow dependencies. Because this is the XL story, the LLD should split its work into the reopened definitions, the backend skeleton and the contract test, without changing the Epic's graph. — owns `sc1`, `sc2`
- `s2`: The phrases and edges tables, keying of phrases by normalized text, storing an entry's phrases and links in the same atomic change as the entry, the rebuild from stored entries, and the way the edge table leaves room for a provenance table later. — owns `sc3`
- `s3`: Vector search over entries and phrases, keyword search over tagged names with loose matching and exact-first ranking, the fetch limits, the result limit, the optional threshold and the cut counts. The pure core/retrieval package begins here with the limits, ranking and cut rules. — owns `sc4`
- `s4`: In core/retrieval: the walk over meaning edges with best-path score, per-hop factor and depth, the return of an exception with the rule it limits, and the preferred-only filter for competing entries (asking user's own entry first, then the latest stated). The filter is a pure function that module 6 also calls on merged results. Defaults for depth and factor are settings values, replaced after the quality story.
- `s5`: Proving every read goes through the visibility rule, including reads through shared phrase edges, the case-insensitive treatment of user ids, and the refusal of personal entries by a store whose mode does not accept them.
- `s6`: Refusal of vectors of another embedding identity on write and on search, and the replace-all step with its all-or-nothing behaviour. — owns `sc6`
- `s8`: Deleting a project's entries, history and search data in the order the maintenance rules set, removing phrases left without entries, leaving global entries and other projects untouched, and completing after a failure.
- `s9`: Opening the store for each mode from settings, the written statement of what is built first and what each later mode needs, and a check against the ports that the sync, server and quality work can be added without a change to the stored shape.

## 2. Contract details

**Surface level:** internal-shared

### 2.1 `Maintenance.compact`

```typescript
def compact(self, now: str, purge_after_days: int | None, *, max_entries: int) -> CompactionBatch
```

**Parameters:**
- `now: str` — The time of the run, as ISO 8601 text in UTC, the form retired_at is kept in.
- `purge_after_days: int | None` — How many whole days a moved entry stays as a blank row in the active store after its retirement; None keeps it, 0 purges it in the same batch (direct calls and tests; the settings loader accepts one or more). History rows are never purged.
- `max_entries: int` — The most retired entries this batch handles; at least one. It bounds how long the batch holds the write lock.

**Returns:** `CompactionBatch` — Counts of this batch: moved_to_history (retired entries whose search data this batch removed, each with its history row in place), purged (rows deleted from the active store), and more (true when retired entries that still need work remain beyond those this batch handled).

**Errors:**
- `Failure(invalid_input)` when now is not a time, purge_after_days is negative, max_entries is below one, or a stored retired_at cannot be read; the message names the argument or 'retired_at' and never repeats the value
- `Failure(backend_failed)` when A table cannot be read or written, or the write lock was not obtained within write_wait_seconds; the steps done stay valid and a repeat finishes the work

**Preconditions:**
- Called by the compaction thread, through CompactionJob; the write lock of s1 keeps it apart from the indexer thread's writes, so the caller does not coordinate.
- The store is open and its index is current.

**Postconditions:**
- One batch is one hold of the write lock for the whole call; the rows, the plan and the records it needs are read inside the lock, so no write can change them between the read and the steps.
- The batch takes the retired rows that still need work in order of retired_at and then id, up to max_entries.
- The steps run in a fixed order and each can be repeated: history rows upserted by id; edges, then phrases; links and terms; the vector, names_text and name_keys set to NULL; rows that are due and have a history row deleted from the active store.
- Edges are removed before the phrases they name, so a reader never meets an edge to a missing phrase.
- Every entry of the batch that had search data has none, has a history row with the same written_by, retired_by and retired_at, and is no longer a source of phrases, edges, terms or links.
- No history row is changed or removed.
- A retired row is deleted from the active store only when its history row exists and due_for_purge is true.
- After a failure at any step a repeat finishes the work; an entry is never in neither place and never has both a history row and search data.
- The counts are those of this call; after a failure the sum of two calls is not asserted, the stored state after the finishing run is.
- Works on the current generation: the GenerationSnapshot of s6 is read at the start of the batch, so a batch never mixes tables of two generations.

### 2.2 `Maintenance.maintained_tables`

```typescript
def maintained_tables(self) -> tuple[str, ...]
```

**Returns:** `tuple[str, ...]` — The names of the tables whose old versions compaction removes: the current generation's entries, terms and phrases tables, the history table and the store tables, in a fixed order.

**Errors:**
- `Failure(backend_failed)` when The store metadata cannot be read

**Preconditions:**
- The store is open.

**Postconditions:**
- A read; it does not take the write lock.
- The list is as of the call; a generation switch afterwards can make a name stale, which tidy_versions tolerates.

### 2.3 `Maintenance.tidy_versions`

```typescript
def tidy_versions(self, table: str, keep_versions_minutes: int) -> TidyResult
```

**Parameters:**
- `table: str` — One of the names from maintained_tables.
- `keep_versions_minutes: int` — Table versions younger than this many minutes are kept, so a reader that started within the window finishes; at least one.

**Returns:** `TidyResult` — versions_removed for this table (from the version list before and after, since the library returns no count) and failed, true when the library call for this table raised.

**Errors:**
- `Failure(invalid_input)` when keep_versions_minutes is below one
- `Failure(backend_failed)` when The table list cannot be read, or the write lock was not obtained within write_wait_seconds

**Preconditions:**
- The store is open.

**Postconditions:**
- One hold of the write lock for one table.
- A table that no longer exists, for example after a generation switch between batches, gives zero removed and failed false.
- A failure of the library's cleanup call for the table is caught and reported as failed true; it is not raised, because the data moves are done.
- Never removes a version younger than the window.

### 2.4 `Maintenance.record_compaction`

```typescript
def record_compaction(self, now: str) -> None
```

**Parameters:**
- `now: str` — The time of the run that completed.

**Returns:** `None` — store_meta.last_compacted holds now.

**Errors:**
- `Failure(invalid_input)` when now is not a time
- `Failure(backend_failed)` when The store metadata cannot be written, or the write lock was not obtained within write_wait_seconds

**Preconditions:**
- The run completed: every batch and every table of it was done.

**Postconditions:**
- One short hold of the write lock; a failed or stopped run does not call it, so last_compacted never moves for an incomplete run.

### 2.5 `Maintenance.last_compacted`

```typescript
def last_compacted(self) -> str | None
```

**Returns:** `str | None` — The now of the last run that completed, or None when none has.

**Errors:**
- `Failure(backend_failed)` when The store metadata cannot be read

**Preconditions:**
- The store is open.

**Postconditions:**
- A read; it does not take the write lock.

### 2.6 `CompactionJob.run`

```typescript
class CompactionJob: def __init__(self, maintenance: Maintenance, settings: CompactionSettings) -> None; def run(self, now: str, should_stop: Callable[[], bool]) -> CompactionResult
```

**Parameters:**
- `now: str` — The time of the run, used for every batch and for last_compacted.
- `should_stop: Callable[[], bool]` — Asked between the holds of the lock; when it returns true the run stops there.

**Returns:** `CompactionResult` — The totals of the run: moved_to_history, purged, versions_removed, version_cleanup_failed and completed (false when the run stopped early).

**Errors:**
- `Failure(invalid_input)` when now is not a time; the settings were checked when built
- `Failure(backend_failed)` when A batch, a table cleanup read, or the record write fails, the write lock is not obtained in time, or a batch handled nothing while it said more remained; the work done stays valid and last_compacted is not written

**Preconditions:**
- The store is open and no other job runs on it; the worker runs one at a time.

**Postconditions:**
- Calls Maintenance.compact with settings.batch_entries until more is false, then tidy_versions for each of maintained_tables, then record_compaction only when every one of them was done.
- now is fixed for the whole run.
- should_stop is asked before each batch and each table; a stopped run returns completed false with the counts so far, leaves the store consistent and does not call record_compaction.
- Between two holds the job holds nothing, so a write that waited for the lock goes ahead before the job's next request.
- A repeat after a complete run returns zero counts.

### 2.7 `CompactionWorker.start`

```typescript
class CompactionWorker: def __init__(self, job: CompactionJob, maintenance: Maintenance, settings: CompactionSettings, clock: Callable[[], str], on_result: Callable[[CompactionResult], None], on_failure: Callable[[Failure], None]) -> None; def start(self) -> None
```

**Returns:** `None` — A daemon thread named for compaction is running.

**Errors:**
- `Failure(invalid_input)` when The worker was already started

**Preconditions:**
- The store is open; module 6 builds the worker with the callbacks that record counts and failures.

**Postconditions:**
- The thread waits seconds_until_due on a stop event, then runs the job with the clock's now, calls on_result with the totals or on_failure with the Failure, and waits again.
- After a failed run, including a read of last_compacted that failed, it waits one interval before the next try, from its own memory of the failure time.
- An unexpected exception at the thread boundary is converted into Failure(backend_failed) with the cause chained and handed to on_failure; the thread goes on.
- The callbacks run on the compaction thread and must not raise.

### 2.8 `CompactionWorker.stop`

```typescript
def stop(self, timeout_seconds: float) -> bool
```

**Parameters:**
- `timeout_seconds: float` — The longest to wait for the thread to end.

**Returns:** `bool` — True when the thread has ended; false when a batch was still running at the timeout.

**Postconditions:**
- Sets the stop event, which ends a wait at once and makes a running job stop at its next boundary, so it waits for at most the batch in progress.
- Safe before start and when called twice.
- Module 6 calls it before the store is closed.

### 2.9 `seconds_until_due`

```typescript
def seconds_until_due(last_compacted: str | None, last_failed: str | None, now: str, interval_minutes: int) -> float
```

**Parameters:**
- `last_compacted: str | None` — From Maintenance.last_compacted.
- `last_failed: str | None` — When the worker's last run failed, or None.
- `now: str` — The current time as ISO 8601 text in UTC.
- `interval_minutes: int` — CompactionSettings.interval_minutes.

**Returns:** `float` — 0 when a run is due: nothing has completed and no failure is within one interval, or a completed run is one interval old; otherwise the seconds until it is, never more than one interval.

**Errors:**
- `Failure(invalid_input)` when A time cannot be read or interval_minutes is below one

**Postconditions:**
- Pure: no clock and no thread; the worker calls it with the store's last_compacted and its clock.
- A failure later than the last completed run delays the next run to one interval after the failure.
- A now earlier than a stored time never waits longer than one interval.

### 2.10 `due_for_purge`

```typescript
def due_for_purge(retired_at: str, now: str, purge_after_days: int | None) -> bool
```

**Parameters:**
- `retired_at: str` — When the entry was retired.
- `now: str` — The time of the run.
- `purge_after_days: int | None` — As in compact.

**Returns:** `bool` — False when purge_after_days is None; otherwise True when now is at least purge_after_days days after retired_at.

**Errors:**
- `Failure(invalid_input)` when retired_at or now is not a time, or purge_after_days is negative; the message names the argument

**Postconditions:**
- Pure; a value of 0 is due as soon as the entry is retired; a now earlier than retired_at is never due.

### 2.11 `orphaned_phrases`

```typescript
def orphaned_phrases(candidates: Collection[str], remaining: Iterable[EntryRecord]) -> tuple[str, ...]
```

**Parameters:**
- `candidates: Collection[str]` — Phrase keys that may have lost their support: the keys the removed entries' records name.
- `remaining: Iterable[EntryRecord]` — The records of every stored entry other than the removed ones, whatever its status; the backend may read only those that name a candidate, which must give the same answer.

**Returns:** `tuple[str, ...]` — The candidates that no remaining record names, as a term or in a link, in sorted order.

**Postconditions:**
- Pure; the HLD sketch took edges, which carry no record of who contributed them, so it takes the records s2 keeps; s8 uses the same rule after a project deletion.

### 2.12 `plan_graph_removal`

```typescript
def plan_graph_removal(moved: Iterable[EntryRecord], remaining: Iterable[EntryRecord], moved_ids: AbstractSet[str]) -> GraphRemoval
```

**Parameters:**
- `moved: Iterable[EntryRecord]` — The records (terms and links) of the entries that leave the search index in this batch.
- `remaining: Iterable[EntryRecord]` — The records of every stored entry that is not moved in this batch, whatever its status.
- `moved_ids: AbstractSet[str]` — The ids of the entries that leave the index.

**Returns:** `GraphRemoval` — The edges to delete: those the moved records give that no remaining record also gives, and every edge a remaining record gives that names a moved entry; and the phrases to delete: those of orphaned_phrases over the phrases the moved records name.

**Postconditions:**
- Pure; built on derive_graph of s2, so what is left equals what a rebuild from the remaining records gives.
- A phrase shared with a remaining record keeps its row and its vector.
- Correct for any split of the retired entries into batches: a phrase shared by retired entries of two batches goes with the later one.

### 2.13 `plan_compaction`

```typescript
def plan_compaction(rows: Sequence[RetiredRow], now: str, purge_after_days: int | None, max_entries: int) -> CompactionPlan
```

**Parameters:**
- `rows: Sequence[RetiredRow]` — The retired rows of the current entries table: id, retired_at, whether the vector is already blank and whether a history row exists.
- `now: str` — The time of the run.
- `purge_after_days: int | None` — As in compact.
- `max_entries: int` — The most rows in the plan; at least one.

**Returns:** `CompactionPlan` — From the rows that still need work (not yet in history, not yet blank, or due and in history), ordered by retired_at and then id and cut at max_entries: the ids to copy to history, the ids whose search data goes, the ids to purge (in history or in the copy set, and due), each sorted, and more, true when rows needing work were left out.

**Errors:**
- `Failure(invalid_input)` when A time cannot be read, purge_after_days is negative, max_entries is below one, or two rows have the same id; the message names the field

**Postconditions:**
- Pure; no id is in the purge set without being in the history set or already in history.
- The same rows give the same plan, so a repeat after a failure plans only what is left, and a row that needs no work is never in a plan.
- Following the plans batch after batch ends, because each plan removes work from the rows it takes.

### 2.14 `CompactionSettings`

```typescript
@dataclass(frozen=True, kw_only=True) class CompactionSettings: interval_minutes: int = 360; purge_after_days: int | None = 7; keep_versions_minutes: int = 60; batch_entries: int = 100
```

**Parameters:**
- `interval_minutes: int` _(optional)_ — Minutes between compactions; a whole number of at least 1.
- `purge_after_days: int | None` _(optional)_ — Whole days a moved entry stays as a blank row before it is purged, 7 by default; None keeps it; at least 1 in settings.
- `keep_versions_minutes: int` _(optional)_ — The window in which old table versions are kept; at least 1, 60 by default.
- `batch_entries: int` _(optional)_ — The most retired entries one batch handles, so one hold of the write lock is short against write_wait_seconds; at least 1, 100 by default.

**Returns:** `CompactionSettings` — Read from the compaction section by the loader as the other fields are.

**Errors:**
- `Failure(invalid_input)` when A field is not a whole number of at least 1 (a boolean is refused); purge_after_days may also be None

**Postconditions:**
- The history is never purged whatever purge_after_days says.

## 3. Data model changes

### 3.1 `core/maintenance` — new

A new pure package that imports only core/common and core/utils. It holds due_for_purge, seconds_until_due, orphaned_phrases, plan_graph_removal, plan_compaction and the types RetiredRow, CompactionPlan and GraphRemoval. It starts no thread, reads no clock, file or store, and its rows are built by the backend.

```
+ due_for_purge, seconds_until_due, orphaned_phrases, plan_graph_removal, plan_compaction
+ RetiredRow(id, retired_at, blank, in_history), CompactionPlan(history_ids, removal_ids, purge_ids, more), GraphRemoval(edges, phrases)
```

**Call sites:**
- `tests/test_architecture.py`

### 3.2 `core/compaction` — new

A new package for the job and the thread. It imports core/common, core/utils, core/maintenance and the standard library's threading, and no storage library and no recorder. CompactionJob holds the loop, CompactionWorker the thread; both talk to the store only through the Maintenance protocol, so the in-memory store and a scripted fake run them in tests.

```
+ CompactionJob(maintenance, settings).run(now, should_stop)
+ CompactionWorker(job, maintenance, settings, clock, on_result, on_failure).start() / .stop(timeout_seconds)
```

**Call sites:**
- `tests/test_architecture.py`

### 3.3 `Maintenance` — new

A protocol beside CompactionResult in core/common/storage.py with compact, maintained_tables, tidy_versions, record_compaction and last_compacted. EntryStore inherits it and keeps every member it had; compact moves from EntryStore to Maintenance and becomes one batch. delete_project is not a member: it stays on ProjectStore, where s1 put it, and s8 changes its return type.

```
+ class Maintenance(Protocol): compact(now, purge_after_days, *, max_entries), maintained_tables(), tidy_versions(table, keep_versions_minutes), record_compaction(now), last_compacted()
~ EntryStore(EntryWriter, EntryLookup, EntrySearch, Maintenance, Protocol)
```

**Call sites:**
- `src/agent_pfc/core/common/storage.py`
- `tests/test_storage_interfaces.py`
- `tests/protocol_checks.py`

### 3.4 `CompactionBatch and TidyResult` — new

Two small result types in core/common/storage.py, checked like CompactionResult: CompactionBatch(moved_to_history, purged, more) and TidyResult(versions_removed, failed). The store takes no recorder; the job adds them up.

```
+ CompactionBatch(moved_to_history: int, purged: int, more: bool)
+ TidyResult(versions_removed: int, failed: bool)
```

**Call sites:**
- `src/agent_pfc/core/common/storage.py`
- `tests/test_storage_definitions.py`

### 3.5 `CompactionResult` — field-add

Now the total of a run, produced by CompactionJob. It gains version_cleanup_failed (a count of tables whose cleanup failed, checked like the others) and completed (false when the run stopped early). The store takes no recorder, so a failed cleanup is counted, not recorded and not raised; module 6 records the totals (HLD observability).

```
+ version_cleanup_failed: int
+ completed: bool
```

**Call sites:**
- `src/agent_pfc/core/common/storage.py`
- `tests/test_storage_definitions.py`

### 3.6 `EntryStore.compact` — invariant-change

The documented behaviour changes: compact no longer purges history older than purge_after_days and is no longer one call for the whole run. It does one batch: it moves retired entries to history, deletes the retired row of the active store when due, and leaves old versions to tidy_versions. History is never removed by compaction, which keeps E10 and k4.

**Call sites:**
- `src/agent_pfc/core/common/storage.py`

### 3.7 `CompactionSettings` — field-modify

purge_after_days defaults to 7 and its comment changes from 'None means history is never purged' to 'None keeps a retired entry's blank row in the active store; history is never purged'; it stays a whole number of one or more in settings. keep_versions_minutes (default 60, one or more) and batch_entries (default 100, one or more) are added and read from the compaction section by the loader as the other fields are. compact itself accepts a purge_after_days of 0 for direct calls and tests.

```
~ purge_after_days: int | None = 7  -- comment
+ keep_versions_minutes: int = 60
+ batch_entries: int = 100
```

**Call sites:**
- `src/agent_pfc/core/common/settings.py`
- `src/agent_pfc/core/config/loader.py`
- `tests/test_config.py`
- `tests/test_settings.py`
- `tests/test_runtime_factory.py`

### 3.8 `entries table (current generation)` — field-modify

The vector column of s1 and the two keyword columns names_text and name_keys of s3 are nullable. A retired row whose three columns are NULL is a blank stub; every search filters on status active, so it is never reached, and the full-text index on names_text ignores NULL. s6's replace_vectors copies a stub with a NULL vector as it already states.

```
~ vector fixed_size_list[dimension] -> nullable
~ names_text string -> nullable
~ name_keys string -> nullable
```

**Call sites:**
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S003/LLD.md`
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S006/LLD.md`

### 3.9 `history table` — field-add

Written by compaction with the columns s1 gave it (id, status, reach, project, module_key, user_key, entry_json, written_by, retired_by, retired_at; no vector and no name columns): one row per retired entry, upserted by id, with written_by, retired_by and retired_at as stored, so that deletion (s8) and the personal check (s5) can read the scope columns. A row is never changed or removed by compaction.

**Call sites:**
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S005/LLD.md`

### 3.10 `store_meta` — field-add

The key last_compacted holds the now of the last completed compaction, written by record_compaction after every batch and every table of the run. The keys of the table are format, pin, generation, index_format and last_compacted.

```
store_meta(key, value)  -- keys: format, pin, generation, index_format, + last_compacted
```

**Call sites:**
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S006/LLD.md`

### 3.11 `LanceStore._version_window` — new

A private method of the LanceDB store, in core/store_lancedb, that turns keep_versions_minutes into the time window handed to the library. Tests replace it to use a window other than whole minutes, such as zero; no public hook is added.

**Call sites:**
- `tests/test_store_lancedb.py`

### 3.12 `WRITE_METHODS` — field-add

Rows for compact, tidy_versions and record_compaction in the table of writing methods that s1 keeps in the store test, so each takes the write lock and the test proves a second write waits for it and goes ahead in arrival order. s1 listed compact; the other two are added by the batching.

**Call sites:**
- `tests/test_store_contract.py`
- `tests/test_store_lancedb.py`

## 4. Interaction with shared contracts

| Contract | Role | How |
| :--- | :--- | :--- |
| `sc5` | implements | Maintenance.compact and CompactionResult are as the HLD sketches, with batching added: compact does one batch with a max_entries argument and returns CompactionBatch, tidy_versions, record_compaction, maintained_tables and last_compacted are added, and CompactionResult is the run's total with version_cleanup_failed and completed. due_for_purge is as sketched and orphaned_phrases takes records because edges carry no contributor. delete_project is not on Maintenance: s1 keeps it on ProjectStore, s8 changes it, and the HLD sketch is amended (draft AMD-5). The sketch's 'indexer thread only' is replaced by requirements 0.16: the compaction thread writes, one write at a time through the write lock; a methodAdd amendment for tidyVersions is proposed in step s5. |
| `sc1` | consumes | Reads the retired rows that apply wrote (status retired, written_by, retired_by, retired_at) and changes only the vector and keyword columns of a retired row and its existence; apply is not called and no result changes. The id of a purged entry is kept through the history row, so apply still refuses it. Uses the write lock of s1 as provided: every method of Maintenance that writes holds it for one call, and none takes it twice. |
| `sc3` | consumes | Removes edges, phrases, links and terms of the moved entries with the derive_graph rule of s2, over the records of the current generation's tables; neighbours and rebuild_from_entries are not changed and a rebuild after compaction equals the index compaction leaves. |

## 5. Error paths

**Error cases**

- **A batch stops after the history rows are written and before the search data is removed** (recoverable)
  - Detection: On the next batch plan_compaction reads each retired row and finds its vector not blank, and the history lookup finds its row already there.
  - Response: The history upsert by id writes nothing new for those rows; the graph removal, the record removal and the blanking are done, and the rows count as moved in that batch.
  - User impact: No entry is lost and none is kept twice as active data; search skipped the rows throughout because it filters on status active.
- **A batch stops after the edges and phrases are removed and before the terms and links are removed** (recoverable)
  - Detection: The row is not yet blank, so the next batch plans it again; the removal plan is built from the terms and links still stored and part of its edges and phrases are already gone.
  - Response: Deleting rows that are not there is a no-op, the terms and links are then removed and the row is blanked.
  - User impact: None; a rebuild during that time leaves out the retired entry as s2 specifies, and a reader never met an edge to a missing phrase because edges go first.
- **A batch stops after the terms and links are removed and before the row is blanked** (recoverable)
  - Detection: The row is not blank, so the next batch plans it again, but it has no records left, so the moved records are empty.
  - Response: The graph removal still removes every edge a remaining record gives that names the moved id, nothing else is left to delete, and the row is blanked.
  - User impact: None.
- **A batch stops after a row is blanked and before due rows are deleted** (recoverable)
  - Detection: The next batch's plan finds a retired row, blank, with a history row and due_for_purge true.
  - Response: The row is deleted and nothing else is repeated; the batch counts it as purged and not as moved.
  - User impact: The stub stays a little longer in the active store, returned by entry(id) as retired.
- **A retired row due for purge has no history row** (recoverable)
  - Detection: plan_compaction finds a due row whose history flag is false and puts it in the history set before the purge set; the backend checks for the history row again before it deletes.
  - Response: The history row is written first, then the active row is deleted. If the history write fails, the delete is not made.
  - User impact: An entry is never removed from the active store without a history copy.
- **A table cannot be read or written during a batch, for example the disk is full** (recoverable)
  - Detection: The library call raises and the backend wraps it inside the hold of the write lock.
  - Response: Failure(backend_failed); the lock is released on the way out, the steps done stay valid, the job stops without calling record_compaction, and the worker passes the Failure to on_failure and waits one interval.
  - User impact: Compaction is late; search and the indexer's writes are not affected.
- **A compaction request waits for the write lock longer than write_wait_seconds, for example behind s6's replace-all or a project deletion** (recoverable)
  - Detection: WriteLock.hold of s1 leaves the queue when its timeout passes, and the store wraps it as Failure(backend_failed) naming the field store.writer.
  - Response: Nothing was held and nothing is written by that request; the job stops with the Failure, the earlier batches stay valid and the worker retries after one interval.
  - User impact: Compaction is late; the other write is not disturbed.
- **A batch holds the write lock so long that a write of the indexer thread waits past write_wait_seconds** (recoverable)
  - Detection: The indexer's WriteLock.hold times out while a batch of this story holds the lock; the batch itself is not told.
  - Response: The indexer's apply fails with Failure(backend_failed) naming store.writer and writes nothing, and its caller applies the change again; the batch completes. batch_entries is the control: one batch handles at most that many entries, so the hold is short against the limit.
  - User impact: A retryable failure on a write, only if batch_entries is set too large for the store's speed.
- **now, purge_after_days, max_entries or keep_versions_minutes is invalid, or a retired row has no readable retired_at** (recoverable)
  - Detection: The pure rules parse the time and check the numbers before any table is written; a stored retired_at that cannot be read is found when plan_compaction parses it, before any write of the batch.
  - Response: Failure(invalid_input) naming the argument or 'retired_at', never the value; for a bad stored value nothing is written by that batch and the row is named by its position, not its text.
  - User impact: No run happens with a bad argument; a bad stored row stops compaction until it is looked at, and the worker reports it and retries after an interval.
- **A batch handles no entry although it reports that more remain** (recoverable)
  - Detection: CompactionJob compares the batch's counts with the previous plan and sees moved_to_history and purged both zero while more is true.
  - Response: The job stops with Failure(backend_failed) naming the field compaction.progress, without calling record_compaction, so the loop cannot spin.
  - User impact: A reported failure instead of a run that never ends; the stored state is whatever the batches finished.
- **A reader that started before a cleanup is still reading a table version older than the window** (recoverable)
  - Detection: The library raises on the removed version when the reader asks for more of it, and the read wraps the error.
  - Response: That read fails with Failure(backend_failed); the next read uses the current version. Compaction does not wait for readers, because the library cannot name them.
  - User impact: A read slower than keep_versions_minutes (default 60) can fail and be repeated.
- **Removing old versions fails for one table** (recoverable)
  - Detection: The library call that removes old versions raises for that table, and tidy_versions catches it there.
  - Response: The result has failed true, the job adds it to version_cleanup_failed, the other tables are still cleaned, the run goes on to record_compaction and returns its counts without raising, since the data moves are done. The store has no recorder; the caller records the counts.
  - User impact: Disk is used longer; the next run tries again.
- **The current generation changes between two batches, so a table name from maintained_tables no longer exists** (recoverable)
  - Detection: tidy_versions finds the table missing from the table list; compact reads the GenerationSnapshot at the start of every batch.
  - Response: tidy_versions returns zero removed and failed false for the missing table; each batch works on one generation's tables, and the next batch reads the new snapshot. Stale generations are left to s6.
  - User impact: None.
- **The worker is stopped while a run is in progress** (recoverable)
  - Detection: CompactionJob asks should_stop before each batch and each table and finds the stop event set.
  - Response: The job returns completed false with the counts so far at that boundary and does not call record_compaction; the worker ends its thread.
  - User impact: The store is consistent; the next worker starts a run again because last_compacted did not move.
- **An unexpected exception, not a Failure, escapes the job on the compaction thread** (recoverable)
  - Detection: CompactionWorker wraps the job call at the thread boundary and catches Exception there.
  - Response: It is converted into Failure(backend_failed) with the cause chained and passed to on_failure; the worker waits one interval and goes on.
  - User impact: The thread does not die silently; module 6 sees the failure and records it.
- **The store is closed while the worker still runs** (recoverable)
  - Detection: A read of last_compacted or a batch raises backend_failed on the closed store.
  - Response: The failure goes to on_failure and the worker retries after an interval; it is a lifecycle mistake of the caller, so module 6 calls stop before it closes the store and s9's close takes the write lock.
  - User impact: A reported failure, no damage; the closing order is fixed in module 6 and s9.
- **A callback given to the worker raises** (terminal)
  - Detection: The exception escapes on the compaction thread, outside the worker's guard around the job.
  - Response: The thread ends and the exception goes to the thread's exception hook; no further run happens until module 6 starts a new worker.
  - User impact: Compaction stops; the contract forbids it and module 6's callbacks are written not to raise.

**Edge cases**

| Input | Expected |
| :--- | :--- |
| purge_after_days is None | Retired entries are moved and blanked and stay as blank stubs in the active store; nothing is deleted from it, and history is complete. |
| purge_after_days is the default 7 and an entry was retired six days ago, then seven days ago | At six days it is moved and stays a blank stub; once seven days have passed a run deletes the stub from the active store and history keeps the entry. |
| purge_after_days is 0 on a direct call | A retired entry is copied, blanked and deleted from the active store in the same batch (moved and purged both count it), and entry(id) then returns None while apply still refuses the id. The settings loader refuses 0, so a scheduled run never passes it. |
| 250 retired entries and batch_entries 100 | Three batches of 100, 100 and 50 in order of retired_at and id; the first two report more true and the third false; the lock is released between them. |
| An apply of the indexer thread is waiting while a batch runs | It waits for that batch only and goes ahead before the job's next request for the lock, because the lock serves the longest waiter first; the apply is not lost and its order against other waiting writes is kept. |
| A change retires an entry between two batches of one run | The next batch of the same run plans it, since each batch reads the retired rows again inside its own hold; or the next run does, with the same result. |
| A change adds an entry whose phrase an earlier batch removed | The apply writes the phrase again as s2 specifies; no plan is held across batches, so no stale plan removes it. |
| A retired entry whose phrase is shared with an active entry | The phrase row and its vector stay; only the edges that name the retired entry are removed. |
| A retired entry whose phrases only it named | Its edges and phrases are removed, so a phrase search no longer reaches a phrase with no entry. |
| Two retired entries share a phrase and land in different batches | The first batch keeps the phrase because the other's records still name it; the second batch finds it unsupported and removes it, so the final state equals one batch. |
| An active entry holds a link to an entry that is moved later | The edge of that link is removed with the moved entry; the active entry's link record stays and a rebuild leaves the edge out. |
| A store with no retired entries | One batch handles nothing and reports more false; old versions are trimmed per table and last_compacted is recorded; the counts for moved and purged are zero. |
| A retired entry is moved in one run and its purge becomes due in a later run | The later run deletes its blank row and writes nothing to history, since the row is there already; it counts one purged and none moved. |
| A personal retired entry | Its history row keeps the user column as stored, so the personal check of s5 and the deletion of s8 can still see it. |
| last_compacted is None when the worker starts | seconds_until_due is 0 and the first run starts at once; a run that failed five minutes ago with an interval of 360 minutes waits 355 minutes. |
| The clock reads earlier than last_compacted or retired_at | seconds_until_due never waits longer than one interval and a purge is not due, whatever the days; no failure is raised. |
| A store that was re-embedded and holds blank stubs | The stubs were copied with a NULL vector by replace_vectors; compact finds them blank, plans nothing for them but their purge, and the new generation's tables are the ones it works on. |
| A reader starts while a batch is half done | It reads the last committed version of each table; retired entries are filtered by status, so the result is the same as before the batch, and no read waits. |

**Invariants to preserve**

- A retired entry moves to history without its embeddings, those of its related terms, or its keyword index, and history is never purged except by an explicit deletion. [[c2]]
- A compaction job runs on a schedule, on its own thread and in batches; it moves retired entries to history, purges them when due and removes old table versions; reads continue and the indexer thread's writes go ahead between batches; until a retired entry is moved, search skips it. [[c1]]
- The search index only indexes entries and can be rebuilt from them, because the entries are the record. [[c4]]
- The rules for what moves and when to run are pure and in core/maintenance, the loop and the thread are in core/compaction, and the library calls are in the backend package only. [[c10]]

## 6. Test strategy

**Test framework:** `pytest, with mypy for types, as the project already runs; test files named test_*.py under tests/, shared builders and fakes in plain modules beside them (project_builders.py, fake_embedder.py, protocol_checks.py), and the store contract module run against both stores through one fixture`

**Test levels**

- **unit** — Prove the pure rules in core/maintenance, the result types and the settings without a store, a thread or a clock.
  - Subjects: `tests/test_maintenance_rules.py: due_for_purge for None, 0, a day before and after the limit, a clock earlier than retired_at, a negative number and an unreadable time`, `tests/test_maintenance_rules.py: seconds_until_due is 0 with no completed run, 0 at exactly one interval, the remainder before it, one interval after a later failure, never more than one interval when the clock reads earlier than a stored time, and refuses an interval below one or an unreadable time`, `tests/test_maintenance_rules.py: plan_compaction takes only rows that still need work, in order of retired_at and then id, cuts at max_entries and sets more; puts every row without a history row in the history set, every row not yet blank in the removal set, and a due row in the purge set only when it is in history or in the copy set; following plan after plan on the rows each plan left ends with no row needing work; a repeat of the plan on the rows a failed batch left plans only what is left; two rows with one id and max_entries below one are refused`, `tests/test_maintenance_rules.py: plan_graph_removal removes the edges only the moved records give and every edge a remaining record gives that names a moved entry, keeps a phrase that a remaining term or link names with its row, takes the remaining records whatever their status, equals what derive_graph over the remaining records leaves, and gives the same final state for any split of the moved entries into batches`, `tests/test_maintenance_rules.py: orphaned_phrases returns the candidates no remaining record names, sorted`, `tests/test_architecture.py: core/maintenance imports only core/common and core/utils and no thread, clock or storage library; core/compaction imports only core/common, core/utils, core/maintenance and the standard library, and no storage library or recorder`, `tests/test_storage_interfaces.py and tests/test_storage_definitions.py: Maintenance has compact, maintained_tables, tidy_versions, record_compaction and last_compacted, EntryStore inherits it with every member it had, delete_project is not a member, and CompactionBatch, TidyResult and CompactionResult check their counts like the other results`, `tests/test_settings.py and tests/test_config.py: purge_after_days defaults to 7, is refused at 0 by the settings and accepted by compact and may be None; keep_versions_minutes defaults to 60 and batch_entries to 100, each refused below one or as a boolean; the loader reads all four from the compaction section`
  - Fixtures: `tests/project_builders.py builders for entries and records`, `small EntryRecord builders over the phrases and links of s2`
- **unit** — Prove the job and the worker against a scripted store and a fake clock, so no real thread timing is relied on.
  - Subjects: `tests/test_compaction_job.py: against a scripted Maintenance the job calls compact with batch_entries until more is false, then tidy_versions once for each table of maintained_tables, then record_compaction once, and returns the totals including version_cleanup_failed`, `tests/test_compaction_job.py: should_stop true before a batch or between two tables ends the run with completed false, the counts so far and no record_compaction call`, `tests/test_compaction_job.py: a batch with zero moved and zero purged and more true stops the run with a backend_failed Failure naming compaction.progress`, `tests/test_compaction_job.py: a batch that raises stops the run, record_compaction is not called and the earlier counts are not returned as a complete run; a failed tidy result is counted and the run still records`, `tests/test_compaction_job.py: a table the store reports as gone is counted as zero and does not fail the run; now is the same for every call of one run`, `tests/test_compaction_worker.py: with an injected clock and events the worker runs a job when seconds_until_due is 0, waits when it is not, calls on_result with the totals, and stop ends a wait at once and returns true`, `tests/test_compaction_worker.py: a Failure from the job goes to on_failure and the worker waits one interval before it tries again; a plain exception is converted to a backend_failed Failure with its cause and the thread goes on; a failure reading last_compacted is handled the same way`, `tests/test_compaction_worker.py: stop while a scripted batch is in progress waits for that batch and returns true after it, and false when the batch outlasts the timeout; stop before start and a second stop are safe; a second start is refused`, `tests/test_compaction_worker.py: the thread is a daemon with the compaction name`
  - Fixtures: `a scripted fake Maintenance in tests/ that returns queued batches, tidy results and failures`, `a fake clock that returns ISO UTC text and advances on demand`, `threading events so that no test sleeps for a duration`
- **contract** — One suite run against the in-memory store and the LanceDB store, so both compact in the same way and a repeat after a failure finishes the work.
  - Subjects: `tests/test_store_contract.py, compaction section: one batch copies a retired entry to history with the same written_by, retired_by and retired_at, blanks its vector and keyword text, removes its terms, links, edges and only-supported phrases, and no search reaches it (ac1)`, `a phrase shared with an active entry keeps its row, its vector and its edges to that entry (ac1)`, `with purge_after_days None a blank stub stays; with a limit not yet reached it stays; when due it is deleted from the active store while its history row stays, entry(id) returns None and apply still refuses the id (ac2)`, `history rows are identical before and after every batch (ac2)`, `the counts are those of the batch: moved on the batch that blanks, purged on the one that deletes, more true while rows needing work are left (ac2)`, `running the job with a small batch_entries until it completes gives the same stored entries, history, terms, links, edges and phrases as one batch that handles everything (ac1, ac5)`, `a failure injected after each step of a batch in turn (history write, edge removal, phrase removal, link removal, term removal, blanking, purge): the next batch finishes the work, and after the job completes the stored state equals that of an uninterrupted run and a further run returns zero counts; no entry is missing from history and none has both a history row and search data (ac5)`, `a stop requested between batches leaves a consistent state, last_compacted unchanged, and a later run completes with the same final state (ac5)`, `a rebuild from the entries after compaction equals the index compaction left (ac1)`, `after replace_vectors, compact works on the new generation's tables, leaves blank stubs blank and does not touch the old generation (ac1)`, `tidy_versions on a table that does not exist returns zero removed and not failed; record_compaction writes last_compacted and last_compacted reads it back (ac3)`
  - Fixtures: `tests/test_store_contract.py fixture that runs each test against both stores`, `a store populated with active entries, retired entries that share phrases with them, a link from an active entry to a retired one, and a personal retired entry`, `the fault hook of s1 to fail a chosen write step`
- **integration** — Prove what only LanceDB does: the write lock between the two writer threads, readers during a batch, nullable columns, the keyword index after blanking and removal of table versions.
  - Subjects: `tests/test_store_lancedb.py: while a batch holds the write lock, held inside a wrapped table call by an event, an apply from another thread waits, and once the batch ends the apply completes before the next batch starts; the order of lock holds is recorded and asserted (ac4)`, `tests/test_store_lancedb.py: several applies queued while a long run is in progress are all applied, none lost, in the order they asked, between batches (ac4)`, `tests/test_store_lancedb.py: while a batch holds the lock, entry, active_entries and a search return at once with the last committed version, all of the earlier state and none of the half-finished batch, and a retired entry stays out of every result (ac4)`, `tests/test_store_lancedb.py: an apply that waits longer than write_wait_seconds because a batch is held fails with a backend_failed Failure naming store.writer and writes nothing, and the batch then completes; a compact request that waits behind a held replace_vectors fails the same way and writes nothing (ac4)`, `tests/test_store_lancedb.py: compact, tidy_versions and record_compaction are rows of WRITE_METHODS and each takes the write lock (ac4)`, `tests/test_store_lancedb.py: the vector, names_text and name_keys columns are nullable and a vector search, a name search and a phrase search never return a blank stub`, `tests/test_store_lancedb.py: after the job, versions older than the window are removed from every table of the current generation and from history and the store tables, and the count removed equals the drop in list_versions`, `tests/test_store_lancedb.py: with LanceStore._version_window replaced to give a window of zero, every old version is removed, a reader on a removed version fails with a backend_failed Failure and the next read succeeds; with the default window a read started before cleanup finishes (ac3)`, `tests/test_store_lancedb.py: a failed cleanup of one table is counted in version_cleanup_failed, the other tables are cleaned, last_compacted is written and the run does not raise (ac3)`, `tests/test_store_lancedb.py: close and reopen between batches and finish the run (ac5)`, `tests/test_store_lancedb.py: store_meta holds last_compacted after a complete run and not after a failed or stopped one, and seconds_until_due follows it`
  - Fixtures: `a LanceDB store in a temporary directory`, `a test that replaces the private LanceStore._version_window`, `events that hold a batch inside a wrapped table call, so every overlap is certain and no test depends on timing`, `a small batch_entries and a short write_wait_seconds set by the test`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_store_contract.py::test_compaction_moves_a_retired_entry_to_history_without_its_search_data[memory]`, `tests/test_store_contract.py::test_compaction_moves_a_retired_entry_to_history_without_its_search_data[lancedb]`, `tests/test_store_contract.py::test_a_phrase_shared_with_an_active_entry_is_kept`, `tests/test_store_contract.py::test_batches_give_the_same_state_as_one_batch`, `tests/test_store_contract.py::test_compaction_works_on_the_current_generation`, `tests/test_maintenance_rules.py::test_plan_graph_removal_equals_what_derive_graph_leaves`, `tests/test_store_lancedb.py::test_a_blank_stub_is_never_returned_by_any_search` |
| `ac2` | `tests/test_store_contract.py::test_a_due_retired_row_is_deleted_from_the_active_store_and_history_stays[memory]`, `tests/test_store_contract.py::test_a_due_retired_row_is_deleted_from_the_active_store_and_history_stays[lancedb]`, `tests/test_store_contract.py::test_history_rows_are_unchanged_by_compaction`, `tests/test_maintenance_rules.py::test_due_for_purge`, `tests/test_settings.py::test_purge_after_days_defaults_to_seven` |
| `ac3` | `tests/test_store_lancedb.py::test_versions_older_than_the_window_are_removed_and_counted`, `tests/test_store_lancedb.py::test_a_read_started_inside_the_window_finishes_after_cleanup`, `tests/test_store_lancedb.py::test_a_reader_on_a_removed_version_fails_and_the_next_read_succeeds`, `tests/test_store_lancedb.py::test_a_failed_cleanup_is_counted_and_does_not_fail_the_run`, `tests/test_compaction_job.py::test_a_missing_table_is_skipped` |
| `ac4` | `tests/test_store_lancedb.py::test_an_apply_waits_for_a_batch_and_goes_ahead_before_the_next`, `tests/test_store_lancedb.py::test_queued_applies_are_all_applied_in_order_between_batches`, `tests/test_store_lancedb.py::test_reads_return_during_a_batch_with_all_or_none`, `tests/test_store_lancedb.py::test_a_write_past_the_wait_limit_fails_and_writes_nothing`, `tests/test_store_lancedb.py::test_compaction_methods_take_the_write_lock (every compaction row of WRITE_METHODS)`, `tests/test_compaction_worker.py::test_the_worker_is_the_only_caller_and_runs_one_job_at_a_time` |
| `ac5` | `tests/test_store_contract.py::test_a_failure_after_each_step_is_finished_by_the_next_batch[memory]`, `tests/test_store_contract.py::test_a_failure_after_each_step_is_finished_by_the_next_batch[lancedb]`, `tests/test_store_contract.py::test_a_stop_between_batches_leaves_a_consistent_state`, `tests/test_store_contract.py::test_a_second_run_after_a_complete_run_changes_nothing`, `tests/test_store_lancedb.py::test_close_and_reopen_between_batches_finishes_the_run`, `tests/test_compaction_job.py::test_a_stopped_run_does_not_record_and_a_failed_run_does_not_record` |

## 7. Alternatives considered

### 7.1 a1: Pure plan, bounded batches under the write lock, a job and a worker thread of its own, a blank stub until the purge is due — **CHOSEN**

Each batch is one short lock hold planned by pure rules; a job loops the batches and a worker thread runs the job on a schedule.

Pure rules in core/maintenance choose the retired rows that still need work, in a fixed order and up to a batch size, and say whether more remain. The store's compact does one batch inside one hold of s1's write lock: it reads the rows and the records it needs inside the lock, then runs repeatable steps (history rows, edges, phrases, links and terms, blank the three search columns, purge due rows). Old versions are removed one table per lock hold and last_compacted is written in its own hold. A new package core/compaction holds CompactionJob, which loops batches, then the tables, then records the run, checking a stop flag between holds, and CompactionWorker, a daemon thread that sleeps until the next run is due, runs the job and hands the result or the failure to callbacks from module 6. Because the lock is first come first served, the indexer thread's queued writes go ahead between batches. A moved row stays a blank stub until its purge is due; None keeps it.

### 7.2 a2: The whole run in one hold of the write lock on the compaction thread

A thread of its own runs compaction as one call that holds the lock from the first history row to the last cleanup.

The compaction thread calls one store method, compact(now, purge_after_days, keep_versions_minutes), that does what the earlier draft did, from history rows to old-version cleanup and last_compacted, inside a single hold of the write lock. The worker thread only decides when to call it. There are no batches and no job class.

**Rejected because:** Partial on sc5, sc1 and k6: one call holds the write lock for the whole run, so the indexer thread's writes wait for all of it and can fail past write_wait_seconds, and V8 asks for batches.

### 7.3 a3: Batches run on the indexer thread when it is idle

No second writer thread: the indexer thread calls one batch whenever its queue is empty.

The same pure rules and the same batch call as a1, but the indexer thread itself calls compact between the changes it applies, so the store keeps one writer thread and needs no waiting. A scheduler on the indexer thread decides when a batch is due and calls tidy_versions and record_compaction at the end.

**Rejected because:** Partial on ac4, sc5, k2, k6 and k11: batches run on the indexer thread, which is what the Define says and what requirements 0.16 V3 and V8 no longer say, and the scheduling would sit in the indexer loop of module 6.

### 7.4 a4: Move and purge in one step, no blank stub

Each batch copies a retired row to history and deletes it from the active store at once.

Batches as in a1, but a retired row is copied to history and its row, terms, links, edges and orphaned phrases are deleted in the same batch. There is no stub stage, so no column becomes nullable and s1 and s3 are untouched. purge_after_days stays in the signature and has no effect, so purged is always zero.

**Rejected because:** Violates ac2 and is partial on sc5 and k6: a retired row deleted with the move leaves nothing for the purge period, and its 7-day default, to do.

## 8. References

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-service-and-storage`
- **[[c2]]** `doc` `docs/REQUIREMENTS.md#3-memory-entries`
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c12]]** `code` `src/agent_pfc/core/common/settings.py`
- **[[c13]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- **[[c14]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- **[[c15]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S003/LLD.md`
- **[[c16]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S006/LLD.md`
- **[[c17]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S005/LLD.md`

## 9. Open questions

- HLD amendments. The draft AMD-5 (fieldRemove of deleteProject from sc5, since delete_project stays on ProjectStore) is filed from the earlier run of this story. Step s5 of this run proposes sharedContract.methodAdd of tidyVersions on sc5 for the batching. Both are drafts until the user decides. The HLD lines that compaction is called through the indexer thread, and the sc1, sc3 and sc5 comments 'indexer thread only', are superseded by requirements 0.16 V3 and V8 and are corrected in the HLD clean-up.
- The Define's s7 text (ac4: writes through the indexer thread and never beside it; the functional requirement 'writes only through the indexer thread') and the epic constraints k2 and k6 still use the one-writer wording. This LLD follows requirements 0.16: the compaction thread writes, one write at a time through s1's write lock. Correcting the Define is the user's call.
- Neighbour wording. s3's LLD does not say that names_text and name_keys are nullable; s3's build makes them so for the blank stub, and the cross review of s3's text is the user's to schedule. s1 already allows a NULL vector.
- Other holders of the lock. s6's replace-all and s8's project deletion hold the write lock for their whole call. A compaction request that waits behind one longer than write_wait_seconds fails and is retried one interval later, and an indexer write that waits behind a long deletion fails the same way. s8's revision should keep its holds short or batch them.
- Lifecycle. Module 6 builds the worker with callbacks that record the returned counts and failures through the activity recorder, starts it after the store opens and stops it before the store closes; s9's close should take the write lock so no batch is in flight when the store closes. With nothing compacted yet the first run starts as soon as the worker starts.
- batch_entries (100) and write_wait_seconds (60) are starting values, not measured. Each batch reads the light columns of every retained retired row, which grows with the number of blank stubs kept for 7 days. Both are to be measured after the build.
- Old table versions are removed by age, not by knowing the readers: a read that outlives keep_versions_minutes (default 60) can fail and be repeated. The spike (LanceDB 0.42.1, macOS, outside the project) showed that optimize returns no counts, so versions_removed comes from list_versions before and after, and that a handle opened before cleanup kept reading, which may be a cache. Linux and Windows, large tables and the keyword index after a column is set to NULL are not measured; Linux and Windows testing is the user's.
- Nothing reads history. After a purge entry(id) returns None, so a caller cannot see an old entry's text or replaced_by; V7 (list and retire entries) is Proposed and module 6 may need a history read. It is not designed here.
- Audit notes from step s8, graded partial: some call sites name new packages, test files and a private seam that this story introduces, the new names (tidy_versions, record_compaction, maintained_tables, CompactionJob, CompactionWorker, seconds_until_due, plan_compaction) are owned by this story, and the invariants cite requirement anchors, not code, because the code does not exist yet.

## Citations

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-service-and-storage`
- **[[c2]]** `doc` `docs/REQUIREMENTS.md#3-memory-entries`
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c12]]** `code` `src/agent_pfc/core/common/settings.py`
- **[[c13]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- **[[c14]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- **[[c15]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S003/LLD.md`
- **[[c16]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S006/LLD.md`
- **[[c17]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S005/LLD.md`
