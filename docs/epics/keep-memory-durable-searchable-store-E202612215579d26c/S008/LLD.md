<!-- insrc:artifact LLD-5579d26c8d62e65f-s8 -->

# LLD: STORY-5579d26c8d62e65f-s8 — Delete a removed project's memory

## Summary

**Epic:** `keep-memory-durable-searchable-store`
**HLD base run:** `wf-1797861148076-xr2ig4`
**HLD effective hash:** `1f56ef3cc616...`
**Tracker:** [subhagho/agent-pfc#49](https://github.com/subhagho/agent-pfc/issues/49)

This story makes the deletion of a project's memory complete, repeatable and gentle on the other writers. delete_project works in batches: each pass takes the store's write lock once, removes up to a batch of the project's entries with their history, terms, links, edges and the phrases that lose all support, and lets go, so the indexer thread and the compaction thread take turns between passes. Which entries belong to the project and how a batch is cut are pure rules in core/maintenance; the graph removal is the one s7 uses, with every stored entry of any status counted as support for a phrase. The call returns counts of its own work for the caller to record, and repeating it after a failure finishes the job.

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

**Rollout phase:** Phase D — Graph walk and project deletion
**Consumes:** `sc1` (Entry write contract), `sc2` (Store mode and visibility rule), `sc3` (Phrase graph contract), `sc5` (Maintenance and deletion contract)

**Adjacent scope (owned by other stories — do NOT implement here):**
- `s1`: The new backend package core/store_lancedb with its entries and history tables, the checkpoint and project tables, atomic application of a change and the single-writer precondition. The safe-name encoding of user ids and the SQL-free filter construction used by every query. The embedding identity pin. The in-memory implementation and the shared contract test that both implementations run. Also the architecture-table rows for core/store_lancedb, core/retrieval and core/maintenance, and the lancedb and Arrow dependencies. Because this is the XL story, the LLD should split its work into the reopened definitions, the backend skeleton and the contract test, without changing the Epic's graph. — owns `sc1`, `sc2`
- `s2`: The phrases and edges tables, keying of phrases by normalized text, storing an entry's phrases and links in the same atomic change as the entry, the rebuild from stored entries, and the way the edge table leaves room for a provenance table later. — owns `sc3`
- `s3`: Vector search over entries and phrases, keyword search over tagged names with loose matching and exact-first ranking, the fetch limits, the result limit, the optional threshold and the cut counts. The pure core/retrieval package begins here with the limits, ranking and cut rules. — owns `sc4`
- `s4`: In core/retrieval: the walk over meaning edges with best-path score, per-hop factor and depth, the return of an exception with the rule it limits, and the preferred-only filter for competing entries (asking user's own entry first, then the latest stated). The filter is a pure function that module 6 also calls on merged results. Defaults for depth and factor are settings values, replaced after the quality story.
- `s5`: Proving every read goes through the visibility rule, including reads through shared phrase edges, the case-insensitive treatment of user ids, and the refusal of personal entries by a store whose mode does not accept them.
- `s6`: Refusal of vectors of another embedding identity on write and on search, and the replace-all step with its all-or-nothing behaviour. — owns `sc6`
- `s7`: The pure maintenance rules in core/maintenance, the move of retired entries to history without vectors and phrase links, purging, removal of old table versions, and the scheduled call to compact through the indexer thread. — owns `sc5`
- `s9`: Opening the store for each mode from settings, the written statement of what is built first and what each later mode needs, and a check against the ports that the sync, server and quality work can be added without a change to the stored shape.

## 3. Contract details

**Surface level:** internal-shared

### 3.1 `ProjectStore.delete_project`

```typescript
def delete_project(self, project: ProjectId, max_entries: int = DEFAULT_DELETE_BATCH_ENTRIES) -> DeletionResult
```

**Parameters:**
- `project: ProjectId` — The project whose memory is deleted, as named by Overwritten.deleted of the identity rules.
- `max_entries: int` _(optional)_ — The most entries one pass handles, so one hold of the write lock is short against write_wait_seconds; at least 1, 100 by default.

**Returns:** `DeletionResult` — What this call removed: entry rows, history rows, phrases and edges, and the number of passes; zeros when nothing was left.

**Errors:**
- `Failure(invalid_input)` when max_entries is not a whole number of at least 1 (a boolean is refused); the message names the field and nothing is written
- `Failure(backend_failed)` when A table cannot be read or written, or the write lock was not obtained within write_wait_seconds; the passes done stay valid, no counts are returned, and a repeat finishes the deletion

**Preconditions:**
- Called by the indexer thread or any other thread that may write; each pass takes the write lock itself, so the caller holds no write lock and the call is not made from inside another write method (the lock is not re-entrant).
- Called for a project the caller has decided to delete; the store does not check that its last path has gone.

**Postconditions:**
- Every entry whose scope key is of project or module reach and names the project is gone from the entries table and from history, retired, blank or active, personal or not; its terms, links and edges are gone.
- A phrase that no stored entry of any status names, as a term or in a link, is gone with its vector; a phrase a stored entry names stays.
- Global entries, entries of other projects and their records stay, and so does every history row of another project.
- The project record is removed in the same hold as the last pass, after its rows; a project that has neither a record nor rows is left alone and the counts are zero.
- Each pass is one hold of the write lock and the lock is free between passes, so a write that waited goes ahead before the next pass.
- Repeating the call after a failure at any step finishes the deletion; a second call after a complete one returns zero counts.
- Deleted data is not returned by any new read once the call returns; older table versions can still hold it until compaction trims them.

### 3.2 `belongs_to_project`

```typescript
def belongs_to_project(key: ScopeKey, project: ProjectId) -> bool
```

**Parameters:**
- `key: ScopeKey` — The scope key of an entry.
- `project: ProjectId` — The project being deleted.

**Returns:** `bool` — True when the key has project or module reach and names the project, whether or not it carries a user; false for every global key and for any other project.

**Postconditions:**
- Pure; the in-memory store uses it and the contract test holds the LanceDB project filter, built by the safe filter builder of s1, equal to it over the same entries and history rows.

### 3.3 `plan_deletion_batch`

```typescript
def plan_deletion_batch(entry_ids: Iterable[str], history_ids: Iterable[str], max_entries: int) -> DeletionBatchPlan
```

**Parameters:**
- `entry_ids: Iterable[str]` — Ids of the project's rows in the entries table, as read inside the hold; at most max_entries + 1 are needed.
- `history_ids: Iterable[str]` — Ids of the project's rows in the history table, read the same way.
- `max_entries: int` — The batch size; at least 1.

**Returns:** `DeletionBatchPlan` — The sorted distinct ids of this pass, cut at max_entries, which of them have an entries row and which a history row, and whether more remain.

**Errors:**
- `Failure(invalid_input)` when max_entries is below 1 or not an integer; the message names the field

**Postconditions:**
- Pure; an id in both tables is one id of the batch and both its rows go with it.
- more is true exactly when an id was cut off, so a pass with more false is the last.

### 3.4 `DELETION_ORDER`

```typescript
DELETION_ORDER: tuple[DeletionStep, ...]
```

**Returns:** `tuple[DeletionStep, ...]` — edges, phrases, links, terms, entries, history: the steps of one pass, each step's input still stored until the step has finished.

**Postconditions:**
- The ids and records a step needs are removed only by a later step, so a repeat after a failure at any step can plan the rest.
- The project record is not a step of a pass; it is removed in the hold of the last pass, after the last history step.

### 3.5 `DeletionResult`

```typescript
class DeletionResult: entries_deleted: int; history_deleted: int; phrases_removed: int; edges_removed: int; batches: int
```

**Parameters:**
- `entries_deleted: int` — Rows removed from the entries table by this call, retired and blank ones included.
- `history_deleted: int` — Rows removed from the history table by this call.
- `phrases_removed: int` — Phrase rows removed because no stored entry names them.
- `edges_removed: int` — Edges removed because they touch a deleted entry or a removed phrase.
- `batches: int` — The passes this call made, each one hold of the write lock.

**Returns:** `DeletionResult` — Counts of the work done in the call that returns them, for the caller to record; a call that fails returns none.

**Errors:**
- `Failure(invalid_input)` when A count is negative, not an integer or a boolean; the message names the field

**Postconditions:**
- Frozen, with the position check CompactionResult uses.

## 4. Data model changes

### 4.1 `core/maintenance/deletion.py` — new

A pure module beside the rules of s7. It holds belongs_to_project, plan_deletion_batch, DELETION_ORDER, DEFAULT_DELETE_BATCH_ENTRIES and the types DeletionStep and DeletionBatchPlan. It imports only core/common, core/utils and the removal rules of core/maintenance, starts no thread and reads no file, clock or store. The graph part of a pass is plan_graph_removal of s7 and is not repeated here.

**Call sites:**
- `tests/test_architecture.py`

### 4.2 `DeletionResult` — new

A frozen dataclass of five counts beside CompactionResult in core/common/storage.py, with the same position check.

```
+ class DeletionResult: entries_deleted, history_deleted, phrases_removed, edges_removed, batches
```

**Call sites:**
- `src/agent_pfc/core/common/storage.py`
- `tests/test_storage_definitions.py`

### 4.3 `ProjectStore.delete_project` — field-modify

The signature gains an optional max_entries and the return type changes from None to DeletionResult so that the caller can record counts; no caller exists, so nothing else changes. The method stays on ProjectStore, where the code and s1 have it, and Maintenance of s7 is not edited. The docstring line that the call is made only by the single indexer thread is replaced: it is called by any writing thread and takes the write lock once per pass.

```
~ delete_project(project: ProjectId) -> None  =>  delete_project(project: ProjectId, max_entries: int = DEFAULT_DELETE_BATCH_ENTRIES) -> DeletionResult
```

**Call sites:**
- `src/agent_pfc/core/common/storage.py:256-283`
- `tests/test_storage_interfaces.py:37`
- `tests/test_storage_interfaces.py:102-103`
- `tests/protocol_checks.py`

### 4.4 `ProjectStore postconditions` — invariant-change

The documented line 'no older table version holds it after the next compaction' becomes 'older table versions can hold it until compaction trims them, which keeps a version for its window'. 'Called only by the single indexer thread' becomes 'each pass holds the write lock'. Everything else, including that global entries stay and that a repeat completes it, is kept.

**Call sites:**
- `src/agent_pfc/core/common/storage.py:256-275`

### 4.5 `entries and history tables` — invariant-change

No column is added. The delete reads the project column that s1 gave the entries table and s7 gave the history table; a global row has a NULL project, so an equality test on the project never selects it. A history row is removed here and nowhere else, which is the explicit deletion E10 and k4 allow.

**Call sites:**
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S007/LLD.md`

## 5. Interaction with shared contracts

| Contract | Role | How |
| :--- | :--- | :--- |
| `sc5` | consumes | Uses plan_graph_removal and orphaned_phrases of s7 for each pass's edges and phrases, with remaining taken as the records of every stored entry that is not in the pass, whatever its status, and the same read of those records that compact uses; so a phrase an active or a retired-but-not-compacted entry still names stays. It takes s7's batching idea for the write lock and does not edit Maintenance: delete_project stays on ProjectStore (draft AMD-5), and the sc5 sketch's 'indexer thread only' is replaced by requirements 0.16 V3. |
| `sc1` | consumes | Reads the scope columns, project, reach and user, that apply wrote, and takes the write lock of s1 once per pass, as a row of WRITE_METHODS; apply is not called and no stored shape or result changes. ProjectStore.delete_project, which s1 left for this story, gains max_entries and a DeletionResult; a methodAdd on sc1 records it (proposed in step s5). |
| `sc2` | consumes | Uses ScopeKey and Reach as they are; belongs_to_project is a deletion rule, not a read rule, and the contract test holds the store's project filter equal to it as it holds visibility_filter equal to Eligibility.includes. |
| `sc3` | consumes | Reads and removes terms, links, edges and phrases with the record tables and the derive_graph rule of s2; neighbours and rebuild_from_entries are unchanged and a rebuild after the deletion equals the index the deletion leaves. |

## 6. Error paths

**Error cases**

- **max_entries is below 1, not a whole number, or a boolean** (recoverable)
  - Detection: The argument check at the head of delete_project and of plan_deletion_batch, before the write lock is requested
  - Response: Failure(invalid_input) naming the field max_entries and never repeating the value; nothing is written
  - User impact: None; the caller passes a valid size or none
- **A pass waits for the write lock longer than write_wait_seconds, for example behind a compaction batch, a replace-all of s6 or a burst of the indexer thread's applies** (recoverable)
  - Detection: WriteLock.hold of s1 leaves the queue when its timeout passes, and the store wraps it as Failure(backend_failed) naming the field store.writer
  - Response: The call raises; the passes already done stay valid, the pass that waited wrote nothing, no counts are returned, and a repeat of the call finishes the deletion
  - User impact: The deletion is late; the data of other projects is not affected
- **A pass stops after the edges are removed and before the phrases are removed** (recoverable)
  - Detection: On the repeat the pass is planned again from the records, which are still stored: the edges it would remove are not found and the phrases that no stored record names still are
  - Response: Removing edges that are gone does nothing; the phrases, links, terms and rows are then removed in order
  - User impact: None; the phrases of the deleted entries are unreachable until then, since the edges that led to them are gone
- **A pass stops after the phrases are removed and before the links and terms are removed** (recoverable)
  - Detection: The records of the batch's ids are still stored and the plan is made from them; the phrases are not found
  - Response: Removing a phrase that is gone does nothing; the links, terms and rows are removed next
  - User impact: None
- **A pass stops after the terms and links are removed and before the entries rows are removed** (recoverable)
  - Detection: The ids are read again from the entries and history tables by the project column, which still hold the rows; no records are found for them
  - Response: The plan holds no graph work for them; the entries rows and the history rows are removed
  - User impact: Until the repeat the entries still answer a vector or name search, since the rows and vectors remain, though their phrases and edges are gone
- **A pass stops after the entries rows are removed and before the history rows are removed** (recoverable)
  - Detection: The history table still holds rows with the project column, found by the same filter on the repeat
  - Response: The history rows of those ids are removed with the next pass; the id is in the batch again through the history table
  - User impact: None; history is not returned by any read
- **The last pass stops after the history rows are removed and before the project record is removed** (recoverable)
  - Detection: The project record is stored while no row names the project, so the first pass of the repeat finds no id
  - Response: That pass removes only the record and the counts are zero
  - User impact: The project stays in the list of projects until the repeat
- **A table cannot be read or written during a pass, for example the disk is full or the files are locked** (recoverable)
  - Detection: The library call raises inside the hold and the backend wraps it
  - Response: Failure(backend_failed) naming the step; the hold is released on the way out so the next waiter goes ahead, the project record is kept so the caller knows the deletion is unfinished, and a repeat finishes it
  - User impact: The deletion is late; the data of other projects is not affected
- **A call fails after some passes and the caller records the counts of the repeat only** (recoverable)
  - Detection: A failed call raises and returns no DeletionResult, so no code path hands out the counts of the passes it did
  - Response: The counts of the failed call are not reported; the repeat reports what it removed
  - User impact: A recorded total can be lower than the rows removed; the rows are all gone either way
- **delete_project is called from a thread that already holds the write lock, for example from inside another write method** (recoverable)
  - Detection: WriteLock records the thread that holds it and refuses a second request from it at once
  - Response: Failure(backend_failed) naming store.writer; nothing is written
  - User impact: A programming error in the caller, found by the first test that does it
- **A pass holds the lock so long that a write of the indexer thread waits past write_wait_seconds** (recoverable)
  - Detection: The indexer's WriteLock.hold times out while a pass holds the lock; the pass itself is not told
  - Response: The indexer's apply fails with Failure(backend_failed) naming store.writer and writes nothing, and its caller applies the change again; the pass completes. max_entries is the control, so a pass is short against the limit
  - User impact: A change of the indexer is retried; no data is lost
- **The deleted data is still held by an older table version after the call returns** (recoverable)
  - Detection: The versions of the entries, history, terms, entry_links, phrases and edges tables listed by the backend include one from before the deletion, as the tests check with list_versions
  - Response: Nothing at delete time; the next compaction removes versions older than its window, and a reader that started earlier can still read the old version until then
  - User impact: The data is not returned by any new read, but it stays on disk for up to the window plus the time until the next compaction
- **An entry for the deleted project is applied after the deletion finished, for example by a session that started before it** (recoverable)
  - Detection: The store does not check the project record when it applies a change, so nothing in apply notices it; a later contract test finds rows naming a project with no record
  - Response: The store keeps the entry as it would for any project; calling delete_project for the project again removes it
  - User impact: A few entries of a deleted project can reappear until the caller deletes it again; the caller decides what a session of a deleted project may write
- **An entry is applied, or a compaction batch runs, between two passes or between a failed call and its repeat** (recoverable)
  - Detection: Each pass reads the ids, the records and the supporting records again inside its own hold, so it sees what is stored then
  - Response: A new entry of the project is deleted with the rest; a new or retired entry of another project that names a phrase a pass would have removed keeps it, because remaining is read at that time; an entry the compaction moved to history is found by the history table
  - User impact: None; no phrase that a stored entry names is removed

**Edge cases**

| Input | Expected |
| :--- | :--- |
| A project that has a record and no entries | One pass finds no id and removes only the project record; the counts are zero and batches is 1 |
| A project id that has no record and no rows | Nothing is written and the counts are zero |
| A project id that has rows but no record | The rows are deleted by the project column, as for any project; removing a record that is not there does nothing |
| A project of 250 entries with max_entries 100 | Three passes, each one hold of the lock, with batches equal to 3; the lock is free between them |
| A project of exactly max_entries entries | One pass removes them and finds nothing cut off, so it also removes the project record; there is no empty second pass |
| A global entry learned in the project, whose phrases only it and the project's entries name | The global entry and every phrase it names stay; only the edges to the deleted entries go |
| A phrase named by a deleted entry and by an active entry of another project | The phrase row and its vector stay, and so does its edge to the other project's entry; only the edge to the deleted entry goes |
| A phrase named by a deleted entry and by a retired entry of another project that is not yet compacted | The phrase stays, since remaining counts every stored entry whatever its status; compaction of s7 removes it later if nothing else names it |
| A phrase named by two entries of the project that fall in different passes | The first pass keeps it, since the other entry is still stored; the pass that removes the last of them removes the phrase |
| A personal entry of the project that belongs to a user who is not the caller | It is deleted with the rest, whoever the user is, since the project is the unit of deletion |
| A personal entry with global reach, with a user and no project | It stays, since its key names no project |
| A module entry of the project | It is deleted whatever its module path |
| A blank stub left by compaction, and a history row, of the same id | Both are deleted by the project column in the pass that takes the id, and nothing is looked up in the records |
| An entry of the project that was purged from the entries table and has only its history row | It is found through the history table and its history row is deleted |
| An active entry of another project that links to a deleted entry | The edge of that link is removed; the link record stays and a rebuild leaves the edge out |
| delete_project is called twice in a row for the same project | The second call returns zero counts and changes nothing |
| A project of which only some paths were removed | The caller does not call delete_project, since the identity rules name no project to delete; the store never decides this |

**Invariants to preserve**

- A retired entry's history is never purged except by an explicit deletion such as the removal of a project's last path, and compaction never removes a history row. [[c2]]
- Removing the last path of a project deletes its project, module and personal entries, including history, while global entries learned there stay, and the deletion cannot be undone. [[c8]]
- The search index only indexes entries and can be rebuilt from them, because the entries are the record. [[c4]]
- Every writing method of the store holds the write lock for one pass of its work, never takes it twice at once, and reads never take it. [[c13]]
- Remaining, for the removal of phrases and edges, is the records of every stored entry that is not removed, whatever its status, and a phrase one of them names keeps its row and vector. [[c15]]

## 7. Test strategy

**Test framework:** `pytest, with mypy for types, as the project already runs; test files named test_*.py under tests/, shared builders and fakes in plain modules beside them (project_builders.py, fake_embedder.py, protocol_checks.py), and the store contract module run against both stores through one fixture`

**Test levels**

- **unit** — Prove the pure deletion rules in core/maintenance and the result and protocol definitions without a store.
  - Subjects: `tests/test_deletion_rules.py: belongs_to_project is true for a project key and a module key of the project, with or without a user, and false for a global key (with or without a user) and for another project`, `tests/test_deletion_rules.py: plan_deletion_batch takes the sorted distinct ids of both tables, treats an id in both as one id with both rows, cuts at max_entries, sets more exactly when an id was cut off, and refuses max_entries below 1, a fraction or a boolean by field name`, `tests/test_deletion_rules.py: following plan after plan on the ids each plan left ends with no id, and a repeat of a plan on the rows a failed pass left plans only what is left`, `tests/test_deletion_rules.py: DELETION_ORDER is edges, phrases, links, terms, entries, history, and no step's input is removed by an earlier step`, `tests/test_deletion_rules.py: the graph removal of a pass, through plan_graph_removal with remaining taken as every stored record that is not in the pass whatever its status, keeps a phrase a remaining active or retired record names, removes a phrase only deleted records name, and gives the same final state for any split of the project's entries into passes`, `tests/test_deletion_rules.py: the graph the passes leave equals what derive_graph over the remaining records gives`, `tests/test_storage_definitions.py: DeletionResult is frozen, takes five counts and refuses a negative, non-integer or boolean one by field name`, `tests/test_storage_interfaces.py and tests/protocol_checks.py: ProjectStore.delete_project takes project and an optional max_entries and returns DeletionResult, and ProjectStore keeps every member it had`, `tests/test_architecture.py: core/maintenance imports only core/common and core/utils and no thread, clock or storage library`
  - Fixtures: `tests/project_builders.py builders for entries, scope keys and EntryRecord`, `builders for a project with project, module and personal entries and global entries sharing phrases`
- **contract** — One suite run against the in-memory store and the LanceDB store, so both delete the same data in batches and a repeat after a failure finishes it.
  - Subjects: `tests/test_store_contract.py, deletion section: a project with project, module and personal entries of two users, retired, blank and history rows, is deleted and none of them is returned by any read or found in any table, and its terms, links and edges are gone (ac1)`, `a history row of the project is removed, and a history row of another project and of a global entry is not (ac1, ac4)`, `a global entry learned in the project, and a personal global entry, stay with their records and with every phrase a stored entry names (ac2)`, `a phrase that only deleted entries named is gone with its vector, and a rebuild from the remaining entries equals the index left (ac3)`, `a phrase shared with a retired, not yet compacted entry of another project keeps its row and vector (ac2, ac3)`, `entries, history, records, edges and phrases of another project are byte for byte as before, and a phrase they share with the project keeps its row, its vector and its edge to them (ac4)`, `a project of more entries than max_entries is deleted in the expected number of passes, batches counts them, and the final state equals that of a single pass (ac1, ac3)`, `a failure injected after each step of a pass in turn (edges, phrases, links, terms, entries, history) and after the history step of the last pass: the repeat finishes, nothing of the project remains, and the repeat returns counts that add the work of its passes only (ac1, ac3)`, `a second call after a complete one returns zero counts; a project with a record and no rows loses its record; an unknown project changes nothing`, `an entry of another project applied, and a compaction batch run, between two passes keep the phrases they name and the project's rows are still found and deleted (ac4)`, `belongs_to_project over many generated scope keys equals the rows the store's project filter selects in entries and in history (ac4)`
  - Fixtures: `tests/test_store_contract.py fixture that runs each test against both stores`, `a store holding two projects, global entries and personal entries that share phrases, with some entries retired and compacted and some retired and not yet compacted`, `the fault hook of s1 to fail a chosen write step`
- **integration** — Prove what only LanceDB does: the project filter on both tables, the write lock taken once per pass and free between passes, deleted rows leaving every table, and the old versions that still hold them.
  - Subjects: `tests/test_store_lancedb.py: the project filter, built by the safe filter builder, selects the same rows as belongs_to_project for project ids with quotes, spaces and non-ASCII text, and no query is built from raw text (ac4)`, `tests/test_store_lancedb.py: after delete_project no table of the current generation holds a row naming the project, and the full-text index and vector search return none of its entries (ac1)`, `tests/test_store_lancedb.py: delete_project is a row of WRITE_METHODS; each pass takes the write lock once and the order of lock holds is recorded and asserted, so a write that waited between two passes goes ahead before the next pass (ac4)`, `tests/test_store_lancedb.py: while a pass holds the lock, held inside a wrapped table call by an event, entry, active_entries and a search return at once with the last committed version`, `tests/test_store_lancedb.py: a pass that waits longer than write_wait_seconds because a compaction batch holds the lock fails with a backend_failed Failure naming store.writer, writes nothing, and a repeat finishes the deletion`, `tests/test_store_lancedb.py: a call from the thread that holds the write lock is refused at once and writes nothing`, `tests/test_store_lancedb.py: an older table version from before the deletion still holds the rows until compact trims it, and after a compaction with a zero window it does not`, `tests/test_store_lancedb.py: close and reopen between passes and finish the deletion (ac1)`, `tests/test_store_lancedb.py: a project of several times max_entries with a small max_entries finishes and removes every row (ac1)`
  - Fixtures: `a LanceDB store in a temporary directory`, `events that hold a pass inside a wrapped table call, so every overlap is certain and no test depends on timing`, `a small max_entries and a short write_wait_seconds set by the test`, `the test-only hook of s7 that gives compaction a time window other than whole minutes`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_store_contract.py::test_delete_project_removes_its_entries_history_and_search_data[memory]`, `tests/test_store_contract.py::test_delete_project_removes_its_entries_history_and_search_data[lancedb]`, `tests/test_store_contract.py::test_a_project_larger_than_one_batch_is_deleted_in_passes[memory]`, `tests/test_store_contract.py::test_a_project_larger_than_one_batch_is_deleted_in_passes[lancedb]`, `tests/test_store_contract.py::test_a_failure_after_each_deletion_step_is_finished_by_the_next_call[memory]`, `tests/test_store_contract.py::test_a_failure_after_each_deletion_step_is_finished_by_the_next_call[lancedb]`, `tests/test_store_lancedb.py::test_after_delete_project_no_table_holds_a_row_naming_the_project`, `tests/test_deletion_rules.py::test_belongs_to_project`, `tests/test_deletion_rules.py::test_plan_deletion_batch_cuts_at_max_entries_and_sets_more` |
| `ac2` | `tests/test_store_contract.py::test_global_entries_and_their_phrases_stay_when_a_project_is_deleted[memory]`, `tests/test_store_contract.py::test_global_entries_and_their_phrases_stay_when_a_project_is_deleted[lancedb]`, `tests/test_store_contract.py::test_a_phrase_a_retired_entry_of_another_project_names_is_kept[memory]`, `tests/test_store_contract.py::test_a_phrase_a_retired_entry_of_another_project_names_is_kept[lancedb]`, `tests/test_deletion_rules.py::test_a_phrase_a_remaining_record_names_is_kept` |
| `ac3` | `tests/test_store_contract.py::test_a_phrase_only_deleted_entries_named_is_gone[memory]`, `tests/test_store_contract.py::test_a_phrase_only_deleted_entries_named_is_gone[lancedb]`, `tests/test_deletion_rules.py::test_the_graph_left_equals_what_derive_graph_gives`, `tests/test_deletion_rules.py::test_any_split_into_passes_gives_the_same_final_state` |
| `ac4` | `tests/test_store_contract.py::test_entries_of_other_projects_are_unchanged[memory]`, `tests/test_store_contract.py::test_entries_of_other_projects_are_unchanged[lancedb]`, `tests/test_store_contract.py::test_writes_and_compaction_between_passes_do_not_disturb_other_projects[memory]`, `tests/test_store_contract.py::test_writes_and_compaction_between_passes_do_not_disturb_other_projects[lancedb]`, `tests/test_store_contract.py::test_the_project_filter_equals_belongs_to_project`, `tests/test_store_lancedb.py::test_the_project_filter_selects_what_belongs_to_project_for_unusual_ids`, `tests/test_store_lancedb.py::test_each_pass_takes_the_write_lock_once_and_frees_it_between_passes` |

## 8. Alternatives considered

### 8.1 a1: Batched deletion by entry id, each batch one short hold of the write lock — **CHOSEN**

A pure rule picks up to N of the project's entry ids per batch; each batch removes their graph rows, record rows, entries and history rows in a fixed order inside one hold, and the project record goes last.

Add core/maintenance/deletion.py beside s7's rules with belongs_to_project(key, project), plan_deletion_batch(ids, max_entries) (sorted ids cut at max_entries, with a more flag) and DELETION_ORDER (edges, phrases, links, terms, entry rows, history rows). delete_project(project, max_entries=100) stays on ProjectStore and loops: each pass takes the write lock of s1 once, reads inside the hold the ids of the project's rows in entries and history by the project column (built by the safe filter of s1), cuts a batch, reads the records of the batch and the records that name its phrases, runs s7's plan_graph_removal with remaining taken as the records of every stored entry that is not in the batch whatever its status, applies the steps in order, and releases the lock. The loop ends when a pass finds no id; then one more short hold removes the project record. Between passes the lock goes to whoever waited longest, so the indexer thread and the compaction thread are never held up past one batch. Each step is repeatable, each batch's inputs outlive its own steps, and the returned DeletionResult adds the counts of the passes of this call; a call that fails raises and returns no counts. No recorder, no thread, no settings change: max_entries is an argument with a default constant.

### 8.2 a2: The whole deletion in one hold of the write lock

One call holds the lock from the first edge removal to the project record.

delete_project takes the write lock once, reads every id of the project from entries and history, plans the whole graph removal with plan_graph_removal over all of them and runs the seven steps (edges, phrases, links, terms, entry rows, history rows, project record) in one hold, as the earlier draft did. No batch argument and no loop. The call returns counts of the single pass.

**Rejected because:** Partial on sc5: one call holds the write lock for the whole deletion, so a large project makes the indexer thread's and the compaction thread's writes time out past write_wait_seconds, against requirements 0.16 V3 and V8 and s7's request that s8 keep its holds short.

### 8.3 a3: Delete rows by project filter, then rebuild the graph

Remove the project's rows from every table with one filter, then rebuild the derived phrases and edges from the remaining records.

The backend deletes rows with the project filter from entries, history, terms, entry_links and the project record, then calls rebuild_from_entries of s2 to recompute phrases and edges from the remaining active records. No new rule beyond belongs_to_project and no batching in the store; the rebuild drops what lost its support.

**Rejected because:** Partial on ac3, sc3 and sc5: a stop between the delete and the rebuild leaves phrases no entry names with nothing recording that a rebuild is owed, and the rebuild is a write of the whole store.

### 8.4 a4: Mark the project deleting, hide it at once, then sweep

A deleting state on the project record hides its entries from every read; a sweep then removes the data.

The first write sets a deleting state on the project row; every read filter of s1, s3 and s5 excludes entries of a project in that state; a sweep then deletes the rows, records and phrases in batches as in a1 and removes the record last.

**Rejected because:** Partial on sc1, sc2, k7 and k10: it reopens the projects table of s1 and the read filters of s1, s3 and s5, puts a cost on every search for a rare operation, and still needs a1's batched sweep.

## 9. References

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-service-and-storage`
- **[[c2]]** `doc` `docs/REQUIREMENTS.md#3-memory-entries`
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index`
- **[[c5]]** `doc` `docs/REQUIREMENTS.md#16-deployment`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c7]]** `code` `src/agent_pfc/core/common/users.py`
- **[[c8]]** `doc` `docs/REQUIREMENTS.md#6-projects-and-registration`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c13]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- **[[c14]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- **[[c15]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S007/LLD.md`

## 10. Open questions

- HLD amendments. The draft AMD-5 (fieldRemove of deleteProject from sc5, since delete_project stays on ProjectStore) is filed from the earlier run of s7. Step s5 of this run proposes sharedContract.methodAdd of ProjectStore.deleteProject on sc1, so the batch argument and the result are recorded where s1 owns the store protocols. Both are drafts until the user decides. The HLD lines that say deletion is called through the indexer thread, that the sc1, sc3 and sc5 sketches are 'indexer thread only', that k2 makes the indexer thread the only writer, and the observability line that deletion records counts through core/activity are superseded by requirements 0.16 and by the decision that the store takes no recorder; they are corrected in the HLD clean-up.
- Counts of a failed call. A call that fails raises and returns no counts, so the passes it did are not reported and the repeat reports only what was left; a total recorded by module 6 can be lower than the rows removed. Returning partial counts inside the Failure would change the shared Failure type, and is left to the user.
- Deleted data stays in older table versions after delete_project returns, for up to the compaction window (60 minutes by default) plus the time to the next compaction. A reader that started earlier can still read it. Whether a deletion should trim the versions at once, which would fail readers that started earlier, is the user's decision; the ProjectStore docstring is reworded to say what holds.
- Partial visibility between passes. A project's data is removed in several writes, so between two passes a reader can reach some of its entries by vector or name search with part of their graph gone. A single committed hide (a deleting state on the project) was considered as alternative a4 and rejected for the cost it puts on every search; the user can reopen that.
- The store does not check the project record when it applies a change, so an entry for a deleted project can be stored by a session that started before the deletion, and calling delete_project again removes it. Whether apply should refuse an unknown project, or the caller should end such sessions, belongs to s1's rules and module 6 and is not decided here.
- The loop of passes ends when a pass finds nothing cut off. A writer that adds more than max_entries entries for the project during every pass would keep it going; no cap is set, since the caller does not write for a project it deletes. A cap on the number of passes is the user's call.
- What decides that a project's last path has gone, who calls delete_project, from which thread, and who records the returned counts belong to core/identity (Overwritten.deleted) and module 6; the store has no thread, caller or overwrite logic here.
- max_entries (100) is a starting value, not measured, and each pass reads the ids of the project from two tables and the records that name the batch's phrases; the cost of the supporting-records read on a large store is to be measured after the build, together with write_wait_seconds.
- Linux and Windows are not tested; the deletion is shown only by the in-memory store and the macOS LanceDB spikes of the earlier stories. Linux and Windows testing is the user's.
- Audit notes from step s8, graded partial: some call sites name new files and test files that do not mention deletion yet, the new names (belongs_to_project, plan_deletion_batch, DELETION_ORDER, DeletionResult, DeletionBatchPlan, DEFAULT_DELETE_BATCH_ENTRIES) are owned by this story, the invariants cite requirement anchors and approved LLDs, not code, because the code does not exist yet, and the departures from the sc5 text (delete_project on ProjectStore, batched, any writing thread, no recorder) are recorded as draft amendments, not yet applied to the HLD.

## Citations

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-service-and-storage`
- **[[c2]]** `doc` `docs/REQUIREMENTS.md#3-memory-entries`
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index`
- **[[c5]]** `doc` `docs/REQUIREMENTS.md#16-deployment`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c7]]** `code` `src/agent_pfc/core/common/users.py`
- **[[c8]]** `doc` `docs/REQUIREMENTS.md#6-projects-and-registration`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c13]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- **[[c14]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- **[[c15]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S007/LLD.md`
