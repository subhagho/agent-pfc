<!-- insrc:artifact LLD-5579d26c8d62e65f-s2 -->

# LLD: STORY-5579d26c8d62e65f-s2 — Keep related terms and phrases that lead to entries

## Summary

**Epic:** `keep-memory-durable-searchable-store`
**HLD base run:** `wf-1797861148076-xr2ig4`
**HLD effective hash:** `1f56ef3cc616...`
**Tracker:** [subhagho/agent-pfc#43](https://github.com/subhagho/agent-pfc/issues/43)

This story lets an entry be reached through the phrases and links that name the decisions it bears on. Each entry carries what it contributed: its phrases, each with a vector, and any further links. The store keeps that as a record and derives from the records of active entries one shared table of phrases, each held once for every project, and one table of edges. A batched read returns the edges at a set of nodes, leaving out any that touch an entry the caller may not see, and a rebuild derives the same tables again from the records alone, with no model. Nothing in the derived tables says which entry contributed a row, so tracing links to their entries can be added later as a new table.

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

**Rollout phase:** Phase B — Shared phrase graph
**Owns:** `sc3` (Phrase graph contract)
**Consumes:** `sc1` (Entry write contract)

**Adjacent scope (owned by other stories — do NOT implement here):**
- `s1`: The new backend package core/store_lancedb with its entries and history tables, the checkpoint and project tables, atomic application of a change and the single-writer precondition. The safe-name encoding of user ids and the SQL-free filter construction used by every query. The embedding identity pin. The in-memory implementation and the shared contract test that both implementations run. Also the architecture-table rows for core/store_lancedb, core/retrieval and core/maintenance, and the lancedb and Arrow dependencies. Because this is the XL story, the LLD should split its work into the reopened definitions, the backend skeleton and the contract test, without changing the Epic's graph. — owns `sc1`, `sc2`
- `s3`: Vector search over entries and phrases, keyword search over tagged names with loose matching and exact-first ranking, the fetch limits, the result limit, the optional threshold and the cut counts. The pure core/retrieval package begins here with the limits, ranking and cut rules. — owns `sc4`
- `s4`: In core/retrieval: the walk over meaning edges with best-path score, per-hop factor and depth, the return of an exception with the rule it limits, and the preferred-only filter for competing entries (asking user's own entry first, then the latest stated). The filter is a pure function that module 6 also calls on merged results. Defaults for depth and factor are settings values, replaced after the quality story.
- `s5`: Proving every read goes through the visibility rule, including reads through shared phrase edges, the case-insensitive treatment of user ids, and the refusal of personal entries by a store whose mode does not accept them.
- `s6`: Refusal of vectors of another embedding identity on write and on search, and the replace-all step with its all-or-nothing behaviour. — owns `sc6`
- `s7`: The pure maintenance rules in core/maintenance, the move of retired entries to history without vectors and phrase links, purging, removal of old table versions, and the scheduled call to compact through the indexer thread. — owns `sc5`
- `s8`: Deleting a project's entries, history and search data in the order the maintenance rules set, removing phrases left without entries, leaving global entries and other projects untouched, and completing after a failure.
- `s9`: Opening the store for each mode from settings, the written statement of what is built first and what each later mode needs, and a check against the ports that the sync, server and quality work can be added without a change to the stored shape.

## 2. Contract details

**Surface level:** internal-shared

### 2.1 `GraphReader.neighbours`

```typescript
def neighbours(self, nodes: Sequence[NodeRef], eligibility: Eligibility) -> tuple[Edge, ...]
```

**Parameters:**
- `nodes: Sequence[NodeRef]` — The phrases and entries whose edges are wanted; one call serves a whole hop of a walk.
- `eligibility: Eligibility` — Whose view this is; an edge that touches an entry the eligibility does not include is left out.

**Returns:** `tuple[Edge, ...]` — Every edge that has one of the nodes as its source or its target, each once, ordered by source, target and word, leaving out an edge that touches an entry that is not stored, not active or not included. An edge between two phrases is returned whatever entries those phrases lead to.

**Errors:**
- `Failure(backend_failed)` when The edges or entries table cannot be read.
- `Failure(invalid_input)` when A node names a phrase whose key is not normalized.

**Postconditions:**
- Reads each table at its last committed version once, so a change in progress is seen whole or not at all.
- Makes one read of the edges table and one of the entries table, whatever the number of nodes.
- No phrase text and no entry outside the eligibility is returned: the edges carry keys and ids only.

### 2.2 `GraphReader.phrases`

```typescript
def phrases(self, keys: Sequence[str]) -> tuple[PhraseNode, ...]
```

**Parameters:**
- `keys: Sequence[str]` — Normalized phrase texts to look up.

**Returns:** `tuple[PhraseNode, ...]` — The stored phrase node of each key that exists, once, in the order asked.

**Errors:**
- `Failure(backend_failed)` when The phrases table cannot be read.
- `Failure(invalid_input)` when A key is not normalized.

**Postconditions:**
- A phrase that several entries share, from any projects, comes back as one node.

### 2.3 `GraphReader.index_is_current`

```typescript
def index_is_current(self) -> bool
```

**Returns:** `bool` — True when both derived tables exist and the stored index format equals the one this version writes; false for an empty, damaged or older index.

**Errors:**
- `Failure(backend_failed)` when The store cannot be read at all.

**Postconditions:**
- Writes nothing; a caller that wants the index current calls rebuild_from_entries when this is false.

### 2.4 `GraphReader.rebuild_from_entries`

```typescript
def rebuild_from_entries(self) -> None
```

**Returns:** `None` — The phrases and edges tables hold what derive_graph gives from the records of the active entries, and the index format is current.

**Errors:**
- `Failure(backend_failed)` when A table cannot be read or written, or another write is in progress. Repeating the call completes it.

**Preconditions:**
- Called only by the single indexer thread.

**Postconditions:**
- Calls no model: it uses only the records the entries carry.
- A damaged or missing derived table is replaced, not repaired.
- The result is the index that applying the same active entries one change at a time gives, apart from links of retired entries that compaction has not yet removed.

### 2.5 `Addition`

```typescript
@dataclass(frozen=True, kw_only=True) class Addition: entry: Entry; vector: StoredVector; terms: tuple[Term, ...] = (); links: tuple[Edge, ...] = ()
```

**Parameters:**
- `links: tuple[Edge, ...]` _(optional)_ — Further edges this entry contributes, between its own entry or its own phrases and other phrases or entries; empty by default.

**Returns:** `Addition` — An addition whose links are distinct and each of which is an Edge.

**Errors:**
- `Failure(invalid_input)` when links is not a tuple of Edge, or repeats an edge.

**Postconditions:**
- An addition built without links is exactly as valid and as stored as before.

### 2.6 `normalize_phrase`

```typescript
def normalize_phrase(text: str) -> str
```

**Parameters:**
- `text: str` — A phrase as written.

**Returns:** `str` — The key of the phrase: NFKC form, case-folded, whitespace runs collapsed to one space and trimmed.

**Errors:**
- `Failure(invalid_input)` when The text is not text, or nothing is left after normalizing.

**Postconditions:**
- Idempotent: normalizing a key gives the key.
- Pure: it reads and writes nothing; every caller makes the same key.

### 2.7 `plan_graph`

```typescript
def plan_graph(additions: Sequence[PlannedEntry], *, entry_state: Mapping[str, EntryState], known_phrases: AbstractSet[str]) -> GraphPlan
```

**Parameters:**
- `additions: Sequence[PlannedEntry]` — The additions of a change still to be written, from plan_change, each possibly already retired by the change.
- `entry_state: Mapping[str, EntryState]` — Whether each entry a link names, other than those in the change, is stored and active.
- `known_phrases: AbstractSet[str]` — The keys of the phrases already stored that the links name.

**Returns:** `GraphPlan` — The record rows (terms, links) and the derived rows (phrases, edges) to write, with the vector each new phrase gets.

**Errors:**
- `Failure(invalid_input)` when A term text is not normalized; a link word does not fit the word library; a link joins a node to itself; a link has no endpoint that is its own entry or one of its own phrases; a link names an entry that is neither stored and active nor an addition of the change that stays active; or a link names a phrase that no term and no stored phrase holds. The message names the field and never the text.

**Postconditions:**
- Pure: reads nothing and writes nothing.
- Calls read_word and build_word from the word library and applies no rule about which combinations are valid, which stays with requirement L10.

### 2.8 `derive_graph`

```typescript
def derive_graph(records: Iterable[EntryRecord]) -> DerivedGraph
```

**Parameters:**
- `records: Iterable[EntryRecord]` — The terms and links of each active entry.

**Returns:** `DerivedGraph` — The phrases, one node per key, and the edges, one per source, target and word, that these records give: an index edge from each term's phrase to its entry, and each link.

**Postconditions:**
- Pure and independent of the order of records in everything but which of several equal-text phrase vectors a shared node keeps, which is the one of the entry with the least id.
- The writer builds its rows from this function and the rebuild builds the tables from it, so the two cannot differ.

### 2.9 `EntryWriter.apply`

```typescript
def apply(self, change: Change) -> ChangeResult
```

**Parameters:**
- `change: Change` — One step of a session, now possibly with links on its additions.

**Returns:** `ChangeResult` — As s1 defines it; this story adds writes to the same call and changes no result.

**Errors:**
- `Failure(invalid_input)` when The refusals of plan_graph, raised before anything is written.

**Preconditions:**
- Called only by the single indexer thread.

**Postconditions:**
- The order of writes is the pin, the phrases, the edges, the term and link records, the entries in one merge, and the checkpoint, and every write is repeatable.
- A phrase or edge written before its entry is invisible to neighbours until the entry is stored.

## 3. Data model changes

### 3.1 `Addition` — field-add

Adds an optional links field with an empty default, so every Addition built before this story is valid and is stored as it was. A Term now stands for a phrase of the entry: its text must be the normalized key when a change is applied, a rule of apply and not of the Term definition.

```
~ Addition: + links: tuple[Edge, ...] = ()
```

**Call sites:**
- `src/agent_pfc/core/common/storage.py`
- `src/agent_pfc/core/common/contract_update.py`

### 3.2 `NodeRef, Edge and PhraseNode` — new

A new module core/common/graph.py. PhraseRef (key) and EntryRef (id) make a NodeRef. An Edge holds a source, a target and a word that fits 32 bits. A PhraseNode holds a key and a StoredVector and no separate text, since the key is the text that is embedded. Each checks itself when created.

```
+ PhraseRef(key: str); EntryRef(id: str); NodeRef = PhraseRef | EntryRef
+ Edge(source: NodeRef, target: NodeRef, word: int)
+ PhraseNode(key: str, vector: StoredVector)
```

**Call sites:**
- `src/agent_pfc/core/common/relations.py`
- `src/agent_pfc/core/common/storage.py`

### 3.3 `GraphReader` — new

A new protocol beside EntryLookup, implemented by the in-memory store and the LanceDB store. It names no product.

```
+ class GraphReader(Protocol): neighbours, phrases, index_is_current, rebuild_from_entries
```

**Call sites:**
- `src/agent_pfc/core/common/storage.py`
- `tests/protocol_checks.py`

### 3.4 `terms and entry_links record tables` — new

terms (from s1) holds one row per phrase of an entry, keyed by the entry and the hex of the normalized text, with the vector. entry_links holds one row per further link of an entry, keyed by the entry and the five fields of the edge. Both are written before the entries and are the record that a rebuild reads; only the records of active entries are read.

```
terms(entry_id, term_key = hex of normalized text, term_json, vector)  -- as s1
entry_links(entry_id, source_kind, source_ref, target_kind, target_ref, word int64)
```

**Call sites:**
- `src/agent_pfc/core/common/storage.py`
- `src/agent_pfc/core/common/relations.py`

### 3.5 `phrases and edges derived tables` — new

phrases holds one row per normalized phrase, with its vector, for all projects. edges holds one row per distinct source, target and word. A phrase reference is the hex of its key and an entry reference is the entry id, so no filter holds raw text. Neither table names a contributor. A store_meta row index_format records the version that wrote them.

```
phrases(phrase_key = hex of normalized text, key_json, vector)
edges(source_kind, source_ref, target_kind, target_ref, word int64)  -- unique on all five
store_meta(key = 'index_format', value)
```

**Call sites:**
- `src/agent_pfc/core/common/relations.py`
- `src/agent_pfc/core/common/storage.py`

## 4. Diagrams

- [ER model](./er-model.html)

## 5. Interaction with shared contracts

| Contract | Role | How |
| :--- | :--- | :--- |
| `sc3` | implements | s2 defines the contract's nodes, edge and reader in core/common and implements the reader in both stores. It refines the HLD sketch: there is no GraphChange and no Change.graph, because each entry's phrases (Addition.terms) and further links (Addition.links) travel on its Addition, which is what lets a rebuild know what each entry contributed; PhraseNode has no separate text; the reader also has phrases and index_is_current. Equal keys are one node, and edges are unique by source, target and word, as the sketch says, and no field names a contributor. |
| `sc1` | consumes | apply, the change, the checkpoint order and the repeat rule are s1's and are used as they are. This story adds writes to the same call and one optional field to Addition, and extends the refusals with those of plan_graph; it adds no field to Change, no result and no method to EntryWriter. |

## 6. Error paths

**Error cases**

- **A term's text is not the normalized key** (recoverable)
  - Detection: plan_graph compares each term text with normalize_phrase of it and they differ.
  - Response: Raise Failure(invalid_input) 'additions.terms.text must be normalized', naming the field and not the text; write nothing.
  - User impact: A caller that does not normalize with the shared rule is told at the first write, and no two spellings of one phrase become two nodes.
- **A link has a word that does not fit the word library** (recoverable)
  - Detection: read_word raises for a value that is not a whole number or does not fit 32 bits, and plan_graph passes the failure on as a field failure.
  - Response: Raise Failure(invalid_input) naming 'additions.links.word'; write nothing.
  - User impact: A malformed word never reaches a table.
- **A link joins a node to itself, or neither of its ends is the entry's own entry or one of its own phrases** (recoverable)
  - Detection: plan_graph compares the two ends with each other, and then each end with the entry id and the keys of the addition's terms.
  - Response: Raise Failure(invalid_input) naming 'additions.links.source' or 'additions.links.target'; write nothing.
  - User impact: Every edge has an entry that contributed it, so the rebuild can reproduce it and an entry cannot create edges between unrelated nodes.
- **A link names an entry that is not stored, is retired, or is retired by the same change** (recoverable)
  - Detection: plan_graph looks the id up in the states read for the change and in the additions that stay active, and finds neither.
  - Response: Raise Failure(invalid_input) naming 'additions.links.target'; write nothing.
  - User impact: No edge points at an entry that never becomes active.
- **A link names a phrase that no term of the change and no stored phrase holds** (recoverable)
  - Detection: plan_graph looks the key up in the terms of the change's additions and in the known_phrases read from the phrases table.
  - Response: Raise Failure(invalid_input) naming 'additions.links.source' or 'additions.links.target'; write nothing.
  - User impact: A phrase never exists without a vector.
- **The library fails between two of the graph writes, after the phrases or edges and before the entries or the checkpoint** (recoverable)
  - Detection: A call into the library raises an exception that is not a Failure.
  - Response: Raise Failure(backend_failed) naming the table; the checkpoint is not advanced. Phrases and edges already written stay, and no read can reach them through an entry that is not stored.
  - User impact: Applying the same change again writes nothing twice and completes it.
- **The phrases or edges table is missing, unreadable or written by another index format** (recoverable)
  - Detection: index_is_current finds a table missing or an unreadable table, or the stored index_format differs from the one this version writes.
  - Response: index_is_current returns false; neighbours and phrases raise Failure(backend_failed) 'the search index is not current' when a table cannot be read, and are not repaired by themselves.
  - User impact: The caller sees the index is not usable and runs rebuild_from_entries; no wrong result is returned.
- **A rebuild is started while another write is running, or stops part way** (recoverable)
  - Detection: The non-blocking write lock of s1 cannot be taken, or the library raises while a derived table is being replaced.
  - Response: Raise Failure(backend_failed). The index_format is written last, so an interrupted rebuild leaves the index not current, and repeating the rebuild completes it.
  - User impact: A half-rebuilt index is never reported as current.
- **A stored record row cannot be read back into a term or a link** (terminal)
  - Detection: Decoding a term_json or a ref or a word from a record row raises while the rebuild reads it.
  - Response: Raise Failure(backend_failed) naming the table and never the text; the derived tables are not replaced.
  - User impact: The damaged record is reported and the old index is kept, so a bad row cannot empty the index.

**Edge cases**

| Input | Expected |
| :--- | :--- |
| A phrase spelled 'List  Views' by one entry and 'list views' by another, normalized by both callers | Both produce the key 'list views'; the phrase is one node with two index edges, one to each entry. |
| The same phrase contributed by entries of two different projects and by a global entry | One phrase row; neighbours of the phrase for a caller in the first project returns the edges to the global entry and to that project's entry and leaves out the edge to the other project's entry. |
| A personal entry's phrase read by another user | The edge to the personal entry is left out for every user but its own, compared on lower-cased text; the phrase node itself carries no entry text. |
| A change with an entry that has no terms and no links | The entry is stored and no phrase, edge or record row is written. |
| Two entries in one change that link to each other | Each link is accepted because the other entry is an addition of the change that stays active; both edges are written. |
| A link from the new entry to an entry that is retired by a different, earlier change | The change is refused as in the errors; nothing is written. |
| The same edge contributed by two entries | One edge row; each entry has its own record row, so a rebuild gives the same single edge. |
| Two entries that share a phrase whose vectors differ in the last bits | The shared phrase keeps the vector of the entry with the least id in a rebuild and the first stored one while the index is built incrementally; the contract says the phrase has one vector, not which one. |
| A rebuild of an index whose entries were all added one change at a time | The phrases and edges equal the incremental ones, row for row, when no entry has been retired. |
| A rebuild after an entry was retired and compaction has not yet run | The rebuilt index leaves out the retired entry's phrases and edges, and neighbours of the incremental index leaves out the same edges because it skips edges that touch a retired entry. |
| A rebuild of an empty store | Both derived tables exist and are empty, and the index format is current. |
| A phrase text holding a quote, a percent sign or a lone surrogate | The key is stored as its hex and its ASCII-escaped JSON, so no filter or column holds the raw text. |

**Invariants to preserve**

- The search index only indexes entries and can be rebuilt from them; the entries are the record. [[c4]]
- A phrase edge is shared across projects, and entries are filtered by scope when read. [[c4]]
- The storage library is imported only by its backend package; core/common names no product and does no I/O. [[c10]]

## 7. Test strategy

**Test framework:** `pytest, with mypy for types; stores are held to the same checks by tests/test_store_contract.py and protocol_checks.assert_matches`

**Test levels**

- **unit** — Prove the pure rules with no store: normalization, the derivation, the planning refusals and the value checks.
  - Subjects: `tests/test_graph.py: normalize_phrase (idempotent; NFKC, case-fold, whitespace; refuses empty), PhraseRef, EntryRef, Edge (word range checked through read_word, kinds, self-edge) and PhraseNode`, `tests/test_graph_rules.py: plan_graph refusals (term not normalized, word out of range, self-edge, link with no own end, link to a missing or retired entry, link to an unknown phrase) and the accepted cases (two entries in one change linking each other, a link to a stored phrase)`, `tests/test_graph_rules.py: derive_graph (one node per key, one edge per source, target and word, an index edge from every term, independent of the order of records, least entry id keeps the shared vector)`, `tests/test_storage.py: Addition with and without links; a repeated link is refused`
  - Fixtures: `small builders for Entry, Term and Edge in tests/graph_builders.py`, `fixed vectors from tests/vector_checks.py`
- **contract** — Hold both stores to the same graph behaviour with one set of checks, so the in-memory fake and the LanceDB store cannot differ.
  - Subjects: `tests/test_store_contract.py: a graph section run against the in-memory store and the LanceDB store: each term is stored once with its vector and an index edge to its entry (ac1), a phrase shared by two projects and a global entry is one node and neighbours differ by eligibility (ac2), a personal entry's edge is shown only to its user compared on lower-cased text (ac2), a repeated change writes nothing twice, a rebuild equals the incremental index when no entry is retired (ac3), a rebuild after a retirement leaves out the retired entry's phrases and edges (ac3), an empty store rebuilds to empty current tables, index_is_current is false for a missing table or another index format and true after a rebuild (ac3)`, `tests/protocol_checks.py: GraphReader added to the members compared against both stores`
  - Fixtures: `tests/memory_store.py extended with the graph tables, built from derive_graph`, `a LanceDB directory under pytest tmp_path`
- **integration** — Prove the LanceDB tables and the failure and restart behaviour that only the real backend has.
  - Subjects: `tests/test_store_lancedb.py: the phrases, edges, terms and entry_links tables exist with the columns of the LLD; one merge per table; a failure injected after the phrases and before the entries leaves nothing reachable and the same change applied again completes it with nothing stored twice; an interrupted rebuild leaves index_is_current false and a second rebuild completes it; a damaged table is replaced by a rebuild and the entries are untouched; a phrase text with a quote, a percent sign or a lone surrogate round-trips; a reader opened before a change keeps its version`, `tests/test_store_keys.py: the exact hex of phrase text, which does not lower-case`
  - Fixtures: `a store opened on tmp_path`, `a fault hook that makes one table write raise`
- **contract** — Show that the stored shape of links does not depend on tracing links to entries (L12, Proposed), so adding it later changes no existing data or protocol.
  - Subjects: `tests/test_graph_provenance_ready.py: no column of phrases or edges names an entry other than as an endpoint, GraphReader and EntryWriter have the same members as before, and a table derived from the record tables (entry_id, edge key) can be computed from them with a plain function and no change to any stored table`
  - Fixtures: `a store with entries sharing phrases and links`
- **unit** — Keep the package boundaries.
  - Subjects: `tests/test_architecture.py: core/common/graph.py, graph_rules.py and phrases.py import only core/common and core/utils; core/store_lancedb is the only package that imports lancedb; the new modules appear in the pinned sets with an 'Added by' comment`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_store_contract.py::test_each_term_is_stored_with_its_vector_and_an_index_edge`, `tests/test_store_contract.py::test_a_repeated_change_stores_no_phrase_or_edge_twice`, `tests/test_graph_rules.py::test_every_term_gives_an_index_edge`, `tests/test_store_lancedb.py::test_a_failure_before_the_entries_leaves_nothing_reachable_and_repeats_cleanly` |
| `ac2` | `tests/test_store_contract.py::test_a_phrase_shared_across_projects_is_one_node`, `tests/test_store_contract.py::test_neighbours_leave_out_entries_the_eligibility_does_not_include`, `tests/test_store_contract.py::test_a_personal_entry_edge_is_shown_only_to_its_user_ignoring_case`, `tests/test_store_contract.py::test_neighbours_leave_out_edges_of_a_retired_entry` |
| `ac3` | `tests/test_store_contract.py::test_a_rebuild_equals_the_incremental_index`, `tests/test_store_contract.py::test_a_rebuild_after_a_retirement_leaves_out_the_retired_entry`, `tests/test_store_contract.py::test_an_empty_store_rebuilds_to_empty_current_tables`, `tests/test_store_contract.py::test_index_is_not_current_for_a_missing_table_or_another_format`, `tests/test_store_lancedb.py::test_an_interrupted_rebuild_is_not_current_and_repeating_it_completes`, `tests/test_graph_rules.py::test_derive_graph_is_independent_of_record_order` |
| `ac4` | `tests/test_graph_provenance_ready.py::test_derived_tables_name_no_contributor`, `tests/test_graph_provenance_ready.py::test_protocols_have_the_same_members_after_provenance_is_computed`, `tests/test_graph_provenance_ready.py::test_a_provenance_table_can_be_derived_from_the_records` |

## 8. Alternatives considered

### 8.1 a1: Each entry's record of phrases and links, with a derived index — **CHOSEN**

Every entry keeps a record of the phrases and links it contributed; the shared phrases and edges tables are derived from the records of active entries, and a rebuild runs that derivation again.

An Addition carries its phrases (the terms it has today, each with a vector) and an optional tuple of further links, each a source, a target and a relationship word. The store keeps these as two record tables keyed by entry (the s1 terms table, and a new entry_links table), written before the entries. It also keeps two derived tables: phrases, one row per normalized phrase text with one vector, and edges, one row per distinct source, target and word, where each term gives an index edge from its phrase to its entry. Derived rows are written with insert-only merges, so a phrase shared by many entries, in any project, is held once and a repeated change writes nothing twice. A pure function in core/common derives the phrases and edges from the records, and both the in-memory store and the LanceDB store use it, so the incremental index and a rebuild cannot differ. A batched neighbours read returns the edges at a set of nodes and drops any edge that touches an entry that is not active or that the eligibility does not include. Nothing in the derived tables says which entry contributed a row; the records do, so a provenance table added later is derived from them and changes no existing table.

### 8.2 a2: Write the shared index directly and treat it as the index only

A change writes phrases and edges straight into the shared tables with no per-entry record; a rebuild re-creates only what the entries themselves can give.

The phrases table and the edges table are written in the same change as the entries by insert-only merges. No record of which entry contributed what is kept. A rebuild reads the active entries and recreates the links that follow from them alone, such as an index edge from an entry's own text, and leaves phrases and the links between phrases to be written again by the model through a basic reindex in module 9.

This is the smallest set of tables and the least duplication of vectors.

**Rejected because:** Entries cannot give back their phrases, so the index could not be rebuilt from the entries (violates ac3 and k8).

### 8.3 a3: Records only, no derived tables

Phrases and links stay in the per-entry records and are searched and walked there directly, so nothing is derived and nothing needs rebuilding.

The terms table and the entry_links table are the whole graph. A search over phrases reads the terms rows and the walk reads the entry_links rows; a phrase shared by several entries appears once for each of them, and a reader groups the rows by phrase key. There is no phrases table, no edges table and no rebuild, because nothing is derived.

This removes the second copy of the vectors and the rebuild step.

**Rejected because:** A phrase shared by several entries would be held once per entry and every reader would repeat the grouping (violates ac2, partial on sc3, k8 and k11).

## 9. References

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-the-entry-and-its-scope`
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c13]]** `analyze-bundle` `What store-related definitions, protocols and fakes already exist in agent-pfc (s1 bundle 1)`
- **[[c14]]** `code` `src/agent_pfc/core/common/relations.py`
- **[[c15]]** `doc` `docs/standalone/link-memory-rules-through-phrase-graph-E20261215701d0e62/SPEC.md`
- **[[c16]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- **[[c17]]** `analyze-bundle` `What LanceDB 0.42.1 does that the graph tables rely on (s1 bundle 5, measured in a scratch environment)`

## 10. Open questions

- HLD amendment: this LLD departs from the HLD sketch of sc3 (no GraphChange or Change.graph, the links ride on Addition; PhraseNode has no separate text; the reader also has phrases and index_is_current). Should these refinements be recorded as an HLD amendment, or left as stated in this LLD?
- Which vector a phrase shared by several entries keeps is not fixed by the contract: the first stored one while the index is built incrementally, and the one of the entry with the least id in a rebuild, so the two can differ in the last bits. Tests compare keys and links exactly and vectors only when the contributing vectors are equal.
- A rebuild equals the incrementally built index only once compaction (s7) has removed the links of retired entries; until then neighbours skips edges that touch a retired entry. s7 must remove the phrases and edges of the entries it retires and keep written_by and retired_by on its history rows.
- Who calls index_is_current and rebuild_from_entries at start-up is left to s9, which opens the store; so is the lock against a second writer process raised in the s1 LLD.
- The new symbols (normalize_phrase, plan_graph, derive_graph, PhraseRef, EntryRef, Edge, PhraseNode, GraphPlan, DerivedGraph, EntryRecord, EntryState) have no existing definition to check against; they are named in the data model and are checked when built.
- The invariants cite the requirements and the project rules, not behaviour found in code, since the graph is new.
- The test framework (pytest and mypy) is taken from pyproject and the tests directory, not reported by an analyze bundle.
- The other Epic constraints are not each scored against every alternative; the judgment scores the acceptance criteria, sc1, sc3 and k8, k10 and k11.
- Phrase text is shared across projects (L5), so a phrase written by one project's entry is known to the store for all; it is never returned to callers, only the entries that the eligibility includes.
- For s1's build: table_names() is deprecated in the library version tested (0.42.1); use table_exists() or list_tables().

## Citations

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-the-entry-and-its-scope`
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c13]]** `analyze-bundle` `What store-related definitions, protocols and fakes already exist in agent-pfc (s1 bundle 1)`
- **[[c14]]** `code` `src/agent_pfc/core/common/relations.py`
- **[[c15]]** `doc` `docs/standalone/link-memory-rules-through-phrase-graph-E20261215701d0e62/SPEC.md`
- **[[c16]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- **[[c17]]** `analyze-bundle` `What LanceDB 0.42.1 does that the graph tables rely on (s1 bundle 5, measured in a scratch environment)`
