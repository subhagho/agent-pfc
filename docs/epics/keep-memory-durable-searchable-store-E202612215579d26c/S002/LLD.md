<!-- insrc:artifact LLD-5579d26c8d62e65f-s2 -->

# LLD: STORY-5579d26c8d62e65f-s2 — Keep related terms and phrases that lead to entries

## Summary

**Epic:** `keep-memory-durable-searchable-store`
**HLD base run:** `wf-1797861148076-xr2ig4`
**HLD effective hash:** `1f56ef3cc616...`
**Tracker:** [subhagho/agent-pfc#43](https://github.com/subhagho/agent-pfc/issues/43)

This story lets an entry be reached through the phrases and links that name the decisions it bears on. Each entry carries what it contributed, its phrases with their vectors and any further links, and the store derives from the records of active entries one table of phrases shared by all projects and one table of edges. A phrase or an edge is returned only when the entries it leads to are ones the caller may see, so nothing in the index shows that an entry of another scope exists. A rebuild derives the same reads from the stored entries alone, with no model, and nothing derived names the entry that contributed a row, so tracing links to entries can be added later as a new table.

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
- `eligibility: Eligibility` — Whose view this is.

**Returns:** `tuple[Edge, ...]` — Every edge that has one of the nodes as source or target, each once, ordered by source, target and word, and only those whose two ends are both visible. An entry end is visible when the entry is stored, active and included by the eligibility. A phrase end is visible when it has an index edge to at least one visible entry.

**Errors:**
- `Failure(backend_failed)` when The edges, entries or phrases table cannot be read, or the index is not current.
- `Failure(invalid_input)` when A node names a phrase whose key is not normalized.

**Postconditions:**
- Reads each table at its last committed version, so a change in progress is seen whole or not at all.
- Makes at most three reads whatever the number of nodes: the edges at the nodes, the index edges of the phrase ends found, and the entries named by both, selected with id_filter and visibility_filter.
- An edge whose end is a phrase that leads only to entries the caller may not see, or only to retired entries, is not returned, so no phrase key and no edge reveals that such an entry exists.
- A node that is itself not visible gives no edges.

### 2.2 `GraphReader.phrases`

```typescript
def phrases(self, keys: Sequence[str], eligibility: Eligibility) -> tuple[PhraseNode, ...]
```

**Parameters:**
- `keys: Sequence[str]` — Normalized phrase texts to look up.
- `eligibility: Eligibility` — Whose view this is; a phrase is returned only when it leads to at least one visible entry.

**Returns:** `tuple[PhraseNode, ...]` — The stored node of each key that exists and is visible, once, in the order asked.

**Errors:**
- `Failure(backend_failed)` when The phrases, edges or entries table cannot be read, or the index is not current.
- `Failure(invalid_input)` when A key is not normalized.

**Postconditions:**
- A phrase that several entries share, from any projects, comes back as one node.
- A phrase that leads only to entries the caller may not see, or only to retired entries, is not returned, whatever its key.

### 2.3 `GraphReader.index_is_current`

```typescript
def index_is_current(self) -> bool
```

**Returns:** `bool` — True when the store has no pin and no entries, since there is nothing to index; otherwise true only when both derived tables exist and store_meta.index_format equals the format this version writes. False for an empty-but-pinned, damaged or older index.

**Errors:**
- `Failure(backend_failed)` when The store cannot be read at all.

**Postconditions:**
- Writes nothing; a caller that wants the index current calls rebuild_from_entries when this is false.

### 2.4 `GraphReader.rebuild_from_entries`

```typescript
def rebuild_from_entries(self) -> None
```

**Returns:** `None` — The phrases and edges tables hold what derive_graph gives from the records of the active entries, and store_meta.index_format is current. On a store with no pin nothing is written, because the first change that pins creates the tables.

**Errors:**
- `Failure(backend_failed)` when A table cannot be read or written, or another write is in progress. Repeating the call completes it.

**Preconditions:**
- Called only by the single indexer thread.

**Postconditions:**
- Takes the writer guard of s1, as every writing method does.
- Calls no model: it reads only the entries table and the record tables.
- A damaged or missing derived table is replaced, not repaired.
- index_format is written last, so an interrupted rebuild leaves the index not current.
- Reads through neighbours and phrases give the same result as for an index built one change at a time; the table rows differ only by the phrases and edges of retired entries that compaction has not yet removed, and by which of several equal vectors a shared phrase keeps.

### 2.5 `Addition`

```typescript
@dataclass(frozen=True, kw_only=True) class Addition: entry: Entry; vector: StoredVector; terms: tuple[Term, ...] = (); links: tuple[Edge, ...] = ()
```

**Parameters:**
- `links: tuple[Edge, ...]` _(optional)_ — Further edges this entry contributes, between its own entry or its own phrases and other phrases or entries; empty by default.

**Returns:** `Addition` — An addition whose links are distinct Edge values.

**Errors:**
- `Failure(invalid_input)` when links is not a tuple of Edge, or repeats an edge.

**Postconditions:**
- An addition built without links is exactly as valid and as stored as before.
- The update request of module 5 builds its additions from NewAddition, which carries terms and no links, so only a direct caller of Addition can send a link.

### 2.6 `Edge`

```typescript
@dataclass(frozen=True, kw_only=True) class Edge: source: NodeRef; target: NodeRef; word: int
```

**Parameters:**
- `source: NodeRef` — Where the edge starts: a PhraseRef or an EntryRef.
- `target: NodeRef` — Where it ends.
- `word: int` — The relationship word, built and read by relations.py.

**Returns:** `Edge` — A valid edge.

**Errors:**
- `Failure(invalid_input)` when An end is not a NodeRef; the two ends are equal; the word is not a whole number or does not fit 32 bits (read_word refuses it).

**Postconditions:**
- Owns every check on one edge, so no other function repeats them.
- PhraseRef refuses a key that normalize_phrase would change, and EntryRef refuses an id that is not text, so an Edge always holds normalized keys.

### 2.7 `normalize_phrase`

```typescript
def normalize_phrase(text: str) -> str
```

**Parameters:**
- `text: str` — A phrase as written.

**Returns:** `str` — The key of the phrase: NFKC form, case-folded, NFKC form again, whitespace runs collapsed to one space and trimmed.

**Errors:**
- `Failure(invalid_input)` when The text is not text that require_text accepts, or nothing is left after normalizing.

**Postconditions:**
- Idempotent: normalizing a key gives the key; the second NFKC pass is what makes this hold for characters whose case fold is not itself NFKC.
- Pure: it reads and writes nothing; every caller makes the same key.
- A key never holds text that UTF-8 cannot encode, since require_text refuses it first.

### 2.8 `plan_graph`

```typescript
def plan_graph(additions: Sequence[PlannedEntry], *, entry_state: Mapping[str, EntryState], known_phrases: AbstractSet[str]) -> GraphPlan
```

**Parameters:**
- `additions: Sequence[PlannedEntry]` — The additions of a change still to be written, from plan_change, each possibly already retired by the change.
- `entry_state: Mapping[str, EntryState]` — Whether each entry a link names, other than those in the change, is stored and active; an entry not in the mapping is not stored.
- `known_phrases: AbstractSet[str]` — The keys of the phrases already stored that the links name.

**Returns:** `GraphPlan` — The record rows (terms and links of every addition) and the derived rows (phrases and edges of the additions that stay active) to write, with the vector each new phrase gets.

**Errors:**
- `Failure(invalid_input)` when A term text is not its normalized key; a link has no end that is its own entry or one of its own phrases; a link names an entry that is neither stored and active nor an addition of the change that stays active; or a link names a phrase that no term of the change and no stored phrase holds. The message names the field and never the text.

**Postconditions:**
- Pure: reads nothing and writes nothing.
- Checks nothing about a single edge, which Edge owns; and applies no rule about which relationship types may combine, which stays with requirement L10 and the word library.
- An addition retired by the same change gets record rows and no derived rows.

### 2.9 `derive_graph`

```typescript
def derive_graph(records: Iterable[EntryRecord]) -> DerivedGraph
```

**Parameters:**
- `records: Iterable[EntryRecord]` — The terms and links of every active entry, one record each, including entries with no terms and no links.

**Returns:** `DerivedGraph` — The phrases, one node per key, and the edges, one per source, target and word, that these records give: an index edge from each term's phrase to its entry, and each link whose ends are both an entry in the records or a phrase some record holds.

**Postconditions:**
- Pure; a link with an end that is not an active entry of the records or not a phrase of the records is dropped, since the entry it named was retired after the link was accepted.
- Independent of the order of the records in everything but which of several equal-text phrase vectors a shared node keeps, which is the one of the entry with the least id.
- The writer builds its rows from the same rules and the rebuild builds the tables from this function, so the two cannot differ in which phrases and edges are visible.

### 2.10 `EntryWriter.apply`

```typescript
def apply(self, change: Change) -> ChangeResult
```

**Parameters:**
- `change: Change` — One step of a session, now possibly with links on its additions.

**Returns:** `ChangeResult` — As s1 defines it; this story adds writes to the same call and changes no result.

**Errors:**
- `Failure(invalid_input)` when The refusals of plan_graph, raised before anything is written and after the checks of s1.

**Preconditions:**
- Called only by the single indexer thread.

**Postconditions:**
- Keeps s1's order of checks: unchanged or out_of_sequence, the identity pin, then ids, scopes and mode; plan_graph runs after those and before any write.
- The order of writes is the pin, the phrases, the edges, the term and link records, the entries in one merge, and the checkpoint last; every write is repeatable.
- A phrase or edge written before its entry is invisible to neighbours and phrases until the entry is stored and active.

## 3. Data model changes

### 3.1 `Addition` — field-add

Adds an optional links field with an empty default, so every Addition built before this story is valid and is stored as it was. A Term now stands for a phrase of the entry: its text must be the normalized key when a change is applied, a rule of apply and not of the Term definition.

```
~ Addition: + links: tuple[Edge, ...] = ()
```

**Call sites:**
- `src/agent_pfc/core/common/storage.py`
- `src/agent_pfc/core/common/contract_update.py`

### 3.2 `PhraseRef, EntryRef, NodeRef and Edge` — new

A new module core/common/graph.py that holds only the reference types and the edge, and imports only relations.py, phrases.py and core/utils, so storage.py can import it with no cycle. PhraseRef holds a normalized key and EntryRef an entry id; an Edge holds a source, a target and a word, and checks itself when created.

```
+ PhraseRef(key: str); EntryRef(id: str); NodeRef = PhraseRef | EntryRef
+ Edge(source: NodeRef, target: NodeRef, word: int)
```

**Call sites:**
- `src/agent_pfc/core/common/relations.py`
- `src/agent_pfc/core/common/storage.py`

### 3.3 `PhraseNode` — new

A new module core/common/phrase_nodes.py. A PhraseNode holds a key and a StoredVector and no separate text, since the key is the text that is embedded. It lives apart from graph.py because it needs StoredVector from storage.py, which already imports graph.py.

```
+ PhraseNode(key: str, vector: StoredVector)
```

**Call sites:**
- `src/agent_pfc/core/common/storage.py`

### 3.4 `normalize_phrase` — new

A new module core/common/phrases.py that imports only core/utils and the standard library's unicodedata and re.

```
+ normalize_phrase(text) -> str
```

**Call sites:**
- `src/agent_pfc/core/utils/validation.py`

### 3.5 `EntryRecord, EntryState, PlannedGraph rows and DerivedGraph` — new

A new module core/common/graph_rules.py, pure. EntryRecord holds an entry id, its terms and its links. EntryState is ACTIVE or RETIRED and an entry absent from the mapping is not stored. GraphPlan holds the record rows and the derived rows of a change; DerivedGraph holds the phrase nodes and edges derive_graph gives. It imports only core/common and core/utils.

```
+ EntryRecord(entry_id: str, terms: tuple[Term, ...], links: tuple[Edge, ...])
+ EntryState: ACTIVE | RETIRED
+ GraphPlan(records: tuple[EntryRecord, ...], phrases: tuple[PhraseNode, ...], edges: tuple[Edge, ...])
+ DerivedGraph(phrases: tuple[PhraseNode, ...], edges: tuple[Edge, ...])
+ plan_graph, derive_graph
```

**Call sites:**
- `src/agent_pfc/core/common/storage.py`
- `src/agent_pfc/core/common/relations.py`

### 3.6 `GraphReader` — new

A new protocol beside EntryLookup, implemented by the in-memory store and the LanceDB store. It names no product. rebuild_from_entries is a write method of s1's writer-guard table.

```
+ class GraphReader(Protocol): neighbours, phrases, index_is_current, rebuild_from_entries
```

**Call sites:**
- `src/agent_pfc/core/common/storage.py`
- `tests/protocol_checks.py`

### 3.7 `terms and entry_links record tables` — new

terms (from s1) holds one row per phrase of an entry, keyed by the entry and the hex of the normalized text, with the vector. entry_links holds one row per further link of an entry, keyed by the entry and the five fields of the edge. Both are written before the entries, for every addition, and are the record a rebuild reads; only the records of active entries are read.

```
terms(entry_id, term_key = hex of normalized text, term_json, vector)  -- as s1
entry_links(entry_id, source_kind, source_ref, target_kind, target_ref, word int64)
```

**Call sites:**
- `src/agent_pfc/core/common/storage.py`
- `src/agent_pfc/core/common/relations.py`

### 3.8 `phrases and edges derived tables` — new

phrases holds one row per normalized phrase, with its vector, for all projects. edges holds one row per distinct source, target and word. A phrase reference is the hex of its key and an entry reference is the entry id, so no filter holds raw text. Neither table names a contributor. They are created by the first change that pins the embedding identity, or by a rebuild of a pinned store, and store_meta.index_format records the version that wrote them; s1 holds the one list of store_meta keys.

```
phrases(phrase_key = hex of normalized text, key_json, vector)
edges(source_kind, source_ref, target_kind, target_ref, word int64)  -- unique on all five
store_meta(key = 'index_format', value)
```

**Call sites:**
- `src/agent_pfc/core/common/relations.py`
- `src/agent_pfc/core/common/storage.py`

## 4. Interaction with shared contracts

| Contract | Role | How |
| :--- | :--- | :--- |
| `sc3` | implements | s2 defines the contract's nodes, edge and reader in core/common and implements the reader in both stores. It refines the HLD sketch and states each departure: there is no GraphChange and no Change.graph, because an entry's phrases (Addition.terms) and further links (Addition.links) travel on its Addition, which lets a rebuild know what each entry contributed; PhraseNode has no separate text; the reader also has phrases(keys, eligibility) and index_is_current; and the phrase-to-phrase edges and phrases are filtered by the entries they lead to, which the sketch's 'filtered by eligibility on the entries they reach' does not say. Equal keys are one node and edges are unique by source, target and word, and no field names a contributor. |
| `sc1` | consumes | apply, the change, the checkpoint order, the order of checks and the repeat rule are s1's and are used as they are. This story adds writes to the same call and one optional field to Addition, extends the refusals with those of plan_graph, and adds rebuild_from_entries to the writer-guard table; it adds no field to Change, no result and no method to EntryWriter. |

## 5. Error paths

**Error cases**

- **A term's text is not the normalized key** (recoverable)
  - Detection: plan_graph compares each term text with normalize_phrase of it and they differ
  - Response: Raise Failure(invalid_input) 'additions.terms.text must be normalized', naming the field and not the text; write nothing
  - User impact: A caller that does not normalize with the shared rule is told at the first write, and no two spellings of one phrase become two nodes
- **A link has an end or a word that Edge refuses, or an end that is the other end** (recoverable)
  - Detection: The Edge constructor checks the ends, their equality and read_word of the word when the link is built; the Addition constructor refuses a links tuple that holds a non-Edge or repeats an edge
  - Response: Raise Failure(invalid_input) naming 'links' or 'links.word' when the Addition or the Edge is built, so the change never reaches the store
  - User impact: A malformed link never reaches a table and no later function repeats the check
- **Neither end of a link is the entry's own entry or one of its own phrases** (recoverable)
  - Detection: plan_graph compares each end with the entry id and the keys of the addition's terms
  - Response: Raise Failure(invalid_input) naming 'additions.links.source' or 'additions.links.target'; write nothing
  - User impact: Every edge has an entry that contributed it, so the rebuild can reproduce it and an entry cannot create edges between unrelated nodes
- **A link names an entry that is not stored, is retired, or is retired by the same change** (recoverable)
  - Detection: plan_graph looks the id up in entry_state and in the additions of the change that stay active, and finds neither
  - Response: Raise Failure(invalid_input) naming 'additions.links.target'; write nothing
  - User impact: No edge points at an entry that never becomes active
- **A link names a phrase that no term of the change and no stored phrase holds** (recoverable)
  - Detection: plan_graph looks the key up in the terms of the change's additions and in known_phrases read from the phrases table
  - Response: Raise Failure(invalid_input) naming 'additions.links.source' or 'additions.links.target'; write nothing
  - User impact: A phrase never exists without a vector
- **The library fails between two of the graph writes, after the phrases or edges and before the entries or the checkpoint** (recoverable)
  - Detection: A call into the library raises an exception that is not a Failure
  - Response: Raise Failure(backend_failed) naming the table; the checkpoint is not advanced. Phrases, edges and records already written stay, and no read reaches them through an entry that is not stored
  - User impact: Applying the same change again writes nothing twice and completes it
- **The phrases or edges table is missing, unreadable or written by another index format on a store that holds entries or a pin** (recoverable)
  - Detection: index_is_current finds a table missing or unreadable, or the stored index_format differs from the one this version writes
  - Response: index_is_current returns false; neighbours and phrases raise Failure(backend_failed) 'the search index is not current' when a table cannot be read, and are not repaired by themselves
  - User impact: The caller sees the index is not usable and runs rebuild_from_entries; no wrong result is returned
- **A rebuild is started while another write is running, or stops part way** (recoverable)
  - Detection: The non-blocking writer guard of s1 cannot be taken, or the library raises while a derived table is being replaced
  - Response: Raise Failure(backend_failed). index_format is written last, so an interrupted rebuild leaves the index not current, and repeating the rebuild completes it
  - User impact: A half-rebuilt index is never reported as current
- **A stored record row cannot be read back into a term or a link** (terminal)
  - Detection: Decoding a term_json, a ref or a word from a record row raises while the rebuild reads it
  - Response: Raise Failure(backend_failed) naming the table and never the text; the derived tables are not replaced
  - User impact: The damaged record is reported and the old index is kept, so a bad row cannot empty the index

**Edge cases**

| Input | Expected |
| :--- | :--- |
| A phrase spelled 'List  Views' by one entry and 'list views' by another, normalized by both callers | Both produce the key 'list views'; the phrase is one node with two index edges, one to each entry |
| A phrase whose case fold is not NFKC, normalized twice | The second normalization gives the same key, because the form is applied again after the case fold |
| The same phrase contributed by entries of two different projects and by a global entry | One phrase row; neighbours of the phrase for a caller in the first project returns the edges to the global entry and to that project's entry and leaves out the edge to the other project's entry; phrases returns the node |
| A phrase that only an entry of another project leads to, read by a caller outside that project | phrases and neighbours do not return the phrase or any edge at it, as if it did not exist |
| A personal entry's phrase read by another user | The edge to the personal entry is left out for every user but its own, compared on lower-cased text; a phrase only that entry leads to is not returned to anyone else |
| A phrase whose only entry has been retired and compaction has not run | The phrase and its edges are not returned, and a rebuild leaves them out, so both give the same reads |
| A change with an entry that has no terms and no links | The entry is stored and no phrase, edge or record row is written |
| Two entries in one change that link to each other | Each link is accepted because the other entry is an addition of the change that stays active; both edges are written |
| A link from the new entry to an entry that is retired by a different, earlier change | The change is refused as in the errors; nothing is written |
| An entry that a link named is retired later | The edge row stays until compaction; neighbours does not return it, and a rebuild drops it, so both agree |
| An addition retired by the change that adds it | Its records are written and no phrase or edge is, so a rebuild, which reads active entries only, agrees |
| The same edge contributed by two entries | One edge row; each entry has its own record row, so a rebuild gives the same single edge |
| Two entries that share a phrase whose vectors differ in the last bits | The shared phrase keeps the vector of the entry with the least id in a rebuild and the first stored one while the index is built incrementally; the contract says the phrase has one vector, not which one |
| A rebuild of an index whose entries were all added one change at a time | Reads through neighbours and phrases equal the incremental ones, and the table rows equal them when no entry has been retired |
| A rebuild of a store that has no pin and no entries | Nothing is written and index_is_current is true; the first change that pins creates both tables |
| A rebuild of a pinned store with no active entries | Both derived tables exist and are empty, and the index format is current |
| A phrase text holding a quote or a percent sign | The key is stored as its hex and its ASCII-escaped JSON, so no filter or column holds the raw text; a phrase with a lone surrogate cannot arise, because require_text refuses it before a Term exists |

**Invariants to preserve**

- The search index only indexes entries and can be rebuilt from them; the entries are the record. [[c4]]
- A phrase edge is shared across projects, and entries are filtered by scope when read. [[c4]]
- The storage library is imported only by its backend package; core/common names no product and does no I/O. [[c10]]

## 6. Test strategy

**Test framework:** `pytest, with mypy for types; stores are held to the same checks by tests/test_store_contract.py and tests/protocol_checks.py`

**Test levels**

- **unit** — Prove the pure rules with no store: normalization, the edge and reference checks, the derivation and the planning refusals.
  - Subjects: `tests/test_phrases.py: normalize_phrase is idempotent, applies NFKC, case fold and NFKC again, collapses whitespace, refuses empty and non-UTF-8 text`, `tests/test_graph.py: PhraseRef refuses a key normalize_phrase would change, EntryRef, and Edge (word range through read_word, equal ends, non-NodeRef end)`, `tests/test_phrase_nodes.py: PhraseNode holds a key and a StoredVector and no text`, `tests/test_graph_rules.py: plan_graph refusals (term not normalized, link with no own end, link to a missing, retired or retired-by-the-same-change entry, link to an unknown phrase) and accepted cases (two entries in one change linking each other, a link to a stored phrase, an addition retired by its own change gets record rows and no derived rows)`, `tests/test_graph_rules.py: derive_graph (one node per key, one edge per source, target and word, an index edge from every term, a link to an entry or phrase not in the records dropped, independent of record order, least entry id keeps the shared vector)`, `tests/test_storage.py: Addition with and without links; a repeated link is refused`
  - Fixtures: `tests/graph_builders.py: small builders for Entry, Term, Edge and EntryRecord`, `tests/vector_checks.py: fixed vectors`, `tests/fake_embedder.py`
- **contract** — Hold both stores to the same graph behaviour with one set of checks, so the in-memory fake and the LanceDB store cannot differ.
  - Subjects: `tests/test_store_contract.py graph section, run against the in-memory store and the LanceDB store: each term is stored once with its vector and an index edge to its entry (ac1); a phrase shared by two projects and a global entry is one node and neighbours and phrases differ by eligibility (ac2); a phrase that only an entry of another project, a retired entry or another user's personal entry leads to is not returned by phrases or neighbours (ac2); a personal entry's edge is shown only to its user compared on lower-cased text (ac2); a repeated change writes nothing twice; reads after a rebuild equal reads of the incremental index, including after a retirement before compaction (ac3); a rebuild of a pinned empty store gives empty current tables and of an unpinned empty store writes nothing yet reports current (ac3); index_is_current is false for a missing table or another index format and true after a rebuild (ac3)`, `tests/protocol_checks.py: GraphReader added to the members compared against both stores, with assert_matches for the fake and assert_implements for the LanceDB class`
  - Fixtures: `tests/memory_store.py extended with the graph tables, built from derive_graph and plan_graph`, `a LanceDB directory under pytest tmp_path`
- **integration** — Prove the LanceDB tables and the failure and restart behaviour that only the real backend has.
  - Subjects: `tests/test_store_lancedb.py: the phrases, edges, terms and entry_links tables exist with the columns of the LLD; neighbours makes at most three reads; one merge per table; a failure injected after the phrases and before the entries leaves nothing reachable and the same change applied again completes it with nothing stored twice; an interrupted rebuild leaves index_is_current false and a second rebuild completes it; rebuild_from_entries is a row of the writer-guard table and fails at once during a write; a damaged table is replaced by a rebuild and the entries are untouched; a phrase text with a quote or a percent sign round-trips; a reader opened before a change keeps its version`, `tests/test_store_keys.py: the exact hex of phrase text, which does not lower-case`
  - Fixtures: `a store opened on tmp_path`, `a fault hook that makes one table write raise`
- **contract** — Show that the stored shape of links does not depend on tracing links to entries (L12, Proposed), so adding it later changes no existing data or protocol.
  - Subjects: `tests/test_graph_provenance_ready.py: no column of phrases or edges names an entry other than as an endpoint, GraphReader and EntryWriter have the same members as before, and a table derived from the record tables (entry_id, edge key) can be computed from them with a plain function and no change to any stored table`
  - Fixtures: `a store with entries sharing phrases and links`
- **unit** — Keep the package boundaries and the import direction.
  - Subjects: `tests/test_architecture.py: core/common/graph.py imports only relations.py, phrases.py and core/utils and not storage.py; phrase_nodes.py, graph_rules.py and phrases.py import only core/common and core/utils; core/store_lancedb is the only package that imports lancedb or pyarrow; the new modules appear in the pinned sets with an 'Added by' comment`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_store_contract.py::test_each_term_is_stored_with_its_vector_and_an_index_edge`, `tests/test_store_contract.py::test_a_repeated_change_stores_no_phrase_or_edge_twice`, `tests/test_graph_rules.py::test_every_term_gives_an_index_edge`, `tests/test_store_lancedb.py::test_a_failure_before_the_entries_leaves_nothing_reachable_and_repeats_cleanly` |
| `ac2` | `tests/test_store_contract.py::test_a_phrase_shared_across_projects_is_one_node`, `tests/test_store_contract.py::test_neighbours_leave_out_entries_the_eligibility_does_not_include`, `tests/test_store_contract.py::test_a_phrase_that_only_hidden_entries_lead_to_is_not_returned`, `tests/test_store_contract.py::test_a_personal_entry_edge_is_shown_only_to_its_user_ignoring_case`, `tests/test_store_contract.py::test_neighbours_leave_out_edges_of_a_retired_entry` |
| `ac3` | `tests/test_store_contract.py::test_reads_after_a_rebuild_equal_the_incremental_reads`, `tests/test_store_contract.py::test_a_rebuild_after_a_retirement_gives_the_same_reads`, `tests/test_store_contract.py::test_an_empty_store_rebuilds_to_current_tables`, `tests/test_store_contract.py::test_index_is_not_current_for_a_missing_table_or_another_format`, `tests/test_store_lancedb.py::test_an_interrupted_rebuild_is_not_current_and_repeating_it_completes`, `tests/test_graph_rules.py::test_derive_graph_is_independent_of_record_order` |
| `ac4` | `tests/test_graph_provenance_ready.py::test_derived_tables_name_no_contributor`, `tests/test_graph_provenance_ready.py::test_protocols_have_the_same_members_after_provenance_is_computed`, `tests/test_graph_provenance_ready.py::test_a_provenance_table_can_be_derived_from_the_records` |

## 7. Alternatives considered

### 7.1 a1: Each entry's record of phrases and links, with a derived index filtered by what the caller can reach — **CHOSEN**

Every entry keeps the phrases and links it contributed; the shared phrases and edges tables are derived from the records of active entries by one pure function, and reads return a phrase or an edge only when the entries it leads to are visible.

An Addition carries its phrases (its terms, each with a vector) and an optional tuple of further links. The store keeps them as two record tables keyed by entry (the s1 terms table and a new entry_links table), written before the entries. Two derived tables hold one row per normalized phrase, with one vector for all projects, and one row per distinct source, target and word; each term gives an index edge from its phrase to its entry. Derived rows are written by insert-only merges, only for additions that stay active. A pure function in core/common derives the tables from records and a second plans what a change writes; both stores use them. Reads are filtered by reach: a phrase is visible to a caller only when it has an index edge to at least one active entry the eligibility includes, an entry end must be stored, active and included, and an edge is returned only when both ends are visible, so no phrase or edge discloses an entry the caller may not see and a rebuild gives the same reads as the incremental index. The graph definitions are split so that graph.py holds the reference and edge types and phrase_nodes.py holds the phrase node, which avoids a cycle with storage.py.

### 7.2 a2: Write the shared index directly and treat it as the index only

A change writes phrases and edges straight into the shared tables with no per-entry record; a rebuild re-creates only what entries alone can give.

Phrases and edges are written in the same change as the entries by insert-only merges. No per-entry record is kept. A rebuild reads the active entries and recreates the links that follow from entry text alone, and leaves phrases and meaning links to be written again by the model through a reindex of a later module.

**Rejected because:** Violates ac3 and k8: entries cannot give back their phrases, so the index cannot be rebuilt from the entries alone and a rebuild would need the model; ac4 and k10 are only partial.

### 7.3 a3: Records only, no derived tables

Phrases and links stay in the per-entry records and are searched and walked there directly, so nothing is derived.

The terms table and the entry_links table are the whole graph. A phrase search reads the terms rows, the walk reads the entry_links rows, and a reader groups rows by phrase key; there is no phrases table, no edges table and no rebuild.

**Rejected because:** Violates ac2 and is partial on sc3, k8 and k11: a phrase shared by several entries is held once per entry and every reader repeats the grouping.

## 8. References

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-service-and-storage`
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c13]]** `analyze-bundle` `src/agent_pfc/core/common/storage.py:66-107`
- **[[c14]]** `code` `src/agent_pfc/core/common/relations.py`
- **[[c15]]** `doc` `docs/standalone/link-memory-rules-through-phrase-graph-E20261215701d0e62/SPEC.md`
- **[[c16]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- **[[c17]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- **[[c18]]** `step-output` `design.story s2 run, steps s1 to s8`

## 9. Open questions

- s3's search over phrases must return only phrases visible to the caller: it should read phrase nodes through phrases(keys, eligibility), or apply the same rule, so a vector hit cannot show that a hidden entry exists. This is s3's to design; it is recorded here as a consequence.
- s7's compaction must remove the phrases, edges and records of the entries it retires, and the phrases that lose their last active entry, and keep written_by and retired_by on its history rows; until it runs, reads skip them and the table rows differ from a rebuild.
- Which vector a phrase shared by several entries keeps is not fixed by the contract: the first stored one while the index is built incrementally, and the one of the entry with the least id in a rebuild, so the two can differ in the last bits. Tests compare keys and links exactly and vectors only when the contributing vectors are equal.
- The visibility of a phrase costs a second read of the edges table and a read of the entries table per call; this is bounded at three reads and is measured when built.
- NewAddition carries terms and no links, so the update request of module 5 cannot send a link; links come only from a direct caller of Addition until module 5 is designed to carry them.
- Departures from the sc3 sketch that an amendment cannot express are recorded in this LLD: no GraphChange or Change.graph, PhraseNode without a text field, and GraphReader with phrases and index_is_current; the HLD still shows the old form until it is corrected.
- Who calls index_is_current and rebuild_from_entries at start-up is left to s9, which opens the store.
- cd1 and sbdry3 and sbdry5 are partial: normalize_phrase, plan_graph, derive_graph and the other new symbols have no existing definition to check against and are checked when built, and the HLD proposals raised here must be confirmed as amendment records before the HLD is treated as corrected.
- Phrase text is shared across projects (L5), so a phrase written by one project's entry is known to the store for all; it is never returned to callers who cannot see an entry it leads to.

## Citations

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-service-and-storage`
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c13]]** `analyze-bundle` `src/agent_pfc/core/common/storage.py:66-107`
- **[[c14]]** `code` `src/agent_pfc/core/common/relations.py`
- **[[c15]]** `doc` `docs/standalone/link-memory-rules-through-phrase-graph-E20261215701d0e62/SPEC.md`
- **[[c16]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- **[[c17]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- **[[c18]]** `step-output` `design.story s2 run, steps s1 to s8`
