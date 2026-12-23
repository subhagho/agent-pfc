<!-- insrc:artifact LLD-5579d26c8d62e65f-s4 -->

# LLD: STORY-5579d26c8d62e65f-s4 — Walk from direct matches to correlated entries

## Summary

**Epic:** `keep-memory-durable-searchable-store`
**HLD base run:** `wf-1797861148076-xr2ig4`
**HLD effective hash:** `1f56ef3cc616...`
**Tracker:** [subhagho/agent-pfc#45](https://github.com/subhagho/agent-pfc/issues/45)

This story lets a search reach past its direct matches. When a walk depth is set, the search starts from the entries and phrases it found, follows only edges that carry meaning, one batched read per hop, and scores each entry it reaches by its best path: the score of where the path began, lowered by a factor at every hop, up to the depth, and never more than a per-call budget of edges. The walk is off by default (depth 0). An entry that is limited by an exception always comes back with that exception, outside the result limit, so an agent does not act on a rule without its exception. Entries that compete are cut to the preferred one before the limits are applied: the asking user's own entry, then the one stated latest. All of it is pure code in core/retrieval over the existing graph and entry ports, and it works with the walk off.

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
- A word with the index group and no meaning group is INDEX.
- Specializes with negates reads EXCEPTION with the source narrower; generalizes with negates reads EXCEPTION with the target narrower; specializes or generalizes alone reads REFINEMENT with the same ends; same with negates reads COMPETING.
- Specializes together with generalizes, a negates with none of those nor same, and any other meaning word read RELATED with no narrower end; a word with no group reads NONE.
- Unknown bits do not change the reading and are not refused.
- The same word always gives the same reading; nothing is read from a store.

### 2.2 `RetrievalSettings`

```typescript
@dataclass(frozen=True, kw_only=True) class RetrievalSettings: candidates: int = 20; max_results: int = 5; min_score: float | None = None; walk_depth: int = DEFAULT_WALK_DEPTH; hop_factor: float = DEFAULT_HOP_FACTOR; walk_edge_budget: int = DEFAULT_WALK_EDGE_BUDGET
```

**Parameters:**
- `walk_depth: int` _(optional)_ — How many meaning edges a path may follow from a start; 0 turns the walk off, and it is off by default.
- `hop_factor: float` _(optional)_ — What a score is multiplied by at each meaning edge; above 0 and not above 1.
- `walk_edge_budget: int` _(optional)_ — The most edges the walk of one lookup looks at, so the cost of a lookup is finite whatever the graph holds; a whole number of one or more.

**Returns:** `RetrievalSettings` — The settings, with the three walk fields taken from named constants in settings.py when the configuration does not give them: DEFAULT_WALK_DEPTH is 0, DEFAULT_HOP_FACTOR is 0.5 and DEFAULT_WALK_EDGE_BUDGET is 500, all provisional until the quality story.

**Errors:**
- `Failure(invalid_configuration)` when walk_depth is not a whole number from 0 to MAX_WALK_DEPTH (5), hop_factor is not a number above 0 and not above 1, or walk_edge_budget is not a whole number of one or more (a boolean is refused); the message names the field and never the value.

**Preconditions:**
- The existing checks on candidates, max_results and min_score still hold.

**Postconditions:**
- The loader reads [retrieval] walk_depth, hop_factor and walk_edge_budget by the field names, with no change to its code.
- The quality story changes the three DEFAULT_ constants in settings.py, or a user sets the values; no logic changes.
- With the defaults the walk does not run, so a caller that sets nothing gets the direct matches of s3, the preferred-only filter and the exception pairing.

### 2.3 `GraphView`

```typescript
class GraphView: def __init__(self, reader: GraphReader, eligibility: Eligibility) -> None; def neighbours(self, nodes: Sequence[NodeRef]) -> tuple[Edge, ...]; @property def reads(self) -> int
```

**Parameters:**
- `reader: GraphReader` — The port of s2 that reads the edges at a batch of nodes.
- `eligibility: Eligibility` — Who is asking; passed to every read.
- `nodes: Sequence[NodeRef]` — The nodes whose edges are wanted.

**Returns:** `tuple[Edge, ...]` — Every edge that touches one of the nodes, as the reader returns them; nodes read before in the same call come from memory. reads counts the reader calls made.

**Errors:**
- `Failure` when Whatever the reader raises is passed on unchanged.

**Preconditions:**
- One GraphView is made for one retrieve call and dropped after it.

**Postconditions:**
- A node is read from the reader at most once in the life of the view.
- One reader call is made for all the nodes not yet read; none when all were read.
- An edge to an entry the asker may not see is never held, because the reader leaves it out.

### 2.4 `phrase_starts`

```typescript
def phrase_starts(search: EntrySearch, graph: GraphReader, eligibility: Eligibility, vector: StoredVector, limit: int) -> tuple[Reached, ...]
```

**Parameters:**
- `search: EntrySearch` — For nearest_phrases.
- `graph: GraphReader` — For phrases, the only way a phrase key may be followed.
- `eligibility: Eligibility` — Whose view this is.
- `vector: StoredVector` — The vector of the lookup.
- `limit: int` — The size of the one page of phrases read; RetrievalSettings.candidates.

**Returns:** `tuple[Reached, ...]` — The phrases of the nearest page that lead to an entry the asker may see and whose similarity is above zero, each as a Reached with its similarity as score, best first, ties by key.

**Errors:**
- `Failure` when A port raises; it is passed on unchanged.

**Preconditions:**
- The walk is on: walk_depth is above zero. With the walk off this function is not called and nothing is read.

**Postconditions:**
- Reads exactly one page, nearest_phrases(vector, limit, 0), and never asks for a next page: the walk refines what s3 found and does not hunt for more phrases, so its cost is two reads for each lookup, whatever the store holds.
- Passes every key through GraphReader.phrases, so a phrase that leads to no entry the asker may see is never a start.
- s3's search flow is not touched: s3's phrase path and this read are independent.

### 2.5 `walk_meaning`

```typescript
def walk_meaning(starts: Sequence[Reached], view: GraphView, settings: RetrievalSettings) -> WalkResult
```

**Parameters:**
- `starts: Sequence[Reached]` — The direct matches: the entries of s3's result and the phrases of phrase_starts, each with its score.
- `view: GraphView` — The cached reads of the graph for this call.
- `settings: RetrievalSettings` — walk_depth, hop_factor, walk_edge_budget and candidates (which bounds how many nodes one hop expands).

**Returns:** `WalkResult` — reached: every entry id the walk reached, the starts that are entries included, each with the best score of any path, ordered by score and then id; truncated: true when the edge budget stopped the walk before it ended by itself.

**Errors:**
- `Failure` when A read of the view fails or an edge holds a word that read_word refuses; nothing partial is returned.

**Preconditions:**
- settings has passed its own checks.

**Postconditions:**
- A path follows only edges read as a meaning relationship (EXCEPTION, REFINEMENT, COMPETING or RELATED, never HISTORY, INDEX or NONE), in either direction, and a replacement is never followed.
- Each meaning edge lowers the score by hop_factor and counts one hop; an index edge is followed only from a phrase to the entries it indexes, costs nothing and counts no hop, and an entry is never walked to its phrases.
- An entry's score is the greatest over its own start score and every path of at most walk_depth meaning edges; a walk can raise an entry's score above its direct score, and scope is never read.
- A node whose score is zero or below is not expanded, and a start of that score is only itself.
- Each hop expands at most candidates nodes, the highest scored first, ties by key, and a node is expanded again only when a path gives it a higher score than it had.
- The walk looks at no more than walk_edge_budget edges: nodes are taken in the order above and each node's edges in the reader's order; when the budget is spent the hop in progress ends, no further hop runs and truncated is true.
- With walk_depth 0 the result is the starts that are entries and nothing is read; otherwise at most walk_depth plus one reads are made, the last for the index edges of the phrases reached at the final hop.

### 2.6 `find_competitions`

```typescript
def find_competitions(edges: Sequence[Edge]) -> tuple[Competition, ...]
```

**Parameters:**
- `edges: Sequence[Edge]` — Edges between entries, as read from the store.

**Returns:** `tuple[Competition, ...]` — One Competition for each edge that reads COMPETING, ordered by the two ids; each pair once.

**Errors:**
- `Failure(invalid_input)` when An edge holds a word that read_word refuses.

**Postconditions:**
- Only edges between two entries are read; an edge that reads anything else is ignored.
- An exception or a refinement is never a competition.

### 2.7 `filter_preferred`

```typescript
def filter_preferred(entries: Sequence[ScoredEntry], competitions: Sequence[Competition], asking: UserId | None) -> Preferred
```

**Parameters:**
- `entries: Sequence[ScoredEntry]` — The entries that would be returned, each with its score; it holds every entry of a competition that should be decided, which the caller fetched.
- `competitions: Sequence[Competition]` — Which entries compete.
- `asking: UserId | None` _(optional)_ — The user who asks; an entry one of whose sources was stated by this user is the user's own. UserId equality ignores case.

**Returns:** `Preferred` — The entries to keep, with the preferred entry of each group of competing entries, and the entries dropped, each with the entry kept in its place.

**Preconditions:**
- Scope is not an input: the function cannot rank by it.

**Postconditions:**
- Entries joined by competitions, directly or through a chain, form one group; one entry of each group is kept.
- The kept entry is the asking user's own, else the one with the latest spoken_at of its sources, else the least id.
- The kept entry has the greatest score of its group and the place of the best scored entry of the group.
- An entry in no competition is returned unchanged; a competition that names an entry not in the list has no effect on the others.
- The result does not depend on the order of entries or competitions beyond the placing above.

### 2.8 `pair_exceptions`

```typescript
def pair_exceptions(kept: Sequence[str], edges: Sequence[Edge]) -> tuple[ExceptionPair, ...]
```

**Parameters:**
- `kept: Sequence[str]` — The ids of the entries returned after the limits.
- `edges: Sequence[Edge]` — The edges read at those entries.

**Returns:** `tuple[ExceptionPair, ...]` — One pair for each edge that reads EXCEPTION where the limited entry (the rule) is one of the kept ids, naming the rule and the entry that limits it.

**Errors:**
- `Failure(invalid_input)` when An edge holds a word that read_word refuses.

**Postconditions:**
- The narrower end of the edge, as read_relationship gives it, is the exception and the other end is the rule.
- An exception whose rule is not kept is not paired; a kept entry that is itself an exception is not paired with the rule it limits unless that rule is also kept.
- Each pair appears once, ordered by rule then exception id.

### 2.9 `Retrieval.retrieve`

```typescript
def retrieve(self, lookups: Sequence[Lookup], eligibility: Eligibility, settings: RetrievalSettings, kind: EntryKind | None = None) -> tuple[Retrieved, ...]
```

**Parameters:**
- `lookups: Sequence[Lookup]` — Each lookup is one phrase of the query with its vector and names; as in s3.
- `eligibility: Eligibility` — Who asks; every read uses it, and its user is the asking user of the preference.
- `settings: RetrievalSettings` — Limits, threshold, depth, factor and the walk budget.
- `kind: EntryKind | None` _(optional)_ — Restrict the direct matches to one kind, as in s3.

**Returns:** `tuple[Retrieved, ...]` — One Retrieved for each lookup. entries holds the kept entries, then the exceptions that limit them; exceptions says which limits which; walk_truncated says the budget stopped the walk.

**Errors:**
- `Failure` when Any port raises one (invalid input, a store that cannot be read, another embedding identity); it is passed on and no partial result is returned for any lookup.

**Preconditions:**
- settings has passed its checks.

**Postconditions:**
- For each lookup the order is: direct matches (s3's three sources merged by score_candidates), walk, competition filter, threshold, count limit (s3's apply_limits), exception pairing.
- With walk_depth 0 no walk read is made and the result of the direct matches, the filter and the pairing is what is returned.
- The walk adds at most candidates entries that were not direct matches, the highest scored; the others are dropped and not counted as cut.
- A loser of a competition takes no slot and is not counted as cut.
- The kept entries number at most max_results; the exceptions that limit them are added outside max_results and outside the threshold, once each, so a result can be longer than max_results by exceptions_added.
- An entry is returned once: an exception already kept is not added again, and it is still named in exceptions.
- The walk and the pairing read only edges and entries the asker may see.
- One GraphView serves all the lookups of the call. Neighbour reads are at most walk_depth plus two for a lookup (zero when the walk is off, plus one for the competition and exception edges of the candidates not yet read), phrase reads are two for a lookup with the walk on, and reads of entries by id are at most three: the walk's entries, the partners of competitions, the exceptions.

## 3. Data model changes

### 3.1 `core/common/relation_readings.py` — new

A new module that imports relations and nothing else. It holds Reading (INDEX, EXCEPTION, REFINEMENT, COMPETING, RELATED, HISTORY, NONE), End (SOURCE, TARGET), Relationship (reading, narrower) and read_relationship, so the model that writes edges (module 5) and the walk read a word the same way and in one place.

```
+ Reading, End, Relationship(reading, narrower), read_relationship(word)
```

**Call sites:**
- `src/agent_pfc/core/common/relations.py`
- `src/agent_pfc/core/common/relation_rules.py`
- `tests/test_architecture.py`

### 3.2 `RetrievalSettings` — field-add

Adds walk_depth (whole number 0 to MAX_WALK_DEPTH, default DEFAULT_WALK_DEPTH of 0, so the walk is off), hop_factor (above 0 up to 1, default 0.5) and walk_edge_budget (whole number of one or more, default 500). The defaults are provisional named constants: the requirement leaves their values to the quality story's accuracy tests, which compare depths from 0 up. s3 reused the class and added no walk field, so these are added to the same class here.

```
+ walk_depth: int = DEFAULT_WALK_DEPTH  (0)
+ hop_factor: float = DEFAULT_HOP_FACTOR  (0.5)
+ walk_edge_budget: int = DEFAULT_WALK_EDGE_BUDGET  (500)
+ MAX_WALK_DEPTH, DEFAULT_WALK_DEPTH, DEFAULT_HOP_FACTOR, DEFAULT_WALK_EDGE_BUDGET (module constants)
```

**Call sites:**
- `src/agent_pfc/core/common/settings.py`
- `src/agent_pfc/core/config/loader.py`
- `tests/test_config.py`
- `tests/test_settings.py`

### 3.3 `Retrieved` — field-add

Adds exceptions (tuple of ExceptionPair, default empty: the pairs of rule and exception among the returned entries), exceptions_added (whole number, default 0: how many entries at the end of entries were added only because they limit a kept entry) and walk_truncated (bool, default False). It is a result s3 owns (sc4); the old shape is read unchanged by a caller that does not use the fields.

```
+ exceptions: tuple[ExceptionPair, ...] = ()
+ exceptions_added: int = 0
+ walk_truncated: bool = False
```

**Call sites:**
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S003/LLD.md`
- `src/agent_pfc/core/retrieval/retrieved.py`

### 3.4 `Retrieved` — invariant-change

s3 states that no result holds more than max_results entries. It becomes: the entries before the last exceptions_added number at most max_results; the exceptions that limit them follow. The type checks that exceptions_added is not above the length of entries and that both ids of every pair are in entries; the count against max_results is held by Retrieval, as the limit is not a field of the type.

**Call sites:**
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S003/LLD.md`

### 3.5 `ExceptionPair, Competition, Preferred, Dropped, Reached, WalkResult` — new

Frozen values in core/retrieval, each checking itself in __post_init__ with Failure(invalid_input): ExceptionPair(rule, exception) of entry ids; Competition(first, second) with first the lesser id; Dropped(loser, kept) and Preferred(kept, dropped), the data the decision log of L16 will record; Reached(node, score) with a NodeRef of s2 and a finite score; WalkResult(reached, truncated). Competition is public because module 6 passes it with merged results.

```
+ ExceptionPair(rule: str, exception: str)
+ Competition(first: str, second: str)
+ Dropped(loser: str, kept: str); Preferred(kept: tuple[ScoredEntry, ...], dropped: tuple[Dropped, ...])
+ Reached(node: NodeRef, score: float); WalkResult(reached: tuple[Reached, ...], truncated: bool)
```

**Call sites:**
- `src/agent_pfc/core/retrieval/walk.py`
- `src/agent_pfc/core/retrieval/preference.py`
- `src/agent_pfc/core/retrieval/exceptions.py`
- `tests/test_architecture.py`

### 3.6 `Edge` — invariant-change

No field changes. This story fixes a direction for the word of a meaning edge, read from source to target: the source of specializes is the narrower end, so the source of an exception edge is the exception and its target the rule. The edge's endpoints, order, cardinality (many edges per node, unique by source, target and word) and ownership (derived from the entries' own records) stay as s2 states; edges written in s2's tests carry no such pair, so nothing is rewritten.

