<!-- insrc:artifact LLD-5579d26c8d62e65f-s6 -->

# LLD: STORY-5579d26c8d62e65f-s6 — Keep embedding models apart

## Summary

**Epic:** `keep-memory-durable-searchable-store`
**HLD base run:** `wf-1797861148076-xr2ig4`
**HLD effective hash:** `1f56ef3cc616...`
**Tracker:** [subhagho/agent-pfc#47](https://github.com/subhagho/agent-pfc/issues/47)

This story keeps one embedding model in a store and lets that model be replaced as a whole. One pure check refuses any vector of another identity, whether it is written or used to search, and its failure names the two models and the fields that differ, but never a digest, a vector or an entry. To change the model, the store builds a complete new set of vectors for its entries, terms and phrases beside the old set, and one write to the store's metadata makes the new set current together with the new identity. Until that write the old set serves every read, and a failure before it leaves the old set whole.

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
- `pinned: EncoderFingerprint | None` — The identity the store holds, or None when it has pinned none yet.
- `offered: EncoderFingerprint` — The identity of the vector being written or searched with.
- `field: str` — The name of the argument the vector came in, such as 'additions.vector.fingerprint' or 'vector', so the failure names where it was found.

**Returns:** `None` — Nothing; the call returns when the offered identity may be used with the store.

**Errors:**
- `Failure(invalid_input)` when pinned is not None and offered is not equal to it; the message names field, the two model names as provider/model and the names of the identity fields that differ (such as dimension or model_digest), and never holds a digest, a quantization value, a vector or an entry
- `Failure(invalid_input)` when offered is not an EncoderFingerprint, or pinned is neither None nor an EncoderFingerprint

**Postconditions:**
- Pure: it reads no store and no file; lives in core/common/embedding_identity.py
- When pinned is None it returns, since there is nothing to compare; a write then pins the offered identity and a search finds nothing to search
- Two identities with the same model name and a different digest are refused and the message names model_digest as the field that differs

### 2.2 `differing_fields`

```typescript
def differing_fields(a: EncoderFingerprint, b: EncoderFingerprint) -> tuple[str, ...]
```

**Parameters:**
- `a: EncoderFingerprint` — One identity.
- `b: EncoderFingerprint` — The other identity.

**Returns:** `tuple[str, ...]` — The names of the fields of EncoderFingerprint in which a and b differ, in the order the class declares them; empty when they are equal.

**Errors:**
- `Failure(invalid_input)` when a or b is not an EncoderFingerprint

**Postconditions:**
- Pure; returns names only, never values
- An absent digest or quantization differs from a present one

### 2.3 `Reembedder.pinned`

```typescript
def pinned(self) -> EncoderFingerprint | None
```

**Returns:** `EncoderFingerprint | None` — The identity of the current generation, or None when the store has pinned none.

**Errors:**
- `Failure(backend_failed)` when The metadata cannot be read

**Postconditions:**
- Lets a caller decide whether a configured model differs from the store's before it calls replace_vectors
- Reads the current generation's pin once, from one snapshot

### 2.4 `Reembedder.replace_vectors`

```typescript
def replace_vectors(self, next: EncoderFingerprint, vectors_for: Callable[[Sequence[str]], Sequence[StoredVector]]) -> ReembedResult
```

**Parameters:**
- `next: EncoderFingerprint` — The identity of the new set of vectors.
- `vectors_for: Callable[[Sequence[str]], Sequence[StoredVector]]` — Embeds a batch of document texts and returns one vector per text, in order, each of identity next. The caller supplies it from its embedder; the store never loads a model.

**Returns:** `ReembedResult` — What was done: status 'replaced' or 'unchanged' (next already is the pin), the counts of entries, terms and phrases written to the new generation, and old_tables_left, the number of old-generation tables that could not be removed.

**Errors:**
- `Failure(invalid_input)` when next is not an EncoderFingerprint, or vectors_for returned a wrong count or a vector of an identity other than next; the message names 'next' or 'vectors_for' and a position, never a text
- `Failure(backend_failed)` when A table of the new generation cannot be written, the switch cannot be written, the new tables do not hold the counts the plan expects, another write is in progress, or vectors_for raised an error that is not a Failure; the cause is not repeated
- `Failure (as raised by vectors_for)` when vectors_for raised a Failure of any kind; it is raised again as it is, so the caller sees why the embedder failed

**Preconditions:**
- Called only on the indexer thread, so no apply runs while it works (k2)
- next differs from the pin, or the call returns 'unchanged' at once and writes nothing

**Postconditions:**
- Takes the writer guard; it is a row of s1's WRITE_METHODS table
- Until the switch is written every read and write uses the old generation and its pin; after it every read and write uses the new one
- A failure at any point before the switch leaves the old generation and the pin as they were; repeating the call starts the new generation again from nothing
- On a store with no pin it creates generation 1 empty at next's dimension and type, pins next and returns replaced with zero counts
- Every row that has a vector (active, and retired not yet compacted) and every term of those entries gets one vector of identity next; a blank stub with a null vector is copied with a null vector; the phrases are derived with derive_graph from the terms of all stored entries
- The history, edges, entry_links, checkpoints and projects tables are not touched
- Old-generation tables are removed after the switch; one that cannot be removed is counted in old_tables_left and does not fail the call, and the next call removes any table of a generation other than the current one first

### 2.5 `plan_reembedding`

```typescript
def plan_reembedding(entry_texts: Mapping[str, str], term_texts: Mapping[tuple[str, str], str], batch_size: int) -> ReembedPlan
```

**Parameters:**
- `entry_texts: Mapping[str, str]` — The text each entry with a vector is embedded from, by entry id.
- `term_texts: Mapping[tuple[str, str], str]` — The text of each term of those entries, by entry id and term key.
- `batch_size: int` — How many texts to give vectors_for at once; at least one.

**Returns:** `ReembedPlan` — The distinct texts to embed, once each, in a fixed order, split into batches, and the map from every entry and term to the text whose vector it takes.

**Errors:**
- `Failure(invalid_input)` when batch_size is below one, or a text is blank; the message names the argument and the position, never the text

**Postconditions:**
- Pure: it reads no store
- The same input gives the same batches in the same order
- A text shared by an entry and several terms is embedded once

### 2.6 `require_vectors_for`

```typescript
def require_vectors_for(texts: Sequence[str], vectors: Sequence[StoredVector], next: EncoderFingerprint) -> None
```

**Parameters:**
- `texts: Sequence[str]` — The batch that was given to vectors_for.
- `vectors: Sequence[StoredVector]` — What vectors_for returned.
- `next: EncoderFingerprint` — The identity every vector must have.

**Returns:** `None` — Nothing; the call returns when there is one vector per text and each is of identity next.

**Errors:**
- `Failure(invalid_input)` when The counts differ, or a vector's fingerprint is not next; the message names 'vectors_for' and the position, and for an identity the two model names, never a text

**Postconditions:**
- Pure: it is the only place the returned batch is checked, so the in-memory store and the backend cannot differ

## 3. Data model changes

### 3.1 `core/common/embedding_identity.py` — new

A new module in core/common that holds require_same_identity and differing_fields. It imports only EncoderFingerprint and Failure.

**Call sites:**
- `src/agent_pfc/core/common/embedding.py`
- `src/agent_pfc/core/common/failures.py`

### 3.2 `core/common/reembedding.py` — new

A new module in core/common that holds the Reembedder protocol (pinned, replace_vectors), ReembedResult (status, entries, terms, phrases, old_tables_left), ReembedPlan, plan_reembedding and require_vectors_for. It imports only core/common and core/utils and names no product. ReembedResult carries a count where an activity record might be expected, because the store takes no recorder and its caller records counts.

**Call sites:**
- `src/agent_pfc/core/common/storage.py`
- `src/agent_pfc/core/common/embedding.py`

### 3.3 `store_meta` — invariant-change

s1 lists generation among the one list of keys. The two rows generation (a whole number as text, 1 with the first pin) and pin (the fingerprint) are written together by one merge_insert, so a reader sees both old values or both new ones. The first pin writes generation 1; replace_vectors writes N+1 with the new pin. The format number is unchanged.

```
store_meta(key, value)  -- generation and pin always written together
```

**Call sites:**
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`

### 3.4 `entries, terms and phrases tables` — field-modify

Each of the three tables that hold a vector is named with its generation: entries_g<N>, terms_g<N>, phrases_g<N>, from the first pin. Their columns are those of s1, s2 and s3 (including names_text and name_keys and their indexes, which are created on the new table before the switch); the vector column is created at the dimension and type of the generation's pin. The edges, entry_links, history, checkpoints and projects tables have no vector and carry no generation.

```
- entries, terms, phrases
+ entries_g<N>, terms_g<N>, phrases_g<N>
```

**Call sites:**
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S003/LLD.md`

### 3.5 `EntryWriter.apply` — invariant-change

The refusal of a vector of another identity is raised by require_same_identity, which names the two models; it was raised by plan_change with only the field named. It stays at s1's identity step, after the unchanged and out_of_sequence decision and before ids, scopes and mode, so a change applied before a model replacement is still unchanged. The set of refused changes does not change.

**Call sites:**
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- `src/agent_pfc/core/common/storage.py`

### 3.6 `EntrySearch` — invariant-change

Every method that takes a vector (nearest_entries, nearest_phrases and entries_named, with the signatures s3 gives them) calls require_same_identity with the pin of its snapshot before it reads, and returns an empty result when the store has pinned none. EntryStore.similar and Retrieval.retrieve reach the store only through these methods and fail the same way. There is no nearest_in_scope.

**Call sites:**
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S003/LLD.md`
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S005/LLD.md`

### 3.7 `GenerationSnapshot` — new

A value in core/store_lancedb (module generation.py): the generation number, the pin and the handles of the three vector tables of that generation, with a pure function that names the tables of a generation and one that lists held tables of a generation other than the current one. The in-memory test store keeps the same value over lists. Every read takes the snapshot once at its start; replace_vectors builds the next one and replaces the reference after the switch is written, so a read never sees a pin of one generation with tables of another. It is a backend detail and is not in core/common.

**Call sites:**
- `src/agent_pfc/core/common/storage.py`

### 3.8 `WRITE_METHODS` — field-add

s1's table of the store's writing methods gets the row replace_vectors, so the writer-guard test covers it.

```
+ replace_vectors (s6)
```

**Call sites:**
- `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`

## 4. Interaction with shared contracts

| Contract | Role | How |
| :--- | :--- | :--- |
| `sc6` | implements | Reembedder is defined as the HLD sketches it, replace_vectors(next, vectors_for), with two refinements: the result is a ReembedResult with counts, and pinned() lets a caller see the pin. Both stores implement it; the backend moves rows, and the pure plan decides batches and checks what vectors_for returned. The caller (module 6 or 10) decides when to call it and records the counts. |
| `sc1` | consumes | apply is used as s1 defines it, in s1's order of checks. Its identity refusal is made by the shared function and names the models; the pin, which s1 holds in store_meta, gains a generation beside it, and the first change that pins creates generation 1. No field of Change, Addition or ChangeResult changes. |
| `sc3` | consumes | The phrases table is rebuilt in the new generation with s2's derive_graph over the term records of all stored entries, active and retired not yet compacted, so a phrase shared by several entries takes the vector of the entry with the least id and the table stays consistent with the untouched edges table. The edges and entry_links tables are not read or written, because they hold no vector. neighbours, phrases and rebuild_from_entries use the current generation's tables. |

## 5. Error paths

**Error cases**

- **A change is applied whose vector is of another embedding identity than the pin** (recoverable)
  - Detection: plan_change calls require_same_identity(pinned, addition.vector.fingerprint, 'additions.vector.fingerprint') at its identity step, after the unchanged and out_of_sequence decision from the checkpoints, and the identities are not equal.
  - Response: Failure(invalid_input) naming the field, the two model names and the identity fields that differ, never a digest or an entry; nothing is written and the checkpoint is not moved.
  - User impact: The indexer sees why the change was refused and the stored vectors stay as they were; the caller must re-embed with replace_vectors or use the stored model.
- **A search is made with a vector of another identity than the pin** (recoverable)
  - Detection: Each of nearest_entries, nearest_phrases and entries_named calls require_same_identity with the pin of its snapshot before it reads any table; similar and retrieve reach the store only through these methods.
  - Response: Failure(invalid_input) naming 'vector' and the two models; no result is returned, not even the entries found by name.
  - User impact: A retrieval after a model change fails visibly, with the models named, and never returns a mix of vectors.
- **vectors_for returns the wrong number of vectors, or a vector of an identity other than next** (recoverable)
  - Detection: require_vectors_for compares the batch with the texts it was given and each fingerprint with next, after every batch.
  - Response: Failure(invalid_input) naming 'vectors_for' and the position; the partial tables of the new generation are left and the switch is not written.
  - User impact: The old set still serves every read; the caller fixes its embedder and calls replace_vectors again, which starts the new generation over.
- **vectors_for raises while a batch is embedded, for example the embedding server is unreachable** (recoverable)
  - Detection: The call to vectors_for in the loop over batches raises.
  - Response: A Failure of any kind is raised again as it is; any other exception becomes Failure(backend_failed) without repeating its message. Nothing is switched.
  - User impact: The old set stays current and the caller can try again later; the work is done again from the start.
- **A table of the new generation cannot be written, for example the disk is full** (recoverable)
  - Detection: The write of entries_g<N+1>, terms_g<N+1> or phrases_g<N+1>, or the creation of an index on it, raises and the backend wraps it.
  - Response: Failure(backend_failed); the switch is not written, so the pin and the generation are unchanged, and the partial tables are removed or overwritten by the next attempt.
  - User impact: Re-embedding stops with the old set whole and usable; more disk is needed for both sets at once.
- **The new tables do not hold the counts the plan expects** (recoverable)
  - Detection: Before the switch the backend counts the rows of each new table and compares them with the counts the plan and the stored records give (rows with a vector, stubs, terms, phrases).
  - Response: Failure(backend_failed) naming the table and not the rows; the switch is not written.
  - User impact: A copy that lost or doubled rows is never made current; the old set stays.
- **The switch write to store_meta fails, or the process stops after the new tables are complete and before it** (recoverable)
  - Detection: The merge_insert on store_meta raises, or on the next open store_meta still holds the old generation while tables of a later generation exist.
  - Response: On failure the call raises Failure(backend_failed) and the old generation stays current. After a stop, the next replace_vectors finds tables of a generation other than the current one and removes them before it starts.
  - User impact: The old set is current after a restart; the work done is lost and repeated.
- **The switch is written but removing the old generation's tables fails** (recoverable)
  - Detection: dropping an old table raises after the switch.
  - Response: The failure is not raised: the call returns replaced with old_tables_left set to the number of tables left, the new generation is current, and the next replace_vectors removes any table of a generation other than the current one first.
  - User impact: Disk is used by the old set for longer; search and writes are not affected, and the caller can record the count.
- **replace_vectors is called while another write runs, or from a thread other than the indexer thread** (recoverable)
  - Detection: The non-blocking writer guard of s1 finds itself held, as for apply.
  - Response: Failure(backend_failed) as in s1; nothing is written.
  - User impact: The caller must call it from the indexer thread; it is not a path for a user.
- **next has a dtype or dimension the tables cannot hold, or is not an EncoderFingerprint** (recoverable)
  - Detection: require_same_identity and the table creation check next before any table is made; an EncoderFingerprint already refuses a dtype that is not a floating type and a dimension below one.
  - Response: Failure(invalid_input) naming 'next'; no table is created.
  - User impact: The configured embedder cannot be used with this store.

**Edge cases**

| Input | Expected |
| :--- | :--- |
| A store that has pinned no identity is searched with any vector | The search returns an empty result and does not fail, since there is nothing to compare with. |
| replace_vectors on a store with no pin and no entries | It creates generation 1 empty at next's dimension and type, pins next in the same write that sets the generation, and returns replaced with zero counts; s1's first apply that pins creates generation 1 in the same way. |
| replace_vectors is called with an identity equal to the pin | It returns unchanged with zero counts and writes nothing, so a repeated call after success is harmless. |
| A change that was already applied is applied again after the model was replaced | It is unchanged, because the checkpoint comparison runs before the identity pin, and nothing is refused. |
| Two identities have the same model name and a different model digest, or a different backend version | They are not equal; the failure names the differing field beside the two equal model names and shows no digest value. |
| The new model has another dimension or dtype than the old one | The new tables are created at the new dimension and type, and the old tables are unchanged until the switch; no vector of one size is written into the other. |
| A blank stub whose vector is null | It is copied to the new table with a null vector and is not sent to vectors_for. |
| A retired entry that compaction has not yet moved to history | It is re-embedded with the active entries, since its row keeps a vector until s7 moves it; entries already in history have no vector and are not touched. |
| An entry text and one of its terms are the same text, or several terms share a text | The text is embedded once and its vector is used for each row that holds it. |
| A phrase is shared by several entries | The new phrases table holds it once, with the vector of the entry with the least id, as derive_graph derives it. |
| A phrase reachable only through a retired entry that has not been compacted | It stays in the new phrases table, since the phrases come from the terms of all stored entries; compaction removes it with its edges. |
| An empty store that has a pin but no entries is re-embedded | The new generation is created empty at the new type and the switch is written, so the pin changes and the next change must use the new identity. |
| A reader calls nearest_entries just before the switch and another just after | The first uses the old generation's pin and tables, the second the new generation's; neither sees the pin of one and the tables of the other. |
| A read started before the switch is still running when the old tables are removed | It finishes on the handle it holds in the same process; a reader in another process is not covered and is recorded as an open question. |
| replace_vectors is called after a crashed attempt left tables of the next generation | They are removed first and the new generation is built from nothing. |
| The embedding_model in an entry's provenance and the new pin | The provenance is not changed, since only a retirement changes an entry; the pin says which model the vectors are of. |

**Invariants to preserve**

- Entries embedded by different embedding models are never mixed; changing the model means re-embedding. [[c11]]
- One indexer thread is the only writer, and the store accepts new entries only as active with an unused id. [[c1]]
- The search index only indexes entries and can be rebuilt from them, because the entries are the record. [[c4]]
- Backend libraries stay inside their own backend package, and core logic does no I/O, so the identity check and the plan are pure in core/common. [[c10]]

## 6. Test strategy

**Test framework:** `pytest, with mypy for types, as the project already runs; test files named test_*.py under tests/, shared fakes in plain modules beside them (fake_embedder.py, protocol_checks.py), and the store contract module run against both stores through one fixture`

**Test levels**

- **unit** — Prove the pure rules: the identity check, the plan of batches and the check of what the embedder returned.
  - Subjects: `tests/test_embedding_identity.py: require_same_identity accepts an equal identity and a None pin; refuses another model, another dimension, another dtype, a different model digest and a different backend version; the message holds both model names and the names of the differing fields and never a digest, a quantization value or a text; differing_fields lists names only, in declared order, and treats an absent digest as different from a present one`, `tests/test_reembedding.py: plan_reembedding gives the same batches in the same order, embeds a shared text once, refuses a batch size below one and a blank text, and names the position and never the text`, `tests/test_reembedding.py: require_vectors_for refuses a wrong count and a vector of another identity and names the position, never a text`, `tests/test_reembedding.py: ReembedResult refuses an unknown status and a negative count`, `tests/test_architecture.py: embedding_identity.py and reembedding.py import only core/common and core/utils and no storage library, and GenerationSnapshot is not defined in core/common`, `tests/test_generation.py: the table names of a generation, and the list of held tables of a generation other than the current one, for tables of the current, an older, a later and an unrelated name`
  - Fixtures: `tests/fake_embedder.py for fingerprints, with a second embedder of another model name, of another dimension and of the same name with another digest`
- **contract** — One suite run against the in-memory store and the LanceDB store so both refuse and replace in the same way.
  - Subjects: `tests/test_store_contract.py, identity section: apply refuses an addition of another identity with a failure that names both models, stores nothing and leaves the checkpoint where it was`, `apply of a change already applied before the identity was replaced is unchanged, not refused`, `nearest_entries, nearest_phrases and entries_named each fail with a vector of another identity and return no result, also when the names would match, and return an empty result on a store with no pin; similar and retrieve fail the same way`, `replace_vectors on a populated store: after it every active and retired entry, term and phrase has a vector of the new identity, a blank stub keeps a null vector, a search with the new embedder returns what the old one did for the same fake texts, and a search or a write with the old identity is refused`, `replace_vectors with another dimension and with another dtype`, `a failure injected into vectors_for (a Failure of another kind is raised as it is, another exception becomes backend_failed), into each write of the new generation and into the switch in turn: the old set answers every read as before, the pin is unchanged, and repeating the call completes`, `replace_vectors with the identity already held returns unchanged and writes nothing, and on a store with no pin creates generation 1 and pins next`, `a phrase reachable only through a retired entry not yet compacted is still in the new phrases table, and phrases shared by several entries take the vector of the entry with the least id`, `a leftover generation from a crashed attempt is removed by the next call`, `entries, edges, entry_links, history, checkpoints and projects are read the same before and after, and the result counts match the rows written`
  - Fixtures: `tests/test_store_contract.py fixture that runs each test against both stores`, `tests/fake_embedder.py with two embedders of different identity, and a vectors_for that fails on a chosen batch`, `a store populated with entries, terms, phrases shared by several entries, a retired entry and a blank stub`
- **integration** — Prove the generation switch survives a close and a reopen, that a read never sees a mixed generation, and that the backend keeps its own rules.
  - Subjects: `tests/test_store_lancedb.py: close and reopen after a completed replace: the new pin and tables are current; reopen after a crash before the switch: the old pin and tables are current and the leftover is removed by the next replace`, `tests/test_store_lancedb.py: a thread searches in a loop while another calls replace_vectors; every search either completes on the old identity with the old vectors or fails because it used the old identity after the switch, and none returns a mix`, `tests/test_store_lancedb.py: store_meta holds the generation and the pin written by one merge_insert, the old generation's tables are dropped after the switch, and a failure to drop an old table is counted in old_tables_left and does not fail the call`, `tests/test_store_lancedb.py: the full-text index on names_text exists on the new entries table before the switch, and a name search works right after it`, `tests/test_store_lancedb.py: replace_vectors is a row of the WRITE_METHODS table and fails at once while another write runs`
  - Fixtures: `a LanceDB store in a temporary directory`, `a hook that raises at a chosen step inside the backend, as in the s1 tests`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_embedding_identity.py::test_a_vector_of_another_model_is_refused_and_both_models_are_named`, `tests/test_store_contract.py::test_apply_refuses_another_identity_and_keeps_what_is_held[memory]`, `tests/test_store_contract.py::test_apply_refuses_another_identity_and_keeps_what_is_held[lancedb]`, `tests/test_store_contract.py::test_a_change_applied_before_the_replacement_is_still_unchanged` |
| `ac2` | `tests/test_store_contract.py::test_every_vector_port_refuses_another_identity_and_returns_nothing[memory]`, `tests/test_store_contract.py::test_every_vector_port_refuses_another_identity_and_returns_nothing[lancedb]`, `tests/test_store_contract.py::test_a_store_with_no_pin_returns_an_empty_search` |
| `ac3` | `tests/test_store_contract.py::test_replace_vectors_gives_every_row_a_vector_of_the_new_identity[memory]`, `tests/test_store_contract.py::test_replace_vectors_gives_every_row_a_vector_of_the_new_identity[lancedb]`, `tests/test_store_contract.py::test_a_failure_before_the_switch_leaves_the_old_set_usable[memory]`, `tests/test_store_contract.py::test_a_failure_before_the_switch_leaves_the_old_set_usable[lancedb]`, `tests/test_store_lancedb.py::test_a_search_during_replace_never_sees_a_mixed_generation`, `tests/test_store_lancedb.py::test_a_crash_before_the_switch_leaves_the_old_generation_current` |

## 7. Alternatives considered

### 7.1 a1: One shared identity check and generation tables switched by one metadata write — **CHOSEN**

A pure check refuses another identity on every write and search; re-embedding builds the new vector tables beside the old and one store_meta write makes them current.

A pure function require_same_identity(pinned, offered, field) in core/common (new module embedding_identity.py) is the one refusal, used by plan_change at the identity step of apply (after the unchanged and out_of_sequence decision, as s1 orders it) and by each EntrySearch port that takes a vector; similar and retrieve reach the store only through those ports and fail the same way. The three tables that hold a vector are named with a generation held in store_meta beside the pin: entries_g<N>, terms_g<N>, phrases_g<N>, and the first pin creates generation 1. Reembedder.replace_vectors(next, vectors_for) reads the text of every row that has a vector, asks vectors_for for them in batches planned by a pure function and checked by another, writes tables of generation N+1 (copying null vectors of blank stubs as null, the other columns as they are, and creating the same indexes), derives the new phrases table with derive_graph from the terms of all stored entries, and then one merge_insert on store_meta sets the generation and the pin together. Readers take one GenerationSnapshot (held only in core/store_lancedb and the in-memory test store) at the start of a call, so a read never sees a pin of one generation with tables of another. Old tables are dropped after the switch, and a table that cannot be dropped is counted in the result and removed by the next call. On a store with no pin it creates generation 1 and pins next.

### 7.2 a2: Refusal only; a model change means writing a new store

Add the identity check on write and search and leave a model change to the operator, who builds a new store from the entries.

Only the shared identity check is added, used on write and on search as in a1. Replacing the model is not a call of the store: a caller makes a new store directory, writes every entry again through apply with new vectors and points the server at it. Table names stay as s1 and s2 give them, no generation is held, and the all-or-nothing behaviour is the caller's.

**Rejected because:** Smallest, but ac3 and sc6 are violated, since there is no replace step, and k2, k4 and k5 are only partly met because checkpoints, history and links would be copied by hand.

### 7.3 a3: Build a whole new store directory and swap it in

The re-embedder copies the store into a new directory with new vectors and then swaps the directories.

Reembedder.replace_vectors opens a second store directory next to the first, copies the entries of all statuses, history, checkpoints, projects and edges with new vectors, rebuilds the phrases, and then renames the directories so the new one takes the old one's name. The old directory is kept until removed. Table names stay as in s1 and s2 and the identity check is as in a1.

**Rejected because:** Meets the story but only in part on ac3, sc6, k1 and k2: the directory swap is not one write, differs on Windows, opens a second writer and a second store, and it costs L.

## 8. References

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-service-and-storage`
- **[[c3]]** `doc` `docs/REQUIREMENTS.md#5-querying`
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c11]]** `doc` `docs/REQUIREMENTS.md#8-models-and-installation`
- **[[c12]]** `code` `src/agent_pfc/core/common/embedding.py`
- **[[c13]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- **[[c14]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- **[[c15]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S003/LLD.md`
- **[[c16]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S005/LLD.md`

## 9. Open questions

- HLD amendment: the sc6 sketch has only replaceVectors. This story adds pinned() and a result with counts; the proposal filed in step s5 of this run is a sharedContract.methodAdd on sc6 for pinned. Check that its record exists before approval. The result type and the naming of the vector tables by generation are not expressible as an amendment and are stated here.
- This story changes what s1, s2 and s3 define: their vector tables are named entries_g<N>, terms_g<N> and phrases_g<N> from the first pin, the first apply that pins creates generation 1 through the same function replace_vectors uses, and replace_vectors is a row of s1's WRITE_METHODS table. s1's approved LLD names the tables without a generation, so the build of s1 must use the generation names from the start, or a later change renames them. s7 and s8 must read the current generation's names from the snapshot, not fixed ones.
- The texts re-embedded are the Entry.text of each entry and the normalized phrase of each term, which this design assumes are what the writer embedded. Module 5 decides what it embeds at write time; if it embeds anything else, a replace would change the meaning of the stored vectors. Module 5's design must state the embedded text, or replace_vectors must be given the rule.
- The switch was measured only in a spike of LanceDB 0.42.1 on macOS, outside the project: one merge_insert on a two-row table changed both values in one table version, and a handle opened before drop_table kept reading. File removal with an open handle on Windows, other machines and large tables are not measured; Linux and Windows testing is the user's, on another machine.
- Only a reader in the same process is covered during the switch. A reader in another process holds table handles of the old generation and fails or reads stale data after the old tables are dropped until it reopens. s9 opens the store for each mode and says whether more than one process may read one directory.
- replace_vectors runs on the indexer thread for the whole time it takes to embed every text, so no change is applied meanwhile. Sessions resume from their checkpoints, but the wait can be long for a large store. A partial new generation is not reused, so a failure repeats all the work, and plan_reembedding holds every distinct text in memory (texts, not vectors); resuming a half-built generation and streaming the texts are not designed.
- Re-embedding needs room for both sets at once and the store does not check free disk before it starts. Retired entries not yet compacted are re-embedded too, which spends embedding work on rows that s7 will strip of their vectors; skipping them would need a null vector on a live row, which s1 allows only for a blank stub.
- Who notices that the configured embedding model differs from the pin, when it calls replace_vectors, and who records the counts of the result belong to the memory server and the daemon (modules 6 and 10) and to the startup in s9; this story gives them pinned() and replace_vectors and nothing more.
- Entry.provenance.embedding_model stays as extracted and is not changed by re-embedding, so after a change of model it can name a model other than the pin. Only the pin says which model the vectors are of.
- Audit items cd1, dm1, ep3 and ts2 passed only in part: require_same_identity, differing_fields, plan_reembedding, require_vectors_for, Reembedder.pinned, ReembedResult and GenerationSnapshot are new names that no analysis can find yet, and the invariants cite requirements and the project convention because the store does not exist. Check them when built.
- Audit items sbdry3 and sbdry5 passed in part: renaming the vector tables by generation and adding a row to s1's WRITE_METHODS table touch definitions that s1, s2 and s3 own. They are stated here and none changes the framework.
- Stale generated diagrams: this LLD authors no ER, sequence or component definition, since the changes are prose and tables, so a sequence-diagram html file beside the earlier s6 LLD describes the old design and should be removed or regenerated.

## Citations

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-service-and-storage`
- **[[c3]]** `doc` `docs/REQUIREMENTS.md#5-querying`
- **[[c4]]** `doc` `docs/REQUIREMENTS.md#14-linking-and-the-search-index`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c11]]** `doc` `docs/REQUIREMENTS.md#8-models-and-installation`
- **[[c12]]** `code` `src/agent_pfc/core/common/embedding.py`
- **[[c13]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- **[[c14]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S002/LLD.md`
- **[[c15]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S003/LLD.md`
- **[[c16]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S005/LLD.md`
