<!-- insrc:artifact LLD-5579d26c8d62e65f-s3 -->

# LLD: STORY-5579d26c8d62e65f-s3 — Find entries by meaning and by name

## Summary

**Epic:** `keep-memory-durable-searchable-store`
**HLD base run:** `wf-1797861148076-xr2ig4`
**HLD effective hash:** `1f56ef3cc616...`
**Tracker:** [subhagho/agent-pfc#44](https://github.com/subhagho/agent-pfc/issues/44)

This story lets an agent ask the store about a phrase and get a short, ranked list of entries, with a count of how many matches the limits cut. Entries are found three ways: by the closeness of their text to the phrase, by the closeness of the phrases attached to them, and by the official names that come with the phrase, spelled loosely. A name that matches exactly puts its entry first. One pure retrieval package scores the candidates, merges them, applies the optional score threshold and the count limit and counts what was cut, so the in-memory store and the LanceDB store only fetch candidates and cannot rank differently. Retired entries and entries outside the caller's scope are never returned, and scope never changes the order.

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

**Returns:** `tuple[Retrieved, ...]` — One Retrieved for each lookup, in order: the ranked entries that passed the limits, and how many were cut by the score threshold and by the count limits.

**Errors:**
- `Failure(backend_failed)` when A port cannot read its table.
- `Failure(invalid_input)` when settings is not a RetrievalSettings, or a lookup is not a Lookup.

**Postconditions:**
- Scores are cosine similarities of unit vectors, plus the exact-name bonus, and are comparable across all lookups of one call.
- The order of entries is by score from high to low, with the entry id breaking ties, and never depends on scope.
- No retired entry and no entry the eligibility does not include is returned.
- Each source is asked for at most settings.candidates matches, and no result list is longer than settings.max_results.
- With min_score None no entry is cut by score.

### 2.2 `EntrySearch.nearest_entries`

```typescript
def nearest_entries(self, eligibility: Eligibility, vector: StoredVector, kind: EntryKind | None, limit: int) -> tuple[ScoredEntry, ...]
```

**Parameters:**
- `eligibility: Eligibility` — Whose view this is.
- `vector: StoredVector` — The vector of the phrase.
- `kind: EntryKind | None` — Only entries of this kind when given.
- `limit: int` — At most this many entries.

**Returns:** `tuple[ScoredEntry, ...]` — The active, included entries whose vectors are nearest, best first, each scored with its cosine similarity.

**Errors:**
- `Failure(invalid_input)` when limit is below one.
- `Failure(backend_failed)` when The entries table cannot be read.

**Postconditions:**
- Reads the table at its last committed version.
- Filters on the status and on the visibility rule before it takes the nearest, so the other entries cannot take a place.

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
- `Failure(invalid_input)` when limit is below one or offset is below zero.
- `Failure(backend_failed)` when The phrases table cannot be read.

**Postconditions:**
- Names no entry and applies no scope: a phrase is shared by every project, and the entries it leads to are filtered where they are read.

### 2.4 `EntrySearch.entries_named`

```typescript
def entries_named(self, eligibility: Eligibility, vector: StoredVector, names: Sequence[str], kind: EntryKind | None, limit: int) -> tuple[ScoredEntry, ...]
```

**Parameters:**
- `eligibility: Eligibility` — Whose view this is.
- `vector: StoredVector` — The vector of the phrase, used only to score the entries found.
- `names: Sequence[str]` — The official names that apply to the phrase.
- `kind: EntryKind | None` — Only entries of this kind when given.
- `limit: int` — At most this many entries.

**Returns:** `tuple[ScoredEntry, ...]` — Active, included entries that carry one of the names, spelled exactly or loosely, each scored with its cosine similarity to the vector. Entries with an exact name come first, then those found loosely, each group by similarity.

**Errors:**
- `Failure(invalid_input)` when limit is below one, or a name is empty after normalizing.
- `Failure(backend_failed)` when The entries table or its keyword index cannot be read.

**Postconditions:**
- Matches only tagged names, never entry text.
- Returns an empty tuple, not a failure, when no name is given or none matches.
- The same status and visibility filters as nearest_entries.

### 2.5 `EntryLookup.entries`

```typescript
def entries(self, ids: Sequence[str], eligibility: Eligibility) -> tuple[Entry, ...]
```

**Parameters:**
- `ids: Sequence[str]` — Entry ids, such as those at the ends of index edges.
- `eligibility: Eligibility` — Whose view this is.

**Returns:** `tuple[Entry, ...]` — The active entries among the ids that the eligibility includes, in the order asked, each once; an unknown, retired or excluded id is left out.

**Errors:**
- `Failure(backend_failed)` when The entries table cannot be read.

**Postconditions:**
- A batch form of EntryLookup.entry with the same rules, read once.

### 2.6 `normalize_name`

```typescript
def normalize_name(text: str) -> str
```

**Parameters:**
- `text: str` — An official name as written, in any spelling.

**Returns:** `str` — The key of the name: NFKC form, case-folded, with everything that is not a letter or a digit removed, so PostgreSQL, Postgre SQL and postgre-sql give one key and a version stays in the key.

**Errors:**
- `Failure(invalid_input)` when The text is not text, or nothing is left after normalizing.

**Postconditions:**
- Idempotent and pure; the store and the retrieval package use this one rule.

### 2.7 `score_candidates`

```typescript
def score_candidates(lookup: Lookup, by_vector: Sequence[ScoredEntry], by_name: Sequence[ScoredEntry], by_phrase: Mapping[str, float], phrase_entries: Mapping[str, Entry], fetch_limit: int) -> Ranked
```

**Parameters:**
- `lookup: Lookup` — The phrase's vector and names; the names decide which name matches are exact.
- `by_vector: Sequence[ScoredEntry]` — Entries found by the closeness of their text.
- `by_name: Sequence[ScoredEntry]` — Entries found by name, scored with their similarity.
- `by_phrase: Mapping[str, float]` — The best phrase similarity for each entry id reached through phrases.
- `phrase_entries: Mapping[str, Entry]` — The entries reached through phrases, by id.
- `fetch_limit: int` — The length each list is trimmed to.

**Returns:** `Ranked` — The merged entries, each once with its best score, ordered by score and then id, and the number removed when the lists were trimmed to the fetch limit.

**Postconditions:**
- An entry whose normalized official names include a normalized name of the lookup scores its similarity plus the exact-name bonus; every other entry scores its best similarity.
- Pure: reads and writes nothing, and takes no scope.

### 2.8 `apply_limits`

```typescript
def apply_limits(ranked: Ranked, settings: RetrievalSettings) -> Retrieved
```

**Parameters:**
- `ranked: Ranked` — The merged, ordered entries of one phrase.
- `settings: RetrievalSettings` — The result limit and the optional threshold.

**Returns:** `Retrieved` — The entries kept, with cut_by_score counting those below the threshold and cut_by_count counting those trimmed to the fetch limit and those beyond the result limit.

**Postconditions:**
- The threshold is applied before the count limit.
- Entries never fetched are not counted.
- Pure.

### 2.9 `Retrieved`

```typescript
@dataclass(frozen=True, kw_only=True) class Retrieved: entries: tuple[ScoredEntry, ...]; cut_by_count: int; cut_by_score: int
```

**Parameters:**
- `entries: tuple[ScoredEntry, ...]` — The ranked entries that passed the limits.
- `cut_by_count: int` — How many matches the count limits removed.
- `cut_by_score: int` — How many matches the score threshold removed.

**Returns:** `Retrieved` — A result whose entries hold an entry once and whose counts are whole numbers of zero or more.

**Errors:**
- `Failure(invalid_input)` when entries is not a tuple of ScoredEntry or repeats an entry, or a count is not a whole number of zero or more.

**Postconditions:**
- Checks itself when it is created.

## 3. Data model changes

### 3.1 `EntrySearch` — new

A new protocol in core/common beside EntryLookup. It replaces EntryStore.search and Matches, which no code uses yet; EntryStore inherits EntrySearch, so a store has the same surface as before apart from those two. It names no product.

```
+ class EntrySearch(Protocol): nearest_entries, nearest_phrases, entries_named
- EntryStore.search
- Matches
~ EntryStore(EntryWriter, EntryLookup, EntrySearch, Protocol)
```

**Call sites:**
- `src/agent_pfc/core/common/storage.py`
- `tests/protocol_checks.py`

### 3.2 `EntryLookup` — field-add

Gains the batch read entries(ids, eligibility), a method added to a protocol that s1 defines; every store implements it with the rules of entry().

```
~ EntryLookup: + entries(ids, eligibility) -> tuple[Entry, ...]
```

**Call sites:**
- `src/agent_pfc/core/common/storage.py`
- `tests/protocol_checks.py`

### 3.3 `PhraseMatch, Retrieved and Ranked` — new

New value types in core/common (PhraseMatch) and core/retrieval (Retrieved, Ranked). PhraseMatch holds a phrase key and a similarity. Retrieved holds the entries that passed the limits and the two cut counts. Ranked holds the merged entries and the number removed by trimming. Each checks itself when created.

```
+ PhraseMatch(key: str, similarity: float)
+ Retrieved(entries: tuple[ScoredEntry, ...], cut_by_count: int, cut_by_score: int)
+ Ranked(entries: tuple[ScoredEntry, ...], trimmed: int)
```

**Call sites:**
- `src/agent_pfc/core/common/storage.py`
- `src/agent_pfc/core/common/settings.py`

### 3.4 `entries table, name columns` — field-add

The entries table gains names_text, the official names of the entry lower-cased and joined by spaces, with a full-text index (ngram tokenizer of lengths 3 to 4, lower case, ascii folding), and name_keys, the normalized name keys joined and wrapped by bars so that a LIKE filter finds a whole key. A pure function in core/common derives both from the entry's entities, so they can be derived again from the entry record.

```
entries: + names_text string (full-text indexed), + name_keys string ('|key|key|')
```

**Call sites:**
- `src/agent_pfc/core/common/entries.py`
- `src/agent_pfc/core/common/storage.py`

## 4. Diagrams

- [ER model](./er-model.html)
- [Sequence diagram](./sequence-diagram.html)

## 5. Interaction with shared contracts

| Contract | Role | How |
| :--- | :--- | :--- |
| `sc4` | implements | s3 defines Retrieval.retrieve and Retrieved as the sketch has them, and implements the pure core/retrieval package. It reuses the RetrievalSettings that already exists (candidates is the fetch limit, max_results the result limit, min_score the threshold) and does not add fetchLimit, resultLimit or scoreThreshold. The walk depth and factor are not added here: their defaults are left to the quality story and only s4's walk reads them, so s4 adds them to the same class. |
| `sc1` | consumes | apply is used as it is. This story adds two derived name columns to the entries row that apply writes, in the same merge, and one batch read, entries(ids, eligibility), to the EntryLookup protocol that s1 defines; both are additive. |
| `sc2` | consumes | Every port read takes an Eligibility and builds its filter with s1's visibility filter; no read of this story filters on scope in any other way. |
| `sc3` | consumes | Turns the phrases found by nearest_phrases into entries with GraphReader.neighbours (keeping only index-group edges from the phrase to an entry, read with read_word) and EntryLookup.entries. It reads the phrases table s2 defines by vector; it changes neither the phrases nor the edges. |

## 6. Error paths

**Error cases**

- **A port is called with a limit below one, or an offset below zero** (recoverable)
  - Detection: Each EntrySearch method compares limit and offset with their bounds before it reads, and Retrieval.retrieve gets its limits only from a RetrievalSettings, whose own checks already refuse a fetch limit below one.
  - Response: Raise Failure(invalid_input) naming 'limit' or 'offset' and not the value; nothing is read.
  - User impact: A caller that builds its own limit is told at once; calls through Retrieval.retrieve cannot reach this.
- **A name of a lookup has nothing left after normalizing, such as a name of only punctuation** (recoverable)
  - Detection: normalize_name raises when no letter or digit is left, and Retrieval.retrieve normalizes every name of every lookup before it makes any read.
  - Response: Raise Failure(invalid_input) naming 'lookups.names', without the name; no port is called for any lookup of the call.
  - User impact: The agent learns that a name is unusable and sends the call again without it; no partial answer is given.
- **The settings are not a RetrievalSettings, or a lookup is not a Lookup** (recoverable)
  - Detection: Retrieval.retrieve checks the types of its arguments before it reads.
  - Response: Raise Failure(invalid_input) naming 'settings' or 'lookups'.
  - User impact: A mistake in wiring shows at the first call.
- **The vector of a lookup carries the identity of another embedding model than the one the store pinned** (recoverable)
  - Detection: The store compares the fingerprint of the vector with its pinned one in each port that takes a vector; the refusal itself belongs to s6.
  - Response: Retrieval.retrieve does not catch it: the Failure(invalid_input) from the store reaches the caller, and no entry is returned for any lookup.
  - User impact: Vectors of different models are never compared, and the caller is told the model changed.
- **A table cannot be read: the entries table, the phrases table, or the edges table behind neighbours** (recoverable)
  - Detection: A call into the library raises an exception that is not a Failure, and the port turns it into a Failure.
  - Response: Raise Failure(backend_failed) naming the table and never a value; Retrieval.retrieve gives no answer for any lookup of the call.
  - User impact: A search either answers completely or fails; it never answers from part of the index.
- **The keyword index on names_text is missing or cannot be read** (recoverable)
  - Detection: The full-text query raises in the library, or the table has no such index.
  - Response: Raise Failure(backend_failed) 'the keyword index is not usable' from entries_named. It does not fall back to exact names only, because missing a relevant entry is worse than returning an extra one.
  - User impact: The agent is told that name search is down and can still use a call without names; the index is made again from the entries.
- **A phrase leads through an index edge to an entry that was retired or removed between the read of the edges and the read of the entries** (recoverable)
  - Detection: EntryLookup.entries returns fewer entries than the ids asked, since it leaves out any that is not active or not included.
  - Response: The missing entries are dropped, and the result is as if the phrase had not reached them; this is not an error.
  - User impact: A search never returns a retired entry, even while compaction has not run.

**Edge cases**

| Input | Expected |
| :--- | :--- |
| A lookup with no names | entries_named is not called; the result comes from the vector and phrase matches only. |
| Two names of one lookup that normalize to the same key, such as PostgreSQL and Postgre SQL | One key is used; an entry that carries either spelling is an exact match. |
| An entry that carries the name 'PostgreSQL 16' and a lookup that names 'PostgreSQL' | The keys differ because the version stays in the key, so the entry is a loose match, found by the keyword index, and scores its similarity without the bonus. |
| An entry that is found by vector and by exact name and by a phrase | It is returned once, scored with its best similarity plus the exact-name bonus. |
| Two entries with an exact name match | Both score above every entry without one, and they are ordered between themselves by similarity, then by id. |
| A threshold above every score | No entry is returned, cut_by_score counts every merged entry, and cut_by_count is zero. |
| A threshold set on an entry with an exact name | The entry scores its similarity plus one, so it passes any threshold up to one, and is cut only by a threshold above that. |
| Fewer matches than the result limit | All are returned and both counts are zero. |
| A result limit of one with five merged matches | One entry is returned and cut_by_count is four. |
| More distinct matches than the fetch limit after the lists are merged | Each list is trimmed to the fetch limit by score, the trimmed ones count in cut_by_count, and the loose name matches that are not among the best by score are the ones trimmed. |
| The nearest phrases all lead only to entries of other projects | The phrase search asks for the next page of phrases, up to a fixed number of pages, until it holds the fetch limit of entries the caller may see or the table has no more; the pages are never more than that fixed number. |
| The phrase table has fewer phrases than a page | The first page is the last; the loop stops without a second read. |
| An empty store | Each lookup gives no entries and zero counts, and the keyword query on an empty index returns nothing. |
| Two lookups that reach the same entry | The entry appears in both results, each with its own score; merging across phrases belongs to the memory server. |
| A name or phrase text with a quote, a percent sign or a lone surrogate | Names are reduced to letters and digits before they reach any filter or query, so no raw text is in a filter and a lone surrogate is removed. |
| A lookup for a kind that no entry has | All three sources return nothing and the result is empty with zero counts. |

**Invariants to preserve**

- Retrieved entries are ranked, and configurable count and score thresholds choose those returned for each phrase; by default the count limit is on and the threshold is off with no default value. [[c3]]
- Scope does not affect ranking; scope only chooses which entries may be read. [[c3]]
- Until compaction runs, search skips retired entries. [[c1]]
- Only tagged entities are keyword indexed, and names are matched loosely because missing a relevant entry is worse than returning an extra one. [[c3]]
- Core logic does no I/O and the storage library is imported only by its backend package. [[c10]]

## 7. Test strategy

**Test framework:** `pytest, with mypy for types; the stores are held to the same checks by tests/test_store_contract.py and protocol_checks.assert_matches`

**Test levels**

- **unit** — Prove the pure rules with no store: name normalization, scoring, merging, trimming, the threshold, the count limit and the cut counts.
  - Subjects: `tests/test_names.py: normalize_name (PostgreSQL, Postgre SQL and postgre-sql give one key; a version stays in the key; idempotent; refuses a name with no letter or digit; removes a lone surrogate)`, `tests/test_retrieval_rules.py: score_candidates (an exact name adds the bonus; a loose name keeps its similarity; an entry found three ways is returned once with its best score; order is by score then id; scope is not an input)`, `tests/test_retrieval_rules.py: apply_limits (threshold before count; cut_by_score and cut_by_count as defined; no threshold cuts nothing by score; fewer matches than the limit give zero counts; a threshold above every score cuts all)`, `tests/test_retrieval_rules.py: Retrieved and Ranked refuse a repeated entry and a negative count`, `tests/test_retrieval.py: Retrieval.retrieve over fake ports: each source gets limit settings.candidates; no names means entries_named is not called; the phrase search asks for the next page when the entries are filtered out and stops at the page bound or when a page is short; a name with no letters is refused before any read`
  - Fixtures: `tests/fake_search.py: fake EntrySearch, GraphReader and EntryLookup that record their calls`, `small builders for Entry with entities, and fixed unit vectors from tests/vector_checks.py`
- **contract** — Hold the in-memory store and the LanceDB store to the same search behaviour with one set of checks, run through Retrieval.retrieve.
  - Subjects: `tests/test_store_contract.py: a search section run against both stores: at most the fetch limit from each source (ac1); a fetch limit below the result limit is refused by the settings (ac1); entries come back in score order and the same entries ordered the same for callers of different scope (ac2); the threshold and the count limit choose the entries and the counts say how many were cut (ac2, ac3); an entry named exactly ranks first, a loose spelling such as Postgre SQL finds PostgreSQL 16 below an exact match, and names are not matched against entry text (ac4); a retired entry is not returned by any of the three sources before compaction (ac5); an entry of another project is not returned by any source, including through a phrase it shares (ac2 of s2 and k7)`, `tests/protocol_checks.py: EntrySearch and the new EntryLookup.entries compared against both stores`
  - Fixtures: `tests/memory_store.py extended with the three EntrySearch reads and entries()`, `a LanceDB directory under pytest tmp_path`, `a set of entries with names, phrases and two projects`
- **integration** — Prove the LanceDB parts that only the real backend has: the filters, the index and its behaviour on an empty table.
  - Subjects: `tests/test_store_lancedb.py: nearest_entries filters before it takes the nearest, so entries of other projects and retired ones cannot take places; similarity is one minus the cosine distance; nearest_phrases pages with offset and ends with a short page`, `tests/test_store_lancedb.py: entries_named finds PostgreSQL by postgres, PostgreSQL and Post gre SQL; returns exact keys before loose ones; honours the same filters; works on an empty table and on rows added after the index was made; a missing keyword index gives backend_failed`, `tests/test_store_lancedb.py: the name columns are derived from the entry again by the pure function and equal what was stored`, `tests/test_store_keys.py: name_keys hold only letters and digits in hex-free form wrapped by bars, and no key can match inside another`
  - Fixtures: `a store opened on tmp_path`, `a fault hook that makes the keyword index unavailable`
- **unit** — Keep the package boundaries.
  - Subjects: `tests/test_architecture.py: core/retrieval imports only core/common and core/utils and no storage library; the new modules and the replaced protocol member appear in the pinned sets with an 'Added by' comment`, `tests/test_config.py: RetrievalSettings keeps its fields, defaults and checks, so the config reader is untouched`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_retrieval.py::test_each_source_is_asked_for_the_fetch_limit`, `tests/test_store_contract.py::test_a_search_fetches_at_most_the_fetch_limit_from_each_source`, `tests/test_config.py::test_candidates_below_max_results_is_refused`, `tests/test_store_lancedb.py::test_nearest_entries_filters_before_it_takes_the_nearest` |
| `ac2` | `tests/test_retrieval_rules.py::test_order_is_by_score_then_id_and_scope_is_not_an_input`, `tests/test_retrieval_rules.py::test_the_threshold_is_applied_before_the_count_limit`, `tests/test_store_contract.py::test_callers_of_different_scope_see_the_same_order`, `tests/test_store_contract.py::test_threshold_and_count_limit_choose_the_entries_returned` |
| `ac3` | `tests/test_retrieval_rules.py::test_cut_counts_say_how_many_matches_the_limits_removed`, `tests/test_retrieval_rules.py::test_a_threshold_above_every_score_cuts_all_by_score`, `tests/test_store_contract.py::test_the_answer_says_how_many_matches_were_cut` |
| `ac4` | `tests/test_names.py::test_loose_spellings_give_one_key`, `tests/test_retrieval_rules.py::test_an_exact_name_ranks_first`, `tests/test_store_contract.py::test_an_exact_name_ranks_first_and_a_loose_spelling_still_finds_the_entry`, `tests/test_store_contract.py::test_names_are_not_matched_against_entry_text`, `tests/test_store_lancedb.py::test_entries_named_finds_loose_spellings_and_puts_exact_keys_first` |
| `ac5` | `tests/test_store_contract.py::test_a_retired_entry_is_returned_by_no_source_before_compaction`, `tests/test_store_lancedb.py::test_every_search_read_filters_on_status_active`, `tests/test_retrieval.py::test_an_entry_retired_between_reads_is_dropped` |

## 8. Alternatives considered

### 8.1 a1: Narrow search ports, with all ranking and limits in core/retrieval — **CHOSEN**

The store only fetches candidates by vector and by name; one pure package scores, merges, limits and counts.

EntryStore.search and Matches are replaced by a small EntrySearch protocol with three reads: nearest entries to a vector, nearest phrases to a vector (over the shared phrases table), and entries whose tagged names equal or loosely match given names. Each returns candidates with a plain cosine similarity or a name-match class and applies only the eligibility, the retired filter and a count; none ranks across lists. A batch read of entries by id is added to EntryLookup so that the edges GraphReader returns can be turned into entries. core/retrieval then owns the rules: the name normalization that classes a match as exact or loose, the score of an entry (its best similarity, with an exact name match scoring the top of the scale so it ranks first), the merge of the entries found by text, by names and through phrases, the widening of the phrase search when the eligibility cuts too many, the optional threshold, the count limit and the two cut counts. The entries table gains two derived columns for names: a text column with a full-text index (ngram, for loose spelling) and a column of normalized name keys (for exact matching). RetrievalSettings is reused unchanged.

### 8.2 a2: Keep EntryStore.search; the backend gathers and ranks, with shared pure helpers

The existing search returns ranked Matches; core/retrieval only merges, thresholds and counts them.

EntryStore.search stays as it is and returns one ranked list on entry text and one on phrases for each lookup. Each store gathers its own candidates, including the loose and exact name matches and the phrase matches through the edges, and ranks them, calling pure helpers in core/common (name normalization and the exact-name rule) so the rule is written once. core/retrieval then takes the two lists of each lookup and merges them, applies the threshold and the count limit and gives the cut counts. The entries table gains the same two name columns.

**Rejected because:** Ranking is repeated in each store and retrieval policy sits in the backend (partial on ac2, ac4, k7 and k11).

### 8.3 a3: Smallest: two ranked lists from the store, one fixed over-fetch for phrases

As a2, but with no widening: phrases are over-fetched by a fixed multiple and cut by eligibility afterwards.

As a2, with names matched only by the full-text index (no separate exact column): the text list ranks a name hit above the same entry's plain vector score using the index score, and the phrase list fetches a fixed multiple of the fetch limit of phrases, follows their index edges through GraphReader.neighbours, and keeps the first fetch limit of eligible entries. core/retrieval merges, thresholds and counts. No new column beyond the names text column.

**Rejected because:** Full-text scores are not on the cosine scale, so one score cannot order both lists (violates ac2), and a fixed over-fetch silently loses matches (partial on ac1).

## 9. References

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-the-entry-and-its-scope`
- **[[c3]]** `doc` `docs/REQUIREMENTS.md#13-store`
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index`
- **[[c5]]** `doc` `docs/REQUIREMENTS.md#16-deployment`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c7]]** `code` `src/agent_pfc/core/common/users.py`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c13]]** `analyze-bundle` `What search definitions already exist: Lookup, ScoredEntry, Matches and EntryStore.search (s1 bundle 1)`
- **[[c14]]** `code` `src/agent_pfc/core/common/settings.py`
- **[[c15]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- **[[c16]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- **[[c17]]** `analyze-bundle` `What LanceDB 0.42.1 does that vector and keyword search rely on (s1 bundle 6, measured in a scratch environment)`

## 10. Open questions

- HLD amendment: this LLD departs from the HLD sketch of sc4. It reuses the existing RetrievalSettings names (candidates, max_results, min_score) instead of fetchLimit, resultLimit and scoreThreshold, leaves walkDepth and hopFactor to s4 (which adds them to the same class, with defaults left to the quality story), and gives Retrieval.retrieve an optional kind argument. Should these refinements be recorded as an HLD amendment, or left as stated in this LLD?
- This story adds two things to what s1 owns: the batch read EntryLookup.entries(ids, eligibility), and the two derived columns names_text and name_keys on the entries table (written in the same merge as the entry, with a full-text index on names_text). Both are additive. Should they be recorded as an amendment to sc1, and is the s1 build to include them or does the s3 build add them?
- The existing EntryStore.search and Matches are replaced by the EntrySearch ports. Nothing in the repository calls them, but module 6 (the memory server) will call Retrieval.retrieve and not the store.
- The exact-name bonus is a rule constant of one added to the similarity, so an exact name ranks above every entry without one and exact names order among themselves by similarity. It is a rule, not a setting, and the quality story may revisit it.
- The phrase search pages through the nearest phrases until it holds the fetch limit of visible entries; the number of pages is bounded by a constant (chosen at build) so a phrase table dominated by other projects cannot make one search unbounded. A search that reaches the bound may miss matches that are further away, and this is not reported.
- Matches that were never fetched (beyond the fetch limit of any source) are not counted in the cut counts; the count covers what the stores returned.
- A store directory built before this story has no name columns; since nothing is released, an older directory is refused by the format check of s1 and made again, and no migration is written.
- The new symbols (EntrySearch and its three methods, PhraseMatch, Ranked, normalize_name, score_candidates, apply_limits, EntryLookup.entries) have no existing definition to check against; they are named in the data model and are checked when built.
- The invariants cite the requirements and project rules, not behaviour found in code.
- The test framework (pytest and mypy) is taken from pyproject and the tests directory, not reported by an analyze bundle.
- The other Epic constraints (k1 to k5, k9, k10, k12) are not each scored against every alternative.
- The refusal of a vector of another embedding model belongs to s6; this story only lets the store's Failure reach the caller.
- Loose matching uses the library's ngram full-text index, which was measured only on tiny tables on macOS; large tables, Linux and Windows, many unindexed rows and the effect of optimize are not checked.
- From s1's LLD, still open: the lock against a second writer process (s9?), and whether to record an HLD amendment for the refinements of s1 and s2.

## Citations

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-the-entry-and-its-scope`
- **[[c3]]** `doc` `docs/REQUIREMENTS.md#13-store`
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index`
- **[[c5]]** `doc` `docs/REQUIREMENTS.md#16-deployment`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c7]]** `code` `src/agent_pfc/core/common/users.py`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c13]]** `analyze-bundle` `What search definitions already exist: Lookup, ScoredEntry, Matches and EntryStore.search (s1 bundle 1)`
- **[[c14]]** `code` `src/agent_pfc/core/common/settings.py`
- **[[c15]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- **[[c16]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- **[[c17]]** `analyze-bundle` `What LanceDB 0.42.1 does that vector and keyword search rely on (s1 bundle 6, measured in a scratch environment)`
