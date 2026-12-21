<!-- insrc:artifact LLD-5579d26c8d62e65f-s4 -->

# LLD: STORY-5579d26c8d62e65f-s4 — Walk from direct matches to correlated entries

## Summary

**Epic:** `keep-memory-durable-searchable-store`
**HLD base run:** `wf-1797861148076-xr2ig4`
**HLD effective hash:** `1f56ef3cc616...`
**Tracker:** [subhagho/agent-pfc#45](https://github.com/subhagho/agent-pfc/issues/45)

This story makes a search reach past the direct matches. From the entries and phrases a search finds, a walk follows the edges that carry meaning, one batched read per hop, and scores each entry it reaches by its best path: the score of where the path began, lowered by a factor at every hop, up to a depth. Depth and factor are two new retrieval settings. An entry that is limited by an exception always comes back with that exception, outside the result limit, so an agent does not act on a rule without its exception. Entries that compete are cut to the preferred one before the limits are applied: the asking user's own entry, then the one stated latest.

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
**Consumes:** `sc3` (Phrase graph contract), `sc4` (Retrieval settings and ranked result)

**Adjacent scope (owned by other stories — do NOT implement here):**
- `s1`: The new backend package core/store_lancedb with its entries and history tables, the checkpoint and project tables, atomic application of a change and the single-writer precondition. The safe-name encoding of user ids and the SQL-free filter construction used by every query. The embedding identity pin. The in-memory implementation and the shared contract test that both implementations run. Also the architecture-table rows for core/store_lancedb, core/retrieval and core/maintenance, and the lancedb and Arrow dependencies. Because this is the XL story, the LLD should split its work into the reopened definitions, the backend skeleton and the contract test, without changing the Epic's graph. — owns `sc1`, `sc2`
- `s2`: The phrases and edges tables, keying of phrases by normalized text, storing an entry's phrases and links in the same atomic change as the entry, the rebuild from stored entries, and the way the edge table leaves room for a provenance table later. — owns `sc3`
- `s3`: Vector search over entries and phrases, keyword search over tagged names with loose matching and exact-first ranking, the fetch limits, the result limit, the optional threshold and the cut counts. The pure core/retrieval package begins here with the limits, ranking and cut rules. — owns `sc4`
- `s5`: Proving every read goes through the visibility rule, including reads through shared phrase edges, the case-insensitive treatment of user ids, and the refusal of personal entries by a store whose mode does not accept them.
- `s6`: Refusal of vectors of another embedding identity on write and on search, and the replace-all step with its all-or-nothing behaviour. — owns `sc6`
- `s7`: The pure maintenance rules in core/maintenance, the move of retired entries to history without vectors and phrase links, purging, removal of old table versions, and the scheduled call to compact through the indexer thread. — owns `sc5`
- `s8`: Deleting a project's entries, history and search data in the order the maintenance rules set, removing phrases left without entries, leaving global entries and other projects untouched, and completing after a failure.
- `s9`: Opening the store for each mode from settings, the written statement of what is built first and what each later mode needs, and a check against the ports that the sync, server and quality work can be added without a change to the stored shape.

## 2. Contract details

**Surface level:** internal-shared

### 2.1 `read_relationship`

```typescript
def read_relationship(word: int) -> Relationship
```

**Parameters:**
- `word: int` — The 32-bit relationship word of an edge, as built by build_word.

**Returns:** `Relationship` — The reading of the word: INDEX, EXCEPTION, REFINEMENT, COMPETING, RELATED, HISTORY or NONE, and for an exception or refinement which end of the edge is the narrower one (SOURCE or TARGET), otherwise no end.

**Errors:**
- `Failure(invalid_input)` when The word is not a whole number that fits in 32 bits (raised by read_word, which this function calls).

**Preconditions:**
- The word is one of an edge read from the store; no validity rule is applied here (L10 is Proposed).

**Postconditions:**
- A word with the history group is HISTORY, whatever else it holds.
- Specializes with negates reads EXCEPTION with the source narrower; generalizes with negates reads EXCEPTION with the target narrower; specializes or generalizes alone reads REFINEMENT; same with negates reads COMPETING.
- Specializes together with generalizes, or a negates with neither of those nor same, reads RELATED with no narrower end.
- Unknown bits do not change the reading and are not refused.
- The same word always gives the same reading; nothing is read from a store.

### 2.2 `RetrievalSettings`

```typescript
@dataclass(frozen=True, kw_only=True) class RetrievalSettings: candidates: int = 20; max_results: int = 5; min_score: float | None = None; walk_depth: int = DEFAULT_WALK_DEPTH; hop_factor: float = DEFAULT_HOP_FACTOR
```

**Parameters:**
- `walk_depth: int` _(optional)_ — How many meaning edges a path may follow from a direct match; 0 turns the walk off.
- `hop_factor: float` _(optional)_ — What a score is multiplied by at each meaning edge; above 0 and not above 1.

**Returns:** `RetrievalSettings` — The settings, with walk_depth and hop_factor taken from named constants in settings.py when the configuration does not give them.

**Errors:**
- `Failure(invalid_configuration)` when walk_depth is not a whole number from 0 to MAX_WALK_DEPTH, or hop_factor is not a number above 0 and not above 1; the message names the field and never the value.

**Preconditions:**
- The existing checks on candidates, max_results and min_score still hold.

**Postconditions:**
- The loader reads [retrieval] walk_depth and [retrieval] hop_factor by the field names, with no change to its code.
- The quality story changes the two DEFAULT_ constants in settings.py, or a user sets the two values; no logic changes.

### 2.3 `GraphView`

```typescript
class GraphView: def __init__(self, reader: GraphReader, eligibility: Eligibility) -> None; def neighbours(self, nodes: Sequence[NodeRef]) -> tuple[Edge, ...]
```

**Parameters:**
- `reader: GraphReader` — The port of sc3 that reads the edges at a batch of nodes.
- `eligibility: Eligibility` — Who is asking; passed to every read.
- `nodes: Sequence[NodeRef]` — The nodes whose edges are wanted.

**Returns:** `tuple[Edge, ...]` — Every edge that touches one of the nodes, as the reader returns them; nodes read before in the same call come from memory.

**Errors:**
- `Failure` when Whatever the reader raises is passed on unchanged.

**Preconditions:**
- One GraphView is made for one retrieve call and dropped after it.

**Postconditions:**
- A node is read from the reader at most once in the life of the view.
- One reader call is made for all the nodes not yet read; none when all were read.
- An edge to an entry the asker may not see is never held, because the reader leaves it out.

### 2.4 `walk_meaning`

```typescript
def walk_meaning(starts: Sequence[Reached], view: GraphView, settings: RetrievalSettings) -> tuple[Reached, ...]
```

**Parameters:**
- `starts: Sequence[Reached]` — The direct matches: entries and matched phrases, each with its score from s3.
- `view: GraphView` — The cached reads of the graph for this call.
- `settings: RetrievalSettings` — walk_depth, hop_factor and candidates (which bounds how many nodes one hop expands).

**Returns:** `tuple[Reached, ...]` — Every entry reached, the starts that are entries included, each with the best score of any path of at most walk_depth meaning edges, ordered by score then id.

**Errors:**
- `Failure` when A read of the view fails; nothing partial is returned.

**Preconditions:**
- settings has passed its own checks.

**Postconditions:**
- A path follows only edges read as a meaning relationship (the group meaning and not the group history); a replacement is never followed.
- Each meaning edge, in either direction, lowers the score by hop_factor; an index edge is followed only from a phrase reached by a meaning edge to the entry it indexes, and costs nothing.
- An entry's score is the greatest over all its paths, and never above its score as a start.
- Each hop expands at most candidates nodes, the highest scored first, ties by key.
- With walk_depth 0 the result is the starts that are entries, and nothing is read.
- At most walk_depth plus one reads are made.

### 2.5 `find_competitions`

```typescript
def find_competitions(edges: Sequence[Edge]) -> tuple[Competition, ...]
```

**Parameters:**
- `edges: Sequence[Edge]` — Edges between entries, as read from the store.

**Returns:** `tuple[Competition, ...]` — One Competition for each edge that reads COMPETING, ordered by the two ids; each pair once.

**Postconditions:**
- Only edges between two entries are read; an edge that reads anything else is ignored.
- An exception or a refinement is never a competition.

### 2.6 `filter_preferred`

```typescript
def filter_preferred(entries: Sequence[ScoredEntry], competitions: Sequence[Competition], asking: UserId | None) -> Preferred
```

**Parameters:**
- `entries: Sequence[ScoredEntry]` — The entries that would be returned, each with its score; it holds every entry of a competition that should be decided, which the caller fetched.
- `competitions: Sequence[Competition]` — Which entries compete.
- `asking: UserId | None` _(optional)_ — The user who asks; an entry one of whose sources was stated by this user is the user's own.

**Returns:** `Preferred` — The entries to keep, in the order they were given, with the preferred entry of each group of competing entries, and the entries dropped, each with the entry kept in its place.

**Preconditions:**
- Scope is not an input: the function cannot rank by it.

**Postconditions:**
- Entries joined by competitions, directly or through a chain, form one group; one entry of each group is kept.
- The kept entry is the asking user's own, else the one with the latest spoken_at of its sources, else the least id.
- The kept entry has the greatest score of its group and the place of the best scored entry of the group.
- An entry in no competition is returned unchanged; a competition that names an entry not in the list has no effect on the others.
- The result does not depend on the order of entries or competitions beyond the placing above.

### 2.7 `pair_exceptions`

```typescript
def pair_exceptions(kept: Sequence[EntryId], edges: Sequence[Edge]) -> tuple[ExceptionPair, ...]
```

**Parameters:**
- `kept: Sequence[EntryId]` — The ids of the entries returned after the limits.
- `edges: Sequence[Edge]` — The edges read at those entries.

**Returns:** `tuple[ExceptionPair, ...]` — One pair for each edge that reads EXCEPTION where the limited entry (the rule) is one of the kept ids, naming the rule and the entry that limits it.

**Postconditions:**
- The narrower end of the edge, as read_relationship gives it, is the exception and the other end is the rule.
- An exception whose rule is not kept is not paired; a kept entry that is itself an exception is not paired with the rule it limits.
- Each pair appears once, ordered by rule then exception id.

### 2.8 `Retrieval.retrieve`

```typescript
def retrieve(self, lookups: Sequence[Lookup], eligibility: Eligibility, settings: RetrievalSettings, kind: EntryKind | None = None) -> tuple[Retrieved, ...]
```

**Parameters:**
- `lookups: Sequence[Lookup]` — Each lookup is one phrase of the query with its vector and names; as in s3.
- `eligibility: Eligibility` — Who asks; every read uses it.
- `settings: RetrievalSettings` — Limits, threshold, depth and factor.
- `kind: EntryKind | None` _(optional)_ — Restrict the direct matches to one kind, as in s3.

**Returns:** `tuple[Retrieved, ...]` — One Retrieved for each lookup. entries holds the kept entries, then the exceptions that limit them; exceptions says which limits which.

**Errors:**
- `Failure` when Any port raises one (invalid input, a store that cannot be read, another embedding identity); it is passed on and no partial result is returned.

**Preconditions:**
- settings has passed its checks.

**Postconditions:**
- For each lookup the order is: direct matches (s3), walk, trim to candidates, competition filter, threshold, count limit, exception pairing.
- A loser of a competition takes no slot and is not counted as cut.
- The kept entries number at most max_results; the exceptions that limit them are added outside max_results and outside the threshold, once each, so a result can be longer than max_results by its exceptions.
- An entry is returned once: an exception already kept is not added again, and it is still named in exceptions.
- The walk and the pairing read only edges and entries the asker may see.
- Neighbour reads are at most walk_depth plus two for a lookup, and reads of entries by id at most three: the walk's entries, the partners of competitions, the exceptions.

## 3. Data model changes

### 3.1 `RetrievalSettings` — field-add

Adds walk_depth (int, 0 to MAX_WALK_DEPTH, default DEFAULT_WALK_DEPTH) and hop_factor (float above 0 up to 1, default DEFAULT_HOP_FACTOR). The defaults are provisional named constants: the requirement leaves their values to the quality story's accuracy tests, which compare depths from 0 up.

```
+ walk_depth: int = DEFAULT_WALK_DEPTH
+ hop_factor: float = DEFAULT_HOP_FACTOR
+ MAX_WALK_DEPTH, DEFAULT_WALK_DEPTH, DEFAULT_HOP_FACTOR (module constants)
```

**Call sites:**
- `src/agent_pfc/core/common/settings.py`
- `src/agent_pfc/core/config/loader.py`
- `tests/test_config.py`
- `tests/test_settings.py`

### 3.2 `Retrieved` — field-add

Adds exceptions: tuple[ExceptionPair, ...] = (), the pairs of rule and exception among the returned entries. It is a field added to the result s3 owns (sc4); the old shape is read unchanged by a caller that does not use it.

```
+ exceptions: tuple[ExceptionPair, ...] = ()
```

**Call sites:**
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S003/LLD.md`

### 3.3 `Retrieved` — invariant-change

s3 states that entries is never longer than max_results. It becomes: the entries that are not the exception of a pair number at most max_results; the exceptions are added to them.

**Call sites:**
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S003/LLD.md`

### 3.4 `ExceptionPair` — new

Frozen pair (rule: EntryId, exception: EntryId), in core/retrieval. Both ids appear in the entries of the same Retrieved.


### 3.5 `Competition` — new

Frozen pair (first: EntryId, second: EntryId) with first the lesser id, so one edge always gives the same pair; built from an edge that reads COMPETING. In core/retrieval, because module 6 passes it with merged results.


### 3.6 `Preferred` — new

Frozen result of filter_preferred: kept (tuple[ScoredEntry, ...]) and dropped (tuple[Dropped, ...]) where Dropped(loser: EntryId, kept: EntryId) is what the decision log of L16 will record.


### 3.7 `Relationship` — new

Frozen result of read_relationship: reading (a Reading enum) and narrower (End SOURCE or TARGET, or none). In a new module core/common/relation_readings.py that imports relations and nothing else; the model that writes edges (module 5) and this walk read a word the same way.

**Call sites:**
- `src/agent_pfc/core/common/relations.py`
- `src/agent_pfc/core/common/relation_rules.py`

### 3.8 `Reached` — new

Frozen pair (node: NodeRef, score: float): a start or a node the walk reached, with its best score. In core/retrieval.


### 3.9 `Edge` — invariant-change

No field changes. This story fixes a direction for the word of a meaning edge, read from source to target: the source of specializes is the narrower end, so the source of an exception edge is the exception and its target the rule. Edges already written by s2's tests carry no such pair, so nothing is rewritten. The edge's endpoints, order, cardinality (many edges per node, unique by source, target and word) and ownership (the entries' own record) stay as s2 states.

**Call sites:**
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- `src/agent_pfc/core/common/relations.py`

## 4. Diagrams

- [ER model](./er-model.html)
- [Sequence diagram](./sequence-diagram.html)

## 5. Interaction with shared contracts

| Contract | Role | How |
| :--- | :--- | :--- |
| `sc3` | consumes | Reads only GraphReader.neighbours, in batches through GraphView, and EntryLookup.entries to turn ids into visible active entries. No port is added or changed. The walk relies on neighbours leaving out an edge that touches an entry the asker may not see, so a path never passes through an entry that is hidden from the asker, and on edges between two phrases being returned whatever entries they lead to. |
| `sc4` | consumes | Adds walk_depth and hop_factor to RetrievalSettings as the sketch names them (in snake case), and adds the optional exceptions field to Retrieved with the changed length rule. These are refinements of a contract s3 owns and are recorded as an open question for an HLD amendment; no caller of s3 breaks, because the field has an empty default and a result without exceptions keeps s3's rule. |

## 6. Error paths

**Error cases**

- **walk_depth or hop_factor is outside its range in the settings file (a negative depth, a depth above the maximum, a factor of 0, a factor above 1, or not a number)** (recoverable)
  - Detection: The checks in RetrievalSettings.__post_init__ run when the loader builds the settings, before any search; they test the type and the range of each field.
  - Response: A Failure of kind invalid_configuration that names the field (retrieval.walk_depth or retrieval.hop_factor) and never repeats the value; the loader adds the file name as it does for every other field.
  - User impact: The memory server does not start with the file as it is, and the message says which setting to correct.
- **A port raises while the walk runs: a neighbour read, or a read of entries by id, fails or reports another embedding identity** (recoverable)
  - Detection: GraphView.neighbours and EntryLookup.entries raise a Failure; retrieve does not catch it.
  - Response: The Failure is passed to the caller unchanged and no partial Retrieved is returned for any lookup of the call; the GraphView is dropped with the call.
  - User impact: The one search fails with the store's reason; the next search starts clean, with no state kept between calls.
- **An edge holds a word that is not a whole number of 32 bits, so it cannot be read** (recoverable)
  - Detection: read_relationship calls read_word, which refuses it.
  - Response: The Failure(invalid_input) is passed up and the search fails; the walk does not skip the edge, because a store that holds such a word is broken and a silent skip would hide it.
  - User impact: The search fails with a message that names the field; the store must be repaired or rebuilt from the entries.
- **An entry reached by the walk is not returned by the batch read of entries, because it was retired, moved out of the asker's reach or removed between the neighbour read and the entry read** (recoverable)
  - Detection: The ids asked for in one EntryLookup.entries call are compared with the entries returned; an id with no entry is missing.
  - Response: The missing entry is dropped from the candidates and nothing is raised; it is not counted as cut, and an edge to it is never followed again in the call.
  - User impact: The search returns the entries still there, as a search without the walk would after the same change.

**Edge cases**

| Input | Expected |
| :--- | :--- |
| walk_depth is 0 | No neighbour read is made for the walk; the candidates are the direct matches, the competition filter and the limits apply, and exceptions of the kept entries are still paired and returned. |
| The graph has a cycle, for example A overlaps B and B overlaps A, or an entry related to itself | A node is expanded again only when a path gives it a higher score; with a factor of at most 1 a cycle never does, so the walk ends, and an entry is never limited by itself. |
| hop_factor is exactly 1 | A path of any length scores the same as its start; the best path is then the shortest, and the walk is bounded by walk_depth and by candidates per hop. |
| An entry is reached by two paths, one of one hop from a high start and one of three hops from a higher start | It takes the greater of the two scores; the path of three hops counts only when walk_depth is at least three. |
| A path would pass through an entry the asker may not see | The reader leaves out every edge that touches that entry, so the path does not exist and entries behind it are reached only by other paths; nothing about the hidden entry is returned or counted. |
| A replacement edge (history group) joins an old entry to its successor | It is not followed, so the walk never returns an entry because of what it replaced; a word that holds both the history and the meaning groups is also not followed. |
| A word with unknown bits that also holds the meaning group | The walk follows it as a meaning edge; the unknown bits are not refused here, and the reading ignores them. |
| A rule has two exceptions and one of them is already among the kept entries | Both pairs are recorded in exceptions; the exception already kept is not added a second time and the other is added after the kept entries, outside max_results. |
| The exception is reached by the walk with a score below the threshold, or is cut by the count limit, while its rule is kept | It is returned with its rule anyway, in the exception position, and it is not counted in cut_by_count or cut_by_score. |
| The rule is cut by the limits while its exception is kept on its own score | The exception is returned as an ordinary entry; it is not paired, because its rule is not returned. |
| Two competing entries both match, one the asking user's own and the other later stated by another user | The asking user's own entry is kept and the other is dropped, whatever the dates; the dropped one takes no slot and appears in dropped. |
| Two competing entries, neither the asker's own, stated at different times | The one whose sources hold the latest spoken_at is kept; equal times keep the entry with the least id, so the result never depends on the order of the matches. |
| Both competing entries are the asker's own, or both have a source stated by the asker | The own-entry rule does not decide; the latest spoken_at decides, then the least id. |
| The asker is unknown (Eligibility.user is None) | No entry is the asker's own, so the latest spoken_at decides; a personal entry is not visible to such an asker in any case. |
| Only the losing entry of a competition matches the query | The partner is read by id, added with the loser's score, and then kept in its place; if the partner is not visible to the asker it is not found, and the loser is kept, because no preferred entry can be returned. |
| A chain of competing entries, A with B and B with C, where A and C are not linked | The three form one group and one entry is kept, the preferred of the three; this is a simplification that is recorded as an open question. |
| A competing pair where one of the two is also the exception of a kept rule | The competition filter runs first, so a dropped exception is not added by the pairing, because the pairing reads only entries kept after the filter and the limits, and the exception is read from the edge, so it is added only if it is visible; if it is also the loser of a competition with a kept entry it is still added, and this is recorded as an open question. |
| An entry that is both the narrower end of an exception edge and a plain match | It is returned on its own score as an ordinary entry; being an exception is shown only through the pair. |
| A very popular phrase reached by the walk that indexes many entries | All its edges are read in the one batch, as the reader returns them, and its entries compete as candidates; the trim to candidates keeps the highest scored. How much one read can return is not bounded here, and this is recorded as an open question. |
| Lookups for several phrases of one query | Each lookup gets its own walk, filter and result; the GraphView is shared by the lookups of the call, so a node read for one lookup is not read again for another. |

**Invariants to preserve**

- Reads return global entries and the caller's own project, module and personal entries, and scope does not affect ranking: the preference between competing entries never uses the scope of an entry. [[c1]]
- The graph only indexes entries and is never written by a read; the walk and the pairing change nothing in the store. [[c4]]
- Backend libraries stay in their backend package and core logic does no I/O: the walk, the filter and the pairing import no storage library and reach the store only through the ports. [[c10]]

## 7. Test strategy

**Test framework:** `pytest, with mypy for types, as the project already runs; test files named test_*.py under tests/, shared builders and fakes in plain modules beside them, and protocol checks through tests/protocol_checks.py`

**Test levels**

- **unit** — Prove each pure rule alone with small hand-built inputs: the reading of a word, the best-path walk over a fake graph, the pairing of exceptions, the preferred-only filter and the settings checks.
  - Subjects: `read_relationship: every group and type combination of L8, the history group winning, specializes with generalizes, negates alone, unknown bits, a word out of range`, `walk_meaning: one hop, several hops, best of two paths, a cycle, hop_factor 1, walk_depth 0, a history edge not followed, an index edge followed only from a phrase reached by a meaning edge, the per-hop bound of candidates, the number of reads`, `find_competitions and pair_exceptions: direction of the narrower end, a rule not kept, an exception that is itself kept, order of the pairs`, `filter_preferred: own entry first, latest spoken_at, least id, a chain of three, an entry not in the list, no asker, independence of the order of the inputs, the score and place the kept entry takes`, `RetrievalSettings: defaults come from the named constants, the ranges of walk_depth and hop_factor, the message names the field and not the value`, `GraphView: a node is read once, one reader call for the nodes not yet read, none when all were read`
  - Fixtures: `tests/fake_graph.py: a fake GraphReader built from a list of edges that counts its calls and applies an eligibility`, `entry builders in tests/project_builders.py with sources of chosen users and times`
- **integration** — Run Retrieval.retrieve with the fake search, graph and entries ports to prove the order of the steps and the numbers it reports.
  - Subjects: `a direct match, its meaning neighbour and a neighbour of the neighbour, with scores and the depth that stops the walk`, `a rule kept with its exception outside max_results and the threshold, with the pair named in exceptions`, `competing entries cut before the limits, so the loser takes no slot and is not counted as cut`, `only the loser matching, so the preferred entry is returned in its place`, `a path through an entry the asker may not see`, `several lookups sharing one GraphView`, `a failing port, so that nothing partial is returned`
  - Fixtures: `tests/fake_search.py from s3, extended with edges`, `an in-memory EntryLookup with eligibility`
- **contract** — Hold the LanceDB store to the same reads the walk relies on, with the shared contract test of s1 that runs against the fake and the backend.
  - Subjects: `neighbours returns the meaning edges of an entry and a phrase in both directions and leaves out an edge that touches an entry the asker may not see`, `the word of an edge comes back unchanged, so that read_relationship reads what was written`, `an exception edge written with the exception as source reads back with the same ends`
  - Fixtures: `tests/test_store_contract.py from s1 and the LanceDB store opened in a temporary directory`
- **unit** — Keep the architecture rules and the pinned sets that this story touches.
  - Subjects: `tests/test_architecture.py: core/retrieval and core/common/relation_readings import no storage library and only the modules they may`, `tests/test_config.py: the names and defaults of the [retrieval] fields, with the two new fields and their refusals`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_walk.py::test_walk_scores_entries_by_best_path_and_factor`, `tests/test_walk.py::test_walk_stops_at_the_depth`, `tests/test_walk.py::test_walk_does_not_follow_a_replacement`, `tests/test_walk.py::test_walk_makes_one_read_per_hop`, `tests/test_retrieval.py::test_retrieve_returns_entries_reached_by_the_walk` |
| `ac2` | `tests/test_exceptions.py::test_exception_is_paired_with_the_rule_it_limits`, `tests/test_exceptions.py::test_exception_end_follows_the_direction_of_the_word`, `tests/test_retrieval.py::test_retrieve_returns_the_exception_outside_the_limits`, `tests/test_relation_readings.py::test_specializes_with_negates_reads_as_an_exception` |
| `ac3` | `tests/test_preference.py::test_filter_keeps_the_asking_users_own_entry`, `tests/test_preference.py::test_filter_keeps_the_latest_stated`, `tests/test_preference.py::test_filter_does_not_depend_on_the_order`, `tests/test_retrieval.py::test_competing_entry_takes_no_slot_and_the_preferred_is_returned_when_only_the_loser_matches` |
| `ac4` | `tests/test_settings.py::test_walk_settings_default_to_the_named_constants`, `tests/test_config.py::test_retrieval_walk_settings_are_read_from_the_file`, `tests/test_config.py::test_retrieval_walk_settings_are_refused_out_of_range`, `tests/test_walk.py::test_walk_uses_only_the_settings_it_is_given` |

## 8. Alternatives considered

### 8.1 a1: Pure walk, pairing and filter over the existing ports, with exceptions outside the count limit — **CHOSEN**

core/retrieval gains a walk, an exception pairing and a preferred-only filter that read the graph through GraphReader.neighbours and add no port.

A new pure module core/common/relation_readings.py reads a word into a reading (exception, refinement, competing, other meaning, history, index) with one stated direction. core/retrieval gains three pure steps, called in order inside Retrieval.retrieve after the direct matches of s3 are merged and before the limits: a walk, which takes the direct matches as its start, makes one batched neighbours read per hop over meaning edges (never history edges), scores each node reached by the best path of parent score times the hop factor, turns the phrases reached into entries through their index edges and EntryLookup.entries, and stops at the depth; a pairing, which finds for each entry kept the entries that limit it and adds them outside the count limit and the threshold, recording the pairs; and a filter, which for each entry that has a competing partner keeps only the preferred one of the pair (the asking user's own, then the latest spoken_at, then the id), giving it the best score of the pair and the place of the loser. The filter takes the competition as data, so module 6 can call the same function on merged results. A graph view caches neighbours for the call, so the pairing and the filter reuse the first read of the walk. RetrievalSettings gains walk_depth and hop_factor with checks; Retrieved gains an optional list of exception pairs. The depth and factor defaults are named constants in settings.py and the configuration can set both.

### 8.2 a2: Exceptions take result slots like any entry

As a1, but the paired exception is only given a score and competes for the count limit.

As a1, with the walk and the filter the same, but an exception that limits an entry is not added outside the limits: it is scored (the rule's score times the factor) and ranked with every other entry, so the count limit and the threshold can cut it. Retrieved is unchanged, so s3's rule that no list is longer than max_results holds, and no pair list is added.

**Rejected because:** Simplest on sc4 but fails the point of the story: a rule can come back without its exception, because the count limit or the threshold can cut the exception (violates ac2).

### 8.3 a3: The walk runs inside the store as a port

A new port method walks the edges in the backend and returns the entries reached with their scores.

EntrySearch gains a walk method that takes the start nodes, the depth and the factor, and each store repeats the hop reads and the best-path scoring inside itself, returning scored entries. core/retrieval keeps only the exception pairing, the filter and the limits.

**Rejected because:** Violates the rule that retrieval policy is pure in core/retrieval (k11): the walk would be written twice, in the fake and in the LanceDB store, and is partial on sc3, k7 and k10.

## 9. References

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-the-entry-and-its-scope`
- **[[c3]]** `doc` `docs/REQUIREMENTS.md#13-store`
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index`
- **[[c5]]** `doc` `docs/REQUIREMENTS.md#16-deployment`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c7]]** `code` `src/agent_pfc/core/common/users.py`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c13]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S003/LLD.md`
- **[[c14]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- **[[c15]]** `code` `src/agent_pfc/core/common/relations.py`
- **[[c16]]** `code` `src/agent_pfc/core/common/settings.py`
- **[[c17]]** `code` `src/agent_pfc/core/common/entries.py`
- **[[c18]]** `doc` `docs/standalone/link-memory-rules-through-phrase-graph-E20261215701d0e62/SPEC.md`

## 10. Open questions

- HLD amendment. This LLD refines sc4, which s3 owns: it adds walk_depth and hop_factor to RetrievalSettings (the HLD sketch calls them walkDepth and hopFactor), adds an exceptions field to Retrieved, and relaxes s3's rule that no result is longer than max_results, so that a rule's exceptions come back outside the limit. It also fixes, for the first time, which end of an edge is the narrower one (the source of specializes), in a new module core/common/relation_readings.py that module 5, which writes the edges, must follow. These are recorded here as in the s1, s2 and s3 LLDs and no amendment is filed; the user decides whether to file one.
- The shipped values of walk_depth and hop_factor are provisional. The requirement leaves them to the quality story's accuracy tests (depths from 0 up). The build sets MAX_WALK_DEPTH to 5, DEFAULT_WALK_DEPTH to 2 and DEFAULT_HOP_FACTOR to 0.5 as named constants in settings.py and says in a comment that they are provisional; the quality story replaces them without a change of logic.
- s3's retrieve must hand its direct entry matches, and the phrases its phrase search matched, with their scores, to the walk. This changes s3's internal flow (it must keep the phrase matches instead of turning them straight into entries) and so touches a story this one does not own. The change is small and is made in the build of this story; if s3 is built first it needs a follow-up edit.
- The HLD says a walk of depth d costs d neighbour reads. The walk costs at most d plus one (the phrases reached at the last hop must be turned into entries), and the competition and exception steps add one more read for the candidates not yet read, so d plus two, with at most three reads of entries by id. The HLD's performance line should be corrected when the amendment is filed.
- A chain of competing entries (A with B, B with C) is treated as one group of which one entry is kept. Whether a chain should be resolved pairwise instead, and how an exception that is also the loser of a competition should be handled, is not settled by L14; the quality story's tests may show which is right.
- 'Latest' in L14 is read as the greatest spoken_at of an entry's sources. L15, which says the same and adds that a repeated statement updates a last-said date, is Proposed, so no last-said date is modelled; if L15 is agreed, the preference reads that date instead.
- The walk follows an index edge only from a phrase to the entries it indexes, never from an entry to its phrases, because a shared phrase would otherwise give every entry that uses it the score of a match. Whether walking from an entry through its own phrases helps recall is for the quality story to measure.
- How many edges one read can return is not bounded. A very popular phrase reached by the walk can return a large batch; the trim to candidates keeps the result small but not the read. A cap per node is not designed here.
- Where the dropped entries of a competition (Preferred.dropped) are recorded for the decision log of L16 is not designed here: this story returns the data and names no writer of the log.
- Proving that every read of the walk goes through the visibility rule belongs to s5; this LLD relies on neighbours and entries leaving out what the asker may not see, and its contract tests only check that the reads the walk uses behave so.

## Citations

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-the-entry-and-its-scope`
- **[[c3]]** `doc` `docs/REQUIREMENTS.md#13-store`
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index`
- **[[c5]]** `doc` `docs/REQUIREMENTS.md#16-deployment`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c7]]** `code` `src/agent_pfc/core/common/users.py`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c13]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S003/LLD.md`
- **[[c14]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- **[[c15]]** `code` `src/agent_pfc/core/common/relations.py`
- **[[c16]]** `code` `src/agent_pfc/core/common/settings.py`
- **[[c17]]** `code` `src/agent_pfc/core/common/entries.py`
- **[[c18]]** `doc` `docs/standalone/link-memory-rules-through-phrase-graph-E20261215701d0e62/SPEC.md`
