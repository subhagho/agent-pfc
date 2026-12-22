<!-- insrc:artifact LLD-5579d26c8d62e65f-s7 -->

# LLD: STORY-5579d26c8d62e65f-s7 — Compact the store on a schedule

## Summary

**Epic:** `keep-memory-durable-searchable-store`
**HLD base run:** `wf-1797861148076-xr2ig4`
**HLD effective hash:** `1f56ef3cc616...`
**Tracker:** [subhagho/agent-pfc#48](https://github.com/subhagho/agent-pfc/issues/48)

This story makes the store tidy itself. On a schedule the indexer thread calls compact: each retired entry is copied to history, its search data is removed (vector, terms, phrases and edges only it supported, and its keyword text) and its row stays in the active store as a blank stub until its purge is due; due stubs are then deleted from the active store, and table versions older than a window are removed. History rows are never removed by compaction. The rules for what moves, what is due and which phrases are left without support are pure functions in a new package, so every step can be repeated and a failure part-way is finished by the next run.

## Contents

1. [HLD context](#1-hld-context)
2. [Contract details](#2-contract-details)
3. [Data model changes](#3-data-model-changes)
4. [Diagrams](#4-diagrams)
5. [Interaction with shared contracts](#5-interaction-with-shared-contracts)
6. [Error paths](#6-error-paths)
7. [Test strategy](#7-test-strategy)
8. [Alternatives considered](#8-alternatives-considered)
9. [References](#9-references)
10. [Open questions](#10-open-questions)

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
def compact(self, now: str, purge_after_days: int | None, *, keep_versions_minutes: int = 60) -> CompactionResult
```

**Parameters:**
- `now: str` — The time of the run, as ISO 8601 text in UTC, the form retired_at is kept in.
- `purge_after_days: int | None` — How many days a retired entry stays as a blank row in the active store after its retirement; None keeps it, 0 purges it in the same run. History rows are never purged.
- `keep_versions_minutes: int` _(optional)_ — Table versions younger than this many minutes are kept, so a reader that started within the window finishes; at least one.

**Returns:** `CompactionResult` — moved_to_history: retired rows blanked and copied in this run; purged: rows deleted from the active store; versions_removed: table versions removed. A repeat after a complete run returns zeros.

**Errors:**
- `Failure(invalid_input)` when now is not a time, purge_after_days is negative, or keep_versions_minutes is below one; the message names the argument and never repeats the value.
- `Failure(backend_failed)` when A table cannot be read or written, or another write is in progress; the work done so far stays valid and a repeat finishes it.

**Preconditions:**
- Called only on the indexer thread, so no apply or replace_vectors runs at the same time (k2).
- The store is open and its index is current.

**Postconditions:**
- Every retired entry that had search data has none, has a history row with the same written_by, retired_by and retired_at, and is no longer an edge or phrase source.
- No history row is changed or removed.
- A retired row is deleted from the active store only when its history row exists and due_for_purge is true.
- Repeating the call after a failure at any step finishes the work and leaves no entry in neither place or in both as active data.
- A successful run records now as the time of the last compaction.

### 2.2 `Maintenance.last_compacted`

```typescript
def last_compacted(self) -> str | None
```

**Returns:** `str | None` — The now of the last compaction that completed, or None when none has.

**Errors:**
- `Failure(backend_failed)` when The store metadata cannot be read.

**Postconditions:**
- A failed run does not change it.

### 2.3 `compaction_due`

```typescript
def compaction_due(last_compacted: str | None, now: str, interval_minutes: int) -> bool
```

**Parameters:**
- `last_compacted: str | None` — From Maintenance.last_compacted.
- `now: str` — The current time as ISO 8601 text in UTC.
- `interval_minutes: int` — CompactionSettings.interval_minutes.

**Returns:** `bool` — True when no compaction has completed or at least interval_minutes have passed since the last one.

**Errors:**
- `Failure(invalid_input)` when A time cannot be read or interval_minutes is below one.

**Postconditions:**
- Pure: the indexer thread calls it with the store's last_compacted and the clock to decide whether to call compact.

### 2.4 `due_for_purge`

```typescript
def due_for_purge(retired_at: str, now: str, purge_after_days: int | None) -> bool
```

**Parameters:**
- `retired_at: str` — When the entry was retired.
- `now: str` — The time of the run.
- `purge_after_days: int | None` — As in compact.

**Returns:** `bool` — False when purge_after_days is None; otherwise True when now is at least purge_after_days days after retired_at.

**Errors:**
- `Failure(invalid_input)` when retired_at or now is not a time, or purge_after_days is negative; the message names the argument.

**Postconditions:**
- Pure; a value of 0 is due as soon as the entry is retired.

### 2.5 `orphaned_phrases`

```typescript
def orphaned_phrases(candidates: Collection[str], remaining: Iterable[EntryRecord]) -> tuple[str, ...]
```

**Parameters:**
- `candidates: Collection[str]` — Phrase keys that may have lost their support: the keys of the phrases the removed entries named.
- `remaining: Iterable[EntryRecord]` — The records of the active entries that name any candidate, read from the store after the removal.

**Returns:** `tuple[str, ...]` — The candidates that no remaining record names, as a term or in a link, in sorted order.

**Postconditions:**
- Pure; the HLD sketch took edges, which carry no record of who contributed them, so it takes the records s2 keeps. s8 uses the same rule after a project deletion.

### 2.6 `plan_graph_removal`

```typescript
def plan_graph_removal(moved: Iterable[EntryRecord], remaining: Iterable[EntryRecord], moved_ids: AbstractSet[str]) -> GraphRemoval
```

**Parameters:**
- `moved: Iterable[EntryRecord]` — The records (terms and links) of the entries that leave the search index.
- `remaining: Iterable[EntryRecord]` — The records of the other active entries that share a phrase, an edge or a link endpoint with them.
- `moved_ids: AbstractSet[str]` — The ids of the entries that leave the index.

**Returns:** `GraphRemoval` — The edges to delete: those the moved records give that no remaining record also gives, and every edge a remaining record gives that names a moved entry; and the phrases to delete: those of orphaned_phrases over the phrases the moved records name.

**Postconditions:**
- Pure; built on derive_graph of s2, so what is left equals what a rebuild from the remaining active entries gives.
- A phrase shared with a remaining record keeps its row and its vector.

### 2.7 `plan_compaction`

```typescript
def plan_compaction(rows: Sequence[RetiredRow], now: str, purge_after_days: int | None) -> CompactionPlan
```

**Parameters:**
- `rows: Sequence[RetiredRow]` — The retired rows of the active store: id, retired_at, whether the vector is already blank and whether a history row exists.
- `now: str` — The time of the run.
- `purge_after_days: int | None` — As in compact.

**Returns:** `CompactionPlan` — The ids to copy to history (every row not yet in history, including due ones), the ids whose search data goes (rows not yet blank), and the ids to purge (rows with a history row or in the copy set, and due), each in sorted order.

**Errors:**
- `Failure(invalid_input)` when A time cannot be read, purge_after_days is negative or two rows have the same id; the message names the field.

**Postconditions:**
- Pure; no id is in the purge set without being in the history set or already in history.
- The same rows give the same plan, so a repeat after a failure plans only what is left.

## 3. Data model changes

### 3.1 `core/maintenance` — new

A new pure package that imports only core/common and core/utils. It holds due_for_purge, compaction_due, orphaned_phrases, plan_graph_removal, plan_compaction and the types RetiredRow, CompactionPlan and GraphRemoval. It reads no file and no store.

**Call sites:**
- `tests/test_architecture.py`

### 3.2 `Maintenance` — new

A protocol beside CompactionResult in core/common/storage.py with compact and last_compacted. EntryStore inherits it, so it keeps every member it had; compact moves from EntryStore to Maintenance with one more keyword argument. delete_project of the HLD sketch is added by s8.

```
+ class Maintenance(Protocol): compact(now, purge_after_days, *, keep_versions_minutes=60), last_compacted()
~ EntryStore(EntryWriter, EntryLookup, EntrySearch, Maintenance, Protocol)
```

**Call sites:**
- `src/agent_pfc/core/common/storage.py`
- `tests/test_storage_interfaces.py`
- `tests/protocol_checks.py`

### 3.3 `EntryStore.compact` — invariant-change

The documented behaviour changes: compact no longer purges history older than purge_after_days. It moves retired entries to history, purges the retired row of the active store when due, and removes old table versions. History is never removed by compaction, which keeps E10 and k4.

**Call sites:**
- `src/agent_pfc/core/common/storage.py`

### 3.4 `CompactionSettings` — field-modify

The comment of purge_after_days changes from 'None means history is never purged' to 'None keeps a retired entry's blank row in the active store; history is never purged'. A field keep_versions_minutes (default 60, at least one) is added, read from the compaction section by the loader as the other fields are.

```
~ purge_after_days: comment
+ keep_versions_minutes: int = 60
```

**Call sites:**
- `src/agent_pfc/core/common/settings.py`
- `src/agent_pfc/core/config/loader.py`
- `tests/test_config.py`
- `tests/test_runtime_factory.py`

### 3.5 `entries table (current generation)` — field-modify

The vector column and the two keyword columns, names_text and name_keys, are nullable. A retired row whose three columns are NULL is a blank stub; every search already filters on status active, so it is never reached. The full-text index on names_text ignores NULL.

```
~ vector fixed_size_list[dimension] -> nullable
~ names_text string -> nullable
~ name_keys string -> nullable
```

**Call sites:**
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S003/LLD.md`

### 3.6 `history table` — field-add

Written by compaction with the columns s1 gave it (the entries columns without vector, names_text and name_keys, and retired_at): one row per retired entry, upserted by id, with written_by, retired_by and retired_at as stored; the user, project, module and reach columns are kept so that deletion and the personal check can read them. A row is never changed or removed by compaction.

```
history(id, entry_json, written_by, retired_by, retired_at) -- + status, reach, project, module_key, user_key as in entries
```

**Call sites:**
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S005/LLD.md`

### 3.7 `store_meta` — field-add

A row last_compacted holds the now of the last completed compaction. It is written last, in one write.

```
store_meta(key, value)  -- keys: format, pin, generation, + last_compacted
```

**Call sites:**
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S006/LLD.md`

### 3.8 `Reembedder.replace_vectors` — invariant-change

s6 says it re-embeds every active and retired entry held; a blank stub has no vector, so it is copied to the new generation with its vector NULL and only rows that have a vector are re-embedded. The text of s6 changes; its interface does not.

**Call sites:**
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S006/LLD.md`

## 4. Diagrams

- [Sequence diagram](./sequence-diagram.html)

## 5. Interaction with shared contracts

| Contract | Role | How |
| :--- | :--- | :--- |
| `sc5` | implements | Maintenance.compact and CompactionResult are as the HLD sketches, with a keyword argument for the version window and a last_compacted read; due_for_purge is as sketched and orphaned_phrases takes records because edges carry no contributor. delete_project is left to s8, which adds it to the protocol. |
| `sc1` | consumes | Reads the retired rows that apply wrote (status retired, written_by, retired_by, retired_at) and changes only the vector and keyword columns of a retired row and its existence; apply is not called and no result changes. It keeps the id of a purged entry used through the history row, so apply still refuses it. |
| `sc3` | consumes | Removes edges, phrases, links and terms with the derive_graph rule of s2 and reads the same record tables; neighbours and rebuild_from_entries are not changed and a rebuild after compaction equals the index compaction leaves. |

## 6. Error paths

**Error cases**

- **Compaction stops after the history rows are written and before the search data is removed** (recoverable)
  - Detection: On the next run plan_compaction reads each retired row's vector and finds it not blank, and the history lookup finds its row already there.
  - Response: The history upsert by id writes nothing new for those rows, the removal and the blanking are done, and the counts report them as moved.
  - User impact: No entry is lost and none is kept twice as active data; search skipped the rows throughout because it filters on status active.
- **Compaction stops after the edges and phrases are removed and before the terms and links are removed** (recoverable)
  - Detection: The row is not yet blank, so the next run plans it again; the removal plan is built from the terms still stored and its edges and phrases are already gone.
  - Response: Deleting rows that are not there is a no-op, the terms and links are then removed and the row is blanked.
  - User impact: None; a rebuild during that time leaves out the retired entry as s2 specifies.
- **Compaction stops after a row is blanked and before due rows are deleted** (recoverable)
  - Detection: The next run's plan finds a retired row, blank, with a history row and due_for_purge true.
  - Response: The row is deleted; nothing else is repeated.
  - User impact: The stub stays a little longer in the active store, returned by entry(id) as retired.
- **A retired row due for purge has no history row** (recoverable)
  - Detection: plan_compaction finds a due row whose in_history flag is false and puts it in the history set before the purge set; the backend checks for the history row again before it deletes.
  - Response: The history row is written first, then the active row is deleted. If the history write fails, the delete is not made.
  - User impact: An entry is never removed from the active store without a history copy.
- **A table cannot be read or written during a run, for example the disk is full** (recoverable)
  - Detection: The library call raises and the backend wraps it.
  - Response: Failure(backend_failed); the steps done stay valid, last_compacted is not written, and the next run finishes the work.
  - User impact: Compaction is late; search and writes are not affected.
- **compact is called while an apply or replace_vectors is running, or from a thread other than the indexer thread** (recoverable)
  - Detection: The single-writer guard of s1 finds a write in progress, as for apply.
  - Response: Failure(backend_failed) naming the busy store; nothing is written.
  - User impact: The caller retries from the indexer thread; it is not a path a user reaches.
- **now, purge_after_days or keep_versions_minutes is invalid, or a retired row has no readable retired_at** (recoverable)
  - Detection: The pure rules parse the time and check the numbers before any table is read; a stored retired_at that cannot be read is found when plan_compaction parses it.
  - Response: Failure(invalid_input) naming the argument or 'retired_at', never the value; for a bad stored value nothing is written and the row is named by its position, not its text.
  - User impact: No run happens with a bad argument; a bad stored row stops compaction until it is looked at.
- **A reader that started before a cleanup is still reading a table version older than the window** (recoverable)
  - Detection: The library raises on the removed version when the reader asks for more of it, and the read wraps the error.
  - Response: That read fails with Failure(backend_failed); the next read uses the current version. Compaction does not wait for readers, because the library cannot name them.
  - User impact: A read slower than keep_versions_minutes (default 60) can fail and be repeated.
- **Removing old versions fails for one table** (recoverable)
  - Detection: optimize raises for that table.
  - Response: The failure is counted and recorded through the activity recorder, the other tables are still cleaned, and the run returns its counts without raising, since the data moves are done.
  - User impact: Disk is used longer; the next run tries again.

**Edge cases**

| Input | Expected |
| :--- | :--- |
| purge_after_days is None | Retired entries are moved and blanked and stay as blank stubs in the active store; nothing is deleted from it, and history is complete. |
| purge_after_days is 0 | A retired entry is copied, blanked and deleted from the active store in the same run, and entry(id) then returns None while apply still refuses the id. |
| A retired entry whose phrase is shared with an active entry | The phrase row and its vector stay; only the edge from the phrase to the retired entry is removed. |
| A retired entry whose phrases only it named | Its edges and phrases are removed, so a phrase search no longer reaches a phrase with no entry. |
| An active entry holds a link to an entry that is moved later | The edge of that link is removed with the moved entry; the active entry's link record stays and a rebuild leaves the edge out. |
| A store with no retired entries | No history row, graph row or entry row is written; only old versions are trimmed and last_compacted is recorded; the counts for moved and purged are zero. |
| A retired entry is moved in one run and its purge becomes due in a later run | The later run deletes its blank row and writes nothing to history, since the row is there already. |
| A history row exists whose entry row was already purged, and the same id is retired again | It cannot happen: apply refuses a used id, including one in history, and only a retirement changes an entry. |
| A personal retired entry | Its history row keeps the user column as stored, so the personal check of s5 and the deletion of s8 can still see it. |
| Two entries retired in the same change share all their phrases | Both move in one run; the removal plan takes both records together, so the shared phrases are removed once and no edge is left to either. |
| last_compacted is None or older than the interval | compaction_due returns true and the indexer thread calls compact; with a recent value it returns false. |
| The clock of now is earlier than retired_at | A purge is not due, whatever the days; nothing is purged and no failure is raised. |

**Invariants to preserve**

- A retired entry moves to history without its embeddings, those of its related terms, or its keyword index, and history is never purged except by an explicit deletion. [[c2]]
- A compaction job moves retired entries to history, purges them when due and removes old table versions on the indexer thread, and until it runs search skips retired entries. [[c1]]
- The search index only indexes entries and can be rebuilt from them, because the entries are the record. [[c4]]

## 7. Test strategy

**Test framework:** `pytest, with mypy for types, as the project already runs; test files named test_*.py under tests/, shared builders and fakes in plain modules beside them (project_builders.py, fake_embedder.py, protocol_checks.py), and the store contract module run against both stores through one fixture`

**Test levels**

- **unit** — Prove the pure rules in core/maintenance without a store.
  - Subjects: `tests/test_maintenance_rules.py: due_for_purge for None, 0, a day before and after the limit, a clock earlier than retired_at, a negative number and an unreadable time`, `tests/test_maintenance_rules.py: compaction_due for no last run, a run just before and just after the interval, and an interval below one`, `tests/test_maintenance_rules.py: plan_compaction puts every row without a history row in the history set, every row not yet blank in the removal set, and a due row in the purge set only when it is in history or in the copy set; a repeat of the plan on the rows a first plan left gives only what is left; two rows with one id are refused`, `tests/test_maintenance_rules.py: plan_graph_removal removes the edges only the moved records give and every edge a remaining record gives that names a moved entry, keeps a phrase that a remaining term or link names with its row, and equals what derive_graph over the remaining records leaves`, `tests/test_maintenance_rules.py: orphaned_phrases returns the candidates no remaining record names, sorted`, `tests/test_architecture.py: core/maintenance imports only core/common and core/utils, and no storage library`, `tests/test_storage_interfaces.py and tests/test_storage_definitions.py: Maintenance has compact and last_compacted and EntryStore inherits it with every member it had`, `tests/test_config.py: keep_versions_minutes defaults to 60 and is refused below one; the loader reads it from the compaction section`
  - Fixtures: `tests/project_builders.py builders for entries and records`, `small EntryRecord builders over the phrases and links of s2`
- **contract** — One suite run against the in-memory store and the LanceDB store, so both compact in the same way and a repeat after a failure finishes the work.
  - Subjects: `tests/test_store_contract.py, compaction section: a retired entry is copied to history with the same written_by, retired_by and retired_at, its vector and keyword text are blank, its terms, links, edges and only-supported phrases are gone, and no search reaches it (ac1)`, `a phrase shared with an active entry keeps its row, its vector and its edges to that entry (ac1)`, `with purge_after_days None a blank stub stays; with a limit not yet reached it stays; when due it is deleted from the active store while its history row stays, entry(id) returns None and apply still refuses the id (ac2)`, `history rows are identical before and after every run (ac2)`, `a failure injected after each step in turn (history write, edge removal, phrase removal, link removal, term removal, blanking, purge, last_compacted): the next run finishes the work and the counts of both runs add up to one run's; no entry is missing from history and none is active in two places (ac5)`, `a second run after a complete run returns zero counts and changes nothing (ac5)`, `compact refused while another write holds the writer guard, and replace_vectors refused while compact runs (ac4)`, `a rebuild from the entries after compaction equals the index compaction left (ac1)`, `replace_vectors on a store with blank stubs copies them with a NULL vector and re-embeds only rows that have one`
  - Fixtures: `tests/test_store_contract.py fixture that runs each test against both stores`, `a store populated with active entries, retired entries that share phrases with them, a link from an active entry to a retired one, and a personal retired entry`, `the fault hook of s1 to fail a chosen write step`
- **integration** — Prove what only LanceDB does: nullable columns, the keyword index after blanking, and removal of table versions.
  - Subjects: `tests/test_store_lancedb.py: the vector and keyword columns are nullable and a vector search, a name search and a phrase search never return a blank stub`, `tests/test_store_lancedb.py: after compaction versions older than the window are removed from every table and the count of versions removed equals the drop in list_versions`, `tests/test_store_lancedb.py: a read that started inside the window finishes after compaction; a backend hook that takes a time window of zero removes every old version and a reader on a removed version fails with a backend_failed Failure and the next read succeeds`, `tests/test_store_lancedb.py: a failed cleanup of one table is counted and does not fail the run`, `tests/test_store_lancedb.py: close and reopen between steps and finish the run`, `store_meta holds last_compacted after a complete run and not after a failed one, and compaction_due follows it`
  - Fixtures: `a LanceDB store in a temporary directory`, `a hook that gives the backend a time window for cleanup other than whole minutes, for tests only`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_store_contract.py::test_compaction_moves_a_retired_entry_to_history_without_its_search_data[memory]`, `tests/test_store_contract.py::test_compaction_moves_a_retired_entry_to_history_without_its_search_data[lancedb]`, `tests/test_store_contract.py::test_a_phrase_shared_with_an_active_entry_is_kept`, `tests/test_maintenance_rules.py::test_plan_graph_removal_equals_what_derive_graph_leaves`, `tests/test_store_lancedb.py::test_a_blank_stub_is_never_returned_by_any_search` |
| `ac2` | `tests/test_store_contract.py::test_a_due_retired_row_is_deleted_from_the_active_store_and_history_stays[memory]`, `tests/test_store_contract.py::test_a_due_retired_row_is_deleted_from_the_active_store_and_history_stays[lancedb]`, `tests/test_store_contract.py::test_history_rows_are_unchanged_by_compaction`, `tests/test_maintenance_rules.py::test_due_for_purge` |
| `ac3` | `tests/test_store_lancedb.py::test_versions_older_than_the_window_are_removed_and_counted`, `tests/test_store_lancedb.py::test_a_read_started_inside_the_window_finishes_after_compaction`, `tests/test_store_lancedb.py::test_a_reader_on_a_removed_version_fails_and_the_next_read_succeeds` |
| `ac4` | `tests/test_store_contract.py::test_compact_is_refused_while_another_write_is_running[memory]`, `tests/test_store_contract.py::test_compact_is_refused_while_another_write_is_running[lancedb]`, `tests/test_store_contract.py::test_replace_vectors_is_refused_while_compact_runs`, `tests/test_maintenance_rules.py::test_compaction_due` |
| `ac5` | `tests/test_store_contract.py::test_a_failure_after_each_step_is_finished_by_the_next_run[memory]`, `tests/test_store_contract.py::test_a_failure_after_each_step_is_finished_by_the_next_run[lancedb]`, `tests/test_store_contract.py::test_a_second_run_after_a_complete_run_changes_nothing`, `tests/test_store_lancedb.py::test_close_and_reopen_between_steps_finishes_the_run` |

## 8. Alternatives considered

### 8.1 a1: Pure plan, ordered idempotent steps, a blanked stub until the purge is due — **CHOSEN**

A pure plan names what moves, what graph rows go and what is purged; the backend runs it in a fixed order where each step can be repeated, and a moved row stays as a blank stub in the entries table until its purge is due.

A new pure package core/maintenance holds due_for_purge(retired_at, now, purge_after_days), orphaned_phrases and plan_compaction, which takes the retired rows read from the entries table, the graph records of the retired entries and of the entries that remain at the same phrases, and returns a CompactionPlan: the history rows to write, the edges, phrases, links and terms to remove, the rows to blank and the rows to purge. The backend runs the plan in a fixed order: history rows first (each upserted by id), then the edges, phrases, links and terms of the moved entries, then one update that sets the vector and the two keyword columns of the moved rows to NULL (the vector column becomes nullable), then deletes the rows that are due, then removes table versions older than a retention window. Each step is safe to repeat, and the choice of what is still to do is read from stored state, so a repeat finishes the work. A moved entry stays as a blank stub (status retired, entry and ids kept, no vector, no keyword data) until purge_after_days have passed since its retirement; with None it stays; with 0 it is purged in the same run. A pure compaction_due(last_compacted, now, interval_minutes) says when the indexer thread should call compact; compact writes last_compacted into store_meta. Maintenance (compact, last_compacted) is a new protocol that EntryStore inherits; the existing CompactionResult is kept.

### 8.2 a2: Move and purge in one step, no stub

Compaction writes the history row and then deletes the entries row, the terms and the graph rows at once; purge_after_days then has nothing to do.

Each retired row is copied to history and removed from the entries table, together with its terms, links, edges and orphaned phrases, in one run. There is no stub stage, so no column becomes nullable and s6 and s3 are untouched. purge_after_days is kept in the signature for compatibility and is not used; purged is always zero. Old versions are removed by the same time window.

**Rejected because:** Smallest, but it violates ac2 and is partial on sc5 and k6, since the purge the user chose would have no effect.

### 8.3 a3: Rebuild the active store from the active entries

Compaction writes new entries, terms and graph tables from the active and not-yet-due entries, switches to them and drops the old ones, as replace_vectors does.

Compaction copies the history rows, then builds a new generation of the entries, terms, phrases and edges tables from only the active entries and the retired entries that are not yet due, with the vectors blanked, using derive_graph over all remaining records, switches the generation in store_meta with one write and drops the old tables. Old versions disappear with the dropped tables.

**Rejected because:** Correct but copies every row on every run, holds the indexer thread for the whole copy and couples to s6's switch (partial on ac3, ac5, sc1 and k5, unknown on k10).

## 9. References

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-the-entry-and-its-scope`
- **[[c2]]** `doc` `docs/REQUIREMENTS.md#3-memory-entries`
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c12]]** `code` `src/agent_pfc/core/common/settings.py`
- **[[c13]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- **[[c14]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- **[[c15]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S003/LLD.md`
- **[[c16]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S006/LLD.md`

## 10. Open questions

- HLD amendment. This LLD refines what the HLD sketches for sc5 and changes definitions others own: orphaned_phrases takes records and not edges (edges carry no contributor); delete_project is not defined here and s8 adds it to Maintenance; compact gains keep_versions_minutes and Maintenance gains last_compacted; the vector and keyword columns of s1 and s3 become nullable; the history table gets the scope columns; CompactionSettings gains keep_versions_minutes; and s6's text on re-embedding retired rows changes, since a blank stub has no vector. No amendment is filed; the user decides whether to file one, as for the s1 to s6 refinements.
- The requirements text is not changed. E10 says history is never purged and V8 says compaction purges retired entries when due; the user decided that purge removes only the retired row of the active store and never a history row. REQUIREMENTS.md V8, the Define's wording and the old docstring still say 'purges them' or 'purges history'; whether to reword V8 is the user's.
- Old table versions are removed by age, not by knowing the readers: a read that outlives keep_versions_minutes (default 60) can fail and be repeated. The spike (LanceDB 0.42.1, macOS, outside the project) showed that optimize returns no counts, so versions_removed comes from list_versions before and after, and that a handle opened before cleanup kept reading, which may be a cache. Linux and Windows, large tables and the keyword index after a column is set to NULL are not measured; Linux and Windows testing is the user's.
- Nothing reads history. After a purge entry(id) returns None, so a caller cannot see an old entry's text or replaced_by; V7 (list and retire entries) is Proposed and module 6 may need a history read. It is not designed here.
- The timer and thread that call compact belong to module 6. This story gives compaction_due, last_compacted and the settings. With purge_after_days at its default of None a retired entry keeps a small blank row in the active store for ever; whether the default should be a number of days is the user's.
- compact holds the indexer thread for the whole run, and the first run after a long time may have many entries to move; it is not split into batches. The plan reads the records of every active entry that shares a phrase with a retired one, which costs more where phrases are widely shared.

## Citations

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-the-entry-and-its-scope`
- **[[c2]]** `doc` `docs/REQUIREMENTS.md#3-memory-entries`
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c12]]** `code` `src/agent_pfc/core/common/settings.py`
- **[[c13]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- **[[c14]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- **[[c15]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S003/LLD.md`
- **[[c16]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S006/LLD.md`
