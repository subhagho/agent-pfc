<!-- insrc:artifact LLD-5579d26c8d62e65f-s8 -->

# LLD: STORY-5579d26c8d62e65f-s8 — Delete a removed project's memory

## Summary

**Epic:** `keep-memory-durable-searchable-store`
**HLD base run:** `wf-1797861148076-xr2ig4`
**HLD effective hash:** `1f56ef3cc616...`
**Tracker:** [subhagho/agent-pfc#49](https://github.com/subhagho/agent-pfc/issues/49)

This story makes deleting a project complete and repeatable. When the identity rules name a project whose last path is gone, the indexer thread calls delete_project: the project's phrases that lose all support, their edges, links and terms go first, then its entries rows, its history rows and last its project record. Entries are found by the project column of the entries and history tables, so project, module and personal entries and their history go and global entries and other projects stay. The ordering and the test for what belongs to the project are pure rules in core/maintenance, built on the removal rules of the compaction story; the call returns counts for the caller to record.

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

## 2. Contract details

**Surface level:** internal-shared

### 2.1 `ProjectStore.delete_project`

```typescript
def delete_project(self, project: ProjectId) -> DeletionResult
```

**Parameters:**
- `project: ProjectId` — The project whose memory is deleted, as named by Overwritten.deleted of the identity rules.

**Returns:** `DeletionResult` — How many entries rows, history rows, phrases and edges this call removed; zeros when nothing was left.

**Errors:**
- `Failure(backend_failed)` when A table cannot be read or written, or another write is in progress; the steps done stay valid and a repeat finishes the deletion.

**Preconditions:**
- Called only on the indexer thread, so no apply, compact or replace_vectors runs at the same time (k2).
- Called for a project the caller has decided to delete; the store does not check that its last path has gone.

**Postconditions:**
- Every entry whose scope key is of project or module reach and names the project is gone from the entries table and from history, retired, blank or active, personal or not; its terms, links and edges are gone.
- A phrase that no remaining active entry names, as a term or in a link, is gone with its vector; a phrase a remaining active entry names, global or from another project, stays.
- Global entries, entries of other projects and their records stay, and so does every history row of another project.
- The project record is removed last; a project that has neither a record nor rows is left alone and the counts are zero.
- Repeating the call after a failure at any step finishes the deletion.
- Deleted data is not returned by any read once the call returns; older table versions can still hold it until the next compaction trims them, and compaction keeps a version for its window.

### 2.2 `belongs_to_project`

```typescript
def belongs_to_project(key: ScopeKey, project: ProjectId) -> bool
```

**Parameters:**
- `key: ScopeKey` — The scope key of an entry.
- `project: ProjectId` — The project being deleted.

**Returns:** `bool` — True when the key has project or module reach and names the project, whether or not it carries a user; false for every global key and for any other project.

**Postconditions:**
- Pure; the in-memory store uses it and the contract test holds the LanceDB project filter, built by the safe filter builder of s1, equal to it over the same entries.

### 2.3 `plan_project_deletion`

```typescript
def plan_project_deletion(deleted_ids: AbstractSet[str], deleted: Iterable[EntryRecord], remaining: Iterable[EntryRecord]) -> ProjectDeletionPlan
```

**Parameters:**
- `deleted_ids: AbstractSet[str]` — The ids of every entry of the project, read from the entries and history tables.
- `deleted: Iterable[EntryRecord]` — The terms and links still stored for those ids; a blank stub and a history row have none.
- `remaining: Iterable[EntryRecord]` — The records of the other active entries that share a phrase or a link end with them.

**Returns:** `ProjectDeletionPlan` — The graph rows to remove, taken from plan_graph_removal of s7 (edges and phrases), the ids whose terms and links go, and the steps in DELETION_ORDER.

**Postconditions:**
- Pure; a phrase named by a remaining record is not in the plan, and every edge that names a deleted entry is.
- The same stored state gives the same plan, and a plan made after a partial run holds only what is left.

### 2.4 `DELETION_ORDER`

```typescript
DELETION_ORDER: tuple[DeletionStep, ...]
```

**Returns:** `tuple[DeletionStep, ...]` — edges, phrases, links, terms, entries, history, project: each step's input is still stored when the step before it has finished and until it has itself.

**Postconditions:**
- The ids and records a step needs are removed only by a later step, so a repeat after a failure at any step can plan the rest.
- The project record is last, so a project that is still recorded may still have data to delete.

### 2.5 `DeletionResult`

```typescript
class DeletionResult: entries_deleted: int; history_deleted: int; phrases_removed: int; edges_removed: int
```

**Parameters:**
- `entries_deleted: int` — Rows removed from the entries table, retired and blank ones included.
- `history_deleted: int` — Rows removed from the history table.
- `phrases_removed: int` — Phrase rows removed because no remaining entry names them.
- `edges_removed: int` — Edges removed because they touch a deleted entry or a removed phrase.

**Returns:** `DeletionResult` — Counts that the caller records through the activity recorder.

**Errors:**
- `Failure(invalid_input)` when A count is negative or not an integer; the message names the field.

**Postconditions:**
- Frozen, with the position check CompactionResult uses.

## 3. Data model changes

### 3.1 `core/maintenance/deletion.py` — new

A pure module beside the rules of the compaction story. It holds belongs_to_project, plan_project_deletion, DELETION_ORDER and the types DeletionStep and ProjectDeletionPlan. It imports only core/common, core/utils and the removal rules of core/maintenance, and reads no file and no store. The architecture table needs no new row, since core/maintenance exists.

**Call sites:**
- `tests/test_architecture.py`

### 3.2 `DeletionResult` — new

A frozen dataclass of four counts beside CompactionResult in core/common/storage.py, with the same position check.

```
+ class DeletionResult: entries_deleted, history_deleted, phrases_removed, edges_removed
```

**Call sites:**
- `src/agent_pfc/core/common/storage.py`
- `tests/test_storage_definitions.py`

### 3.3 `ProjectStore.delete_project` — field-modify

The return type changes from None to DeletionResult so that the caller can record counts; no caller exists, so nothing else changes. The method stays on ProjectStore, where the code and s1 have it, and Maintenance of the compaction story is not edited.

```
~ delete_project(project: ProjectId) -> None  =>  -> DeletionResult
```

**Call sites:**
- `src/agent_pfc/core/common/storage.py`
- `tests/test_storage_interfaces.py`
- `tests/protocol_checks.py`

### 3.4 `ProjectStore postconditions` — invariant-change

The documented line 'no older table version holds it after the next compaction' becomes 'older table versions can hold it until compaction trims them, which keeps a version for its window'. Everything else of the documented behaviour, including that global entries stay and that a repeat completes it, is kept.

**Call sites:**
- `src/agent_pfc/core/common/storage.py`

### 3.5 `entries and history tables` — invariant-change

No column is added. The delete reads the project column that s1 gave the entries table and s7 gave the history table; a global row has a NULL project, so an equality test on the project never selects it. A history row is removed here and nowhere else, which is the explicit deletion E10 and k4 allow.

**Call sites:**
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S007/LLD.md`

## 4. Diagrams

- [Sequence diagram](./sequence-diagram.html)

## 5. Interaction with shared contracts

| Contract | Role | How |
| :--- | :--- | :--- |
| `sc5` | consumes | Uses plan_graph_removal and orphaned_phrases of s7 for the edges and phrases, and the same idea that each step can be repeated. It does not edit Maintenance: delete_project stays on ProjectStore, where the HLD sketch has it on Maintenance, and the new ordering rule is added in a module of its own beside s7's. |
| `sc1` | consumes | Reads the scope columns, project, reach and user, that apply wrote and writes through the same single-writer guard; apply is not called and no stored shape or result changes. |
| `sc2` | consumes | Uses ScopeKey and Reach as they are; belongs_to_project is a deletion rule, not a read rule, and the contract test holds the store's project filter equal to it as it holds visibility_filter equal to Eligibility.includes. |
| `sc3` | consumes | Reads and removes terms, links, edges and phrases with the record tables and the derive_graph rule of s2; neighbours and rebuild_from_entries are unchanged and a rebuild after the deletion equals the index the deletion leaves. |

## 6. Error paths

**Error cases**

- **The run stops after the edges are removed and before the phrases are removed** (recoverable)
  - Detection: On the next call the plan is made again from the records, which are still stored; the edges it would remove are not found and the phrases that no remaining record names still are.
  - Response: Removing edges that are gone does nothing; the phrases, links, terms and rows are then removed in order.
  - User impact: None; the phrases of the deleted entries are unreachable until then, since the edges that led to them are gone.
- **The run stops after the phrases are removed and before the links and terms are removed** (recoverable)
  - Detection: The records of the deleted entries are still stored and the plan is made from them; the phrases are not found.
  - Response: Removing a phrase that is gone does nothing; the links, terms and rows are removed next.
  - User impact: None.
- **The run stops after the terms and links are removed and before the entries rows are removed** (recoverable)
  - Detection: The ids are read again from the entries and history tables by the project column, which still hold the rows; no records are found for them.
  - Response: The plan holds no graph work, and the entries rows, the history rows and the project record are removed.
  - User impact: Until the repeat the project's entries still answer a vector or name search, since the rows and vectors remain, though their phrases and edges are gone.
- **The run stops after the entries rows are removed and before the history rows are removed** (recoverable)
  - Detection: The history table still holds rows with the project column, found by the same filter, and the project record is still stored.
  - Response: The history rows and then the project record are removed.
  - User impact: None; history is not returned by any read.
- **The run stops after the history rows are removed and before the project record is removed** (recoverable)
  - Detection: The project record is stored while no row names the project.
  - Response: The record is removed and the counts are zero for the rows.
  - User impact: The project stays in the list of projects until the repeat.
- **A table cannot be read or written during the run, for example the disk is full or the files are locked** (recoverable)
  - Detection: The library call raises and the backend wraps it.
  - Response: Failure(backend_failed) naming the step; the steps done stay valid, the project record is kept so that the caller knows the deletion is unfinished, and a repeat finishes it.
  - User impact: The deletion is late; the data of other projects is not affected.
- **delete_project is called while an apply, compact or replace_vectors is running, or from a thread other than the indexer thread** (recoverable)
  - Detection: The single-writer guard of s1 finds a write in progress, as for apply.
  - Response: Failure(backend_failed) naming the busy store; nothing is written.
  - User impact: The caller retries from the indexer thread; it is not a path a user reaches.
- **The deleted data is still held by an older table version after the call returns** (recoverable)
  - Detection: The versions of the entries, history, terms and phrases tables listed by the backend include one from before the deletion, as the tests check with list_versions.
  - Response: Nothing at delete time; the next compaction removes versions older than its window, and a reader that started earlier can still read the old version until then.
  - User impact: The data is not returned by any new read, but it stays on disk for up to the window plus the time until the next compaction.
- **An entry for the deleted project is applied after the deletion finished, for example by a session that started before it** (recoverable)
  - Detection: The store does not check the project record when it applies a change, so nothing in apply notices it; a later contract test finds rows naming a project with no record.
  - Response: The store keeps the entry as it would for any project; calling delete_project for the project again removes it.
  - User impact: A few entries of a deleted project can reappear until the caller deletes it again; the caller decides what a session of a deleted project may write.
- **An entry is applied between a failed run and its repeat** (recoverable)
  - Detection: The repeat reads the stored state again and makes a new plan from the records that are stored then.
  - Response: An entry of the project is deleted with the rest; a new active entry of another project that names a phrase the first plan would have removed keeps it, because the plan counts the records it reads at that time.
  - User impact: None; no phrase that an active entry names is removed.

**Edge cases**

| Input | Expected |
| :--- | :--- |
| A project that has a record and no entries | Only the project record is removed and the counts are zero. |
| A project id that has no record and no rows | Nothing is written and the counts are zero. |
| A project id that has rows but no record | The rows are deleted by the project column, as for any project, since the record is only the last step. |
| A global entry learned in the project, whose phrases only it and the project's entries name | The global entry and every phrase it names stay; only the edges to the deleted entries go. |
| A phrase named by a deleted entry and by an active entry of another project | The phrase row and its vector stay, and so does its edge to the other project's entry; only the edge to the deleted entry goes. |
| A phrase named only by deleted entries, some of them retired and not yet compacted | The phrase and its edges are removed, since a retired entry does not support a phrase. |
| A personal entry of the project that belongs to a user who is not the caller | It is deleted with the rest, whoever the user is, since the project is the unit of deletion. |
| A personal entry with global reach, with a user and no project | It stays, since its key names no project. |
| A module entry of the project | It is deleted whatever its module path. |
| A blank stub left by compaction, and a history row, of the same entry | Both are deleted by the project column and nothing is looked up in the records. |
| An active entry of another project that links to a deleted entry | The edge of that link is removed; the link record stays and a rebuild leaves the edge out. |
| delete_project is called twice in a row for the same project | The second call returns zero counts and changes nothing. |
| A project of which only some paths were removed | The caller does not call delete_project, since the identity rules name no project to delete; the store never decides this. |

**Invariants to preserve**

- A retired entry's history is never purged except by an explicit deletion such as the removal of a project's last path, and compaction never removes a history row. [[c2]]
- Removing the last path of a project deletes its project, module and personal entries, including history, while global entries learned there stay, and the deletion cannot be undone. [[c8]]
- The search index only indexes entries and can be rebuilt from them, because the entries are the record. [[c4]]

## 7. Test strategy

**Test framework:** `pytest, with mypy for types, as the project already runs; test files named test_*.py under tests/, shared builders and fakes in plain modules beside them (project_builders.py, fake_embedder.py, protocol_checks.py), and the store contract module run against both stores through one fixture`

**Test levels**

- **unit** — Prove the pure deletion rules in core/maintenance without a store.
  - Subjects: `tests/test_deletion_rules.py: belongs_to_project is true for a project key and a module key of the project, with or without a user, and false for a global key (with or without a user) and for another project`, `tests/test_deletion_rules.py: plan_project_deletion removes every edge that names a deleted entry and every phrase no remaining record names, keeps a phrase a remaining active record names as a term or in a link, and holds only what is left when the records of an earlier step are gone`, `tests/test_deletion_rules.py: DELETION_ORDER is edges, phrases, links, terms, entries, history, project, and no step's input is removed by an earlier step`, `tests/test_deletion_rules.py: the graph the plan leaves equals what derive_graph over the remaining active records gives`, `tests/test_storage_definitions.py: DeletionResult is frozen, takes four counts and refuses a negative or non-integer one by field name`, `tests/test_storage_interfaces.py and tests/protocol_checks.py: ProjectStore.delete_project returns DeletionResult and ProjectStore keeps every member it had`, `tests/test_architecture.py: core/maintenance imports only core/common and core/utils and no storage library`
  - Fixtures: `tests/project_builders.py builders for entries, scope keys and EntryRecord`, `builders for a project with project, module and personal entries and global entries sharing phrases`
- **contract** — One suite run against the in-memory store and the LanceDB store, so both delete the same data and a repeat after a failure finishes it.
  - Subjects: `tests/test_store_contract.py, deletion section: a project with project, module and personal entries of two users, retired and blank and history rows, is deleted and none of them is returned by any read or found in any table, and its terms, links and edges are gone (ac1)`, `a history row of the project is removed, and a history row of another project and of a global entry is not (ac1, ac4)`, `a global entry learned in the project, and a personal global entry, stay with their records and with every phrase a remaining active record names (ac2)`, `a phrase that only deleted entries named is gone with its vector, and a rebuild from the remaining entries equals the index left (ac3)`, `entries, history, records, edges and phrases of another project are byte for byte as before, and a phrase they share with the project keeps its row, its vector and its edge to them (ac4)`, `a failure injected after each step in turn (edges, phrases, links, terms, entries, history, project record): the repeat finishes, the counts of both calls add up to one call's, and nothing of the project remains (ac1, ac3)`, `a second call after a complete one returns zero counts; a project with a record and no rows loses its record; an unknown project changes nothing`, `an entry of another project applied between a failed call and its repeat keeps the phrases it names`, `belongs_to_project over many generated scope keys equals the rows the store's project filter selects (ac4)`, `delete_project refused while another write holds the writer guard`
  - Fixtures: `tests/test_store_contract.py fixture that runs each test against both stores`, `a store holding two projects, global entries and personal entries that share phrases, with some entries retired and compacted and some retired and not yet compacted`, `the fault hook of s1 to fail a chosen write step`
- **integration** — Prove what only LanceDB does: the project filter on both tables, deleted rows leaving every table, and the old versions that still hold them.
  - Subjects: `tests/test_store_lancedb.py: the project filter, built by the safe filter builder, selects the same rows as belongs_to_project for project ids with quotes, spaces and non-ASCII text, and no query is built from raw text (ac4)`, `tests/test_store_lancedb.py: after delete_project no table of the current generation holds a row naming the project, and the full-text index and vector search return none of its entries (ac1)`, `tests/test_store_lancedb.py: an older table version from before the deletion still holds the rows until compact trims it, and after a compaction with a zero window it does not`, `tests/test_store_lancedb.py: close and reopen between steps and finish the deletion (ac1)`, `tests/test_store_lancedb.py: a deletion of a project that is larger than one write batch finishes and removes every row`
  - Fixtures: `a LanceDB store in a temporary directory`, `the test-only hook of s7 that gives compaction a time window other than whole minutes`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_store_contract.py::test_delete_project_removes_its_entries_history_and_search_data[memory]`, `tests/test_store_contract.py::test_delete_project_removes_its_entries_history_and_search_data[lancedb]`, `tests/test_store_contract.py::test_a_failure_after_each_deletion_step_is_finished_by_the_next_call[memory]`, `tests/test_store_contract.py::test_a_failure_after_each_deletion_step_is_finished_by_the_next_call[lancedb]`, `tests/test_store_lancedb.py::test_after_delete_project_no_table_holds_a_row_naming_the_project`, `tests/test_deletion_rules.py::test_belongs_to_project` |
| `ac2` | `tests/test_store_contract.py::test_global_entries_and_their_phrases_stay_when_a_project_is_deleted[memory]`, `tests/test_store_contract.py::test_global_entries_and_their_phrases_stay_when_a_project_is_deleted[lancedb]`, `tests/test_deletion_rules.py::test_a_phrase_a_remaining_record_names_is_kept` |
| `ac3` | `tests/test_store_contract.py::test_a_phrase_only_deleted_entries_named_is_gone[memory]`, `tests/test_store_contract.py::test_a_phrase_only_deleted_entries_named_is_gone[lancedb]`, `tests/test_deletion_rules.py::test_the_graph_left_equals_what_derive_graph_gives` |
| `ac4` | `tests/test_store_contract.py::test_entries_of_other_projects_are_unchanged[memory]`, `tests/test_store_contract.py::test_entries_of_other_projects_are_unchanged[lancedb]`, `tests/test_store_contract.py::test_the_project_filter_equals_belongs_to_project`, `tests/test_store_lancedb.py::test_the_project_filter_selects_what_belongs_to_project_for_unusual_ids` |

## 8. Alternatives considered

### 8.1 a1: Pure deletion plan over the records, fixed repeatable order — **CHOSEN**

A pure rule says which entries belong to the project and which graph rows lose their support; the backend deletes in a fixed order in which each step's input outlives the step, and returns counts.

Add a module core/maintenance/deletion.py beside s7's rules, with belongs_to_project(key, project) (true for a project or module key whose project equals the id, personal or not, false for every global key) and plan_project_deletion(deleted, remaining) that takes the records of the project's entries and of the active entries that remain and returns a ProjectDeletionPlan, built on s7's plan_graph_removal and orphaned_phrases. The deleted set is read from the entries table and from history by the project column, built with the SQL-free filter of s1, never from the records, and held equal to belongs_to_project by the contract test. The backend then runs a fixed order in which each step's input survives until the step after it is done: edges, phrases, links, terms, the entries rows, the history rows, the project record last. A repeat plans only what is left, deleting rows that are gone is a no-op, and a project with no record and no rows does nothing. delete_project stays on ProjectStore and returns a DeletionResult of counts for the caller to record. The ProjectStore docstring about older table versions is reworded; no version is trimmed here.

### 8.2 a2: Delete the rows by project, then rebuild the graph

The backend deletes the project's rows from every table with one filter and then calls the rebuild of s2 to remove what lost its support.

The backend deletes the project's rows from the entries, history, terms, entry_links and project tables with the project filter, and then calls rebuild_from_entries of s2 to recompute edges and phrases from the entries that remain, which drops every phrase and edge that no remaining entry gives. No new rule is added and no new module; belongs_to_project is the filter only. delete_project keeps its signature and returns None.

**Rejected because:** Smallest, but partial on ac3, ac4, sc5 and k9, since nothing marks that a rebuild is owed, and its cost follows the whole store.

### 8.3 a3: Mark the project as deleting, hide it at once and sweep

The project record is first set to a deleting state that every read leaves out, and a sweep then removes the rows and the unsupported phrases.

The first write sets a deleting state on the project's row, and every read filter excludes the entries of a project in that state, so the data is unreachable at once and in one version. A sweep then removes the rows, records and phrases in the order of a1 and finally the record. The projects table gains a state column and every read of s1, s3 and s5 gains a join or a second filter against it.

**Rejected because:** Hides the data at once but reopens s1, s3 and s5's read filters and the projects table (partial on sc1, sc2, k7, k10), and still needs a1's whole sweep.

## 9. References

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-the-entry-and-its-scope`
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

- HLD amendment. The HLD sketch puts deleteProject on Maintenance with compact, and s7's LLD says s8 adds it there; this LLD keeps delete_project on ProjectStore, where the code and s1 have it, and does not edit Maintenance, since s8 owns no contract. The return type changes from None to DeletionResult so the caller can record counts, and the new module core/maintenance/deletion.py and the type DeletionResult are added beside s7's. No amendment is filed; the user decides whether to file one, as for the s1 to s7 refinements.
- Deleted data stays in older table versions after delete_project returns, for up to the compaction window (60 minutes by default) plus the time to the next compaction. A reader that started earlier can still read it. Whether a deletion should trim the versions at once, which would fail readers that started earlier, is the user's decision; the ProjectStore docstring is reworded to say what holds.
- The store does not check the project record when it applies a change, so an entry for a deleted project can be stored by a session that started before the deletion. Calling delete_project again removes it. Whether apply should refuse an unknown project, or the caller should end such sessions, belongs to s1's rules and module 6 and is not decided here.
- What decides that a project's last path has gone, who calls delete_project and who records the returned counts belong to core/identity (Overwritten.deleted) and module 6; the store has no thread, caller or overwrite logic here.
- A deleted project's data is removed in several writes, not one: between steps a reader can still reach the project's entries by vector or name search with part of their graph gone. A single committed hide (a deleting state on the project) was considered as alternative a3 and rejected for the cost it puts on every search; the user can reopen that.
- Linux and Windows are not tested; the deletion is shown only by the in-memory store and the macOS LanceDB spikes of the earlier stories, and a project larger than one write batch is not measured. Linux and Windows testing is the user's.

## Citations

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-the-entry-and-its-scope`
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
