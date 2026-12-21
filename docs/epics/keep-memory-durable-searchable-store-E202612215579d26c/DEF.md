<!-- insrc:artifact DEF-5579d26c8d62e65f -->

# Epic: keep-memory-durable-searchable-store

## Summary

**Flavor:** new-capability
**Tracker:** [subhagho/agent-pfc#41](https://github.com/subhagho/agent-pfc/issues/41)

agent-pfc has defined what a memory entry is and what a store must accept, but it has nothing that keeps the memory. This Epic delivers the store: the one place where entries, their related terms and phrases, their history and the search graph are kept, found by scope and by meaning, retired, compacted and removed. It matters because every other part of the system, from the server to the parser to the agents that ask for memory, depends on it, and because its rules about one writer, retired entries, personal entries and embedding models decide whether the memory can be trusted.

## Contents

1. [Problem](#1-problem)
2. [Functional requirements](#2-functional-requirements)
3. [Non-goals](#3-non-goals)
4. [Assumptions](#4-assumptions)
5. [Constraints](#5-constraints)
6. [Stories](#6-stories)
7. [References](#7-references)

## 1. Problem

agent-pfc keeps a memory of short instructions and data points for coding agents, but nothing yet keeps that memory. The code defines what an entry, its scope, its sources and a stored vector are, and what a store must accept and return, but no module writes an entry down, reads it back after a restart, or searches it. The memory server, the parser, the daemon and the tool that agents query all need the same durable answer to the same questions: which entries are active and which are retired, which are visible to a given project, module and user, which match a phrase by meaning or by a named thing, how entries relate through the phrases that point to them, and what to do when an entry is retired, a project is removed or an embedding model changes. The requirements also fix hard rules that a careless design would break: a single writer, new entries accepted only as active with an unused id, retired entries kept without their search data, entries of different embedding models never mixed, and personal entries that must never leave the user's machine. The same memory must work for one user on one machine, for an organisation's server, and for a local cache beside a server. Without one agreed store, each later module would persist data in its own way, the rules would be applied unevenly, and a user id that is no longer safe to use as a file name could leak into names and paths.

## 2. Functional requirements

- **E202612215579d26c:FR001** — A new entry is stored only as active with an unused id, and only a retirement changes a stored entry.
- **E202612215579d26c:FR002** — A retired entry is kept in history without its embeddings or keyword index, and stays there until an explicit deletion removes it.
- **E202612215579d26c:FR003** — Stored entries can be found by the meaning of a phrase and by the official names tagged on them, and each phrase gets ranked results limited by a count and an optional score threshold, with a report of how many the limits cut.
- **E202612215579d26c:FR004** — Related terms and phrases lead to the entries they belong to, and a search can walk from direct matches to entries that correlate in meaning, including exceptions that come back with the rule they limit.
- **E202612215579d26c:FR005** — A read returns only global entries and the caller's own project, module and personal entries, and personal entries reach only their own user.
- **E202612215579d26c:FR006** — Entries embedded by different models are kept apart, and a change of model is handled by re-embedding.
- **E202612215579d26c:FR007** — A scheduled compaction retires entries out of search, purges what is due and removes old table versions.
- **E202612215579d26c:FR008** — Removing a project's last path deletes that project's entries and history and leaves global entries.
- **E202612215579d26c:FR009** — The store can rebuild its search graph from its entries.
- **E202612215579d26c:FR010** — The same store design serves a local user, an organisation server, and a local cache beside a server.

**s1:**

- **E202612215579d26c:S001:FR001** — A new entry is stored only as active with an unused id.
- **E202612215579d26c:S001:FR002** — Only a retirement changes a stored entry.
- **E202612215579d26c:S001:FR003** — Entries and their user ids come back exactly as stored, including ids that cannot be used as file names or encoded as UTF-8.
- **E202612215579d26c:S001:FR004** — One writer path exists, and readers see complete changes only.

**s2:**

- **E202612215579d26c:S002:FR001** — Related terms and phrases are embedded and point to their entry.
- **E202612215579d26c:S002:FR002** — A phrase shared across projects is held once.
- **E202612215579d26c:S002:FR003** — The search index is rebuilt from the stored entries.

**s3:**

- **E202612215579d26c:S003:FR001** — Matches are found by meaning and by tagged names.
- **E202612215579d26c:S003:FR002** — Ranking ignores scope, and count and score limits are configurable.
- **E202612215579d26c:S003:FR003** — An answer reports how many matches the limits cut.

**s4:**

- **E202612215579d26c:S004:FR001** — Search walks meaning edges from direct matches with a per-hop factor and a depth limit.
- **E202612215579d26c:S004:FR002** — A limited entry comes with the entry that limits it.
- **E202612215579d26c:S004:FR003** — A conflict returns only the preferred entry.

**s5:**

- **E202612215579d26c:S005:FR001** — Reads filter entries by scope and user.
- **E202612215579d26c:S005:FR002** — Personal entries are kept only by a store that is local to the user.

**s6:**

- **E202612215579d26c:S006:FR001** — A store holds vectors of one model only and refuses others.
- **E202612215579d26c:S006:FR002** — A model change is handled by re-embedding as a whole.

**s7:**

- **E202612215579d26c:S007:FR001** — Compaction moves retired entries to history without their search data.
- **E202612215579d26c:S007:FR002** — Compaction purges what is due and removes old table versions.
- **E202612215579d26c:S007:FR003** — Compaction writes only through the indexer thread and can be repeated.

**s8:**

- **E202612215579d26c:S008:FR001** — Deleting a project removes its entries and history from every part of the store.
- **E202612215579d26c:S008:FR002** — Global entries and other projects' entries are unaffected.

**s9:**

- **E202612215579d26c:S009:FR001** — One store design serves all three deployment modes through settings.
- **E202612215579d26c:S009:FR002** — The phasing and what each later phase needs are stated.

## 3. Non-goals

- **Designing or relying on edge provenance and edge removal (L12).** — L12 is still Proposed. The design must not assume it, and must leave room for it so adding it later is not a redesign.
- **Synchronising changes between machines, merging batches from many users, or authenticating clients (D6, D8, D9, D11).** — These belong to the memory server and sync work. D12 only requires that the store's design leaves them possible, not that they are built here.
- **Calling the inference or embedding models, writing phrases or deciding relationships, duplicates or replacements.** — The store keeps what it is given. Producing phrases, links and vectors belongs to the parser and the model runtime, and layers depend on protocols, not on each other's backends.
- **Choosing the walking depth and the score factor per hop for graph search (Q16).** — Q16 leaves their default values to the accuracy tests of the quality story. The store makes them configurable and does not fix them.
- **The decision log, the chat archive and the complete reindex from stored histories (L16, A1 to A7).** — The decision log is a file outside the database, and the archive and complete reindex are allocated when the module that owns them is designed. A basic reindex from stored entries is the only part the store must make possible.
- **The HTTP API, MCP tools and process lifecycle.** — They belong to modules 5, 6 and 7. The store is reached only through protocols.

## 4. Assumptions

- `med` The existing storage protocol and result types in core/common are the contract the store implements, but they may need extending for terms, phrases, history and compaction, which they do not yet cover. [[c6]]
- `high` A personal entry is marked in the same index as shared entries and is never sent to a server, so a server's store never holds one while a local store does. [[c5]]
- `med` Embedding vectors arrive from outside; the store validates and keeps them and never produces them. [[c10]]
- `high` A user id reaches the store as text exactly as detected, with its namespace, compared in lower case, and it may hold characters that are unsafe in a file or table name or that UTF-8 cannot encode. [[c7]]
- `med` Because only the indexer thread writes, the store does not have to arbitrate between writers, but readers run while it writes and while compaction runs. [[c1]]

## 5. Constraints

| ID | Type | Text | Source |
| :--- | :--- | :--- | :--- |
| `k1` | contract | There is one store, owned by agent-pfc and not shared with insrc, and it is kept in LanceDB. | [[c1]] |
| `k2` | invariant | One indexer thread, managed by the memory server, is the only writer. There are no external writes. | [[c1]] |
| `k3` | invariant | The store accepts a new entry only as active and with an unused id. Only a retirement changes an existing entry. | [[c1]] |
| `k4` | invariant | A retired entry moves to history without its embeddings, those of its related terms, or its keyword index. History is never purged except by an explicit deletion such as the removal of a project's last path. | [[c2]] |
| `k5` | invariant | Entries embedded by different embedding models are never mixed. Changing the model means re-embedding. | [[c11]] |
| `k6` | invariant | A compaction job runs on a schedule. It moves retired entries to history, purges them when due and removes old table versions, using the indexer thread for its writes. Until it runs, search skips retired entries. | [[c1]] |
| `k7` | contract | Reads return global entries and the caller's own project, module and personal entries. Scope does not affect ranking. | [[c4]] |
| `k8` | invariant | The search index is one global graph of phrases, names and entry texts. It only indexes entries and can be rebuilt from them, because the entries are the record. | [[c4]] |
| `k9` | invariant | Removing the last path of a project deletes its project, module and personal entries, including history, while global entries learned there stay. The deletion cannot be undone. | [[c12]] |
| `k10` | contract | The design covers all three deployment modes (local, server, server plus local). Building may be phased, but a phase may not make a later addition a redesign. | [[c5]] |
| `k11` | convention | Backend libraries stay inside their own backend package. Layers depend on protocols and domain types, core logic does no I/O, and dependencies point one way. A violation fails review. | [[c10]] |
| `k12` | stakeholder | A user id is kept exactly as detected and is not held to a portable file-name rule, so the store encodes it into safe names itself, inside its own backend. Nothing hashes or derives a user id. | [[c7]] |

## 6. Stories

### 6.1 STORY-5579d26c8d62e65f-s1 — Keep entries and retire them

**User value:** `size: XL`

The memory survives a restart: new entries are kept as active, retiring one changes only that entry, and no two writers can disagree about what is stored.

**Extends:** [[c6]]

**Acceptance criteria:**

- **ac1:** Given An entry that is active and whose id is not yet used, when it is added to the store, then it is kept, and it is found again by its id after the store is closed and opened. _(operationalizes `k1`, `k3`)_
- **ac2:** Given An entry whose id is already used, or an entry that is not active, when it is added to the store, then the store refuses it with a failure naming the reason and changes nothing. _(operationalizes `k3`)_
- **ac3:** Given An active stored entry, when it is retired with a retirement record, then the entry is no longer found by a search and its retirement is recorded, and no other field of any entry changes. _(operationalizes `k3`, `k6`)_
- **ac4:** Given The indexer thread is writing, when a reader reads at the same time, then the reader sees either all of a change or none of it, and no second writer path exists. _(operationalizes `k2`)_
- **ac5:** Given A user id with a namespace, mixed case or characters that are unsafe in a file or table name or that UTF-8 cannot encode, when an entry of that user is kept and read back, then the entry comes back with the same user id exactly as detected, and no name or path in the store was built from it unencoded or by hashing it. _(operationalizes `k11`, `k12`)_

**Local constraints:**

- `lc1` (convention) Everything that touches the storage library lives in one backend package. Every other package reaches the store only through the protocols in core/common. [[c10]]

### 6.2 STORY-5579d26c8d62e65f-s2 — Keep related terms and phrases that lead to entries

**User value:** `size: L`

An entry can be reached through the phrases and terms that name the decisions it bears on, and the search index can be rebuilt from the entries alone.

**Depends on:** `s1`

**Acceptance criteria:**

- **ac1:** Given An active entry with related terms and phrases, when it is added, then each term and phrase is kept in the search index with its vector and points to the entry. _(operationalizes `k8`)_
- **ac2:** Given A phrase that several entries share, even from different projects, when the index is read, then the phrase is held once and leads to all those entries, and each entry is shown only if the caller's scope allows it. _(operationalizes `k7`, `k8`)_
- **ac3:** Given A search index that is empty, damaged or from another version, when it is rebuilt from the stored entries, then it holds the same terms, phrases and links as an index built as the entries were added. _(operationalizes `k8`)_
- **ac4:** Given The design for tracing each link to the entries it came from (L12, Proposed), when the stored shape of links is designed, then nothing in it depends on that tracing, and adding it later changes no existing data or protocol. _(operationalizes `k10`)_

### 6.3 STORY-5579d26c8d62e65f-s3 — Find entries by meaning and by name

**User value:** `size: L`

An agent that asks about a phrase gets a short, ranked list of the entries that matter, and learns how many were cut.

**Depends on:** `s1`, `s2`

**Acceptance criteria:**

- **ac1:** Given Stored entries and a phrase, when the store is searched for the phrase, then up to the configured number of matches on entry text and on phrases is fetched, 20 of each by default and never fewer than the result limit. _(operationalizes `k7`, `k8`)_
- **ac2:** Given Fetched matches for a phrase, when the results are ranked, then they are ordered by score alone, scope does not change the order, and a count limit, on by default, and a score threshold, off by default, choose those returned. _(operationalizes `k7`)_
- **ac3:** Given A phrase whose results were cut by a limit, when the answer is returned, then it says how many matches the limits removed. _(operationalizes `k7`)_
- **ac4:** Given Entries that name official entities, such as a library or a tool, when the search names one, in any loose spelling, then exact names rank first, and the names are matched by keyword and not by meaning. _(operationalizes `k8`)_
- **ac5:** Given Retired entries that compaction has not yet moved, when a search runs, then they are not returned. _(operationalizes `k6`)_

### 6.4 STORY-5579d26c8d62e65f-s4 — Walk from direct matches to correlated entries

**User value:** `size: L`

A search also reaches entries that relate in meaning and the exceptions that limit a rule, so an agent does not act on a rule without its exception.

**Depends on:** `s2`, `s3`

**Acceptance criteria:**

- **ac1:** Given Direct matches in the search graph, when the search walks the edges that carry meaning, then it reaches the entries linked to them, the best path to each entry sets its score, and each hop applies a configurable factor up to a configurable depth. _(operationalizes `k8`)_
- **ac2:** Given An entry that limits another entry through a negating edge, when the limited entry is returned, then the entry that limits it is returned with it. _(operationalizes `k8`)_
- **ac3:** Given Two entries in conflict where one is preferred, when both would be returned, then only the preferred entry is returned. _(operationalizes `k7`)_
- **ac4:** Given No depth or factor is set in configuration, when the walk runs, then it uses defaults that the quality story can replace without a change in code. _(operationalizes `k8`)_

### 6.5 STORY-5579d26c8d62e65f-s5 — Show each caller only what their scope allows

**User value:** `size: M`

A project sees its own memory and the global memory, and a person's personal entries never reach anyone else.

**Depends on:** `s1`, `s2`

**Acceptance criteria:**

- **ac1:** Given Global, project, module and personal entries of several projects and users, when a caller asks for entries of a project, module and user, then only global entries and that caller's own project, module and personal entries are returned. _(operationalizes `k7`)_
- **ac2:** Given Two users whose ids differ only in letter case, when each reads personal entries, then they are treated as the same user and each sees the same personal entries. _(operationalizes `k12`)_
- **ac3:** Given A store that serves a server, when a personal entry is offered to it, then the store refuses it, and a local store accepts it. _(operationalizes `k10`)_
- **ac4:** Given A phrase edge shared by several projects, when a caller reads through it, then the edge is followed but each entry behind it is shown only if the scope allows. _(operationalizes `k7`, `k8`)_

### 6.6 STORY-5579d26c8d62e65f-s6 — Keep embedding models apart

**User value:** `size: M`

Vectors from different embedding models are never compared, so changing the model cannot silently corrupt search.

**Depends on:** `s1`, `s2`

**Acceptance criteria:**

- **ac1:** Given A store holding vectors from one embedding model, when a vector from another model is offered, then the store refuses it with a failure naming both models and keeps the vectors it holds. _(operationalizes `k5`)_
- **ac2:** Given A search with a query vector from a model other than the stored one, when the search runs, then it fails and returns no results. _(operationalizes `k5`)_
- **ac3:** Given A change to a new embedding model, when the entries are re-embedded, then the new vectors replace the old ones as a whole, and a failure part-way leaves the old set usable. _(operationalizes `k5`, `k2`)_

### 6.7 STORY-5579d26c8d62e65f-s7 — Compact the store on a schedule

**User value:** `size: L`

Retired entries leave the search index and old data versions go away without anyone acting, and history stays intact.

**Depends on:** `s1`, `s2`

**Acceptance criteria:**

- **ac1:** Given Retired entries still in the search index, when compaction runs, then each moves to history without its vectors, its terms' vectors or its keyword index, and the search no longer reaches it. _(operationalizes `k4`, `k6`)_
- **ac2:** Given Retired entries that are due for purging, when compaction runs, then they are purged from the active store, and history entries stay. _(operationalizes `k4`, `k6`)_
- **ac3:** Given Old table versions that no reader needs, when compaction runs, then they are removed, and a reader that started earlier still finishes. _(operationalizes `k6`)_
- **ac4:** Given Compaction needs to write, when it runs, then it writes through the indexer thread and never beside it. _(operationalizes `k2`, `k6`)_
- **ac5:** Given Compaction fails part-way, when it runs again, then it finishes the work, and no entry is lost or kept in both places. _(operationalizes `k4`, `k6`)_

### 6.8 STORY-5579d26c8d62e65f-s8 — Delete a removed project's memory

**User value:** `size: M`

When the last path of a project goes, the memory learned only for it goes too, and nothing learned for everyone is lost.

**Depends on:** `s1`, `s2`, `s7`

**Acceptance criteria:**

- **ac1:** Given A project, module and personal entries, with their history, when the project's last path is removed by an overwrite, then all of them are deleted, including history and their search data. _(operationalizes `k9`, `k4`)_
- **ac2:** Given Global entries learned in that project, when the project is deleted, then they stay, with every phrase that still leads to one. _(operationalizes `k9`)_
- **ac3:** Given A phrase that led only to deleted entries, when the deletion ends, then it is gone from the search index. _(operationalizes `k8`, `k9`)_
- **ac4:** Given Entries of other projects, when a project is deleted, then they are untouched. _(operationalizes `k9`, `k7`)_

### 6.9 STORY-5579d26c8d62e65f-s9 — Serve every deployment mode with one store design

**User value:** `size: M`

The same store works for one user on one machine, for an organisation's server and for a local cache beside a server, so no mode needs a second store later.

**Depends on:** `s1`, `s5`

**Acceptance criteria:**

- **ac1:** Given Each of the three modes (local, server, server plus local), when the store is opened for it, then it works from one design, with the differences held in settings, such as whether personal entries are allowed. _(operationalizes `k10`)_
- **ac2:** Given The design of this Epic, when it is checked against the sync, server and quality work that follows, then each of them can be added without a change to the stored shape or the protocols. _(operationalizes `k10`)_
- **ac3:** Given The build is phased, when the design is read, then it states which mode is built first and which are left later, and what each later one needs. _(operationalizes `k10`)_

## 7. References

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