**Call sites:**
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- `src/agent_pfc/core/common/relations.py`

## 4. Interaction with shared contracts

| Contract | Role | How |
| :--- | :--- | :--- |
| `sc3` | consumes | Reads only GraphReader.neighbours, in batches through GraphView, and GraphReader.phrases to filter the phrases of one page of nearest phrases. No port is added or changed. The walk relies on neighbours leaving out an edge whose end the asker may not see, so a path never passes through a hidden entry, and on phrases leaving out a phrase that leads to no visible entry. |
| `sc4` | consumes | Composes with s3's Retrieval.retrieve: the three direct sources and score_candidates are unchanged, and the walk, the filter and the pairing are added between the merge and the limits and after them. Adds walk_depth, hop_factor and walk_edge_budget to RetrievalSettings (the HLD sketch calls the first two walkDepth and hopFactor) and the optional exceptions, exceptions_added and walk_truncated to Retrieved, with the changed length rule. These refine a contract s3 owns and are recorded for an HLD clean-up; no caller of s3 breaks because the fields have defaults. The walk is off by default, where the HLD sketch says its defaults are replaced by the quality story. |
| `sc1` | consumes | Reads entries by id through EntryLookup.entries(ids, eligibility), added to sc1 by the draft AMD-2 of the s3 run, to turn the entry ids the walk, the competitions and the exceptions name into visible active entries, in at most three reads of a call. The HLD lists s2, s3, s5, s6, s7, s8 and s9 as consumers of sc1 but not s4; a draft amendment is proposed in step s5. |

