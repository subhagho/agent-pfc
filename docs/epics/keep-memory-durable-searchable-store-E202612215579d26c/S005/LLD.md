<!-- insrc:artifact LLD-5579d26c8d62e65f-s5 -->

# LLD: STORY-5579d26c8d62e65f-s5 — Show each caller only what their scope allows

## Summary

**Epic:** `keep-memory-durable-searchable-store`
**HLD base run:** `wf-1797861148076-xr2ig4`
**HLD effective hash:** `1f56ef3cc616...`
**Tracker:** [subhagho/agent-pfc#46](https://github.com/subhagho/agent-pfc/issues/46)

This story makes sure a caller sees only what their scope allows, and proves it. It closes the two reads that took no eligibility (the list of official names, and the search for similar entries in one scope), refuses to open a store whose mode does not accept personal entries when its directory already holds some, and adds one shared suite that checks every read of every port, on both the in-memory store and the LanceDB store, against the single rule Eligibility.includes. The suite covers global, project, module and personal entries of several projects and users, user ids that differ only in letter case, and phrases shared by several projects.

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
**Consumes:** `sc1` (Entry write contract), `sc2` (Store mode and visibility rule), `sc3` (Phrase graph contract)

**Adjacent scope (owned by other stories — do NOT implement here):**
- `s1`: The new backend package core/store_lancedb with its entries and history tables, the checkpoint and project tables, atomic application of a change and the single-writer precondition. The safe-name encoding of user ids and the SQL-free filter construction used by every query. The embedding identity pin. The in-memory implementation and the shared contract test that both implementations run. Also the architecture-table rows for core/store_lancedb, core/retrieval and core/maintenance, and the lancedb and Arrow dependencies. Because this is the XL story, the LLD should split its work into the reopened definitions, the backend skeleton and the contract test, without changing the Epic's graph. — owns `sc1`, `sc2`
- `s2`: The phrases and edges tables, keying of phrases by normalized text, storing an entry's phrases and links in the same atomic change as the entry, the rebuild from stored entries, and the way the edge table leaves room for a provenance table later. — owns `sc3`
- `s3`: Vector search over entries and phrases, keyword search over tagged names with loose matching and exact-first ranking, the fetch limits, the result limit, the optional threshold and the cut counts. The pure core/retrieval package begins here with the limits, ranking and cut rules. — owns `sc4`
- `s4`: In core/retrieval: the walk over meaning edges with best-path score, per-hop factor and depth, the return of an exception with the rule it limits, and the preferred-only filter for competing entries (asking user's own entry first, then the latest stated). The filter is a pure function that module 6 also calls on merged results. Defaults for depth and factor are settings values, replaced after the quality story.
- `s6`: Refusal of vectors of another embedding identity on write and on search, and the replace-all step with its all-or-nothing behaviour. — owns `sc6`
- `s7`: The pure maintenance rules in core/maintenance, the move of retired entries to history without vectors and phrase links, purging, removal of old table versions, and the scheduled call to compact through the indexer thread. — owns `sc5`
- `s8`: Deleting a project's entries, history and search data in the order the maintenance rules set, removing phrases left without entries, leaving global entries and other projects untouched, and completing after a failure.
- `s9`: Opening the store for each mode from settings, the written statement of what is built first and what each later mode needs, and a check against the ports that the sync, server and quality work can be added without a change to the stored shape.

## 2. Contract details

**Surface level:** internal-shared

### 2.1 `require_mode_fits`

```typescript
def require_mode_fits(settings: StoreSettings, holds_personal: bool) -> None
```

**Parameters:**
- `settings: StoreSettings` — The mode this store is opened in; accepts_personal says whether it may hold personal entries.
- `holds_personal: bool` — Whether the directory being opened already holds at least one personal entry, active or retired.

**Returns:** `None` — Nothing; the call returns when the mode may hold what the directory holds.

**Errors:**
- `Failure(invalid_configuration)` when settings does not accept personal entries and holds_personal is true; the message names the setting 'mode' and never repeats a user id or an entry.
- `Failure(invalid_input)` when settings is not a StoreSettings or holds_personal is not a bool.

**Postconditions:**
- A mode that accepts personal entries never fails, whatever the directory holds.
- A mode that does not accept them fails exactly when personal entries are held.
- The function reads no file and no store; it is pure.

### 2.2 `open_store`

```typescript
def open_store(directory: str, settings: StoreSettings) -> LanceStore
```

**Parameters:**
- `directory: str` — Where the store lives, as in s1.
- `settings: StoreSettings` — The mode of this store, as in s1.

**Returns:** `LanceStore` — The opened store, as in s1; it is returned only after require_mode_fits has accepted what the directory holds.

**Errors:**
- `Failure(invalid_configuration)` when The directory holds personal entries and the mode does not accept them (from require_mode_fits).
- `Failure(backend_failed)` when The directory cannot be read (as in s1).

**Preconditions:**
- As in s1: the format check has passed.

**Postconditions:**
- No read or write is served by a store that was refused.
- The check looks at the entries table whatever the status of the rows, so a retired personal entry also refuses a server store.

### 2.3 `LanceStore.holds_personal`

```typescript
def holds_personal(self) -> bool
```

**Returns:** `bool` — True when at least one row of the entries table or the history table has a personal scope.

**Errors:**
- `Failure(backend_failed)` when The tables cannot be read.

**Preconditions:**
- The store is open.

**Postconditions:**
- The answer comes from the user_key column with a limit of one row; it does not read entry text.
- It is a method of the backend class, not of a port: callers outside the backend never see it.

### 2.4 `EntryStore.names`

```typescript
def names(self, eligibility: Eligibility) -> tuple[str, ...]
```

**Parameters:**
- `eligibility: Eligibility` — Whose view this is; replaces the project argument.

**Returns:** `tuple[str, ...]` — The official names of the active entries the eligibility includes, each once, in sorted order.

**Errors:**
- `Failure(backend_failed)` when The store cannot be read.

**Postconditions:**
- A name that only an entry outside the eligibility carries is not returned, whatever the project.
- A name carried by an included entry and an excluded one is returned once.
- A retired entry's names are not returned.

### 2.5 `EntrySearch.nearest_in_scope`

```typescript
def nearest_in_scope(self, eligibility: Eligibility, scope: ScopeKey, vector: StoredVector, limit: int) -> tuple[ScoredEntry, ...]
```

**Parameters:**
- `eligibility: Eligibility` — Whose view this is.
- `scope: ScopeKey` — The one scope to look in; replaces the scope argument of similar.
- `vector: StoredVector` — The vector of the new entry.
- `limit: int` — How many entries at most; at least one.

**Returns:** `tuple[ScoredEntry, ...]` — The active entries whose scope key equals scope, nearest first, each scored with its cosine similarity.

**Errors:**
- `Failure(invalid_input)` when limit is below one, or eligibility does not include scope; the message names 'scope' and never repeats it.
- `Failure(backend_failed)` when The store cannot be read.

**Postconditions:**
- The scope and status filters are applied before the nearest are taken, so entries of other scopes take no place.
- A personal scope is matched on the lower-cased user, as every other read.
- It replaces EntryStore.similar; Matches is not used.

## 3. Data model changes

### 3.1 `EntryStore` — field-modify

names takes an Eligibility instead of a ProjectId and returns the names of the entries it includes. It is the only change to an existing member; no code calls it yet.

```
- def names(self, project: ProjectId) -> tuple[str, ...]
+ def names(self, eligibility: Eligibility) -> tuple[str, ...]
```

**Call sites:**
- `src/agent_pfc/core/common/storage.py`
- `tests/test_storage_interfaces.py`

### 3.2 `EntryStore` — field-remove

similar is removed. Its exact-scope search becomes EntrySearch.nearest_in_scope, which takes an Eligibility and returns scored entries. s3 already removes Matches, which similar returned.

```
- def similar(self, scope: ScopeKey, lookup: Lookup, fetch_limit: int) -> Matches
```

**Call sites:**
- `src/agent_pfc/core/common/storage.py`
- `tests/test_storage_interfaces.py`
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S003/LLD.md`

### 3.3 `EntrySearch` — field-add

Adds nearest_in_scope to the protocol that s3 defines. It is a read like the others of the protocol and takes an Eligibility first.

```
+ def nearest_in_scope(self, eligibility, scope, vector, limit) -> tuple[ScoredEntry, ...]
```

**Call sites:**
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S003/LLD.md`

### 3.4 `StoreSettings` — invariant-change

s1 states that accepts_personal decides which writes are refused. It also decides which directories may be opened: a mode that does not accept personal entries cannot open a directory that holds some. The settings and the computed field do not change.

**Call sites:**
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`

### 3.5 `READ_SURFACE` — new

A table in tests/test_read_surface.py that lists every public read method of the store classes and ports (EntryLookup, EntrySearch, GraphReader, EntryStore, ProjectRegistry, LanceStore and the in-memory store) and how each is scoped: 'eligibility' for a method that takes an Eligibility and returns entries, names, edges or phrases of entries; 'registry' for ProjectRegistry reads; 'internal' for reads that return no entry content, with a reason. A public method not in the table, or an entry-bearing method with no eligibility parameter, fails the test.

**Call sites:**
- `tests/test_storage_interfaces.py`
- `tests/protocol_checks.py`

### 3.6 `VisibilityWorld` — new

A test fixture in tests/visibility_checks.py: one fixed population of entries (global; project A and project B; modules A/x and A/y; personal entries of alice written as Alice and of bob; entries behind phrases shared by several projects) written through apply into any store, a matrix of callers (each project, module list and user, one with another letter case, one with no user), and expected_ids(world, eligibility), the oracle computed only from Eligibility.includes over the entries' scope keys.

**Call sites:**
- `tests/project_builders.py`
- `tests/test_projects.py`
- `tests/test_users.py`
- `tests/test_scopes.py`

## 4. Interaction with shared contracts

| Contract | Role | How |
| :--- | :--- | :--- |
| `sc1` | consumes | Relies on plan_change refusing a personal addition when the mode does not accept it, and proves it for each mode with the write path of s1; it adds no write path and changes no failure of apply. The check at open is a read of what the directory holds. |
| `sc2` | consumes | Eligibility.includes is the oracle and the rule is unchanged. s5 adds require_mode_fits to the store_mode.py module that s1 creates, and a call to it in open_store; both are additions to s1's definitions and are recorded as an open question. |
| `sc3` | consumes | Reads GraphReader.neighbours as designed and checks that an edge shared by several projects is followed while an entry behind it is shown only if the eligibility includes it; no port or field of s2 changes. |

## 5. Error paths

**Error cases**

- **A server store is opened on a directory that holds personal entries, written earlier by a local store** (recoverable)
  - Detection: open_store calls LanceStore.holds_personal, which asks the entries and history tables for one row with a user_key set, and passes the answer with the settings to require_mode_fits, which compares it with accepts_personal.
  - Response: A Failure of kind invalid_configuration that names the setting 'mode' and not a user or an entry; no store object is returned, so nothing is read or written.
  - User impact: The memory server does not start in server mode on that directory; the message says the mode and the directory do not fit, and the user must use a local mode or a different directory.
- **A personal entry is offered to a store whose mode does not accept it** (recoverable)
  - Detection: plan_change (s1) sees addition.entry.scope.key.is_personal while accepts_personal is false.
  - Response: As in s1: Failure(invalid_input) naming the field, nothing stored and the checkpoint not moved; this story adds a test for each mode and no new failure.
  - User impact: The indexer rejects the change; a server never holds a personal entry.
- **nearest_in_scope is called with a scope the eligibility does not include, for example another user's personal scope** (recoverable)
  - Detection: The method calls Eligibility.includes(scope) before it reads anything and finds it false.
  - Response: Failure(invalid_input) naming 'scope', without repeating the scope; nothing is read.
  - User impact: The caller learns only that it may not look there; no entry or count of the other scope is revealed.
- **holds_personal or a read cannot read the tables** (recoverable)
  - Detection: The LanceDB call raises, and the backend wraps it as a Failure.
  - Response: Failure(backend_failed) from the read or from open_store; open_store does not guess an answer, so a store whose directory cannot be inspected is not opened.
  - User impact: The server does not start, or the search fails, with a backend message; nothing is shown that the rule has not checked.
- **A new public read method is added to a store class or a port without a place in the read-surface table, or an entry-bearing read has no eligibility parameter** (recoverable)
  - Detection: tests/test_read_surface.py lists the public methods of each class by inspection and compares the list with READ_SURFACE and with each method's signature.
  - Response: The test fails and names the method, so the change cannot be merged until the read is classified and takes an Eligibility.
  - User impact: None for a user; a reviewer sees the failure before the read exists in a release.

**Edge cases**

| Input | Expected |
| :--- | :--- |
| A local store holds personal entries of alice and bob; alice reads | Only alice's personal entries are returned with the global and her project and module entries; bob's are not returned by any read. |
| A personal entry written for user Alice and a read by alice, ALICE and aLiCe | All three callers see the same personal entries; the user is compared on lower-cased text and the entry still reads back with the id as detected. |
| A caller whose eligibility has no user | No personal entry is returned by any read, and nearest_in_scope refuses a personal scope. |
| A project B caller reads through a phrase shared with project A | The phrase is followed and the edges to entries of project B and global entries are returned; the edges to project A's entries and to personal entries of others are left out, so the entries behind them are not shown. |
| A phrase indexes only entries the caller may not see | neighbours returns no entry edge for it and no entry is returned; the phrase key is used inside retrieval and never appears in a result. |
| A global entry and a project entry share a phrase and a caller of a third project reads | Only the global entry's edge is returned. |
| A retired personal entry in a directory opened in server mode | The directory is refused, because the check counts rows of any status and of the history table too. |
| An empty directory opened in any mode | It opens; holds_personal is false and require_mode_fits accepts every mode. |
| A local store opened as server_plus_local | It opens; both modes accept personal entries, so the check never refuses between them. |
| names called by two callers whose projects carry the same official name | Each gets the name once, from the entries each is allowed to see; a name carried only by the other project or by another user's personal entry is not returned. |
| nearest_in_scope for a module scope whose path is not among the eligibility's modules | Failure(invalid_input) naming 'scope'; the same module scope with the path listed returns only the entries of that module key. |
| A user id with a namespace and a backslash, such as DOMAIN\Alice, read as domain\alice | Treated as the same user, as s1 stores it; the suite runs this id through every read. |
| Reads through the in-memory store and the LanceDB store over the same world | Every read returns the same ids for the same eligibility, and both equal the oracle. |

**Invariants to preserve**

- Reads return global entries and the caller's own project, module and personal entries, and scope does not affect ranking. [[c1]]
- Personal entries are never sent to the server and are returned only to the user they belong to. [[c5]]
- A user id is kept exactly as detected and compared on lower-cased text; nothing hashes or derives it. [[c7]]

## 6. Test strategy

**Test framework:** `pytest, with mypy for types, as the project already runs; test files named test_*.py under tests/, shared fixtures and checks in plain modules beside them (visibility_checks.py, protocol_checks.py), and one contract module run against both stores through a fixture`

**Test levels**

- **contract** — One suite that runs the visibility checks against the in-memory store and the LanceDB store over the same world, so both are held to the one rule and to each other.
  - Subjects: `tests/visibility_checks.py: VisibilityWorld, the caller matrix and the oracle expected_ids built only from Eligibility.includes`, `every entry read: entry, entries, active_entries, nearest_entries, entries_named, nearest_in_scope, names`, `neighbours over phrases shared by entries of several projects, a global entry and personal entries`, `retrieve over the store for each caller, with the walk on, returns only entries the oracle allows`, `a personal entry written under one letter case and read under others, including DOMAIN\Alice read as domain\alice`, `a caller with no user`, `the same ids from both stores for the same caller`
  - Fixtures: `tests/visibility_checks.py`, `the in-memory store and a LanceDB store in a temporary directory, as in s1's tests/test_store_contract.py`, `a fake embedder from tests/fake_embedder.py for the vectors`
- **integration** — Prove the mode rules end to end: the write refusal for each mode and the check when a directory is opened.
  - Subjects: `a personal addition is refused by server and accepted by local and server_plus_local, with nothing stored and the checkpoint unmoved on refusal`, `open_store on a directory written by a local store: accepted as local and server_plus_local, refused as server, also when the only personal entry is retired or in history`, `an empty directory opens in every mode`, `the in-memory store's constructor makes the same check`
  - Fixtures: `a temporary directory written by a store opened in local mode`
- **unit** — Prove the pure rule and the classification of reads.
  - Subjects: `require_mode_fits for each mode with and without personal entries, and its two invalid-input cases`, `tests/test_read_surface.py: every public read method of each store class and port is in READ_SURFACE, and every entry-bearing method takes an eligibility parameter`, `no result type that leaves core/retrieval holds a phrase key (a scan of the field types of Retrieved, Preferred and ExceptionPair)`, `names and nearest_in_scope refuse or omit what the eligibility does not include`
  - Fixtures: `tests/protocol_checks.py for the protocol shapes`
- **unit** — Keep the architecture rules and the pinned sets that this story touches.
  - Subjects: `tests/test_architecture.py: core/common/store_mode.py imports no storage library and only the modules it may`, `tests/test_storage_interfaces.py and tests/test_storage_definitions.py: EntryStore without similar, names with an eligibility, EntrySearch with nearest_in_scope`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_visibility.py::test_every_read_returns_only_what_the_eligibility_includes[memory]`, `tests/test_visibility.py::test_every_read_returns_only_what_the_eligibility_includes[lancedb]`, `tests/test_visibility.py::test_retrieve_returns_only_what_the_eligibility_includes`, `tests/test_read_surface.py::test_every_public_read_is_classified_and_takes_an_eligibility`, `tests/test_visibility.py::test_names_and_nearest_in_scope_respect_the_eligibility` |
| `ac2` | `tests/test_visibility.py::test_a_personal_entry_is_seen_under_any_letter_case_of_the_user`, `tests/test_visibility.py::test_a_user_id_with_a_namespace_is_matched_on_lower_case`, `tests/test_visibility.py::test_no_user_sees_no_personal_entry` |
| `ac3` | `tests/test_store_mode.py::test_a_personal_entry_is_refused_by_server_and_accepted_by_local_modes`, `tests/test_store_mode.py::test_require_mode_fits_refuses_exactly_when_personal_entries_are_held`, `tests/test_store_lancedb.py::test_open_store_refuses_a_directory_with_personal_entries_in_server_mode`, `tests/test_store_lancedb.py::test_open_store_counts_retired_and_history_rows` |
| `ac4` | `tests/test_visibility.py::test_a_shared_phrase_is_followed_but_only_included_entries_are_shown`, `tests/test_visibility.py::test_a_phrase_that_indexes_only_hidden_entries_returns_nothing`, `tests/test_read_surface.py::test_no_result_type_that_leaves_retrieval_holds_a_phrase_key` |

## 7. Alternatives considered

### 7.1 a1: Close the open reads, check the mode at open, and prove the whole read surface with one shared suite — **CHOSEN**

Give names and similar an Eligibility, refuse a directory that holds personal entries in a mode that does not accept them, and add a world-based visibility suite plus a read-surface registry that both stores must pass.

Three parts. First, the two reads outside the rule are reshaped: EntryStore.names takes an Eligibility instead of a project, and EntryStore.similar is replaced by EntrySearch.nearest_in_scope(eligibility, scope, vector, limit), which returns scored entries and refuses a scope the eligibility does not include; Matches is not needed. Second, a pure function in core/common/store_mode.py, require_mode_fits(settings, holds_personal), is called by open_store (and the in-memory store's constructor) with the answer of a backend method holds_personal(), so a directory with personal entries is refused by a store whose mode does not accept them. Third, the proof, written once and run on both stores: tests/visibility_checks.py builds one population (global, two projects, two modules, personal entries of two users including one written in a different letter case, entries behind shared phrases) and a matrix of callers, computes the expected ids from Eligibility.includes alone, and checks each read of each port against it; tests/test_read_surface.py lists every public read method of the store classes with how it is scoped and fails when a method is not listed or an entry-bearing method has no eligibility parameter. A structural test checks that no result type that leaves core/retrieval holds a phrase key.

### 7.2 a2: Proof only

Add the visibility suite and the read-surface registry and leave names, similar and the open-time check as recorded gaps.

Write tests/visibility_checks.py and tests/test_read_surface.py as in a1 and run them on both stores, but do not change names, similar or open_store. The registry records names and similar as reads that are outside the rule and marks them as known gaps; the missing mode check at open is an open question for s9, which opens the store for each mode.

**Rejected because:** Cheapest, but it violates k7: names and similar stay outside the rule and a registry marks them as accepted gaps, and a server store would serve personal entries from a directory a local store filled (partial on ac1, ac3 and k10).

### 7.3 a3: Bind the eligibility once in a scoped view

Every read goes through a view object made with one Eligibility, so no read method takes one and none can be called without it.

A new class in core/common wraps a store and an Eligibility and offers the read methods without an eligibility parameter; the raw store reads are kept only for the indexer. Callers receive only the view. Retrieval, the walk and the filter would take the view instead of the store and the eligibility.

**Rejected because:** Strong by construction but costs L: it rewrites the read signatures of s1 to s4 (partial on sc2 and sc3), and the suite and the open-time check are still needed (partial on ac3).

## 8. References

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-the-entry-and-its-scope`
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index`
- **[[c5]]** `doc` `docs/REQUIREMENTS.md#16-deployment`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c7]]** `code` `src/agent_pfc/core/common/users.py`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c13]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- **[[c14]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- **[[c15]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S003/LLD.md`
- **[[c16]]** `code` `src/agent_pfc/core/common/projects.py`
- **[[c17]]** `code` `src/agent_pfc/core/common/entries.py`

## 9. Open questions

- HLD amendment. This LLD changes definitions that s1, s2 and s3 own: it adds require_mode_fits to s1's store_mode.py and a call to it, with a holds_personal query, in s1's open_store; it gives EntryStore.names an Eligibility; and it removes EntryStore.similar and adds EntrySearch.nearest_in_scope to s3's port. s3's LLD removes Matches but leaves similar, which returned it, so one of the two had to change. No amendment is filed; the user decides whether to file one, as for the s1 to s4 refinements.
- The proof holds for entries, names and edges. ProjectRegistry.projects returns every registered project, with its paths, to any caller; this LLD treats the registry as outside the entry visibility rule and registers it as 'registry' in the read-surface table. Whether a server should show a caller only the projects that caller may see belongs to the sync and server work (module 6 and later).
- Phrase edges are shared across projects (L5), so a phrase-to-phrase edge that a model created from one project's or one user's entry can be followed by another caller's walk, which then reaches only entries that caller may see. No text or entry is leaked, but the existence of the edge is derived from an entry the caller cannot see. L12 (each edge traced to its entries) is Proposed; if it is agreed, the edge could be filtered by the entries it came from.
- The phrases table keeps the normalized phrase text as its key. No result type that leaves core/retrieval carries a phrase key, and a test scans for it, but nearest_phrases itself takes no eligibility and returns keys to its caller inside the core. A later port that exposes phrases beyond retrieval must filter them by the entries behind them.
- Opening a directory in a mode that does not accept personal entries is refused, not repaired. Whether a user may move a local store to a server by removing its personal entries first, and how, is not designed here; s9 opens the store for each mode and should state it.
- An id that already exists in another scope is refused with the same failure as any other used id, so a writer can learn that an id exists. Ids are written only by the indexer thread, so no caller reaches this; it is noted for the server mode where several users' sessions feed one indexer.

## Citations

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-the-entry-and-its-scope`
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index`
- **[[c5]]** `doc` `docs/REQUIREMENTS.md#16-deployment`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c7]]** `code` `src/agent_pfc/core/common/users.py`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c13]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- **[[c14]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- **[[c15]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S003/LLD.md`
- **[[c16]]** `code` `src/agent_pfc/core/common/projects.py`
- **[[c17]]** `code` `src/agent_pfc/core/common/entries.py`
