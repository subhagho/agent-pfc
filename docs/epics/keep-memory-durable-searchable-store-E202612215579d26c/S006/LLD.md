<!-- insrc:artifact LLD-5579d26c8d62e65f-s6 -->

# LLD: STORY-5579d26c8d62e65f-s6 — Keep embedding models apart

## Summary

**Epic:** `keep-memory-durable-searchable-store`
**HLD base run:** `wf-1797861148076-xr2ig4`
**HLD effective hash:** `1f56ef3cc616...`
**Tracker:** [subhagho/agent-pfc#47](https://github.com/subhagho/agent-pfc/issues/47)

This story keeps one embedding model in a store, and lets the model be changed as a whole. One pure check refuses any vector of another identity, whether it is written or used to search, and its failure names the two models, and which parts of the identity differ, but never a digest, a vector or an entry. To change the model, the store builds a complete new set of vectors for entries, terms and phrases beside the old set, and one write to the store's metadata makes the new set current together with the new identity; until that write the old set serves every read, and a failure before it leaves it untouched.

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
**Owns:** `sc6` (Re-embedding contract)
**Consumes:** `sc1` (Entry write contract), `sc3` (Phrase graph contract)

**Adjacent scope (owned by other stories — do NOT implement here):**
- `s1`: The new backend package core/store_lancedb with its entries and history tables, the checkpoint and project tables, atomic application of a change and the single-writer precondition. The safe-name encoding of user ids and the SQL-free filter construction used by every query. The embedding identity pin. The in-memory implementation and the shared contract test that both implementations run. Also the architecture-table rows for core/store_lancedb, core/retrieval and core/maintenance, and the lancedb and Arrow dependencies. Because this is the XL story, the LLD should split its work into the reopened definitions, the backend skeleton and the contract test, without changing the Epic's graph. — owns `sc1`, `sc2`
- `s2`: The phrases and edges tables, keying of phrases by normalized text, storing an entry's phrases and links in the same atomic change as the entry, the rebuild from stored entries, and the way the edge table leaves room for a provenance table later. — owns `sc3`
- `s3`: Vector search over entries and phrases, keyword search over tagged names with loose matching and exact-first ranking, the fetch limits, the result limit, the optional threshold and the cut counts. The pure core/retrieval package begins here with the limits, ranking and cut rules. — owns `sc4`
- `s4`: In core/retrieval: the walk over meaning edges with best-path score, per-hop factor and depth, the return of an exception with the rule it limits, and the preferred-only filter for competing entries (asking user's own entry first, then the latest stated). The filter is a pure function that module 6 also calls on merged results. Defaults for depth and factor are settings values, replaced after the quality story.
- `s5`: Proving every read goes through the visibility rule, including reads through shared phrase edges, the case-insensitive treatment of user ids, and the refusal of personal entries by a store whose mode does not accept them.
- `s7`: The pure maintenance rules in core/maintenance, the move of retired entries to history without vectors and phrase links, purging, removal of old table versions, and the scheduled call to compact through the indexer thread. — owns `sc5`
- `s8`: Deleting a project's entries, history and search data in the order the maintenance rules set, removing phrases left without entries, leaving global entries and other projects untouched, and completing after a failure.
- `s9`: Opening the store for each mode from settings, the written statement of what is built first and what each later mode needs, and a check against the ports that the sync, server and quality work can be added without a change to the stored shape.

## 2. Contract details

**Surface level:** internal-shared

### 2.1 `require_same_identity`

```typescript
def require_same_identity(pinned: EncoderFingerprint | None, offered: EncoderFingerprint, field: str) -> None
```

**Parameters:**
- `pinned: EncoderFingerprint | None` — The identity the store holds, or None when the store has not pinned one yet.
- `offered: EncoderFingerprint` — The identity of the vector being written or searched with.
- `field: str` — The name of the argument the vector came in, such as 'additions.vector.fingerprint' or 'vector', so the failure names where it was found.

**Returns:** `None` — Nothing; the call returns when the offered identity may be used with the store.

**Errors:**
- `Failure(invalid_input)` when pinned is not None and offered is not equal to it. The message names field, the two model names (pinned and offered, as provider/model) and the names of the identity fields that differ, such as 'dimension' or 'model_digest'; it never holds a digest, a quantization value, a vector or an entry.
- `Failure(invalid_input)` when offered is not an EncoderFingerprint, or pinned is neither None nor an EncoderFingerprint.

**Postconditions:**
- Pure: it reads no store and no file.
- When pinned is None the call returns, because there is nothing to compare; a write then pins the offered identity (s1) and a search finds nothing to search.
- Two identities with the same model name and a different digest are refused, and the message names 'model_digest' as the field that differs.

### 2.2 `EntrySearch.nearest_entries`

```typescript
def nearest_entries(self, eligibility: Eligibility, vector: StoredVector, kind: EntryKind | None, limit: int) -> tuple[ScoredEntry, ...]
```

**Parameters:**
- `eligibility: Eligibility` — As in s3.
- `vector: StoredVector` — The vector of the phrase; its fingerprint is checked against the store's pin before anything is read.
- `kind: EntryKind | None` — As in s3.
- `limit: int` — As in s3.

**Returns:** `tuple[ScoredEntry, ...]` — As in s3; empty when the store has pinned no identity yet.

**Errors:**
- `Failure(invalid_input)` when vector.fingerprint is not the store's pin; raised by require_same_identity with field 'vector', before any table is read, so no result is returned.
- `Failure(backend_failed)` when As in s3.

**Postconditions:**
- The pin and the tables read are of one generation: the store takes one snapshot of the current generation at the start of the call and uses it for both.

### 2.3 `EntrySearch.nearest_phrases`

```typescript
def nearest_phrases(self, vector: StoredVector, limit: int, offset: int) -> tuple[PhraseMatch, ...]
```

**Parameters:**
- `vector: StoredVector` — The vector of the phrase; checked as above.
- `limit: int` — As in s3.
- `offset: int` — As in s3.

**Returns:** `tuple[PhraseMatch, ...]` — As in s3.

**Errors:**
- `Failure(invalid_input)` when vector.fingerprint is not the store's pin; the refusal is the same as above.
- `Failure(backend_failed)` when As in s3.

**Postconditions:**
- Reads the phrases table of the snapshot's generation only.

### 2.4 `EntrySearch.entries_named`

```typescript
def entries_named(self, eligibility: Eligibility, vector: StoredVector, names: Sequence[str], kind: EntryKind | None, limit: int) -> tuple[ScoredEntry, ...]
```

**Parameters:**
- `eligibility: Eligibility` — As in s3.
- `vector: StoredVector` — Used to score the entries found by name; checked as above, so a name search with a vector of another model fails like any other search.
- `names: Sequence[str]` — As in s3.
- `kind: EntryKind | None` — As in s3.
- `limit: int` — As in s3.

**Returns:** `tuple[ScoredEntry, ...]` — As in s3.

**Errors:**
- `Failure(invalid_input)` when vector.fingerprint is not the store's pin.
- `Failure(backend_failed)` when As in s3.

**Postconditions:**
- A refusal returns no entry found by name either.

### 2.5 `EntrySearch.nearest_in_scope`

```typescript
def nearest_in_scope(self, eligibility: Eligibility, scope: ScopeKey, vector: StoredVector, limit: int) -> tuple[ScoredEntry, ...]
```

**Parameters:**
- `eligibility: Eligibility` — As in s5.
- `scope: ScopeKey` — As in s5.
- `vector: StoredVector` — The vector of the new entry; checked as above.
- `limit: int` — As in s5.

**Returns:** `tuple[ScoredEntry, ...]` — As in s5.

**Errors:**
- `Failure(invalid_input)` when vector.fingerprint is not the store's pin, or the errors of s5.
- `Failure(backend_failed)` when As in s5.

**Postconditions:**
- The identity check is made before the scope is read, so the order of errors is the same in both stores.

### 2.6 `EntryWriter.apply`

```typescript
def apply(self, change: Change) -> ChangeResult
```

**Parameters:**
- `change: Change` — As in s1.

**Returns:** `ChangeResult` — As in s1.

**Errors:**
- `Failure(invalid_input)` when As in s1; the refusal of another identity is now raised by require_same_identity with field 'additions.vector.fingerprint' and names the two models, and it is the first check, before any id or scope check, so the same change always gives the same failure.
- `Failure(backend_failed)` when As in s1.

**Preconditions:**
- As in s1: called only by the indexer thread.

**Postconditions:**
- A refused change stores nothing and leaves the checkpoint where it was.
- The terms of an addition share the fingerprint of its vector (Addition checks it), so one check covers all vectors of a change.

### 2.7 `Reembedder.pinned`

```typescript
def pinned(self) -> EncoderFingerprint | None
```

**Returns:** `EncoderFingerprint | None` — The identity of the current generation, or None when the store has pinned none.

**Errors:**
- `Failure(backend_failed)` when The metadata cannot be read.

**Postconditions:**
- Lets a caller decide whether a configured model differs from the store's before it calls replace_vectors.

### 2.8 `Reembedder.replace_vectors`

```typescript
def replace_vectors(self, next: EncoderFingerprint, vectors_for: Callable[[Sequence[str]], Sequence[StoredVector]]) -> ReembedResult
```

**Parameters:**
- `next: EncoderFingerprint` — The identity of the new set of vectors.
- `vectors_for: Callable[[Sequence[str]], Sequence[StoredVector]]` — Embeds a batch of document texts and returns one vector per text in order, each of identity next. The caller supplies it from its embedder; the store never loads a model.

**Returns:** `ReembedResult` — What was done: status 'replaced' or 'unchanged' (next already is the pin), and the counts of entries, terms and phrases written to the new generation.

**Errors:**
- `Failure(invalid_input)` when next is not an EncoderFingerprint, its dtype is not float16, float32 or float64 (as in s1), or vectors_for returned a wrong count, a vector of an identity other than next, or a vector that does not fit next. The message names 'next' or 'vectors_for' and a position, never a text.
- `Failure(backend_failed)` when A table of the new generation cannot be written, the switch cannot be written, or vectors_for raised an error that is not a Failure; the cause is not repeated.
- `Failure(request_failed)` when vectors_for raised a Failure of this kind or of server_unreachable or unavailable; the Failure is raised again as it is, so the caller sees why the embedder failed.

**Preconditions:**
- Called only on the indexer thread, so no apply runs while it works (k2).
- next differs from the pin, or the call returns 'unchanged' at once and writes nothing.

**Postconditions:**
- Until the switch is written every read and write uses the old generation and its pin; after it every read and write uses the new one.
- A failure at any point before the switch leaves the old generation and the pin as they were; repeating the call starts the new generation again.
- The edges, entry links, history, checkpoints and projects are not touched.
- The tables of the old generation are removed after the switch; a failure to remove them does not fail the call, and the next call removes them first.
- Every active and retired entry held, every term and every phrase of the old generation has one vector in the new one, and none other.

### 2.9 `plan_reembedding`

```typescript
def plan_reembedding(entry_texts: Mapping[str, str], term_texts: Mapping[tuple[str, str], str], batch_size: int) -> ReembedPlan
```

**Parameters:**
- `entry_texts: Mapping[str, str]` — The text each held entry is embedded from, by entry id.
- `term_texts: Mapping[tuple[str, str], str]` — The text of each term, by entry id and term key.
- `batch_size: int` — How many texts to give vectors_for at once; at least one.

**Returns:** `ReembedPlan` — The distinct texts to embed, once each, split into batches in a fixed order, and the map from every entry and term to the text whose vector it takes.

**Errors:**
- `Failure(invalid_input)` when batch_size is below one, or a text is blank.

**Postconditions:**
- The same input gives the same batches in the same order.
- A text shared by an entry and several terms is embedded once.
- Pure: it reads no store.

### 2.10 `require_vectors_for`

```typescript
def require_vectors_for(texts: Sequence[str], vectors: Sequence[StoredVector], next: EncoderFingerprint) -> None
```

**Parameters:**
- `texts: Sequence[str]` — The batch that was given to vectors_for.
- `vectors: Sequence[StoredVector]` — What vectors_for returned.
- `next: EncoderFingerprint` — The identity every vector must have.

**Returns:** `None` — Nothing; the call returns when there is one vector per text and each is of identity next.

**Errors:**
- `Failure(invalid_input)` when The counts differ, or a vector's fingerprint is not next; the message names 'vectors_for' and the position, and for an identity the two model names, never a text.

**Postconditions:**
- Pure: it is the only place the returned batch is checked, so the fake and the backend cannot differ.

## 3. Data model changes

### 3.1 `core/common/embedding_identity.py` — new

A new module in core/common that holds require_same_identity and differing_fields(a, b), which lists the names of the identity fields that differ. It imports only EncoderFingerprint and Failure.

**Call sites:**
- `src/agent_pfc/core/common/embedding.py`
- `src/agent_pfc/core/common/failures.py`

### 3.2 `core/common/reembedding.py` — new

A new module in core/common that holds the Reembedder protocol (pinned, replace_vectors), ReembedResult (status, entries, terms, phrases), ReembedPlan, plan_reembedding and require_vectors_for. It imports only core/common and core/utils and names no product.

**Call sites:**
- `src/agent_pfc/core/common/storage.py`
- `src/agent_pfc/core/common/embedding.py`

### 3.3 `store_meta` — field-add

Two rows are held with the pin: generation (a whole number as text, starting at 1 with the first pin) and pin (the fingerprint). They are written together by one merge_insert, so a reader sees either both old values or both new ones. The format number is unchanged.

```
store_meta(key, value)  -- keys: format, pin, + generation
```

**Call sites:**
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`

### 3.4 `entries, terms and phrases tables` — field-modify

Each of the three tables that hold a vector is named with the generation: entries_g<N>, terms_g<N>, phrases_g<N>. Their columns are those of s1, s2 and s3; the vector column is created at the dimension and type of the generation's pin. The edges, entry_links, history, checkpoints and projects tables have no vector and carry no generation.

```
- entries, terms, phrases
+ entries_g<N>, terms_g<N>, phrases_g<N>
```

**Call sites:**
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S003/LLD.md`

### 3.5 `EntryWriter.apply` — invariant-change

The refusal of a vector of another identity is raised by require_same_identity, which names the two models; it was raised by plan_change with only the field named. The refusal is the first check made. The set of refused changes is unchanged.

**Call sites:**
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- `src/agent_pfc/core/common/storage.py`

### 3.6 `EntrySearch` — invariant-change

Every method that takes a vector (nearest_entries, nearest_phrases, entries_named and, from s5, nearest_in_scope) calls require_same_identity with the pin of the snapshot it reads, before reading. The method list and the result types do not change.

**Call sites:**
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S003/LLD.md`
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S005/LLD.md`

### 3.7 `GenerationSnapshot` — new

A value held by each store: the generation number, the pin and the handles of the three vector tables of that generation. Every read takes the snapshot once at its start; replace_vectors builds the next one and replaces the reference after the switch is written, so a read never sees a pin of one generation and tables of another. In the LanceDB store it lives in core/store_lancedb; the in-memory store keeps the same value over lists.

**Call sites:**
- `src/agent_pfc/core/common/storage.py`

## 4. Diagrams

- [Sequence diagram](./sequence-diagram.html)

## 5. Interaction with shared contracts

| Contract | Role | How |
| :--- | :--- | :--- |
| `sc6` | implements | Reembedder is defined as the HLD sketches it, replace_vectors(next, vectors_for), with two refinements: the result is a ReembedResult with counts, and pinned() lets a caller see the pin. Both stores implement it; the backend moves rows and the pure plan decides batches and checks what vectors_for returned. |
| `sc1` | consumes | apply is used as s1 defines it. Its identity refusal is made by the shared function and names the models; the pin, which s1 holds in store_meta, gains a generation beside it. The first change that pins creates generation 1. No field of Change, Addition or ChangeResult changes. |
| `sc3` | consumes | The phrases table is rebuilt in the new generation from the new term vectors with the derive_graph rule of s2, so a phrase shared by several entries takes the vector of the entry with the least id, as in s2. The edges table is not read or written, because it holds no vector and the same terms give the same edges. neighbours and rebuild_from_entries use the current generation's tables. |

## 6. Error paths

**Error cases**

- **A change is applied whose vector is of another embedding identity than the pin** (recoverable)
  - Detection: plan_change calls require_same_identity(pinned, addition.fingerprint, 'additions.vector.fingerprint') as its first check and the identities are not equal.
  - Response: Failure(invalid_input) naming the field, the two model names and the identity fields that differ, never a digest or an entry; nothing is written and the checkpoint is not moved.
  - User impact: The indexer sees why the change was refused and the stored vectors stay as they were; the caller must re-embed (replace_vectors) or use the stored model.
- **A search is made with a vector of another identity than the pin** (recoverable)
  - Detection: Each of nearest_entries, nearest_phrases, entries_named and nearest_in_scope calls require_same_identity with the pin of its snapshot before it reads any table.
  - Response: Failure(invalid_input) naming 'vector' and the two models; no result is returned, not even the entries found by name.
  - User impact: A retrieval after a model change fails visibly, with the models named, and does not return a mix of vectors.
- **vectors_for returns the wrong number of vectors, or a vector of an identity other than next** (recoverable)
  - Detection: require_vectors_for compares the batch with the texts it was given and each fingerprint with next.
  - Response: Failure(invalid_input) naming 'vectors_for' and the position; the new generation's tables are left as a partial leftover and the switch is not written.
  - User impact: The old set still serves every read; the caller fixes its embedder and calls replace_vectors again, which starts the new generation over.
- **vectors_for raises an error while a batch is embedded, for example the embedding server is unreachable** (recoverable)
  - Detection: The call to vectors_for in the loop over batches raises.
  - Response: A Failure of kind request_failed, server_unreachable or unavailable is raised again as it is; any other error becomes Failure(backend_failed) without repeating its message. Nothing is switched.
  - User impact: The old set stays current; the caller can try again later and the work is done again from the start.
- **A table of the new generation cannot be written, for example the disk is full** (recoverable)
  - Detection: The write of entries_g<N+1>, terms_g<N+1> or phrases_g<N+1> raises.
  - Response: Failure(backend_failed); the switch is not written, so the pin and the generation are unchanged, and the partial new tables are removed or overwritten by the next attempt.
  - User impact: Re-embedding stops with the old set whole and usable; more disk is needed for both sets at once.
- **The switch write to store_meta fails or the process stops after the new tables are complete and before it** (recoverable)
  - Detection: The merge_insert on store_meta raises, or on the next open store_meta still holds the old generation while tables of a later generation exist.
  - Response: On failure the call raises Failure(backend_failed) and the old generation stays current. After a stop, the open finds tables of a generation other than the current one and the next replace_vectors removes them before it starts.
  - User impact: The old set is current after a restart; the work done is lost and repeated.
- **The switch is written but removing the old generation's tables fails** (recoverable)
  - Detection: drop_table of an old table raises after the switch.
  - Response: The failure is recorded through the activity recorder as a count and not raised; the new generation is current and the old tables remain as stale files until the next replace_vectors removes any table of a generation other than the current one.
  - User impact: Disk is used by the old set for longer; search and writes are not affected.
- **replace_vectors is called while an apply runs, or from a thread other than the indexer thread** (recoverable)
  - Detection: The single-writer check of s1 finds another write in progress, as for apply.
  - Response: Failure(backend_failed) as in s1; nothing is written.
  - User impact: The caller must call it from the indexer thread; it is not a runtime path for a user.
- **next has a dtype or dimension the tables cannot hold** (recoverable)
  - Detection: next.dtype is not float16, float32 or float64 when the new tables are created, as s1 checks for a pin.
  - Response: Failure(invalid_input) naming 'next'; no table is created.
  - User impact: The configured embedder cannot be used with this store.

**Edge cases**

| Input | Expected |
| :--- | :--- |
| A store that has pinned no identity is searched with any vector | The search returns an empty result and does not fail, since there is nothing to compare with; the first change that pins creates generation 1. |
| replace_vectors is called with an identity equal to the pin | It returns 'unchanged' with zero counts and writes nothing, so a repeated call after success is harmless. |
| Two identities have the same model name and a different model digest, or a different backend version | They are not equal; the failure names the differing field ('model_digest' or 'backend_version') beside the two equal model names, and shows no digest value. |
| The new model has another dimension or dtype than the old one | The new tables are created at the new dimension and type, and the old tables are unchanged until the switch; no vector of one size is written into the other. |
| An empty store (a pin but no entries) is re-embedded | The new generation is created empty at the new type and the switch is written, so the pin changes and the next change must use the new identity. |
| A store holds retired entries that have not yet been compacted | They are re-embedded with the active entries, since their rows keep a vector until s7 moves them to history; entries already in history have no vector and are not touched. |
| An entry text and one of its terms are the same text, or several terms share a text | The text is embedded once and its vector is used for each row that holds it. |
| A phrase is shared by several entries | The new phrases table holds it once, with the vector of the entry with the least id, as s2 derives it. |
| A reader calls nearest_entries just before the switch and another just after | The first uses the old generation's pin and tables, the second the new generation's; neither sees the pin of one and the tables of the other. |
| A read started before the switch is still running when the old tables are dropped | It finishes on the handle it holds in the same process; a handle in another process is not covered and is recorded as an open question. |
| replace_vectors is called after a crashed earlier attempt left tables of the next generation | They are removed first, and the new generation is built from nothing. |
| The Entry.provenance.embedding_model of entries made with the old model | It is not changed; only a retirement changes an entry, and the pin is what says which model the vectors are of. |

**Invariants to preserve**

- Entries embedded by different embedding models are never mixed; changing the model means re-embedding. [[c11]]
- One indexer thread is the only writer, and the store accepts new entries only as active with an unused id. [[c3]]
- The search index only indexes entries and can be rebuilt from them, because the entries are the record. [[c4]]

## 7. Test strategy

**Test framework:** `pytest, with mypy for types, as the project already runs; test files named test_*.py under tests/, shared fakes in plain modules beside them (fake_embedder.py, protocol_checks.py), and the store contract module run against both stores through one fixture`

**Test levels**

- **unit** — Prove the pure rules: the identity check, the plan of batches and the check of what the embedder returned.
  - Subjects: `tests/test_embedding_identity.py: require_same_identity accepts an equal identity and a None pin; refuses another model, another dimension, another dtype, a different model digest and a different backend version; the message holds both model names and the names of the differing fields and never a digest, a quantization value or a text`, `tests/test_reembedding.py: plan_reembedding gives the same batches in the same order, embeds a shared text once, refuses a batch size below one and a blank text`, `tests/test_reembedding.py: require_vectors_for refuses a wrong count and a vector of another identity and names the position, never a text`, `tests/test_architecture.py: embedding_identity.py and reembedding.py import only core/common and core/utils and no storage library`
  - Fixtures: `tests/fake_embedder.py for fingerprints, with a second embedder of another model name, of another dimension and of the same name with another digest`
- **contract** — One suite run against the in-memory store and the LanceDB store so both refuse and replace in the same way.
  - Subjects: `tests/test_store_contract.py, identity section: apply refuses an addition of another identity with a failure that names both models, stores nothing and leaves the checkpoint where it was`, `every port that takes a vector (nearest_entries, nearest_phrases, entries_named, nearest_in_scope) fails with a vector of another identity and returns no result, and returns an empty result on a store with no pin`, `replace_vectors on a populated store: after it, every active and retired entry, term and phrase has a vector of the new identity, a search with the new embedder returns what the old one did for the same fake texts, and a search or a write with the old identity is refused`, `replace_vectors with another dimension and with another dtype`, `a failure injected into vectors_for, into each write of the new generation and into the switch in turn: the old set answers every read as before, the pin is unchanged, and repeating the call completes`, `replace_vectors with the identity already held returns 'unchanged' and writes nothing`, `a leftover generation from a crashed attempt is removed by the next call`, `entries, edges, history, checkpoints and projects are read the same before and after`
  - Fixtures: `tests/test_store_contract.py fixture that runs each test against both stores`, `tests/fake_embedder.py with two embedders of different identity, and a vectors_for that fails on a chosen batch`, `a store populated with entries, terms, phrases shared by several entries and a retired entry`
- **integration** — Prove the generation switch survives a close and a reopen, and that a read never sees a mixed generation.
  - Subjects: `tests/test_store_lancedb.py: close and reopen after a completed replace: the new pin and tables are current; reopen after a crash before the switch: the old pin and tables are current and the leftover is removed by the next replace`, `tests/test_store_lancedb.py: a thread searches in a loop while another calls replace_vectors; every search either completes on the old identity with the old vectors or fails because it used the old identity after the switch, and none returns a mix`, `store_meta holds the generation and the pin written by one merge_insert, and the old generation's tables are dropped after the switch`, `a failure to drop an old table after the switch does not fail the call`
  - Fixtures: `a LanceDB store in a temporary directory`, `a hook that raises at a chosen step inside the backend, as in the s1 tests`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_embedding_identity.py::test_a_vector_of_another_model_is_refused_and_both_models_are_named`, `tests/test_store_contract.py::test_apply_refuses_another_identity_and_keeps_what_is_held[memory]`, `tests/test_store_contract.py::test_apply_refuses_another_identity_and_keeps_what_is_held[lancedb]` |
| `ac2` | `tests/test_store_contract.py::test_every_vector_port_refuses_another_identity_and_returns_nothing[memory]`, `tests/test_store_contract.py::test_every_vector_port_refuses_another_identity_and_returns_nothing[lancedb]`, `tests/test_store_contract.py::test_a_store_with_no_pin_returns_an_empty_search` |
| `ac3` | `tests/test_store_contract.py::test_replace_vectors_gives_every_row_a_vector_of_the_new_identity[memory]`, `tests/test_store_contract.py::test_replace_vectors_gives_every_row_a_vector_of_the_new_identity[lancedb]`, `tests/test_store_contract.py::test_a_failure_before_the_switch_leaves_the_old_set_usable[memory]`, `tests/test_store_contract.py::test_a_failure_before_the_switch_leaves_the_old_set_usable[lancedb]`, `tests/test_store_lancedb.py::test_a_search_during_replace_never_sees_a_mixed_generation`, `tests/test_store_lancedb.py::test_a_crash_before_the_switch_leaves_the_old_generation_current` |

## 8. Alternatives considered

### 8.1 a1: Shared identity check and generation tables flipped by one write — **CHOSEN**

One pure check refuses any other identity on every write and search; re-embedding builds the new vector tables beside the old and a single store_meta write makes them current.

A pure function require_same_identity(pinned, offered, field) in core/common (new module embedding_identity.py) is the one refusal, used by plan_change on write and by every port that takes a vector on search; it raises Failure(invalid_input) naming the field and the two model names (provider/model), and never a digest, vector or entry. The three vector tables (entries, terms, phrases) are named with a generation number held in store_meta beside the pin: the live tables are entries_g<N>, terms_g<N>, phrases_g<N>. Reembedder.replace_vectors(next, vectors_for) reads every active and retired entry text and term text, calls vectors_for in batches, writes the new vectors into tables of generation N+1 (a leftover of a failed earlier attempt is overwritten), checks every row against the new fingerprint, rebuilds phrases from the new terms with the s2 derive_graph, and then makes one merge_insert on store_meta that sets the generation and the pin together (a spike showed it is one table version and a second connection sees both values). Readers hold the table handles of the generation they opened and keep reading the old set until they reopen; the old generation's tables are dropped after the flip. A pure plan function in core/common decides batches, what must be re-embedded and the check that every row has a new vector, so the backend only moves rows. The edges table holds no vectors and is untouched.

### 8.2 a2: Refusal only; re-embedding by building a new store

Add the identity check on write and search and leave a model change to the operator, who re-embeds by writing a new store from the entries.

Only the shared identity check is added (same function as a1, used on write and search). Replacing the model is not a call of the store: the caller makes a new store directory, writes every entry again through apply with the new vectors, and points the server at it. The store has no replace step, so no table naming changes, and the all-or-nothing behaviour is the caller's.

**Rejected because:** Cheapest, but it violates ac3 and sc6: there would be no replace step at all, and a hand copy of checkpoints and history risks k2.

### 8.3 a3: Build a whole new store directory and swap it in

The re-embedder copies the store into a new directory with new vectors and then swaps the directories.

Reembedder.replace_vectors opens a second store directory next to the first, copies the entries (all statuses), history, checkpoints, projects and edges with new vectors, rebuilds phrases, and then renames the directories so the new one takes the old one's name. The old directory is kept until removed. Table names stay as in s1 and s2.

**Rejected because:** Keeps table names but copies every table, needs a directory rename that differs on Windows and breaks open holders, and writes a second store beside the live one (partial on ac3, sc6 and k2).

## 9. References

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-the-entry-and-its-scope`
- **[[c3]]** `doc` `docs/REQUIREMENTS.md#13-store`
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c11]]** `doc` `docs/REQUIREMENTS.md#8-models-and-installation`
- **[[c12]]** `code` `src/agent_pfc/core/common/embedding.py`
- **[[c13]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- **[[c14]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- **[[c15]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S003/LLD.md`
- **[[c16]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S005/LLD.md`

## 10. Open questions

- HLD amendment. This LLD changes definitions that other stories own and refines the HLD: the three vector tables of s1, s2 and s3 are named with a generation (entries_g<N>, terms_g<N>, phrases_g<N>) and s7 and s8 must use the current generation's names, not fixed ones; s1's refusal of another identity moves to a shared function that names the two models, while the HLD says a refusal names the field and never repeats the value (a model name is configuration, not user data, and a digest is never named); and Reembedder gains pinned() and a ReembedResult beyond the HLD sketch. No amendment is filed; the user decides whether to file one, as for the s1 to s5 refinements.
- The switch was measured only in a spike of LanceDB 0.42.1 on macOS, outside the project: one merge_insert on a two-row table changed both values in one table version, and a handle opened before drop_table kept reading. File removal with an open handle on Windows, other machines and large tables are not measured; Linux and Windows testing is the user's, on another machine.
- Only a reader in the same process is covered during the switch. A reader in another process (a second reader of the same directory) holds table handles of the old generation and fails or reads stale data after the old tables are dropped until it reopens. s9 opens the store for each mode and says whether more than one process may read one directory.
- replace_vectors runs on the indexer thread for the whole time it takes to embed every text, so no change is applied meanwhile. Sessions resume from their checkpoints, but the wait can be long for a large store. A partial new generation is not reused, so a failure repeats all the work; resuming a half-built generation is not designed.
- Re-embedding needs room for both sets at once and the store does not check free disk before it starts.
- Who notices that the configured embedding model differs from the pin, and when it calls replace_vectors, belongs to the memory server and the daemon (modules 6 and 10) and to the startup in s9; this story gives them pinned() and replace_vectors and nothing more.
- Entry.provenance.embedding_model stays as extracted and is not changed by re-embedding, so after a change of model it can name a model other than the pin. Only the pin says which model the vectors are of.

## Citations

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-the-entry-and-its-scope`
- **[[c3]]** `doc` `docs/REQUIREMENTS.md#13-store`
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c11]]** `doc` `docs/REQUIREMENTS.md#8-models-and-installation`
- **[[c12]]** `code` `src/agent_pfc/core/common/embedding.py`
- **[[c13]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- **[[c14]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- **[[c15]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S003/LLD.md`
- **[[c16]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S005/LLD.md`