## 5. Error paths

**Error cases**

- **walk_depth, hop_factor or walk_edge_budget is outside its range in the settings file (a negative depth, a depth above the maximum, a factor of 0 or above 1, a budget below one, a boolean, or not a number)** (recoverable)
  - Detection: The checks in RetrievalSettings.__post_init__ run when the loader builds the settings, before any search; they test the type and the range of each field.
  - Response: A Failure of kind invalid_configuration that names the field (retrieval.walk_depth, retrieval.hop_factor or retrieval.walk_edge_budget) and never repeats the value; the loader adds the file name as it does for every other field.
  - User impact: The memory server does not start with the file as it is, and the message says which setting to correct.
- **A port raises during retrieve: a neighbour read, a phrase read, a nearest-phrase read or a read of entries by id fails or reports another embedding identity** (recoverable)
  - Detection: GraphView.neighbours, phrase_starts and EntryLookup.entries raise a Failure; Retrieval.retrieve does not catch it.
  - Response: The Failure is passed to the caller unchanged and no partial Retrieved is returned for any lookup of the call; the GraphView is dropped with the call.
  - User impact: The one search fails with the store's reason; the next search starts clean, because no state is kept between calls.
- **An edge holds a word that is not a whole number of 32 bits, so it cannot be read** (recoverable)
  - Detection: read_relationship calls read_word, which refuses it; walk_meaning, find_competitions and pair_exceptions call read_relationship for every edge they look at.
  - Response: Failure(invalid_input) is passed up and the search fails; the walk does not skip the edge, because a store that holds such a word is broken and a silent skip would hide it.
  - User impact: The search fails with a message that names the field; the index must be rebuilt from the entries.
