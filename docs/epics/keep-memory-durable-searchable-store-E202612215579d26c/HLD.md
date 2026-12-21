<!-- insrc:artifact HLD-5579d26c8d62e65f -->

# HLD: keep-memory-durable-searchable-store

## Summary

**Tracker:** [subhagho/agent-pfc#41](https://github.com/subhagho/agent-pfc/issues/41)

The memory store is built as three layers. The storage protocols in core/common are reopened once, so they describe entries, shared phrases and the relationship edges between them. A pure-logic package applies the retrieval rules over those protocols: limits and the count of what they cut, walking the graph, and returning exceptions with their rules and only the preferred entry of a conflict. A thin LanceDB package does nothing but store and fetch. The same design serves a local user, an organisation server and a local cache, because the modes differ only in settings, and the retrieval rules can be reused by the memory server on merged results.

## Contents

1. [Problem context](#1-problem-context)
2. [Framework summary](#2-framework-summary)
3. [Architecture shape](#3-architecture-shape)
4. [Diagrams](#4-diagrams)
5. [Shared contracts](#5-shared-contracts)
6. [Story boundaries](#6-story-boundaries)
7. [Non-functional targets](#7-non-functional-targets)
8. [Rollout](#8-rollout)
9. [Alternatives considered](#9-alternatives-considered)
10. [References](#10-references)

## 1. Problem context

> See **DEF-5579d26c8d62e65f** § 1. Problem

## 2. Framework summary

Alternative a2: ports, pure policy and a thin backend. The protocols in src/agent_pfc/core/common (storage.py and new modules beside it) are reopened once to hold what the linking spec requires: entries and their history, shared phrase nodes, and edges that carry the 32-bit relationship word from relations.py, with batched reads of a node's neighbours. A new pure-logic package, core/retrieval, applies the rules of Q11 to Q14 and Q16 over those ports: the fetch and result limits and the count of what they cut, the optional score threshold, the walk with its best-path score and per-hop factor, the pairing of an exception with the rule it limits, and the preferred-only filter for competing entries. A second small pure package, core/maintenance, holds the rules for what compaction moves and purges, which phrases become orphans after a deletion, and in what order a project's data is deleted. The only package that imports LanceDB is a new backend package, core/store_lancedb, which implements the ports with tables, vector and keyword search and atomic changes. An in-memory implementation of the same ports lives in tests, and one shared contract test runs against both, so the backend is held to the rules by the same checks as the fake.

## 3. Architecture shape

Dependencies point one way. core/common holds the domain types and the ports and imports only core/utils. core/retrieval and core/maintenance import core/common and core/utils and nothing else; they do no I/O. core/store_lancedb imports core/common, core/utils and core/maintenance, plus the LanceDB and Arrow libraries, which no other package may import (tests/test_architecture.py already forbids this). The memory server (module 6) and the parser (module 9) will depend on the ports and on core/retrieval, never on the backend; composition code outside core chooses the backend.

Storage layout, all inside one LanceDB database: an entries table of active and retired entries with their vectors, a history table of retired entries without vectors, a phrases table holding each phrase once with its vector, a names table that keyword-indexes only tagged official names, an edges table with one relationship word per edge, and small tables for session checkpoints and projects. Retirement marks an entry; compaction later moves it to history, drops its vectors and its phrase links, and removes old table versions. A user id is never part of a table or file name: it is stored as the original text in one column and as a reversible encoding of its lower-cased text, drawn from a small safe alphabet, in a second column that every filter uses, so no filter is built from raw user text and ids that UTF-8 cannot encode are still kept exactly. The graph is built from the entries and can be rebuilt from them by re-reading each entry's phrases; provenance of an edge (L12, Proposed) can later be added as one more table that points at edges, without changing any table that exists. The first build is local mode: one user, personal entries allowed. Server mode differs by refusing personal entries and by the server's merge of batches (D9), which is module 6 work that uses the same change and edge shapes; server plus local differs only by running both and syncing changes in batches, also module 6.

## 4. Diagrams

- [ER model](./er-model.html)
- [Component dependencies](./component-dependency.html)

## 5. Shared contracts

### 5.1 sc1: Entry write contract

**Owner Story:** `s1`
**Consumed by:** `s2`, `s3`, `s5`, `s6`, `s7`, `s8`, `s9`

**Purpose:** How a change is applied: additions of active entries with their vectors, retirements, the session checkpoint, and the refusals. It reopens the existing Change, Addition, Retirement, ChangeResult and checkpoint definitions in core/common/storage.py once, adds the extension point for graph writes (an optional field with an empty default, so s2 adds no break), and fixes that the store pins one embedding identity for all vectors and refuses any other.

**Interface sketch (type-level):**

```
interface Change { fromCheckpoint?: Checkpoint; toCheckpoint: Checkpoint; additions: Addition[]; retirements: Retirement[]; graph?: GraphChange /* added by sc3, default none */ }
interface Addition { entry: Entry /* status active */; vector: StoredVector; terms: Term[] }
interface ChangeResult { status: 'applied' | 'unchanged' | 'out_of_sequence'; checkpoint?: Checkpoint }
interface EntryWriter { apply(change: Change): ChangeResult; checkpoint(agent: string, sessionId: string): Checkpoint | null; entry(id: EntryId): Entry | null }
/* Failures: invalid_input (not active, id used, fingerprint differs, personal entry in a mode that refuses it), backend_failed. Precondition: apply is called only by the indexer thread. Applying a change again after a failure leaves nothing stored twice. */
```

**Assumptions cited:** [[c6]] [[c1]]

### 5.2 sc2: Store mode and visibility rule

**Owner Story:** `s1`
**Consumed by:** `s3`, `s5`, `s8`, `s9`

**Purpose:** The one rule for which entries a caller may see, and the setting that says whether a store may hold personal entries. Eligibility and its includes rule already exist in core/common/projects.py; this contract fixes that every read goes through it and that the store mode is a setting, not a code path.

**Interface sketch (type-level):**

```
type StoreMode = 'local' | 'server' | 'server_plus_local'
interface StoreSettings { mode: StoreMode; acceptsPersonal: boolean /* true for local and server_plus_local */ }
interface Eligibility { project: ProjectId; modules: string[]; user?: UserId } /* existing */
interface Visibility { includes(key: ScopeKey, eligibility: Eligibility): boolean } /* global, own project, own modules, own personal; user compared on lower-cased text */
```

**Assumptions cited:** [[c5]] [[c7]]

### 5.3 sc3: Phrase graph contract

**Owner Story:** `s2`
**Consumed by:** `s3`, `s4`, `s5`, `s6`, `s7`, `s8`

**Purpose:** How shared phrases and edges are written and read. A phrase node is identified by its normalized text and held once for every project. An edge joins a phrase to an entry (index), or two phrases or two entries (meaning, history), and carries one relationship word built by relations.py. The read side returns the edges at a batch of nodes in one call, filtered by eligibility on the entries they reach, so a walk makes one call per hop.

**Interface sketch (type-level):**

```
interface PhraseNode { key: string /* normalized text */; text: string; vector: StoredVector }
interface Edge { source: NodeRef; target: NodeRef; word: number /* 32-bit relationship word, built and read by relations.py */ }
type NodeRef = { kind: 'phrase'; key: string } | { kind: 'entry'; id: EntryId }
interface GraphChange { phrases: PhraseNode[]; edges: Edge[] } /* one entry's phrases and links, written in the same change as the entry */
interface GraphReader { neighbours(nodes: NodeRef[], eligibility: Eligibility): Edge[]; rebuildFromEntries(): void /* indexer thread only */ }
/* Equal keys are one node. Edges are unique by source, target and word. No field names who or what an edge came from; provenance, if adopted, is a separate table that points at edges. */
```

**Assumptions cited:** [[c4]] [[c6]]

### 5.4 sc4: Retrieval settings and ranked result

**Owner Story:** `s3`
**Consumed by:** `s4`

**Purpose:** The configurable limits and walk settings, and the result that says how many matches the limits cut. The pure retrieval package takes these and the ports above, and returns this result for each phrase.

**Interface sketch (type-level):**

```
interface RetrievalSettings { fetchLimit: number /* default 20, never below resultLimit */; resultLimit: number /* default 5, on */; scoreThreshold?: number /* off, no default */; walkDepth: number; hopFactor: number /* defaults replaced by the quality story, never fixed in code */ }
interface Retrieved { entries: ScoredEntry[]; cutByCount: number; cutByScore: number }
interface Retrieval { retrieve(lookups: Lookup[], eligibility: Eligibility, settings: RetrievalSettings): Retrieved[] }
```

**Assumptions cited:** [[c3]]

### 5.5 sc5: Maintenance and deletion contract

**Owner Story:** `s7`
**Consumed by:** `s8`

**Purpose:** How history is moved, purged and trimmed, and how a project's data is deleted. The pure maintenance rules decide what moves, what is due, what phrases are left without entries and in what order to delete; the backend does the writes. Both operations can be repeated after a failure.

**Interface sketch (type-level):**

```
interface Maintenance { compact(now: string, purgeAfterDays?: number): CompactionResult; deleteProject(project: ProjectId): void } /* indexer thread only; repeating either completes it */
interface CompactionResult { movedToHistory: number; purged: number; versionsRemoved: number } /* existing */
interface MaintenanceRules { dueForPurge(retiredAt: string, now: string, purgeAfterDays?: number): boolean; orphanedPhrases(deleted: EntryId[], edges: Edge[]): string[] }
```

**Assumptions cited:** [[c1]] [[c2]]

### 5.6 sc6: Re-embedding contract

**Owner Story:** `s6`

**Purpose:** How all vectors of a store are replaced when the embedding model changes, as one step that either completes or leaves the old set whole. The memory server and the daemon (modules 6 and 10) call it; no story of this Epic consumes it.

**Interface sketch (type-level):**

```
interface Reembedder { replaceVectors(next: EncoderFingerprint, vectorsFor: (texts: string[]) => StoredVector[]): void } /* indexer thread only; the old set stays usable until the new one is complete */
```

**Assumptions cited:** [[c11]] [[c1]]

## 6. Story boundaries

### 6.1 Story STORY-5579d26c8d62e65f-s1

**Owns:** `sc1`, `sc2`

The new backend package core/store_lancedb with its entries and history tables, the checkpoint and project tables, atomic application of a change and the single-writer precondition. The safe-name encoding of user ids and the SQL-free filter construction used by every query. The embedding identity pin. The in-memory implementation and the shared contract test that both implementations run. Also the architecture-table rows for core/store_lancedb, core/retrieval and core/maintenance, and the lancedb and Arrow dependencies. Because this is the XL story, the LLD should split its work into the reopened definitions, the backend skeleton and the contract test, without changing the Epic's graph.

### 6.2 Story STORY-5579d26c8d62e65f-s2

**Owns:** `sc3`
**Depends on:** `sc1`

The phrases and edges tables, keying of phrases by normalized text, storing an entry's phrases and links in the same atomic change as the entry, the rebuild from stored entries, and the way the edge table leaves room for a provenance table later.

### 6.3 Story STORY-5579d26c8d62e65f-s3

**Owns:** `sc4`
**Depends on:** `sc1`, `sc2`, `sc3`

Vector search over entries and phrases, keyword search over tagged names with loose matching and exact-first ranking, the fetch limits, the result limit, the optional threshold and the cut counts. The pure core/retrieval package begins here with the limits, ranking and cut rules.

### 6.4 Story STORY-5579d26c8d62e65f-s4

**Depends on:** `sc3`, `sc4`

In core/retrieval: the walk over meaning edges with best-path score, per-hop factor and depth, the return of an exception with the rule it limits, and the preferred-only filter for competing entries (asking user's own entry first, then the latest stated). The filter is a pure function that module 6 also calls on merged results. Defaults for depth and factor are settings values, replaced after the quality story.

### 6.5 Story STORY-5579d26c8d62e65f-s5

**Depends on:** `sc1`, `sc2`, `sc3`

Proving every read goes through the visibility rule, including reads through shared phrase edges, the case-insensitive treatment of user ids, and the refusal of personal entries by a store whose mode does not accept them.

### 6.6 Story STORY-5579d26c8d62e65f-s6

**Owns:** `sc6`
**Depends on:** `sc1`, `sc3`

Refusal of vectors of another embedding identity on write and on search, and the replace-all step with its all-or-nothing behaviour.

### 6.7 Story STORY-5579d26c8d62e65f-s7

**Owns:** `sc5`
**Depends on:** `sc1`, `sc3`

The pure maintenance rules in core/maintenance, the move of retired entries to history without vectors and phrase links, purging, removal of old table versions, and the scheduled call to compact through the indexer thread.

### 6.8 Story STORY-5579d26c8d62e65f-s8

**Depends on:** `sc1`, `sc2`, `sc3`, `sc5`

Deleting a project's entries, history and search data in the order the maintenance rules set, removing phrases left without entries, leaving global entries and other projects untouched, and completing after a failure.

### 6.9 Story STORY-5579d26c8d62e65f-s9

**Depends on:** `sc1`, `sc2`

Opening the store for each mode from settings, the written statement of what is built first and what each later mode needs, and a check against the ports that the sync, server and quality work can be added without a change to the stored shape.

## 7. Non-functional targets

- **Performance:** A search makes one vector search and one keyword search per lookup, each limited to the fetch limit (20 by default), and a walk makes one batched neighbour read per hop, so a walk of depth d costs d reads. Reads never wait for the writer: a reader sees the last committed table version.
- **Security:** Personal entries are held only by a store whose mode accepts them and are returned only to the user they belong to. User ids never form part of table or file names and no query is built from raw user text; the encoded column draws on a fixed safe alphabet. The store holds no credentials and opens no network connection.
- **Observability:** Each compaction and each project deletion records what it did as counts through the activity recorder in core/activity, and each refusal is a Failure that names the field at fault and never repeats the value.
- **Durability:** A change is applied in one step including its phrases and edges, and its checkpoint advances only when everything is stored, so applying it again after a failure leaves nothing stored twice. Compaction and deletion can be repeated until they complete. Old table versions are removed only when no reader needs them.

## 8. Rollout

**Phase A — Ports, backend skeleton and entries**

**Stories:** `s1`

Owns sc1 and sc2, which every other story consumes. It reopens the storage definitions once, adds the backend package and the shared contract test, and builds the first mode, local, with personal entries allowed. It starts with a check that the LanceDB features the design relies on behave as assumed.

**Backward compat:** The new fields and ports are additive with empty defaults. No code calls EntryStore today, and the tests of storage.py keep passing unchanged.

**Phase B — Shared phrase graph**

**Stories:** `s2`

Owns sc3, which s3 to s8 read. It adds phrases and edges to the same atomic change, and the rebuild from entries.

**Backward compat:** Change gains an optional graph field with an empty default, so changes written by Phase A stay valid.

**Phase C — Search, scope, models and compaction**

**Stories:** `s3`, `s5`, `s6`, `s7`

Four stories that depend only on Phases A and B and not on each other: search with limits (sc4), proof that every read honours scope and mode, the embedding identity checks with re-embedding (sc6), and compaction (sc5). They can be built in any order.

**Backward compat:** Search results keep the existing Matches shape; the new result with cut counts is built on top of it.

**Phase D — Graph walk and project deletion**

**Stories:** `s4`, `s8`

s4 needs the ranked result of s3 and the edges of s2. s8 needs the maintenance rules of s7. Neither blocks the other.

**Backward compat:** The walk is off at depth zero, so a store built without it returns the Phase C results unchanged.

**Phase E — All three modes, stated and checked**

**Stories:** `s9`

Closes the Epic by opening the store for each mode from settings and recording what the server and server plus local modes still need from modules 6 and 10. It needs the scope and mode rules of s5.

**Ordering rationale:** The order follows the Epic's dependency graph and contract ownership: s1 owns sc1 and sc2, s2 owns sc3, s3 owns sc4, s7 owns sc5 and s6 owns sc6, and every consumer is built after its owner. Local mode is built first because it is the mode with the fewest outside parts, and personal entries need it. Server and server plus local modes are designed now through the same ports and settings but are completed by module 6 (merge, authentication and batch sync), so Phase E states their needs and does not build them.

**Risky bits**

| Area | Why | Mitigation |
| :--- | :--- | :--- |
| Atomic change across several tables | A change writes entries, phrases, edges and a checkpoint, and LanceDB keeps a version history per table, so the design cannot assume one transaction covers all of them (not yet verified: the library is not installed). A reader could otherwise see an entry without its phrases, or a checkpoint ahead of the data. | Write phrases and edges first, then the entries, and the checkpoint last, with every write idempotent. Reads reach edges only through entries, so a phrase without its entry is invisible. The shared contract test injects a failure after each write and checks that applying the same change again leaves nothing stored twice. |
| Reopening storage.py | core/common has 201 incoming import edges, and the protocols already carry rules in their docstrings that module 6 and module 9 are designed against. | All changes are additive with empty defaults, made once in Phase A and B, and EntryStore has no callers today. The existing definition tests stay as they are and new ones are added beside them. |
| LanceDB behaviour and platform support | No LanceDB code exists and the library is not installed, so keyword matching of loose names, removal of old table versions and the filter syntax are assumptions from documentation, and Linux and Windows are not tested here. | The first task of s1 is a short check, run against the pinned version, of each feature the design relies on, with its result recorded in the LLD. Platform testing on Linux and Windows is left to the user's other machines. |

## 9. Alternatives considered

### 9.1 a1: One backend package does everything

A single LanceDB package implements writing, search ranking, graph walking, conflict filtering and compaction behind the existing EntryStore protocol.

All store behaviour lives in one new backend package, as the approved stories read literally. The package implements an extended EntryStore: it keeps the entry, history, phrase and edge tables, runs vector and keyword search, applies the count and score limits, counts what they cut, walks the edges with the per-hop factor, drops the losing entry of a competing pair and runs compaction and project deletion. Other packages see one protocol and nothing else.

This is the smallest set of moving parts and keeps every query round trip inside the backend, so a graph walk can be done close to the data. It also puts rules that depend on no database, such as the preferred-entry rule, the best-path score and the cut count, in the same package as the library calls that store the data.

**Pros:**
- One package and one protocol to build, so the first usable store needs the fewest files and one new row in the architecture table.
- A graph walk runs next to the tables, with no per-hop calls across the protocol boundary.
- No second place to decide where a rule lives, so no boundary to get wrong.

**Cons:**
- Ranking, walking and conflict rules would only be testable against a real LanceDB database, so each of their test cases needs a database created on disk instead of plain values.
- The rules of Q11, Q12, Q13 and Q16 would be written against LanceDB types, so the memory server (module 6), which applies L14 and Q18 to merged results, could not reuse them and would repeat them.
- It breaks the prime directive of the project: core logic mixed with I/O inside one package, which the guidelines say fails review.
- Changing the walking depth or factor after the quality story means editing a backend package.

**Cost estimate:** M

**Rejected because:** Violates k11, because core rules would sit in the same package as the library calls, and is partial on k10, because the memory server could not reuse the retrieval rules on merged results.

### 9.2 a2: Ports, pure policy and a thin backend — **CHOSEN**

Extended storage protocols in core/common, pure-logic packages for retrieval and maintenance rules, and a thin LanceDB backend that only stores and fetches.

The store is split by what changes together. The protocols in core/common are reopened for the graph: entries and history, phrase nodes, edges that carry the relationship word, and the maintenance operations. A pure-logic package applies the retrieval rules over those protocols and does no I/O itself: limits and the cut count, the walk with its best-path score and per-hop factor, the exception pairing and the preferred-only filter, and the eligibility rule for scope and user. A second pure piece plans maintenance, which entries move to history, what is purged, what is deleted for a project, and encodes a user id into a safe name. A thin LanceDB package implements the storage protocols with tables, vector and keyword search and atomic changes, and nothing else. An in-memory implementation of the same protocols is used in tests, and one shared contract test runs against both.

This follows the repository's own layout, where model definitions sit in core/common and the backends core/runtime and core/models implement them, and it gives module 6 the same retrieval rules to call. The cost is more packages and more protocol calls across a boundary, so a graph walk makes several reads where a monolith would make one query.

**Pros:**
- Retrieval rules are tested with plain values and run in milliseconds, with no database, and the same rules serve module 6 for merged results.
- LanceDB stays in one package that only stores and fetches, which is the shape the architecture test already enforces and a later second backend would copy.
- The depth and the factor are plain configuration read by pure code, so the quality story changes them without touching the backend.
- The shared contract test run against the in-memory and LanceDB implementations catches a backend that disagrees with the rules.

**Cons:**
- Several packages and protocols to build and wire, so the first usable store comes later than with one package.
- A graph walk needs several calls across the protocol, so the protocol must offer batched neighbour reads or the walk is slow on a large graph.
- The protocols in core/common change, which touches storage.py and its tests, whose package has 201 incoming import edges, so the change must be made once and with care.

**Cost estimate:** L

### 9.3 a3: Record in LanceDB, graph as a separate in-process index

Entries and history live in LanceDB, and the phrase graph is a derived index held in memory and rebuilt from the entries at start.

LanceDB holds only the record: entries, history and vectors. The phrase and name graph, with its edges and relationship words, is a derived structure built in memory when the store opens and kept current by the indexer thread as entries change. Walking and ranking then run on plain in-memory structures, and a rebuild is the normal start-up path, which L2 already requires to be possible.

This makes the graph cheap to walk and trivially rebuildable. The cost is that the second index is not in the store: it must be kept in step with the record by every write, its size is bounded by memory, and a server with many users holds the whole graph in every process that serves reads.

**Pros:**
- A walk touches no disk, so deeper walks cost memory reads only.
- Rebuilding the graph is the start-up path, so it is exercised on every start and cannot rot.
- The record stays small and simple: two tables plus vectors.

**Cons:**
- The requirement V2 asks for one store, and this adds a second index with its own life cycle that must agree with the record after every failure.
- In server mode the graph for an organisation's whole memory must fit in memory in each reading process, and it is rebuilt from every entry at every start, which grows with the memory with no stated bound.
- Phrase vectors and the keyword index would still need a vector store, so the graph's nodes are searched in LanceDB and walked in memory, which splits one index into two.

**Cost estimate:** L

**Rejected because:** Partial on k1, k2, k9, k10 and k11, because it adds a second index outside the one store that must agree with the record after every failure and grows with the whole memory in each reading process.

## 10. References

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-service-and-storage` — "V2 There is one store, in LanceDB, owned by agent-pfc and not shared with insrc. V3 One indexer thread ... is the only writer. V8 A compaction job runs on a schedule. V9 The store accepts a new entry "
- **[[c2]]** `doc` `docs/REQUIREMENTS.md#3-memory-entries` — "E10 A retired entry is moved to history without its embeddings ... History is never purged; only an explicit deletion, such as P8, removes it."
- **[[c3]]** `doc` `docs/REQUIREMENTS.md#5-querying` — "Q12 Retrieved entries are ranked, and configurable count and score thresholds choose those returned for each phrase. Q14 Scope does not affect ranking. Q19 up to 20 matches on entry text and up to 20 "
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index` — "L2 One global graph of phrases, names and entry texts is the search index ... can be rebuilt from them. L5 Phrase edges are shared across projects. Entries are filtered by scope when read. L12 Each ed"
- **[[c5]]** `doc` `docs/REQUIREMENTS.md#16-deployment` — "D4 Personal entries are marked in the same index (E3) and are never sent to the server. D12 Every module is designed for all three deployment modes (D1) ... Building is phased."
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py:286-350` — "EntryStore protocol, with StoredVector, ChangeStatus, ChangeResult, ScoredEntry and Matches"
- **[[c7]]** `code` `src/agent_pfc/core/common/users.py` — "A user id is kept exactly as it was detected, namespace and domain included ... never hashed, trimmed or derived."
- **[[c8]]** `doc` `docs/REQUIREMENTS.md#13-modules-to-design` — "4 | Store | V2, V3, V8, V9, E10, E15, E16, M10, P8, Q10 to Q14, Q16, Q19, L2, L5, L12"
- **[[c9]]** `code` `tests/test_architecture.py:514` — "BACKEND_LIBRARIES = ("llama_cpp", "lancedb")"
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable` — "Backend-specific details, such as llama.cpp or LanceDB, stay inside their backend. Keep pure logic apart from I/O."
- **[[c11]]** `doc` `docs/REQUIREMENTS.md#8-models-and-installation` — "M10 Entries embedded by different embedding models are never mixed. Changing the model means re-embedding."
- **[[c12]]** `doc` `docs/REQUIREMENTS.md#6-projects-and-registration` — "P8 ... If that takes the earlier project's last path, its project, module and personal entries are deleted, including history; global entries learned there stay."
- **[[c13]]** `analyze-bundle` `s1 bundle 1: capability discovery for a LanceDB store; no store backend exists, only the definitions in core/common` — "No store backend exists. core/common holds storage.py (StoredVector, ChangeStatus, ChangeResult, ScoredEntry, Matches, EntryStore), entries.py, vector_checks.py and embedding.py."
- **[[c14]]** `analyze-bundle` `s1 bundle 2: structural map of src/agent_pfc/core; core/common hub, EntryStore has no callers, conventions of core/runtime and core/models` — "core/common is a reuse hub with 201 incoming import edges and 15 outgoing ones, all into core/utils."
- **[[c15]]** `code` `src/agent_pfc/core/common/relations.py` — "One word of 32 bits says how two entries relate. The top 8 bits are flags for the groups the relationship belongs to; the lower 24 are flags for its types."
- **[[c16]]** `code` `src/agent_pfc/core/common/projects.py` — "class Eligibility"
- **[[c17]]** `prior-artifact` `docs/standalone/link-memory-rules-through-phrase-graph-E20261215701d0e62/SPEC.md` — "Module 1's store interface has to be reopened before module 4 is built."
- **[[c18]]** `doc` `docs/REQUIREMENTS.md#13-modules-to-design` — "6 | Memory server | V1, V3 to V7, P1, P3 to P9, Q15, Q18, Q19, C26, L14, D6 to D9"
- **[[c19]]** `code` `src/agent_pfc/core/activity` — "ActivityRecorder"

## Citations

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-service-and-storage` — "V2 There is one store, in LanceDB, owned by agent-pfc and not shared with insrc. V3 One indexer thread ... is the only writer. V8 A compaction job runs on a schedule. V9 The store accepts a new entry "
- **[[c2]]** `doc` `docs/REQUIREMENTS.md#3-memory-entries` — "E10 A retired entry is moved to history without its embeddings ... History is never purged; only an explicit deletion, such as P8, removes it."
- **[[c3]]** `doc` `docs/REQUIREMENTS.md#5-querying` — "Q12 Retrieved entries are ranked, and configurable count and score thresholds choose those returned for each phrase. Q14 Scope does not affect ranking. Q19 up to 20 matches on entry text and up to 20 "
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index` — "L2 One global graph of phrases, names and entry texts is the search index ... can be rebuilt from them. L5 Phrase edges are shared across projects. Entries are filtered by scope when read. L12 Each ed"
- **[[c5]]** `doc` `docs/REQUIREMENTS.md#16-deployment` — "D4 Personal entries are marked in the same index (E3) and are never sent to the server. D12 Every module is designed for all three deployment modes (D1) ... Building is phased."
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py:286-350` — "EntryStore protocol, with StoredVector, ChangeStatus, ChangeResult, ScoredEntry and Matches"
- **[[c7]]** `code` `src/agent_pfc/core/common/users.py` — "A user id is kept exactly as it was detected, namespace and domain included ... never hashed, trimmed or derived."
- **[[c8]]** `doc` `docs/REQUIREMENTS.md#13-modules-to-design` — "4 | Store | V2, V3, V8, V9, E10, E15, E16, M10, P8, Q10 to Q14, Q16, Q19, L2, L5, L12"
- **[[c9]]** `code` `tests/test_architecture.py:514` — "BACKEND_LIBRARIES = ("llama_cpp", "lancedb")"
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable` — "Backend-specific details, such as llama.cpp or LanceDB, stay inside their backend. Keep pure logic apart from I/O."
- **[[c11]]** `doc` `docs/REQUIREMENTS.md#8-models-and-installation` — "M10 Entries embedded by different embedding models are never mixed. Changing the model means re-embedding."
- **[[c12]]** `doc` `docs/REQUIREMENTS.md#6-projects-and-registration` — "P8 ... If that takes the earlier project's last path, its project, module and personal entries are deleted, including history; global entries learned there stay."
- **[[c13]]** `analyze-bundle` `s1 bundle 1: capability discovery for a LanceDB store; no store backend exists, only the definitions in core/common` — "No store backend exists. core/common holds storage.py (StoredVector, ChangeStatus, ChangeResult, ScoredEntry, Matches, EntryStore), entries.py, vector_checks.py and embedding.py."
- **[[c14]]** `analyze-bundle` `s1 bundle 2: structural map of src/agent_pfc/core; core/common hub, EntryStore has no callers, conventions of core/runtime and core/models` — "core/common is a reuse hub with 201 incoming import edges and 15 outgoing ones, all into core/utils."
- **[[c15]]** `code` `src/agent_pfc/core/common/relations.py` — "One word of 32 bits says how two entries relate. The top 8 bits are flags for the groups the relationship belongs to; the lower 24 are flags for its types."
- **[[c16]]** `code` `src/agent_pfc/core/common/projects.py` — "class Eligibility"
- **[[c17]]** `prior-artifact` `docs/standalone/link-memory-rules-through-phrase-graph-E20261215701d0e62/SPEC.md` — "Module 1's store interface has to be reopened before module 4 is built."
- **[[c18]]** `doc` `docs/REQUIREMENTS.md#13-modules-to-design` — "6 | Memory server | V1, V3 to V7, P1, P3 to P9, Q15, Q18, Q19, C26, L14, D6 to D9"
- **[[c19]]** `code` `src/agent_pfc/core/activity` — "ActivityRecorder"
