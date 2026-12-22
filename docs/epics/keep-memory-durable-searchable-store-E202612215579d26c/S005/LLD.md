<!-- insrc:artifact LLD-5579d26c8d62e65f-s5 -->

# LLD: STORY-5579d26c8d62e65f-s5 — Show each caller only what their scope allows

## Summary

**Epic:** `keep-memory-durable-searchable-store`
**HLD base run:** `wf-1797861148076-xr2ig4`
**HLD effective hash:** `1f56ef3cc616...`
**Tracker:** [subhagho/agent-pfc#46](https://github.com/subhagho/agent-pfc/issues/46)

This story makes sure a caller sees only what their scope allows, and proves it. It gives the list of official names an eligibility, so no entry read is left outside the rule, and it refuses to open a store whose mode does not accept personal entries when the directory already holds some. It then adds one shared suite that runs every read of every port, on the in-memory store and the LanceDB store, against the single rule Eligibility.includes, with global, project, module and personal entries of several projects and users, user ids that differ only in letter case, and phrases shared by several projects. A table of reads fails when a read is added without a place in it or takes no eligibility.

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
- `holds_personal: bool` — Whether the directory being opened already holds at least one personal entry, active, retired or in history.

**Returns:** `None` — Nothing; the call returns when the mode may hold what the directory holds.

**Errors:**
- `Failure(invalid_configuration)` when settings does not accept personal entries and holds_personal is true; the message names the setting 'mode' and never repeats a user id or an entry
- `Failure(invalid_input)` when settings is not a StoreSettings or holds_personal is not a bool

**Postconditions:**
- A mode that accepts personal entries never fails, whatever the directory holds
- A mode that does not accept them fails exactly when personal entries are held
- Reads no file and no store; pure; lives in core/common/store_mode.py, the module s1 creates

### 2.2 `open_store`

```typescript
def open_store(directory: str, settings: StoreSettings) -> LanceStore
```

**Parameters:**
- `directory: str` — Where the store lives, as in s1.
- `settings: StoreSettings` — The mode of this store, as in s1.

**Returns:** `LanceStore` — The opened store, as in s1; it is returned only after require_mode_fits has accepted what the directory holds.

**Errors:**
- `Failure(invalid_configuration)` when The directory holds personal entries and the mode does not accept them (from require_mode_fits)
- `Failure(backend_failed)` when The directory cannot be read (as in s1)

**Preconditions:**
- As in s1: the format check has passed

**Postconditions:**
- The format check and the pin read of s1 run first, then holds_personal, then require_mode_fits
- No read or write is served by a store that was refused
- The check looks at the entries table whatever the status of the rows, so a retired personal entry also refuses a server store

### 2.3 `LanceStore.holds_personal`

```typescript
def holds_personal(self) -> bool
```

**Returns:** `bool` — True when at least one row of the current generation of the entries table, or of the history table, has a personal scope; false when neither table exists, as in a directory with no pin.

**Errors:**
- `Failure(backend_failed)` when The tables cannot be read

**Preconditions:**
- The store is open and the generation is read from store_meta, as in s1

**Postconditions:**
- The answer comes from the user_key column with a limit of one row; it does not read entry text
- A missing table counts as no row, so an empty directory opens in every mode
- It is a method of the backend class, not of a port: callers outside the backend never see it

### 2.4 `EntryStore.names`

```typescript
def names(self, eligibility: Eligibility) -> tuple[str, ...]
```

**Parameters:**
- `eligibility: Eligibility` — Whose view this is; replaces the project argument.

**Returns:** `tuple[str, ...]` — The official names of the active entries the eligibility includes, each once, sorted by their text.

**Errors:**
- `Failure(backend_failed)` when The store cannot be read

**Postconditions:**
- The names are decoded from entry_json of the visible active entries, as written, because names_text is lower-cased and lossy
- A name that only an entry outside the eligibility carries is not returned, whatever the project
- A name carried by an included entry and an excluded one is returned once
- A retired entry's names are not returned

### 2.5 `NamesRequest`

```typescript
@dataclass(frozen=True, kw_only=True) class NamesRequest: version: ContractVersion; project: ProjectId; modules: tuple[str, ...] = (); user: UserId | None = None
```

**Parameters:**
- `version: ContractVersion` — The wire version, unchanged in number: the new fields are optional.
- `project: ProjectId` — The project, as before.
- `modules: tuple[str, ...]` _(optional)_ — The module paths that apply; empty means entries of the project and the global ones only.
- `user: UserId | None` _(optional)_ — The user whose personal entries apply; none means no personal entry.

**Returns:** `NamesRequest` — A request from which the memory server builds an Eligibility(project, modules, user).

**Errors:**
- `Failure(invalid_input)` when modules is not a tuple of relative paths or user is not a UserId (the same checks as Eligibility)

**Postconditions:**
- A request built without modules and user keeps its earlier meaning and its encoding
- NamesResponse is unchanged

## 3. Data model changes

### 3.1 `EntryStore` — field-modify

names takes an Eligibility instead of a ProjectId and returns the names of the entries it includes. It is the only change to an existing member of EntryStore by this story; similar keeps the shape s3 gives it (an Eligibility first) and Matches stays. No code calls names yet.

```
- def names(self, project: ProjectId) -> tuple[str, ...]
+ def names(self, eligibility: Eligibility) -> tuple[str, ...]
```

**Call sites:**
- `src/agent_pfc/core/common/storage.py`
- `tests/test_storage_interfaces.py`

### 3.2 `NamesRequest` — field-add

The wire request gains optional modules and user in the current wire version, so a server can build the Eligibility; a request without them keeps its earlier meaning. NamesResponse is unchanged.

```
NamesRequest: + modules: tuple[str, ...] = (), + user: UserId | None = None
```

**Call sites:**
- `src/agent_pfc/core/common/contract_query.py`
- `tests/test_contract_requests.py`
- `tests/test_contract_wire.py`

### 3.3 `StoreSettings` — invariant-change

s1 states that accepts_personal decides which writes are refused. It also decides which directories may be opened: a mode that does not accept personal entries cannot open a directory that holds some. The settings and the computed field do not change.

**Call sites:**
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`

### 3.4 `READ_SURFACE` — new

A table in tests/test_read_surface.py that lists every public read method of the store classes and ports (EntryLookup including entries, EntrySearch, GraphReader including phrases and index_is_current, EntryStore including similar and names, ProjectRegistry, LanceStore and the in-memory store) and how each is scoped: 'eligibility' for a method that takes an Eligibility and returns entries, names, edges or phrases of entries; 'registry' for ProjectRegistry reads; 'internal' for reads that return no entry content, with a reason. A public method not in the table, or an entry-bearing method with no eligibility parameter, fails the test.

**Call sites:**
- `tests/test_storage_interfaces.py`
- `tests/protocol_checks.py`

### 3.5 `VisibilityWorld` — new

A test fixture in tests/visibility_checks.py: one fixed population of entries (global; project A and project B; modules A/x and A/y; personal entries of alice written as Alice and of bob; one personal entry of a namespaced id written as DOMAIN\Alice; entries behind phrases shared by several projects) written through apply into any store, a matrix of callers (each project, module list and user, one with another letter case, one with no user), and expected_ids(world, eligibility), the oracle computed only from Eligibility.includes over the entries' scope keys.

**Call sites:**
- `tests/project_builders.py`
- `tests/test_projects.py`
- `tests/test_users.py`
- `tests/test_scopes.py`

## 4. Interaction with shared contracts

| Contract | Role | How |
| :--- | :--- | :--- |
| `sc1` | consumes | Relies on plan_change refusing a personal addition when the mode does not accept it, and proves it for each mode with the write path of s1; it adds no write path and changes no failure of apply. The order of checks in apply is s1's (unchanged or out_of_sequence, then the identity pin, then ids, scopes and mode), so every mode test uses vectors of the pinned identity. The check at open is a read of what the directory holds. |
| `sc2` | consumes | Eligibility.includes is the oracle and the rule is unchanged. s5 adds require_mode_fits to the store_mode.py module that s1 creates, and a call to it in open_store with the answer of holds_personal; both are additions to s1's definitions and are recorded as an open question and as a method-add amendment proposal. |
| `sc3` | consumes | Reads GraphReader.neighbours, phrases and index_is_current as s2 designed and checks that an edge shared by several projects is followed while an entry or phrase behind it is shown only if the eligibility includes it; no port or field of s2 changes. |

## 5. Error paths

**Error cases**

- **A server store is opened on a directory that holds personal entries, written earlier by a local store** (recoverable)
  - Detection: open_store calls LanceStore.holds_personal, which asks the current generation of the entries table and the history table for one row with a user_key set, and passes the answer with the settings to require_mode_fits, which compares it with accepts_personal.
  - Response: A Failure of kind invalid_configuration that names the setting 'mode' and not a user or an entry; no store object is returned, so nothing is read or written.
  - User impact: The memory server does not start in server mode on that directory; the message says the mode and the directory do not fit, and the user must use a local mode or a different directory.
- **A personal entry is offered to a store whose mode does not accept it** (recoverable)
  - Detection: plan_change (s1) sees addition.entry.scope.key.is_personal while accepts_personal is false, after the unchanged or out_of_sequence decision and the identity pin check have passed.
  - Response: As in s1: Failure(invalid_input) naming the field, nothing stored and the checkpoint not moved; this story adds a test for each mode, built with vectors of the pinned identity so that this refusal and not the identity refusal is what is proved.
  - User impact: The indexer rejects the change; a server never holds a personal entry.
- **similar, nearest_entries or entries_named is called with a scope the eligibility does not include, for example another user's personal scope** (recoverable)
  - Detection: The method calls Eligibility.includes(scope) before it reads anything and finds it false.
  - Response: Failure(invalid_input) naming 'scope', without repeating the scope; nothing is read.
  - User impact: The caller learns only that it may not look there; no entry or count of the other scope is revealed.
- **holds_personal or a read cannot read the tables** (recoverable)
  - Detection: The LanceDB call raises, and the backend wraps it as a Failure; a table that does not exist is not a failure and counts as no row.
  - Response: Failure(backend_failed) from the read or from open_store; open_store does not guess an answer, so a store whose directory cannot be inspected is not opened.
  - User impact: The server does not start, or the search fails, with a backend message; nothing is shown that the rule has not checked.
- **A NamesRequest carries modules that are not relative paths, or a user that is not a UserId** (recoverable)
  - Detection: NamesRequest.__post_init__ runs the same checks as Eligibility on modules and user.
  - Response: Failure(invalid_input) naming 'modules' or 'user'; the server builds no Eligibility.
  - User impact: The caller is told which field is wrong and sends the request again.
- **A new public read method is added to a store class or a port without a place in the read-surface table, or an entry-bearing read has no eligibility parameter** (recoverable)
  - Detection: tests/test_read_surface.py lists the public methods of each class by inspection and compares the list with READ_SURFACE and with each method's signature.
  - Response: The test fails and names the method, so the change cannot be merged until the read is classified and takes an Eligibility.
  - User impact: None for a user; a reviewer sees the failure before the read exists in a release.

**Edge cases**

| Input | Expected |
| :--- | :--- |
| A local store holds personal entries of alice and bob; alice reads | Only alice's personal entries are returned with the global and her project and module entries; bob's are not returned by any read. |
| A personal entry written for user Alice and a read by alice, ALICE and aLiCe | All three callers see the same personal entries; the user is compared on lower-cased text and the entry still reads back with the id as detected. |
| A caller whose eligibility has no user | No personal entry is returned by any read, and similar and the scope argument refuse a personal scope. |
| A project B caller reads through a phrase shared with project A | The phrase is followed and the edges to entries of project B and global entries are returned; the edges to project A's entries and to personal entries of others are left out, so the entries behind them are not shown. |
| A phrase indexes only entries the caller may not see | phrases does not return it and neighbours returns no edge for it, so no entry is returned and the phrase does not show that a hidden entry exists. |
| A phrase-to-phrase edge made from an entry the caller may not see | neighbours returns the edge only when both phrases lead to at least one visible entry, so the edge is not returned if either end is visible only through hidden entries. |
| A global entry and a project entry share a phrase and a caller of a third project reads | Only the global entry's edge is returned. |
| A retired personal entry in a directory opened in server mode | The directory is refused, because the check counts rows of any status and of the history table too. |
| An empty directory, or one with no pin, opened in any mode | It opens; the tables do not exist, holds_personal is false and require_mode_fits accepts every mode. |
| A local store opened as server_plus_local | It opens; both modes accept personal entries, so the check never refuses between them. |
| names called by two callers whose projects carry the same official name | Each gets the name once, from the entries each is allowed to see, spelled as written; a name carried only by the other project or by another user's personal entry is not returned. |
| names with two visible entries that carry PostgreSQL and postgresql | Both spellings are returned, since names are returned as written and de-duplicated by exact text only. |
| similar for a module scope whose path is not among the eligibility's modules | Failure(invalid_input) naming 'scope'; the same module scope with the path listed returns only the entries of that module key. |
| A user id with a namespace and a backslash, such as DOMAIN\Alice, read as domain\alice | Treated as the same user, as s1 stores it; the suite runs this id through every read. |
| Reads through the in-memory store and the LanceDB store over the same world | Every read returns the same ids for the same eligibility, and both equal the oracle. |
| retrieve over the store with the default settings, where the walk depth is zero | Only entries the oracle allows are returned; the walk and the preferred filter are proved by s4, which builds after this story. |

**Invariants to preserve**

- Reads return global entries and the caller's own project, module and personal entries, and scope does not affect ranking. [[c4]]
- Personal entries are never sent to the server and are returned only to the user they belong to. [[c5]]
- A user id is kept exactly as detected and compared on lower-cased text; nothing hashes or derives it. [[c7]]
- Core logic does no I/O and the storage library is imported only by its backend package, so the mode rule is pure and the table query is inside the backend. [[c10]]

## 6. Test strategy

**Test framework:** `pytest, with mypy for types, as the project already runs; test files named test_*.py under tests/, shared fixtures and checks in plain modules beside them (visibility_checks.py, protocol_checks.py), and one contract module run against both stores through a fixture`

**Test levels**

- **contract** — One suite that runs the visibility checks against the in-memory store and the LanceDB store over the same world, so both are held to the one rule and to each other.
  - Subjects: `tests/visibility_checks.py: VisibilityWorld, the caller matrix and the oracle expected_ids built only from Eligibility.includes`, `every entry read of both stores: entry, entries, active_entries, nearest_entries and entries_named (with and without the scope argument), similar, names`, `GraphReader.neighbours, phrases and index_is_current over phrases shared by entries of several projects, a global entry and personal entries; a phrase and a phrase-to-phrase edge that only hidden entries lead to are not returned`, `Retrieval.retrieve for each caller with the default settings (walk depth zero) returns only entries the oracle allows`, `a personal entry written under one letter case and read under others, including DOMAIN\Alice read as domain\alice`, `a caller with no user`, `the same ids from both stores for the same caller`, `names returns the official names as written, once each, sorted, from visible active entries only`
  - Fixtures: `tests/visibility_checks.py`, `the in-memory store and a LanceDB store in a temporary directory, as in s1's tests/test_store_contract.py`, `tests/fake_embedder.py for the vectors`
- **integration** — Prove the mode rules end to end: the write refusal for each mode and the check when a directory is opened.
  - Subjects: `a personal addition is refused by server and accepted by local and server_plus_local, with nothing stored and the checkpoint unmoved on refusal, using vectors of the pinned identity`, `open_store on a directory written by a local store: accepted as local and server_plus_local, refused as server, also when the only personal entry is retired or in history`, `an empty directory and a directory with no pin open in every mode`
  - Fixtures: `a temporary directory written by a store opened in local mode`
- **unit** — Prove the pure rule, the wire type and the classification of reads.
  - Subjects: `tests/test_store_mode.py: require_mode_fits for each mode with and without personal entries, and its two invalid-input cases`, `tests/test_contract_requests.py and tests/test_contract_wire.py: NamesRequest with and without modules and user keeps its earlier encoding, refuses a bad module path and a user that is not a UserId`, `tests/test_read_surface.py: every public read method of each store class and port is in READ_SURFACE, and every entry-bearing method takes an eligibility parameter`, `tests/test_read_surface.py: no type that leaves core/retrieval (Retrieved, Matches, ScoredEntry, Entry) has a field of the type PhraseRef, PhraseNode, PhraseMatch, Edge or NodeRef, found by scanning the field types; the types of s4 are added to the scan by s4's own tests`
  - Fixtures: `tests/protocol_checks.py for the protocol shapes`
- **unit** — Keep the architecture rules and the pinned sets that this story touches.
  - Subjects: `tests/test_architecture.py: core/common/store_mode.py imports no storage library and only the modules it may`, `tests/test_storage_interfaces.py and tests/test_storage_definitions.py: EntryStore with names taking an Eligibility and similar as s3 defines it, and no nearest_in_scope on EntrySearch`, `tests/test_settings.py and tests/test_config.py: StoreSettings keeps its fields and computed accepts_personal`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_visibility.py::test_every_read_returns_only_what_the_eligibility_includes[memory]`, `tests/test_visibility.py::test_every_read_returns_only_what_the_eligibility_includes[lancedb]`, `tests/test_visibility.py::test_retrieve_returns_only_what_the_eligibility_includes`, `tests/test_visibility.py::test_names_and_similar_respect_the_eligibility`, `tests/test_read_surface.py::test_every_public_read_is_classified_and_takes_an_eligibility` |
| `ac2` | `tests/test_visibility.py::test_a_personal_entry_is_seen_under_any_letter_case_of_the_user`, `tests/test_visibility.py::test_a_user_id_with_a_namespace_is_matched_on_lower_case`, `tests/test_visibility.py::test_no_user_sees_no_personal_entry` |
| `ac3` | `tests/test_store_mode.py::test_a_personal_entry_is_refused_by_server_and_accepted_by_local_modes`, `tests/test_store_mode.py::test_require_mode_fits_refuses_exactly_when_personal_entries_are_held`, `tests/test_store_lancedb.py::test_open_store_refuses_a_directory_with_personal_entries_in_server_mode`, `tests/test_store_lancedb.py::test_open_store_counts_retired_and_history_rows`, `tests/test_store_lancedb.py::test_a_directory_with_no_pin_opens_in_every_mode` |
| `ac4` | `tests/test_visibility.py::test_a_shared_phrase_is_followed_but_only_included_entries_are_shown`, `tests/test_visibility.py::test_a_phrase_that_leads_only_to_hidden_entries_is_not_returned`, `tests/test_visibility.py::test_a_phrase_to_phrase_edge_needs_both_ends_visible`, `tests/test_read_surface.py::test_no_type_that_leaves_retrieval_holds_a_phrase_reference` |

## 7. Alternatives considered

### 7.1 a1: Close the open reads, check the mode at open, and prove the whole read surface with one shared suite — **CHOSEN**

names takes an Eligibility, similar keeps its shape from s3, a pure mode check runs at open, and one world-based suite plus a read-surface table hold both stores to Eligibility.includes.

Three parts. First, the one read outside the rule that s5 owns is reshaped: EntryStore.names takes an Eligibility instead of a project and decodes the official names from entry_json of the visible active entries; NamesRequest gains optional modules and user so a server can build the Eligibility; similar is already given an Eligibility by s3 and only gets tests here. Second, a pure function require_mode_fits(settings, holds_personal) in core/common/store_mode.py is called by open_store with the answer of the backend method LanceStore.holds_personal(), which reads the current generation of the entries table and the history table and treats a missing table as none, so a directory holding personal entries is refused by a mode that does not accept them; the in-memory store has no directory and keeps only the write refusal of plan_change. Third, the proof, written once and run on both stores: tests/visibility_checks.py builds one population (global, two projects, two modules, personal entries of two users with one written in another letter case, entries behind shared phrases) and a matrix of callers, computes the expected ids from Eligibility.includes alone, and checks each read of each port against it; tests/test_read_surface.py lists every public read of the stores and ports in a table, classifies each, and fails on a read that is missing or takes no eligibility. Retrieve is checked with the walk off; the walk is proved by s4.

### 7.2 a2: Proof only

Add the visibility suite and the read-surface table, and leave names and the open-time mode check as recorded gaps.

Write tests/visibility_checks.py and tests/test_read_surface.py as in a1 and run them on both stores, but do not change names or open_store. The table records names as a read outside the rule and marks it as a known gap; the missing mode check at open is an open question for s9, which opens the store for each mode.

**Rejected because:** Cheapest, but it leaves names and the mode check as accepted gaps: ac1, ac3, k7 and k10 are only partly met, and a server could open a directory that holds personal entries.

### 7.3 a3: Bind the eligibility once in a scoped view

Every read goes through a view made with one Eligibility, so no read method takes one and none can be called without it.

A new class in core/common wraps a store and an Eligibility and offers the read methods without an eligibility parameter; the raw store reads are kept only for the indexer. Callers receive only the view. Retrieval, the walk and the filter would take the view instead of the store and the eligibility.

**Rejected because:** Strong by construction, but it rewrites signatures that s1 to s3 have approved (sc2, sc3 and k11 partly met), still needs the suite and the open-time check, and costs L.

## 8. References

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-service-and-storage`
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index`
- **[[c5]]** `doc` `docs/REQUIREMENTS.md#16-deployment`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c7]]** `code` `src/agent_pfc/core/common/users.py`
- **[[c8]]** `doc` `docs/REQUIREMENTS.md#13-modules-to-design`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c11]]** `code` `src/agent_pfc/core/common/projects.py:50-85`
- **[[c12]]** `code` `src/agent_pfc/core/common/contract_query.py:117-155`
- **[[c13]]** `analyze-bundle` `s1 bundle 2: the reads that take no eligibility today and the wire types that carry them`
- **[[c14]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- **[[c15]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- **[[c16]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S003/LLD.md`

## 9. Open questions

- HLD amendment: sc2's sketch has only the setting. This story adds the pure rule require_mode_fits(settings, holds_personal) to core/common/store_mode.py and a call to it in open_store; the proposal filed in step s5 of this run is a sharedContract.methodAdd on sc2. Check that its record exists before approval. No other HLD change is proposed here; the sc2 sketch of Visibility is already served by Eligibility.includes.
- This story changes what s1 defines: open_store calls holds_personal and require_mode_fits after the pin read, and store_mode.py gains require_mode_fits. If s1 is built before s5, both land in a later change to s1's files; they are additive and no s1 test changes.
- The earlier s5 design removed EntryStore.similar and added EntrySearch.nearest_in_scope. The cross review reverses it: similar stays with an Eligibility first, as s3 defines it, and nearest_in_scope does not exist. This LLD replaces that design and the READ_SURFACE and the visibility suite are written for the surface s3 approved.
- DuplicateCheckRequest carries a project and a candidate only. The Eligibility for similar has to be built from the project, the candidate's own scope (its modules, and its user when the scope is personal), and the same rule as NamesRequest; whether the wire type should instead gain optional modules and user, as NamesRequest does, is left to module 5's design. This story does not change DuplicateCheckRequest.
- holds_personal reads the current generation of the entries table and the history table. If s6 is built so that the generation is chosen differently, this method follows s6's definition of the current generation; it must not read a generation that a replace-all step has not yet made current.
- The visibility suite runs retrieve with the walk off, as s4 sets the default depth to zero. The walk and the preferred-only filter add reads of their own through GraphReader.neighbours and are held to the same oracle by s4's tests, which extend READ_SURFACE and the scan of result types.
- The name list returned by names is spelled as written and is de-duplicated by exact text only, so PostgreSQL and postgresql are both returned. Whether a caller wants them folded is left to module 5.
- Audit items cd1, dm1, ep3 and ts2 passed only in part: require_mode_fits, LanceStore.holds_personal, tests/visibility_checks.py, tests/test_read_surface.py and tests/test_store_mode.py are new names that no analysis can find yet, and the invariants cite requirements and the project convention because the store does not exist. Check them when built.
- Audit items sbdry3 and sbdry5 passed in part: the mode check at open and names with an eligibility are additions to what sc2 and the EntryStore sketch say. They are stated here and recorded as the sc2 method-add proposal; none changes the framework.
- Stale generated diagrams: this LLD authors no ER, sequence or component definition, since the changes are prose and tables, so any er-model or sequence-diagram html files beside the earlier s5 LLD describe the old design and should be removed or regenerated.

## Citations

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-service-and-storage`
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index`
- **[[c5]]** `doc` `docs/REQUIREMENTS.md#16-deployment`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c7]]** `code` `src/agent_pfc/core/common/users.py`
- **[[c8]]** `doc` `docs/REQUIREMENTS.md#13-modules-to-design`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c11]]** `code` `src/agent_pfc/core/common/projects.py:50-85`
- **[[c12]]** `code` `src/agent_pfc/core/common/contract_query.py:117-155`
- **[[c13]]** `analyze-bundle` `s1 bundle 2: the reads that take no eligibility today and the wire types that carry them`
- **[[c14]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- **[[c15]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- **[[c16]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S003/LLD.md`