- **An entry named by the walk, a competition or an exception is not returned by the batch read of entries, because it was retired, moved out of the asker's reach or removed between the neighbour read and the entry read** (recoverable)
  - Detection: The ids asked for in one EntryLookup.entries call are compared with the entries returned; an id with no entry is missing.
  - Response: The missing entry is dropped from the candidates and nothing is raised; it is not counted as cut, and an edge to it is not followed again in the call.
  - User impact: The search returns the entries still there, as a search without the walk would after the same change.
- **The edge budget is spent before the walk ends by itself** (recoverable)
  - Detection: walk_meaning counts the edges it looks at, node by node, and finds the count would pass walk_edge_budget.
  - Response: The hop in progress ends, no further hop runs, the entries already reached keep their scores, and the result carries truncated true, which Retrieval copies into Retrieved.walk_truncated. Nothing is raised.
  - User impact: A search in a dense graph returns what the budget allowed, and the caller can see that the walk stopped early, so the quality story can tune the budget; no search runs without end.
- **One read of neighbours returns far more edges than the budget, because a phrase indexes very many entries** (recoverable)
  - Detection: The budget is counted on edges looked at, not on edges read, so the count passes the budget while the read has already returned its edges.
  - Response: The extra edges are not looked at; the read itself is not bounded here because the port of s2 returns every edge at a node, and this is recorded as an open question.
  - User impact: Memory and time of that one read grow with the graph, but the walk's own work and the result stay bounded.
