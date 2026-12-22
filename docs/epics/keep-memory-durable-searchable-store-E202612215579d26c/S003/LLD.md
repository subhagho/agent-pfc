<!-- insrc:artifact LLD-5579d26c8d62e65f-s3 -->

# LLD: STORY-5579d26c8d62e65f-s3 — Find entries by meaning and by name

## Summary

**Epic:** `keep-memory-durable-searchable-store`
**HLD base run:** `wf-1797861148076-xr2ig4`
**HLD effective hash:** `1f56ef3cc616...`
**Tracker:** [subhagho/agent-pfc#44](https://github.com/subhagho/agent-pfc/issues/44)

This story lets an agent ask the store about a phrase and get a short ranked list of entries, with a count of how many matches the limits cut. Entries are found three ways: by the closeness of their text, through the phrases that lead to them, and by the official names that come with the phrase, spelled loosely; an exact name ranks first. The store only fetches candidates through narrow reads, and one pure merge and one pure limit rule, shared by both stores, order and cut them, so scope never changes the order. The duplicate check that module 5 sends keeps its Matches result and EntryStore.similar, which gains an eligibility and is built from the same reads.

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
**Owns:** `sc4` (Retrieval settings and ranked result)
**Consumes:** `sc1` (Entry write contract), `sc2` (Store mode and visibility rule), `sc3` (Phrase graph contract)

**Adjacent scope (owned by other stories — do NOT implement here):**
- `s1`: The new backend package core/store_lancedb with its entries and history tables, the checkpoint and project tables, atomic application of a change and the single-writer precondition. The safe-name encoding of user ids and the SQL-free filter construction used by every query. The embedding identity pin. The in-memory implementation and the shared contract test that both implementations run. Also the architecture-table rows for core/store_lancedb, core/retrieval and core/maintenance, and the lancedb and Arrow dependencies. Because this is the XL story, the LLD should split its work into the reopened definitions, the backend skeleton and the contract test, without changing the Epic's graph. — owns `sc1`, `sc2`
- `s2`: The phrases and edges tables, keying of phrases by normalized text, storing an entry's phrases and links in the same atomic change as the entry, the rebuild from stored entries, and the way the edge table leaves room for a provenance table later. — owns `sc3`
- `s4`: In core/retrieval: the walk over meaning edges with best-path score, per-hop factor and depth, the return of an exception with the rule it limits, and the preferred-only filter for competing entries (asking user's own entry first, then the latest stated). The filter is a pure function that module 6 also calls on merged results. Defaults for depth and factor are settings values, replaced after the quality story.
- `s5`: Proving every read goes through the visibility rule, including reads through shared phrase edges, the case-insensitive treatment of user ids, and the refusal of personal entries by a store whose mode does not accept them.
- `s6`: Refusal of vectors of another embedding identity on write and on search, and the replace-all step with its all-or-nothing behaviour. — owns `sc6`
- `s7`: The pure maintenance rules in core/maintenance, the move of retired entries to history without vectors and phrase links, purging, removal of old table versions, and the scheduled call to compact through the indexer thread. — owns `sc5`
- `s8`: Deleting a project's entries, history and search data in the order the maintenance rules set, removing phrases left without entries, leaving global entries and other projects untouched, and completing after a failure.
- `s9`: Opening the store for each mode from settings, the written statement of what is built first and what each later mode needs, and a check against the ports that the sync, server and quality work can be added without a change to the stored shape.

## 2. Contract details

**Surface level:** internal-shared

### 2.1 `Retrieval.retrieve`

```typescript
def retrieve(self, lookups: Sequence[Lookup], eligibility: Eligibility, settings: RetrievalSettings, kind: EntryKind | None = None) -> tuple[Retrieved, ...]
```

**Parameters:**
- `lookups: Sequence[Lookup]` — One lookup for each phrase: its vector and the official names that apply to it.
- `eligibility: Eligibility` — Whose view this is; every read goes through it.
- `settings: RetrievalSettings` — The fetch limit (candidates), the result limit (max_results) and the optional score threshold (min_score).
- `kind: EntryKind | None` _(optional)_ — Only entries of this kind when given.

**Returns:** `tuple[Retrieved, ...]` — One Retrieved for each lookup, in order: the ranked entries that passed the limits, and how many matches the threshold and the count limit cut.

**Errors:**
- `Failure(invalid_input)` when settings is not a RetrievalSettings, a lookup is not a Lookup, or a name of a lookup has no letter or digit left after normalizing; nothing is read
- `Failure(backend_failed)` when A port cannot read its table, or a source returns more than the fetch limit

**Preconditions:**
- The Retrieval was built with an EntrySearch, a GraphReader and an EntryLookup of one store

**Postconditions:**
- Scores are cosine similarities of unit vectors, plus the exact-name bonus, and are comparable across all lookups of one call
- Entries are ordered by score from high to low with the entry id breaking ties, and the order never depends on scope
- No retired entry and no entry the eligibility does not include is returned
- Each source is asked for at most settings.candidates matches, and no result holds more than settings.max_results entries
- With min_score None no entry is cut by score
- The store takes no recorder; the caller records the counts from the results

### 2.2 `EntrySearch.nearest_entries`

```typescript
def nearest_entries(self, eligibility: Eligibility, vector: StoredVector, kind: EntryKind | None, limit: int, scope: ScopeKey | None = None) -> tuple[ScoredEntry, ...]
```

**Parameters:**
- `eligibility: Eligibility` — Whose view this is.
- `vector: StoredVector` — The vector of the phrase.
- `kind: EntryKind | None` — Only entries of this kind when given.
- `limit: int` — At most this many entries.
- `scope: ScopeKey | None` _(optional)_ — When given, only entries whose scope key equals it; the eligibility must include it. Used by similar.

**Returns:** `tuple[ScoredEntry, ...]` — The active, included entries whose vectors are nearest, best first, each scored with its cosine similarity.

**Errors:**
- `Failure(invalid_input)` when limit is below one, or scope is given and the eligibility does not include it
- `Failure(backend_failed)` when The entries table cannot be read

**Postconditions:**
- Reads the table at its last committed version
- Filters on status, visibility and scope inside the query before it takes the nearest, so other entries cannot take a place and a scope narrowing cannot starve the list

### 2.3 `EntrySearch.nearest_phrases`

```typescript
def nearest_phrases(self, vector: StoredVector, limit: int, offset: int) -> tuple[PhraseMatch, ...]
```

**Parameters:**
- `vector: StoredVector` — The vector of the phrase.
- `limit: int` — At most this many phrases.
- `offset: int` — How many of the nearest to skip, so a caller can ask for the next page.

**Returns:** `tuple[PhraseMatch, ...]` — The stored phrases nearest to the vector, best first, each with its key and cosine similarity; fewer than limit when the table has no more.

**Errors:**
- `Failure(invalid_input)` when limit is below one or offset is below zero
- `Failure(backend_failed)` when The phrases table cannot be read

**Postconditions:**
- Applies no scope and names no entry, so its keys are not a result: a caller must pass them through GraphReader.phrases(keys, eligibility), and only phrases that come back from it may be followed

### 2.4 `EntrySearch.entries_named`

```typescript
def entries_named(self, eligibility: Eligibility, vector: StoredVector, names: Sequence[str], kind: EntryKind | None, limit: int, scope: ScopeKey | None = None) -> tuple[ScoredEntry, ...]
```

**Parameters:**
- `eligibility: Eligibility` — Whose view this is.
- `vector: StoredVector` — The vector of the phrase, used only to score the entries found.
- `names: Sequence[str]` — The official names that apply to the phrase.
- `kind: EntryKind | None` — Only entries of this kind when given.
- `limit: int` — At most this many entries.
- `scope: ScopeKey | None` _(optional)_ — When given, only entries whose scope key equals it; the eligibility must include it.

**Returns:** `tuple[ScoredEntry, ...]` — Active, included entries that carry one of the names, spelled exactly or loosely, each scored with its cosine similarity to the vector; entries with an exact name key come first, then the loose ones, each group by similarity.

**Errors:**
- `Failure(invalid_input)` when limit is below one, a name has no letter or digit left after normalizing, or scope is given and the eligibility does not include it
- `Failure(backend_failed)` when The entries table or its keyword index cannot be read

**Postconditions:**
- Matches only tagged names, never entry text
- Returns an empty tuple when no name is given or none matches
- The same status, visibility and scope filters as nearest_entries

### 2.5 `EntryLookup.entries`

```typescript
def entries(self, ids: Sequence[str], eligibility: Eligibility) -> tuple[Entry, ...]
```

**Parameters:**
- `ids: Sequence[str]` — Entry ids, the same text as Entry.id (there is no separate id type), such as those at the ends of index edges.
- `eligibility: Eligibility` — Whose view this is.

**Returns:** `tuple[Entry, ...]` — The active entries among the ids that the eligibility includes, in the order asked, each once; an unknown, retired or excluded id is left out.

**Errors:**
- `Failure(invalid_input)` when an id fails the identifier check of Entry.id
- `Failure(backend_failed)` when The entries table cannot be read

**Postconditions:**
- A batch form of EntryLookup.entry with the same rules, read once, and unlike active_entries it takes ids and returns active entries only

### 2.6 `EntryStore.similar`

```typescript
def similar(self, eligibility: Eligibility, scope: ScopeKey, lookup: Lookup, fetch_limit: int) -> Matches
```

**Parameters:**
- `eligibility: Eligibility` — Whose view this is; it must include scope.
- `scope: ScopeKey` — The one scope to look in; entries of any other scope are not returned.
- `lookup: Lookup` — The vector and official names of the new entry.
- `fetch_limit: int` — The most entries in each list.

**Returns:** `Matches` — by_text holds the entries of exactly this scope found by vector and by name, merged and ranked; by_terms holds those reached through phrases; each is at most fetch_limit long and holds an entry once, and an entry may be in both.

**Errors:**
- `Failure(invalid_input)` when fetch_limit is below one, a name of the lookup has no letter or digit left, or the eligibility does not include the scope
- `Failure(backend_failed)` when A table cannot be read

**Postconditions:**
- Each store implements it by calling similar_matches with its own EntrySearch, GraphReader and EntryLookup, so the rule is written once
- Matches is unchanged, so DuplicateCheckResponse in the wire contract is unchanged
- Applies no threshold and returns no retired entry

### 2.7 `similar_matches`

```typescript
def similar_matches(search: EntrySearch, graph: GraphReader, lookup_port: EntryLookup, eligibility: Eligibility, scope: ScopeKey, lookup: Lookup, fetch_limit: int) -> Matches
```

**Parameters:**
- `search: EntrySearch` — The store's search reads.
- `graph: GraphReader` — The store's phrase graph reads (s2).
- `lookup_port: EntryLookup` — The store's entry reads.
- `eligibility: Eligibility` — Whose view this is.
- `scope: ScopeKey` — The one scope to look in.
- `lookup: Lookup` — Vector and names.
- `fetch_limit: int` — The most entries in each list.

**Returns:** `Matches` — The two lists of EntryStore.similar.

**Errors:**
- `Failure(invalid_input)` when as EntryStore.similar
- `Failure(backend_failed)` when a port fails; passed through

**Postconditions:**
- Lives in core/common beside the ports it drives and imports no storage library and no core/retrieval
- by_text is score_candidates over nearest_entries and entries_named, both with the scope given; by_terms is collect_by_phrases with the scope given

### 2.8 `collect_by_phrases`

```typescript
def collect_by_phrases(search: EntrySearch, graph: GraphReader, lookup_port: EntryLookup, eligibility: Eligibility, vector: StoredVector, kind: EntryKind | None, limit: int, scope: ScopeKey | None = None) -> tuple[ScoredEntry, ...]
```

**Parameters:**
- `search: EntrySearch` — For nearest_phrases.
- `graph: GraphReader` — For phrases and neighbours, the only way a phrase key may be followed.
- `lookup_port: EntryLookup` — For entries.
- `eligibility: Eligibility` — Whose view this is.
- `vector: StoredVector` — The vector of the phrase.
- `kind: EntryKind | None` — Only entries of this kind.
- `limit: int` — At most this many entries; also the page size.
- `scope: ScopeKey | None` _(optional)_ — When given, entries of other scopes are dropped.

**Returns:** `tuple[ScoredEntry, ...]` — Entries reached through phrases, best first, each scored with the best similarity of the phrases that lead to it.

**Errors:**
- `Failure(backend_failed)` when a port fails; passed through

**Postconditions:**
- Reads a page of nearest phrases, keeps those GraphReader.phrases returns, reads their index-group edges (read_word) with neighbours, and turns the entry ids into entries with EntryLookup.entries; it asks for the next page while it holds fewer than limit entries, the page was full and the last similarity is above zero, up to a fixed bound of 5 pages for each lookup
- A phrase whose similarity is zero or below is not followed, so no entry is reached through it
- The bound is per lookup, so one lookup cannot use the reads of another; a call of n lookups makes at most 15 reads per lookup for phrases and never more than 15 times n in all

### 2.9 `normalize_name`

```typescript
def normalize_name(text: str) -> str
```

**Parameters:**
- `text: str` — An official name as written, in any spelling.

**Returns:** `str` — The key of the name: NFKC form, case-folded, with everything that is not a letter or a digit removed, so PostgreSQL, Postgre SQL and postgre-sql give one key and a version stays in the key.

**Errors:**
- `Failure(invalid_input)` when The text is not text, or nothing is left after normalizing

**Postconditions:**
- Idempotent and pure; the stores (to derive the name columns) and the retrieval package use this one rule
- Lives in core/common/names.py with the exact-name bonus constant

### 2.10 `score_candidates`

```typescript
def score_candidates(lookup: Lookup, by_vector: Sequence[ScoredEntry], by_name: Sequence[ScoredEntry], by_phrase: Sequence[ScoredEntry]) -> Ranked
```

**Parameters:**
- `lookup: Lookup` — Its names decide which name matches are exact.
- `by_vector: Sequence[ScoredEntry]` — Entries found by the closeness of their text.
- `by_name: Sequence[ScoredEntry]` — Entries found by name, scored with their similarity.
- `by_phrase: Sequence[ScoredEntry]` — Entries reached through phrases, scored with the best phrase similarity.

**Returns:** `Ranked` — The merged entries, each once with its best score, ordered by score and then id.

**Postconditions:**
- An entry whose normalized official names include a normalized name of the lookup scores its similarity plus the exact-name bonus of 2; every other entry scores its best similarity, so an exact name scores at least one and outranks every entry without one, since a cosine similarity is at most one
- Pure: reads and writes nothing and takes no scope
- Lives in core/common/ranking.py so that similar_matches and core/retrieval share it

### 2.11 `apply_limits`

```typescript
def apply_limits(ranked: Ranked, settings: RetrievalSettings) -> Retrieved
```

**Parameters:**
- `ranked: Ranked` — The merged, ordered entries of one phrase.
- `settings: RetrievalSettings` — The result limit and the optional threshold.

**Returns:** `Retrieved` — The entries kept; cut_by_score counts those with a score below min_score; cut_by_count counts those beyond max_results among the rest.

**Postconditions:**
- The threshold is applied before the count limit; an entry whose score equals min_score is kept
- At most max_results entries are returned, cut_by_score plus cut_by_count plus the entries returned equals the merged length, and entries never fetched are not counted
- Pure; lives in core/retrieval

### 2.12 `Retrieved`

```typescript
@dataclass(frozen=True, kw_only=True) class Retrieved: entries: tuple[ScoredEntry, ...]; cut_by_count: int; cut_by_score: int
```

**Parameters:**
- `entries: tuple[ScoredEntry, ...]` — The ranked entries that passed the limits.
- `cut_by_count: int` — How many matches the count limit removed.
- `cut_by_score: int` — How many matches the score threshold removed.

**Returns:** `Retrieved` — A result whose entries hold an entry once and whose counts are whole numbers of zero or more.

**Errors:**
- `Failure(invalid_input)` when entries is not a tuple of ScoredEntry or repeats an entry, or a count is not a whole number of zero or more

**Postconditions:**
- Checks itself in __post_init__ and raises Failure(invalid_input); a loader that builds it from settings wraps the failure
- The result limit is not a field of Retrieved, so its length is held by apply_limits and not by the type

## 3. Data model changes

### 3.1 `EntrySearch` — new

A new protocol in core/common/storage.py beside EntryLookup, with nearest_entries, nearest_phrases and entries_named. It replaces EntryStore.search, which no code calls; Matches, Lookup, ScoredEntry and EntryStore.similar stay. It names no product.

```
+ class EntrySearch(Protocol): nearest_entries, nearest_phrases, entries_named
- EntryStore.search
```

**Call sites:**
- `src/agent_pfc/core/common/storage.py`
- `tests/protocol_checks.py`
- `tests/test_storage_interfaces.py`

### 3.2 `EntryStore` — field-modify

EntryStore inherits EntrySearch; search is removed; similar takes an Eligibility first and returns the unchanged Matches; the contract in contract_query.py (DuplicateCheckResponse) is untouched.

```
~ EntryStore(EntryWriter, EntryLookup, EntrySearch, Protocol)
- search(eligibility, lookups, kind, fetch_limit)
~ similar(eligibility, scope, lookup, fetch_limit) -> Matches
```

**Call sites:**
- `src/agent_pfc/core/common/storage.py`
- `src/agent_pfc/core/common/contract_query.py`
- `tests/test_storage_interfaces.py`

### 3.3 `EntryLookup` — field-add

Gains the batch read entries(ids, eligibility), a method added to the protocol s1 defines; every store implements it with the rules of entry().

```
~ EntryLookup: + entries(ids, eligibility) -> tuple[Entry, ...]
```

**Call sites:**
- `src/agent_pfc/core/common/storage.py`
- `tests/protocol_checks.py`

### 3.4 `PhraseMatch, Retrieved and Ranked` — new

PhraseMatch (key, similarity) is a new value type in core/common/storage.py; Ranked (entries) is in core/common/ranking.py; Retrieved (entries, cut_by_count, cut_by_score) is in core/retrieval. Each checks itself in __post_init__ and raises Failure(invalid_input). Ranked has no trimmed count: each source is limited at its read and Retrieval refuses a source that returns more than the fetch limit.

```
+ PhraseMatch(key: str, similarity: float)
+ Retrieved(entries: tuple[ScoredEntry, ...], cut_by_count: int, cut_by_score: int)
+ Ranked(entries: tuple[ScoredEntry, ...])
```

**Call sites:**
- `src/agent_pfc/core/common/storage.py`
- `src/agent_pfc/core/common/ranking.py`
- `src/agent_pfc/core/retrieval/retrieved.py`

### 3.5 `core/common names, ranking and phrase path modules` — new

names.py holds normalize_name, the pure derivations of the two name columns from an entry, and the exact-name bonus constant (2.0); ranking.py holds Ranked and score_candidates; search_paths.py holds collect_by_phrases, the page bound constant (5) and similar_matches. All three import only core/common and core/utils and no storage library. core/retrieval holds Retrieved, apply_limits and Retrieval, and imports these. This puts the merge rule in core/common, not core/retrieval as the HLD wording has it, so that EntryStore.similar and Retrieval.retrieve share it; the departure is recorded.

```
+ core/common/names.py, core/common/ranking.py, core/common/search_paths.py
+ core/retrieval/retrieved.py, core/retrieval/limits.py, core/retrieval/retrieval.py
```

**Call sites:**
- `src/agent_pfc/core/common/names.py`
- `src/agent_pfc/core/common/ranking.py`
- `src/agent_pfc/core/common/search_paths.py`
- `src/agent_pfc/core/retrieval/retrieval.py`
- `tests/test_architecture.py`

### 3.6 `entries table, name columns` — field-add

The entries table gains names_text, the official names of the entry lower-cased and joined by spaces, with a full-text index (ngram tokenizer of lengths 3 to 4, lower case, ascii folding), and name_keys, the normalized name keys wrapped by bars so that a LIKE filter finds a whole key; keys hold only letters and digits, so no wildcard character can reach a filter. Both are derived from the entry by the pure functions in names.py, so they can be derived again from entry_json, and they are written in the same merge as the entry.

```
entries: + names_text string (full-text indexed), + name_keys string ('|key|key|')
```

**Call sites:**
- `src/agent_pfc/core/common/names.py`
- `src/agent_pfc/core/common/storage.py`

## 4. Interaction with shared contracts

| Contract | Role | How |
| :--- | :--- | :--- |
| `sc4` | implements | s3 defines Retrieval.retrieve and Retrieved as the sketch has them, with the optional kind argument added. It reuses the RetrievalSettings that exists (candidates is the fetch limit, max_results the result limit, min_score the threshold) and adds no fetchLimit, resultLimit or scoreThreshold. walkDepth and hopFactor are not added: their default is depth 0 (walk off), the code of s4 adds them to the same class, and s3 adds no walk setting. The store takes no recorder; module 6 records counts from the results. |
| `sc1` | consumes | apply is used as it is. s3 adds two derived name columns to the entries row that apply writes, in the same merge, and the batch read entries(ids, eligibility) to the EntryLookup protocol s1 defines; both are additive. |
| `sc2` | consumes | Every port read takes an Eligibility and builds its filter with s1's visibility filter; the optional scope narrowing is an additional equality on the scope key and requires the eligibility to include it. |
| `sc3` | consumes | nearest_phrases reads the phrases table by vector; its keys are then passed through GraphReader.phrases(keys, eligibility) and GraphReader.neighbours(nodes, eligibility), keeping index-group edges from a phrase to an entry (read_word), and EntryLookup.entries gives the entries. The graph is not changed. |

## 5. Error paths

**Error cases**

- **A port is called with a limit below one, an offset below zero, or a scope the eligibility does not include** (recoverable)
  - Detection: Each EntrySearch method compares limit and offset with their bounds and, when a scope is given, asks the eligibility whether it includes the scope, all before it reads; Retrieval.retrieve gets its limits only from a RetrievalSettings, whose own checks refuse a fetch limit below one.
  - Response: Raise Failure(invalid_input) naming 'limit', 'offset' or 'scope' and never the value; nothing is read.
  - User impact: A caller that builds its own limit or scope is told at once; calls through Retrieval.retrieve cannot reach the limit checks.
- **A name of a lookup has nothing left after normalizing, such as a name of only punctuation** (recoverable)
  - Detection: normalize_name raises when no letter or digit is left, and Retrieval.retrieve and similar_matches normalize every name of every lookup before any read.
  - Response: Raise Failure(invalid_input) naming 'lookups.names', without the name; no port is called for any lookup of the call.
  - User impact: The agent learns that a name is unusable and sends the call again without it; no partial answer is given.
- **The settings are not a RetrievalSettings, or a lookup is not a Lookup, or kind is not an EntryKind** (recoverable)
  - Detection: Retrieval.retrieve checks the types of its arguments before it reads.
  - Response: Raise Failure(invalid_input) naming 'settings', 'lookups' or 'kind'.
  - User impact: A mistake in wiring shows at the first call.
- **An id passed to EntryLookup.entries is not a valid identifier** (recoverable)
  - Detection: entries runs the identifier check of Entry.id on every id before it builds the filter with s1's id_filter.
  - Response: Raise Failure(invalid_input) naming 'ids'; nothing is read. An unknown, retired or excluded id is not an error and is left out.
  - User impact: A caller that passes edge ends from GraphReader never meets this; a hand-made id list is refused at once.
- **The vector of a lookup carries the identity of another embedding model than the one the store pinned** (recoverable)
  - Detection: The store compares the fingerprint of the vector with its pinned one in each port that takes a vector; the refusal itself belongs to s6.
  - Response: Retrieval.retrieve does not catch it: the Failure from the store reaches the caller, and no entry is returned for any lookup.
  - User impact: Vectors of different models are never compared, and the caller is told the model changed.
- **A table cannot be read: the entries table, the phrases table, or the edges table behind neighbours** (recoverable)
  - Detection: A call into the library raises an exception that is not a Failure, and the port turns it into a Failure.
  - Response: Raise Failure(backend_failed) naming the table and never a value; Retrieval.retrieve gives no answer for any lookup of the call.
  - User impact: A search either answers completely or fails; it never answers from part of the index.
- **The keyword index on names_text is missing or cannot be read** (recoverable)
  - Detection: The full-text query raises in the library, or the table has no such index.
  - Response: Raise Failure(backend_failed) 'the keyword index is not usable' from entries_named. It does not fall back to exact names only, because missing a relevant entry is worse than returning an extra one.
  - User impact: The agent is told that name search is down and can still use a call without names; the index is made again from the entries.
- **A source returns more entries than the fetch limit it was asked for** (terminal)
  - Detection: Retrieval.retrieve compares the length of each source list with settings.candidates before it merges.
  - Response: Raise Failure(backend_failed) naming the port; nothing is merged, so the cut counts cannot be wrong.
  - User impact: A store that ignores the limit is found by the contract test and by the first call, not by a wrong count.
- **A phrase leads through an index edge to an entry that was retired or removed between the read of the edges and the read of the entries** (recoverable)
  - Detection: EntryLookup.entries returns fewer entries than the ids asked, since it leaves out any that is not active or not included.
  - Response: The missing entries are dropped and the result is as if the phrase had not reached them; this is not an error.
  - User impact: A search never returns a retired entry, even while compaction has not run.

**Edge cases**

| Input | Expected |
| :--- | :--- |
| A lookup with no names | entries_named is not called; the result comes from the vector and phrase matches only. |
| Two names of one lookup that normalize to the same key, such as PostgreSQL and Postgre SQL | One key is used; an entry that carries either spelling is an exact match. |
| An entry that carries the name 'PostgreSQL 16' and a lookup that names 'PostgreSQL' | The keys differ because the version stays in the key, so the entry is a loose match, found by the keyword index, and scores its similarity without the bonus. |
| An entry that is found by vector and by exact name and by a phrase | It is returned once, scored with its best similarity plus the exact-name bonus. |
| An exact-name entry whose similarity to the phrase is zero or negative, and a non-exact entry with similarity 0.9 | The exact entry scores its similarity plus two, so at least one, and still ranks above the other; the bonus is larger than the cosine range so that exact names rank first. |
| Two entries with an exact name match | Both score above every entry without one, and they are ordered between themselves by similarity, then by id. |
| A threshold above every score | No entry is returned, cut_by_score counts every merged entry and cut_by_count is zero. |
| A score equal to the threshold | The entry is kept; only a score below min_score is cut. |
| A threshold set and an entry with an exact name | The entry scores at least one, so it passes any threshold up to one and is cut only by a higher one. |
| Fewer matches than the result limit | All are returned and both counts are zero. |
| A result limit of one with five merged matches and no threshold | One entry is returned, cut_by_count is four and cut_by_score is zero. |
| Three sources that each return the fetch limit of distinct entries | Up to three times the fetch limit are merged; every entry beyond the threshold and the result limit is counted, so the entries returned plus both counts equal the merged length. |
| The nearest phrases all lead only to entries of other projects | Each page of phrases is read through the filtered phrases read, so a hidden phrase is dropped before any entry is read; the loop asks for the next page until it holds the fetch limit of visible entries, the page is short, the similarity reaches zero, or 5 pages were read for this lookup. |
| The phrase table has fewer phrases than a page | The first page is the last; the loop stops without a second read. |
| A phrase whose similarity to the lookup is zero or below | It is not followed and ends the paging, since later phrases are no closer; no entry is reached through it. |
| A similar search for one module scope when entries of other scopes are nearer | The scope is an equality in the query, so the nearer entries of other scopes take no place and the list is full of entries of that scope when it has enough. |
| A similar search for a scope the eligibility does not include | Failure(invalid_input) naming 'scope'; nothing is read. |
| An empty store | Each lookup gives no entries and zero counts, and the keyword query on an empty index returns nothing. |
| Two lookups that reach the same entry | The entry appears in both results, each with its own score; merging across phrases belongs to the memory server. |
| A name or phrase text with a quote, a percent sign or a lone surrogate | Names are reduced to letters and digits before they reach any filter or query, so no raw text is in a filter; a lone surrogate is removed by normalizing or refused earlier by require_text. |
| A lookup for a kind that no entry has | All three sources return nothing and the result is empty with zero counts. |
| Two entries whose spoken_at differ only in the offset notation | No rule of s3 orders by time; where a later story compares times it compares the parsed instants, not the strings. |

**Invariants to preserve**

- Retrieved entries are ranked, and configurable count and score thresholds choose those returned for each phrase; by default the count limit is on and the threshold is off with no default value. [[c3]]
- Scope does not affect ranking; scope only chooses which entries may be read. [[c3]]
- Up to 20 matches on entry text and up to 20 on phrases are fetched by default for each phrase, and the fetch limit is never below the result limit. [[c3]]
- Until compaction runs, search skips retired entries. [[c1]]
- Only tagged entities are keyword indexed, and names are matched loosely because missing a relevant entry is worse than returning an extra one. [[c3]]
- Core logic does no I/O, the storage library is imported only by its backend package, and the pure retrieval rules are shared by both stores. [[c10]]

## 6. Test strategy

**Test framework:** `pytest, with mypy for types; the stores are held to the same checks by tests/test_store_contract.py and tests/protocol_checks.py (assert_implements, assert_matches)`

**Test levels**

- **unit** — Prove the pure rules with no store: name normalization and the column derivations, the merge and exact-name rule, the limits and cut counts, the phrase path with fake ports, and the self-checks of the value types.
  - Subjects: `tests/test_names.py: normalize_name (PostgreSQL, Postgre SQL and postgre-sql give one key; a version stays in the key; idempotent; refuses a name with no letter or digit; removes a lone surrogate or refuses it through require_text) and the pure derivations of names_text and name_keys from an entry (the keys are wrapped by bars, hold only letters and digits, and no key can match inside another)`, `tests/test_ranking.py: score_candidates (an exact name adds the bonus of 2 so an exact entry with similarity zero or below still ranks above a non-exact entry with 0.9; a loose name keeps its similarity; an entry found three ways is returned once with its best score; order is score then id; scope is not an input)`, `tests/test_retrieval_limits.py: apply_limits (threshold before count; a score equal to min_score is kept; cut_by_score and cut_by_count as defined; no threshold cuts nothing by score; fewer matches than the limit give zero counts; a threshold above every score cuts all; returned plus both counts equals the merged length; no result is longer than max_results)`, `tests/test_retrieved.py: Retrieved, Ranked and PhraseMatch refuse a repeated entry, a non-tuple, a negative or non-whole count with Failure(invalid_input)`, `tests/test_search_paths.py: collect_by_phrases over fake ports: a hidden phrase is dropped by the filtered phrases read before neighbours is called; only index-group edges are followed (read_word); the next page is asked while fewer than limit entries are held and stops at a short page, at similarity zero, or after 5 pages; a scope drops entries of other scopes; entries retired between reads are dropped`, `tests/test_search_paths.py: similar_matches over fake ports: the scope is passed to nearest_entries and entries_named, by_text and by_terms each hold at most fetch_limit entries once, and an entry may be in both; a scope the eligibility does not include is refused before any read`, `tests/test_retrieval.py: Retrieval.retrieve over fake ports: each source gets limit settings.candidates; no names means entries_named is not called; a name with no letters, a wrong settings type and a wrong lookup type are refused before any read; a source that returns more than the fetch limit gives backend_failed; a Failure from a port reaches the caller unchanged and no partial answer is given`
  - Fixtures: `tests/fake_search.py: fake EntrySearch, GraphReader and EntryLookup that record their calls`, `tests/fake_embedder.py for fixed vectors, and small builders for Entry with entities`
- **contract** — Hold the in-memory store and the LanceDB store to the same search behaviour with one set of checks, run through Retrieval.retrieve and EntryStore.similar.
  - Subjects: `tests/test_store_contract.py, search section, run against both stores: at most the fetch limit from each source (ac1); a fetch limit below the result limit is refused by the settings (ac1); entries come back in score order and the same entries in the same order for callers of different scope (ac2); the threshold and the count limit choose the entries and the counts say how many were cut (ac2, ac3); an entry named exactly ranks first even when its similarity is low, a loose spelling such as Postgre SQL finds PostgreSQL 16 below an exact match, and names are not matched against entry text (ac4); a retired entry is returned by none of the three sources before compaction (ac5); an entry of another project is not returned by any source, including through a phrase it shares (k7)`, `tests/test_store_contract.py, similar section, run against both stores: similar returns only entries whose scope key equals the scope and which the eligibility includes, fills the list from that scope even when entries of other scopes are nearer, and returns the Matches type the wire contract holds`, `tests/protocol_checks.py: EntrySearch, the new EntryLookup.entries and the changed EntryStore.similar compared against both stores (assert_implements and assert_matches)`
  - Fixtures: `tests/memory_store.py (s1) extended with the three EntrySearch reads, entries() and the scope narrowing`, `a LanceDB directory under pytest tmp_path`, `a set of entries with names, shared phrases and two projects, built with tests/fake_embedder.py`
- **integration** — Prove the LanceDB parts that only the real backend has: the filters, the index and its behaviour on an empty table.
  - Subjects: `tests/test_store_lancedb.py: nearest_entries filters on status, visibility and scope before it takes the nearest, so entries of other projects and retired ones cannot take places; similarity is one minus the cosine distance; nearest_phrases pages with offset and ends with a short page`, `tests/test_store_lancedb.py: entries_named finds PostgreSQL by postgres, PostgreSQL and Post gre SQL; returns exact keys before loose ones; honours the same filters and the scope; works on an empty table and on rows added after the index was made; a missing keyword index gives backend_failed`, `tests/test_store_lancedb.py: the name columns equal the pure derivation from entry_json made again`, `tests/test_store_lancedb.py: every search read filters on status active (ac5)`
  - Fixtures: `a store opened on tmp_path`, `a fault hook that makes the keyword index unavailable`
- **unit** — Keep the package boundaries and the settings unchanged.
  - Subjects: `tests/test_architecture.py: core/retrieval imports only core/common and core/utils and no storage library; names.py, ranking.py and search_paths.py in core/common import no storage library and not core/retrieval; the new modules and the replaced protocol member appear in the pinned sets with an 'Added by' comment`, `tests/test_settings.py: RetrievalSettings keeps its fields, defaults and checks (candidates not below max_results; min_score finite or None) and gains no walk field in this story`, `tests/test_config.py: the config reader still builds RetrievalSettings from the same keys`, `tests/test_storage_interfaces.py and tests/test_storage_definitions.py: EntryStore without search, with the new similar, and EntrySearch with its three methods`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_retrieval.py::test_each_source_is_asked_for_the_fetch_limit`, `tests/test_search_paths.py::test_the_phrase_path_reads_at_most_five_pages_and_stops_on_a_short_page`, `tests/test_store_contract.py::test_a_search_fetches_at_most_the_fetch_limit_from_each_source`, `tests/test_settings.py::test_candidates_below_max_results_is_refused`, `tests/test_store_lancedb.py::test_nearest_entries_filters_before_it_takes_the_nearest` |
| `ac2` | `tests/test_ranking.py::test_order_is_by_score_then_id_and_scope_is_not_an_input`, `tests/test_retrieval_limits.py::test_the_threshold_is_applied_before_the_count_limit`, `tests/test_store_contract.py::test_callers_of_different_scope_see_the_same_order`, `tests/test_store_contract.py::test_threshold_and_count_limit_choose_the_entries_returned` |
| `ac3` | `tests/test_retrieval_limits.py::test_cut_counts_say_how_many_matches_the_limits_removed`, `tests/test_retrieval_limits.py::test_a_threshold_above_every_score_cuts_all_by_score`, `tests/test_store_contract.py::test_the_answer_says_how_many_matches_were_cut` |
| `ac4` | `tests/test_names.py::test_loose_spellings_give_one_key`, `tests/test_ranking.py::test_an_exact_name_ranks_first_even_with_a_low_similarity`, `tests/test_store_contract.py::test_an_exact_name_ranks_first_and_a_loose_spelling_still_finds_the_entry`, `tests/test_store_contract.py::test_names_are_not_matched_against_entry_text`, `tests/test_store_lancedb.py::test_entries_named_finds_loose_spellings_and_puts_exact_keys_first` |
| `ac5` | `tests/test_store_contract.py::test_a_retired_entry_is_returned_by_no_source_before_compaction`, `tests/test_store_lancedb.py::test_every_search_read_filters_on_status_active`, `tests/test_search_paths.py::test_an_entry_retired_between_reads_is_dropped` |

## 7. Alternatives considered

### 7.1 a1: Narrow search ports with an optional scope narrowing, all ranking and limits in core/retrieval, similar built from the same ports — **CHOSEN**

The store only fetches candidates; one pure package scores, merges, limits and counts; EntryStore.search is replaced, similar and Matches stay.

EntryStore.search is replaced by a small EntrySearch protocol in core/common with three reads: nearest_entries(eligibility, vector, kind, limit, scope=None), nearest_phrases(vector, limit, offset), and entries_named(eligibility, vector, names, kind, limit, scope=None). The optional scope narrows the query itself to entries whose scope key equals it (and the eligibility must include it), so a similar search can never be starved by a post-filter. nearest_phrases ranks the shared phrases table by vector only; its keys then pass through s2's filtered GraphReader.phrases(keys, eligibility) and GraphReader.neighbours(nodes, eligibility) and the new batch read EntryLookup.entries(ids, eligibility) (active entries only, in the order asked). EntryLookup gains entries; Matches, Lookup, ScoredEntry and EntryStore.similar stay, and similar gains an eligibility first parameter: similar(eligibility, scope, lookup, fetch_limit) -> Matches, with by_text from the vector and name reads and by_terms from the phrase path. Each store implements similar as a one-line call of one pure-composition function that takes the ports, so the rule is written once; the function sits in core/retrieval and the stores receive the ports, so no backend imports retrieval: the backend-independent composition runs in Retrieval.similar and the store's similar delegates only to its own reads. core/retrieval owns normalize_name, the exact-name bonus, the merge of the three sources, the phrase paging loop with a per-call page budget, the optional threshold, the count limit, and the cut counts. RetrievalSettings is reused unchanged, and the entries table gains two derived name columns (names_text with an ngram full-text index, name_keys of normalized keys).

### 7.2 a2: Keep EntryStore.search; the backend gathers and ranks, with shared pure helpers

Each store ranks its own lists and calls pure name helpers; core/retrieval only merges, thresholds and counts.

EntryStore.search stays and returns Matches (by_text and by_terms) per lookup. Each store gathers candidates, including loose and exact name matches and the phrase matches through the edges, and ranks them, calling pure helpers in core/common for name normalization and the exact-name rule. core/retrieval then takes the two lists of each lookup, merges them, applies the threshold and the count limit and gives the cut counts. similar keeps its shape and gains an eligibility. The entries table gains the same two name columns.

**Rejected because:** Smaller protocol change, but ranking and phrase paging are repeated in each store and policy sits in the backend (k11 violated, ac2 and ac4 partial).

### 7.3 a3: Smallest: two ranked lists from the store, fixed over-fetch for phrases, names only by the full-text score

As a2, with no paging loop and no separate exact-name column.

As a2, but names are matched only by the full-text index so a name hit ranks above the same entry's vector score using the index score, and the phrase list fetches a fixed multiple of the fetch limit of phrases, follows their index edges through GraphReader.neighbours and keeps the first fetch limit of visible entries. No new column besides names_text. core/retrieval merges, thresholds and counts.

**Rejected because:** Smallest, but violates ac2 and k7 through mixed score scales and loses matches silently.

## 8. References

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-service-and-storage`
- **[[c3]]** `doc` `docs/REQUIREMENTS.md#5-querying`
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index`
- **[[c5]]** `doc` `docs/REQUIREMENTS.md#16-deployment`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c7]]** `code` `src/agent_pfc/core/common/users.py`
- **[[c8]]** `doc` `docs/REQUIREMENTS.md#13-modules-to-design`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c13]]** `analyze-bundle` `s1 bundle 1: the search definitions that exist today and who uses them`
- **[[c14]]** `code` `src/agent_pfc/core/common/settings.py`
- **[[c15]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- **[[c16]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- **[[c17]]** `analyze-bundle` `What LanceDB 0.42.1 does that vector and keyword search rely on (measured in a scratch environment during the first s3 design)`

## 9. Open questions

- HLD amendment: this LLD departs from the sketch of sc4. It reuses the existing RetrievalSettings names (candidates, max_results, min_score) instead of fetchLimit, resultLimit and scoreThreshold; it leaves walkDepth and hopFactor to s4 (default depth 0, walk off); it gives Retrieval.retrieve an optional kind argument; it places the merge rule (score_candidates and Ranked) in core/common/ranking.py, not core/retrieval, so that EntryStore.similar and Retrieval.retrieve share it; and the HLD performance line (one vector and one keyword search) now reads three sources (text, names, phrases). The amendment proposals filed with this run are the sc4 rename and the sc1 method add; check that records exist, and keep the rest as stated here.
- This story adds to what s1 owns: the batch read EntryLookup.entries(ids, eligibility) and the two derived columns names_text and name_keys on the entries row (written in the same merge as the entry, with a full-text index on names_text); both are additive. The s1 build can include them or the s3 build can add them.
- s5's approved LLD proposes EntrySearch.nearest_in_scope and the removal of EntryStore.similar; that is dropped by the cross-review decision and s5 must be revised so that similar stays, takes an Eligibility, and uses the scope argument of nearest_entries and entries_named defined here, and so that names gets its Eligibility there.
- The exact-name bonus is a rule constant of two added to a cosine similarity (range minus one to one), so an exact name always scores at least one and ranks above every entry without one; it is a rule, not a setting, and the quality story may revisit it. The earlier bonus of one could rank an exact entry of low similarity below a close non-exact one.
- The phrase path pages through the nearest phrases until it holds the fetch limit of visible entries; it stops after 5 pages for each lookup, at a short page or when similarity reaches zero. A search that reaches the bound may miss matches that are further away, and this is not reported. The value 5 is a rule constant chosen here and may change at build.
- Matches that were never fetched (beyond the fetch limit of any source) are not counted in the cut counts; the counts cover what the stores returned.
- The meaning of Matches.by_terms changes: it now holds entries reached through phrases, not entries matched on the vectors of related terms; module 5's duplicate check reads it as before but over phrases.
- A store directory built before this story has no name columns; since nothing is released, an older directory is refused by the format check of s1 and made again, and no migration is written.
- The new symbols (EntrySearch and its three methods, PhraseMatch, Ranked, Retrieved, normalize_name, score_candidates, apply_limits, collect_by_phrases, similar_matches, EntryLookup.entries) have no existing definition to check against; they are named in the data model and are checked when built (checklist cd1, dm1 partial).
- The invariants cite the requirements and the project rules, not behaviour found in code (checklist ep3 partial).
- The test framework (pytest and mypy) is taken from pyproject and the tests directory read by hand, not reported by an analyze bundle (checklist ts2 partial).
- The refusal of a vector of another embedding model belongs to s6; this story only lets the store's Failure reach the caller.
- Loose matching uses the library's ngram full-text index, which was measured only on tiny tables on macOS; large tables, Linux and Windows, many unindexed rows and the effect of optimize are not checked.
- The diagrams er-model.html and sequence-diagram.html in the S003 folder describe the earlier design; this revision authors no diagram definition, so they are stale and should be regenerated or removed.
- Scope of other stories touched, flagged for their revisions (checklist sbdry5 partial): s1 owns the entries row and the EntryLookup protocol that gain columns and a method here; s2's filtered phrases read is consumed as defined; s4 adds the walk fields to RetrievalSettings; s5 changes names and drops nearest_in_scope; s6 adds the identity check to the three vector reads.

## Citations

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-service-and-storage`
- **[[c3]]** `doc` `docs/REQUIREMENTS.md#5-querying`
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index`
- **[[c5]]** `doc` `docs/REQUIREMENTS.md#16-deployment`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c7]]** `code` `src/agent_pfc/core/common/users.py`
- **[[c8]]** `doc` `docs/REQUIREMENTS.md#13-modules-to-design`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c13]]** `analyze-bundle` `s1 bundle 1: the search definitions that exist today and who uses them`
- **[[c14]]** `code` `src/agent_pfc/core/common/settings.py`
- **[[c15]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- **[[c16]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- **[[c17]]** `analyze-bundle` `What LanceDB 0.42.1 does that vector and keyword search rely on (measured in a scratch environment during the first s3 design)`