- **The graph reader reports that the index is not current, or a store with a different embedding identity is read** (recoverable)
  - Detection: GraphReader raises Failure(backend_failed) or the identity refusal of s6 on the first read.
  - Response: Passed on as in the port error above; with the walk off the pairing read is the first graph read and fails the same way.
  - User impact: The search fails until the index is rebuilt or the identity is repaired, as every graph read does.
- **A caller builds a Retrieved whose exceptions_added is above its number of entries, or whose pair names an id not among the entries** (recoverable)
  - Detection: Retrieved.__post_init__ checks the counts and the ids.
  - Response: Failure(invalid_input) naming the field; Retrieval itself never builds such a value.
  - User impact: A mistake in a caller is found at construction, not in a later read.

**Edge cases**

| Input | Expected |
| :--- | :--- |
| walk_depth is 0, the default | No phrase read and no walk read is made; the candidates are the direct matches of s3, the competition filter and the limits apply, and exceptions of the kept entries are still paired and returned, with one neighbour read for the candidates. |
| A start entry or phrase has a score of zero or below | It is not expanded and no path starts from it; a start entry stays in the result on its own score, and a phrase of that score is never a start because phrase_starts drops it. |
| The graph has a cycle, for example A overlaps B and B overlaps A, or an entry related to itself | A node is expanded again only when a path gives it a higher score; with a factor of at most 1 a cycle never does, so the walk ends, and an entry is never limited by itself. |
| hop_factor is exactly 1 | A path of any length scores the same as its start; the best path is then the shortest, and the walk is bounded by walk_depth, by candidates per hop and by the edge budget. |
| An entry is reached by two paths, one of one hop from a lower start and one of three hops from a higher start | It takes the greater of the two scores; the path of three hops counts only when walk_depth is at least three. |
| An entry is reached by the walk with a higher score than its own direct match | It takes the walk's score, so it can rank above its direct score; scope is not read. |
| A path would pass through an entry the asker may not see | The reader leaves out every edge that touches that entry, so the path does not exist and entries behind it are reached only by other paths; nothing about the hidden entry is returned or counted. |
| A replacement edge (history group) joins an old entry to its successor | It is not followed, so the walk never returns an entry because of what it replaced; a word that holds both the history and the meaning groups reads HISTORY and is not followed. |
| A word with unknown bits that also holds the meaning group | The walk follows it as a meaning edge; the unknown bits are not refused here, and the reading ignores them. |
| A start phrase that indexes entries s3 already returned | Each entry keeps the greater of its direct score and the phrase's similarity at no cost in hops, so nothing is counted twice and no entry appears twice. |
| The walk reaches more than candidates entries that were not direct matches | Only the candidates highest scored are added, the rest are dropped without counting them as cut, and a direct match is never dropped by this rule. |
| A rule has two exceptions and one of them is already among the kept entries | Both pairs are recorded in exceptions; the exception already kept is not added a second time and the other is added after the kept entries, outside max_results, so exceptions_added is one. |
| The exception is reached by the walk with a score below the threshold, or is cut by the count limit, while its rule is kept | It is returned with its rule anyway, in the exception position, and it is not counted in cut_by_count or cut_by_score. |
| The rule is cut by the limits while its exception is kept on its own score | The exception is returned as an ordinary entry; it is not paired, because its rule is not returned. |
| Two competing entries both match, one the asking user's own and the other later stated by another user | The asking user's own entry is kept and the other is dropped, whatever the dates; the dropped one takes no slot and appears in dropped. |
| Two competing entries, neither the asker's own, stated at different times | The one whose sources hold the latest spoken_at is kept; equal times keep the entry with the least id, so the result never depends on the order of the matches. |
| The asker is unknown (Eligibility.user is None) | No entry is the asker's own, so the latest spoken_at decides; a personal entry is not visible to such an asker in any case. |
| The asker's user id differs from a source's only in case | UserId equality ignores case, so the entry is the asker's own; no id is hashed or guessed. |
| Only the losing entry of a competition matches the query | The partner is read by id, added with the loser's score, and then kept in its place; if the partner is not visible to the asker it is not found, and the loser is kept, because no preferred entry can be returned. |
| A chain of competing entries, A with B and B with C, where A and C are not linked | The three form one group and one entry is kept, the preferred of the three; this is a simplification recorded as an open question. |
| An entry is both the narrower end of an exception edge and a plain match | It is returned on its own score as an ordinary entry; being an exception is shown only through the pair. |
| A very popular phrase reached by the walk that indexes many entries | Its edges are read in the one batch and looked at only up to the edge budget; the entries reached compete as candidates and the walk adds at most candidates of them. |
| Lookups for several phrases of one query | Each lookup gets its own walk, filter, budget and result; the GraphView is shared by the lookups of the call, so a node read for one lookup is not read again for another. |
| A store that has not been written to yet | The graph reads give no edges, nothing is walked or paired, and the result is s3's result. |

**Invariants to preserve**

- Reads return global entries and the caller's own project, module and personal entries, and scope does not affect ranking: the preference between competing entries never uses the scope of an entry. [[c1]]
- The search index only indexes entries and can be rebuilt from them; the walk and the pairing change nothing in the store. [[c4]]
- Backend libraries stay in their backend package and core logic does no I/O: the walk, the filter and the pairing import no storage library and reach the store only through the ports. [[c10]]

## 6. Test strategy

**Test framework:** `pytest, with mypy for types, as the project already runs; test files named test_*.py under tests/, shared builders and fakes in plain modules beside them (project_builders.py, fake_embedder.py, protocol_checks.py), and the store contract module run against both stores through one fixture`

**Test levels**

- **unit** — Prove each pure rule alone with small hand-built inputs: the reading of a word, the best-path walk over a fake graph, the pairing of exceptions, the preferred-only filter and the settings checks.
  - Subjects: `tests/test_relation_readings.py: read_relationship for every group and type combination, the history group winning, specializes with negates and generalizes with negates (the narrower end), specializes with generalizes, negates alone, same with negates as COMPETING, unknown bits, a word out of range`, `tests/test_walk.py: walk_meaning with one hop, several hops, the best of two paths, a higher walk score than the direct score, a cycle, hop_factor 1, walk_depth 0 with no read, a history edge not followed, an index edge followed only from a phrase and never from an entry to its phrases, candidates nodes per hop, a start of score zero or below not expanded, the number of reads (at most walk_depth plus one)`, `tests/test_walk.py: the edge budget stops the walk at the hop in progress, sets truncated, keeps the scores already reached, and gives the same entries for the same inputs whatever the order the reader returns nodes in`, `tests/test_walk.py: phrase_starts reads exactly one page of nearest phrases and one phrases read, drops a phrase of similarity zero or below and a phrase the graph does not return, and makes no read when asked with the walk off by its caller`, `tests/test_exceptions.py: find_competitions and pair_exceptions: direction of the narrower end, a rule not kept, an exception that is itself kept, a kept entry that is an exception whose rule is not kept, order of the pairs, once each`, `tests/test_preference.py: filter_preferred: own entry first, case-insensitive user match, latest spoken_at, least id, a chain of three, an entry not in the list, no asker, independence of the order of the inputs, the score and place the kept entry takes, and that scope is never read`, `tests/test_settings.py: RetrievalSettings defaults come from the named constants and the depth is 0, the ranges of walk_depth, hop_factor and walk_edge_budget, a boolean is refused, the message names the field and not the value`, `tests/test_graph_view.py: GraphView reads a node once, makes one reader call for the nodes not yet read, none when all were read, and counts reads`, `tests/test_retrieved.py: Retrieved checks exceptions_added against the entries and the ids of the pairs against the entries, and keeps its old shape when the new fields are omitted`
  - Fixtures: `tests/fake_graph.py: a fake GraphReader built from a list of edges that counts its calls, applies an eligibility and can return edges in a chosen order`, `entry builders in tests/project_builders.py with sources of chosen users and times`
- **integration** — Run Retrieval.retrieve with the fake search, graph and entries ports to prove the order of the steps, the numbers it reports and the cost bounds.
  - Subjects: `tests/test_retrieval.py: with the default settings (walk off) retrieve returns what s3 returns plus the filter and the pairing, and makes no phrase read and no walk read`, `tests/test_retrieval.py: with a depth set, a direct match, its meaning neighbour and a neighbour of the neighbour come back with the scores of the best path, and the depth stops the walk`, `tests/test_retrieval.py: the walk adds at most candidates entries that were not direct matches and does not count the rest as cut`, `tests/test_retrieval.py: a rule kept with its exception outside max_results and the threshold, the pair named in exceptions and exceptions_added counting it`, `tests/test_retrieval.py: competing entries cut before the limits, so the loser takes no slot and is not counted as cut; only the loser matching, so the preferred entry is returned in its place`, `tests/test_retrieval.py: a path through an entry the asker may not see, and an entry removed between the neighbour read and the entry read`, `tests/test_retrieval.py: several lookups sharing one GraphView, with the reads counted against the bounds of the contract (at most walk_depth plus two neighbour reads, two phrase reads and three entry reads for a lookup)`, `tests/test_retrieval.py: a failing port, so that nothing partial is returned for any lookup`, `tests/test_retrieval.py: walk_truncated is copied from the walk`
  - Fixtures: `tests/fake_search.py from s3, extended with edges and phrases`, `an in-memory EntryLookup with eligibility`
- **contract** — Hold the in-memory and LanceDB stores to the same reads the walk relies on, with the shared contract test of s1.
  - Subjects: `tests/test_store_contract.py, graph section: neighbours returns the meaning edges of an entry and a phrase in both directions and leaves out an edge that touches an entry the asker may not see`, `the word of an edge comes back unchanged, so that read_relationship reads what was written`, `an exception edge written with the exception as source reads back with the same ends`, `phrases returns a phrase only when it leads to an entry the asker may see, which phrase_starts relies on`
  - Fixtures: `tests/test_store_contract.py from s1 and the LanceDB store opened in a temporary directory`
- **unit** — Keep the architecture rules and the pinned sets that this story touches.
  - Subjects: `tests/test_architecture.py: core/retrieval and core/common/relation_readings import no storage library and only the modules they may, and no thread or clock`, `tests/test_config.py: the names and defaults of the [retrieval] fields, with the three new fields and their refusals`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_walk.py::test_walk_scores_entries_by_best_path_and_factor`, `tests/test_walk.py::test_walk_stops_at_the_depth`, `tests/test_walk.py::test_walk_does_not_follow_a_replacement`, `tests/test_walk.py::test_walk_makes_at_most_depth_plus_one_reads`, `tests/test_walk.py::test_the_edge_budget_stops_the_walk_and_sets_truncated`, `tests/test_retrieval.py::test_retrieve_returns_entries_reached_by_the_walk` |
| `ac2` | `tests/test_exceptions.py::test_exception_is_paired_with_the_rule_it_limits`, `tests/test_exceptions.py::test_exception_end_follows_the_direction_of_the_word`, `tests/test_retrieval.py::test_retrieve_returns_the_exception_outside_the_limits`, `tests/test_relation_readings.py::test_specializes_with_negates_reads_as_an_exception` |
| `ac3` | `tests/test_preference.py::test_filter_keeps_the_asking_users_own_entry`, `tests/test_preference.py::test_filter_keeps_the_latest_stated`, `tests/test_preference.py::test_filter_does_not_depend_on_the_order`, `tests/test_retrieval.py::test_competing_entry_takes_no_slot_and_the_preferred_is_returned_when_only_the_loser_matches` |
| `ac4` | `tests/test_settings.py::test_walk_settings_default_to_the_named_constants_and_the_walk_is_off`, `tests/test_config.py::test_retrieval_walk_settings_are_read_from_the_file`, `tests/test_config.py::test_retrieval_walk_settings_are_refused_out_of_range`, `tests/test_retrieval.py::test_with_default_settings_no_walk_read_is_made`, `tests/test_walk.py::test_walk_uses_only_the_settings_it_is_given` |

## 7. Alternatives considered

### 7.1 a1: Pure walk, pairing and filter over the existing ports; walk off by default and bounded per call — **CHOSEN**

core/retrieval gains a walk, an exception pairing and a preferred-only filter that read through GraphReader and EntryLookup, with walk depth 0 by default and a per-call edge budget.

A pure module core/common/relation_readings.py reads a relationship word into a reading and a narrower end. core/retrieval gains four pure steps run inside Retrieval.retrieve after s3's merge of the direct matches and before the limits: walk_meaning, which starts from the direct entries (scored by s3) and from the phrases of one page of EntrySearch.nearest_phrases that GraphReader.phrases returns, makes one batched neighbours read per hop over meaning edges only, scores each node by its best path (parent score times hop_factor), does not expand a node whose score is zero or below, expands at most candidates nodes per hop, stops at walk_depth or when the per-call edge budget is spent, and turns the phrases it reached into entries through their index edges; filter_preferred, which keeps one entry of each group of competing entries (the asking user's own, then the latest spoken_at, then the least id); and pair_exceptions, which adds the entries that limit the kept ones outside the count limit and the threshold. A GraphView caches reads for the call. RetrievalSettings gains walk_depth (default 0, walk off), hop_factor (default 0.5) and walk_edge_budget (default 500); Retrieved gains exceptions and walk_truncated. The quality story changes the defaults, or a user sets them, with no change of logic. s3's flow is not changed: the phrase starts are read by s4's own function from the same ports.

### 7.2 a2: Walk from direct entries only, no phrase starts

The walk starts only from the entries s3 returned and follows entry-to-entry meaning edges.

The smallest walk: starts are the ranked entries of s3, and a hop follows only edges whose two ends are entries and that read as meaning. Phrase nodes are never starts and never walked, so no extra read of nearest phrases is needed and the walk needs nothing from the phrase search. The exception pairing and the preferred-only filter are as in a1, and the settings are the same.

**Rejected because:** Partial on ac1 and sc3: starting only from entries leaves out phrase nodes, so the phrase-to-phrase meaning edges that s2 stores are never used and an entry related to the query only through a related phrase is never reached.

### 7.3 a3: Exceptions take result slots like any entry

As a1, but a paired exception is only scored and competes for the count limit.

The walk and the filter are as in a1. An exception that limits an entry is not added outside the limits: it is scored with the rule's score times the factor and ranked with every other entry, so the count limit and the threshold can cut it. Retrieved gets no exceptions field and s3's rule that no list is longer than max_results holds.

**Rejected because:** Violates ac2: a paired exception that competes for a result slot can be cut by the count limit or the threshold, so a rule can come back without its exception.

### 7.4 a4: The walk runs inside the store as a port

A new store method walks the edges in the backend and returns the entries reached with their scores.

EntrySearch gains a walk method taking the start nodes, depth and factor, and each store repeats the hop reads and the best-path scoring inside itself. core/retrieval keeps only the pairing, the filter and the limits.

**Rejected because:** Violates k11 and is partial on sc3 and sc4: the scoring rule would be written twice, in the in-memory store and in the LanceDB store, and a port owned by s2 and s3 would be reopened.

## 8. References

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-service-and-storage`
- **[[c3]]** `doc` `docs/REQUIREMENTS.md#5-querying`
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c7]]** `code` `src/agent_pfc/core/common/users.py`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c13]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S003/LLD.md`
- **[[c14]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- **[[c15]]** `code` `src/agent_pfc/core/common/relations.py`
- **[[c16]]** `code` `src/agent_pfc/core/common/settings.py`
- **[[c17]]** `code` `src/agent_pfc/core/common/entries.py`

## 9. Open questions

- HLD amendments. Step s5 of this run proposes storyBoundary.addConsumer of sc1 for s4, because s4 reads entries by id through EntryLookup.entries (added to sc1 by the draft AMD-2). It is a draft until the user decides. The HLD sc4 sketch also needs a clean-up: it names walkDepth and hopFactor, lists no walk budget, and says a walk of depth d costs d reads, where this LLD states at most d plus two neighbour reads for a lookup. This LLD refines sc4, which s3 owns: three settings fields and three Retrieved fields are added, and the rule that no result is longer than max_results is changed so that a rule's exceptions come back outside it.
- Walk defaults. The walk is off by default (DEFAULT_WALK_DEPTH is 0), as the HLD says, so with defaults a search gets only s3's matches, the preferred-only filter and the exception pairing; ac4 says the defaults apply when the walk runs, and the quality story chooses the depth to switch on. DEFAULT_HOP_FACTOR (0.5) and DEFAULT_WALK_EDGE_BUDGET (500) are provisional named constants in settings.py, replaced by the quality story without a change of logic. MAX_WALK_DEPTH is 5.
- The exact-name bonus of s3 (2) is part of an entry's start score, so a walk from an entry that matched by exact name gives its neighbours scores above the cosine scale. This is intended here, since naming a thing is the strongest match, and the quality story should test it.
- The edge budget bounds what the walk looks at, not what one neighbour read returns: the port of s2 returns every edge at a node, so a very popular phrase makes one read large. Bounding the read needs a limit argument on GraphReader.neighbours, a change to a port s2 owns that is not designed here.
- A chain of competing entries (A with B, B with C) is treated as one group of which one entry is kept. Whether a chain should be resolved pairwise instead, and how an exception that is also the loser of a competition should be handled, is not settled by L14; the quality story's tests may show which is right.
- 'Latest' in L14 is read as the greatest spoken_at of an entry's sources. L15, which says the same and adds that a repeated statement updates a last-said date, is Proposed, so no last-said date is modelled; if L15 is agreed, the preference reads that date instead.
- The walk follows an index edge only from a phrase to the entries it indexes, never from an entry to its phrases, because a shared phrase would otherwise give every entry that uses it the score of a match. Whether walking from an entry through its own phrases helps recall is for the quality story to measure.
- Where the dropped entries of a competition (Preferred.dropped) are recorded for the decision log of L16 is not designed here: this story returns the data and names no writer of the log.
- This story reads a second page of nearest phrases for the walk (one page, no paging), independent of s3's phrase path, which pages up to five pages. If s3's phrase matches were handed on instead, the extra read would go, but s3's flow would have to change; the build may merge the two reads if s3 is built first.
- Retrieval.retrieve is s3's class: s4 adds steps to it. If s3 is built first its build needs a follow-up edit for the walk, the filter and the pairing; the order of the rollout phases (s3 in phase C, s4 in phase D) makes that the expected path.
- Proving that every read of the walk goes through the visibility rule belongs to s5; this LLD relies on neighbours, phrases and entries leaving out what the asker may not see, and its contract tests only check that the reads the walk uses behave so.
- Audit notes from step s8, graded partial: cd1 and dm1 because the new function names and new files are introduced by this story and cannot be in an earlier analysis, ep3 because the invariants cite requirement and convention anchors and no s4 code exists, and sbdry3 because the settings and Retrieved fields and the read count refine the HLD sketch of sc4.

## Citations

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-service-and-storage`
- **[[c3]]** `doc` `docs/REQUIREMENTS.md#5-querying`
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c7]]** `code` `src/agent_pfc/core/common/users.py`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c13]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S003/LLD.md`
- **[[c14]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- **[[c15]]** `code` `src/agent_pfc/core/common/relations.py`
- **[[c16]]** `code` `src/agent_pfc/core/common/settings.py`
- **[[c17]]** `code` `src/agent_pfc/core/common/entries.py`
