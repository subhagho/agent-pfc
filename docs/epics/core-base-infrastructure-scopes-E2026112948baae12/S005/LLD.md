<!-- insrc:artifact LLD-48baae126251975e-s5 -->

# LLD: STORY-48baae126251975e-s5 — Depend on models and storage through interfaces

## Summary

**Epic:** `core-base-infrastructure-scopes`
**HLD base run:** `wf-1795946575257-si57if`
**HLD effective hash:** `966bd0489fbc...`
**Tracker:** [subhagho/agent-pfc#14](https://github.com/subhagho/agent-pfc/issues/14)

This Story declares in the core the interfaces through which other modules use models and storage: an embedder with a separate method for query phrases, one inference model interface that every backend implements, three task interfaces for extracting, comparing and writing related terms, and two storage interfaces that return text matches and term matches separately. The embedding code moves into the core, and the retrieval settings gain a fetch limit of 20 and a result limit of 5. No model is called and nothing is stored by this Story.

## Contents

1. [Epic impact analysis](#1-epic-impact-analysis)
2. [HLD context](#2-hld-context)
3. [Contract details](#3-contract-details)
4. [Data model changes](#4-data-model-changes)
5. [Diagrams](#5-diagrams)
6. [Interaction with shared contracts](#6-interaction-with-shared-contracts)
7. [Error paths](#7-error-paths)
8. [Test strategy](#8-test-strategy)
9. [Alternatives considered](#9-alternatives-considered)
10. [References](#10-references)
11. [Open questions](#11-open-questions)

## 1. Epic impact analysis

**Stories covered:** `s1`, `s2`, `s3`, `s6`

s1: the interfaces carry its Entry, ScopeKey, Retirement, Project, Eligibility, Checkpoint and Failure as they are; related terms stay outside Entry, as the project owner decided that each term is its own index value pointing to the entry. Provenance keeps its two text fields; the provider is part of the model name written there. Search must honour Eligibility.includes. Its import table and boundary tests must be changed to remove the outer embeddings package, whose examples they use, and all its tests must keep passing. s2: this story changes its RetrievalSettings, adding a fetch limit and lowering the default result limit from 20 to 5, with its assertions in tests/test_settings.py and tests/test_config.py; the generic section reader of its loader and its failure rules are kept; CompactionSettings.purge_after_days is what compaction is given. s3: overwrite answers with the receiving project, a losing project that keeps folders and a project id to delete, so storage must be able to save projects and delete one project's entries. Module paths in entries are not canonical; the project owner decided the memory server converts them, which is s4's. s6: a model is chosen as ModelChoice with mode, provider, model and optional file, plus send_history; interfaces must not name a provider, a recorded model name includes the provider, and an embedding identity must be formable for an external model, which has no digest or quantization to report. Its settings are not changed.

**Sources:**
- src/agent_pfc/core/common/entries.py
- src/agent_pfc/core/common/projects.py
- src/agent_pfc/core/common/settings.py
- src/agent_pfc/core/common/identity.py
- src/agent_pfc/core/config/loader.py
- tests/test_architecture.py
- docs/epics/core-base-infrastructure-scopes-E2026112948baae12/S001/BUILD.md
- docs/epics/core-base-infrastructure-scopes-E2026112948baae12/S002/BUILD.md
- docs/epics/core-base-infrastructure-scopes-E2026112948baae12/S003/BUILD.md
- docs/epics/core-base-infrastructure-scopes-E2026112948baae12/S006/BUILD.md

## 2. HLD context

> See **HLD-48baae126251975e** § 2. Framework summary

**Rollout phase:** Phase B: base infrastructure, identity and interfaces
**Owns:** `sc8` (Embedding interface and cache), `sc9` (Extraction and storage interfaces)
**Consumes:** `sc1` (Memory definitions, scope, checkpoints and failures), `sc11` (Project and eligibility definitions), `sc2` (Core layout and import table), `sc10` (Definition checks)

**Adjacent scope (owned by other stories — do NOT implement here):**
- `s1`: How entries, scopes, named entities and projects are checked and represented in Python; the entries, projects, checkpoints and failures modules of core/common; the validation module of core/utils; changing the existing entry definitions to carry a scope; making failures copyable; and the import-direction test for nested packages and module cycles. — owns `sc1`, `sc11`, `sc2`, `sc10`
- `s2`: Per-platform location rules, the configuration file format and its validation, including the compaction interval default, and how activity is written and rotated. Session archiving itself belongs to a later module. — owns `sc3`, `sc4`, `sc5`
- `s3`: How paths are made canonical on each platform, which project contains a location when registered paths are nested, what removing one of several registrations of a project does, and what registering an ID for a path already registered without one does. The last three touch requirements that are still proposed and are put to the project owner in this design. — owns `sc6`
- `s4`: Wire encoding, endpoint layout, version compatibility rule, time limits, the HTTP library, how failures map to shared kinds, and what a query naming an inactive project receives, given that the project's entries are never returned. — owns `sc7`
- `s6`: Private implementation of s6: Configure local or external inference and embedding models

## 3. Contract details

**Surface level:** internal-shared

### 3.1 `Embedder`

```typescript
interface Embedder { fingerprint: EncoderFingerprint; encode(texts: Sequence<str>): ndarray; encode_query(texts: Sequence<str>): ndarray }
```

**Parameters:**
- `texts: Sequence<str>` — For encode, text to be stored or compared as stored text: entry text and related terms. For encode_query, the phrases of a query.

**Returns:** `ndarray` — One unit row per text, in input order, of the fingerprint's size and type; no rows for no texts.

**Errors:**
- `Failure invalid_input` when A text is blank. The message names the position and never the text.
- `Failure backend_failed` when The backend cannot deliver every row as a valid vector.

**Preconditions:**
- Every text has a character that is not whitespace.

**Postconditions:**
- All rows or none.
- Vectors from both methods are comparable under one fingerprint.
- Whatever a model needs added to a query is added by the implementation, never by the caller.
- A change in what is added to either kind of text changes the fingerprint's text_convention.

### 3.2 `EncoderFingerprint`

```typescript
EncoderFingerprint(*, model_name: str, backend_name: str, backend_version: str, dimension: int, text_convention: str, dtype: str, model_digest: str | None = None, quantization: str | None = None)
```

**Parameters:**
- `model_name: str` — The model with its provider, as provider/model.
- `model_digest: str | None` _(optional)_ — Identifies the model's weights; absent when the backend cannot report it.
- `quantization: str | None` _(optional)_ — How the weights are quantized; absent when not reported.

**Returns:** `EncoderFingerprint` — Everything known that can change the vector produced for a text.

**Errors:**
- `Failure invalid_input` when A required text is blank, an optional one is present and blank, model_name has no text before and after a '/', the dimension is below one, or dtype does not name a floating type.

**Postconditions:**
- Two identities are equal only when every field is equal; an absent field differs from a present one.

### 3.3 `CachedEmbedder`

```typescript
CachedEmbedder(inner: Embedder, directory: Path) implements Embedder
```

**Parameters:**
- `inner: Embedder` — Asked for what is not cached.
- `directory: Path` — Where vectors are kept; the caller chooses it.

**Returns:** `CachedEmbedder` — An embedder with the inner one's fingerprint.

**Errors:**
- `Failure backend_failed` when The inner embedder returns too few or invalid rows; nothing of that batch is written.
- `OSError` when A vector cannot be written, as today.

**Postconditions:**
- The key covers the fingerprint, the text and whether it is a query, so a query and a stored text never share a vector.
- An unreadable or invalid cached file is computed again.
- A file appears whole or not at all.

### 3.4 `InferenceModel`

```typescript
interface InferenceModel { model_name: str; complete(instructions: str, text: str, answer_shape: Mapping<str, object>): Mapping<str, object> }
```

**Parameters:**
- `instructions: str` — What the model is to do.
- `text: str` — What it is to do it with.
- `answer_shape: Mapping<str, object>` — A JSON Schema of an object, describing the answer wanted.

**Returns:** `Mapping<str, object>` — The answer as a parsed JSON object.

**Errors:**
- `Failure invalid_input` when Blank instructions or text, or more input than the model accepts.
- `Failure backend_failed` when The model cannot be reached or run, or gives no answer that parses as an object.

**Postconditions:**
- model_name is provider/model.
- An implementation asks its model to follow answer_shape; the caller still checks the answer before using it.
- A failure is raised, never answered by another model.
- No failure message repeats the instructions or the text.

### 3.5 `Extractor`

```typescript
interface Extractor { model_name: str; extract(window: Sequence<Message>, known_names: Sequence<str>, context: ScopeContext): tuple<Candidate> }
```

**Parameters:**
- `window: Sequence<Message>` — Consecutive user and agent messages, text only.
- `known_names: Sequence<str>` — Official names already stored.
- `context: ScopeContext` — The project, module paths and user a scope may be chosen from.

**Returns:** `tuple<Candidate>` — The rules and facts the window yields, possibly none.

**Errors:**
- `Failure backend_failed` when The model fails or its answer cannot be turned into candidates.

**Preconditions:**
- Messages are in conversation order.

**Postconditions:**
- model_name is provider/model.
- Each candidate holds one directive or fact with its condition, at most 500 characters, stated in standard engineering terms keeping every entity, condition and negation (E5, E17).
- Only what the user states or accepts is returned, judged from the whole window including agent messages; a reply such as yes or no is read with what it answers and the candidate states the rule in full (E7, C23).
- Image content is not processed; what an image showed is taken from the agent's later messages (C21).
- Entities are only names that appear in the candidate text, at their positions; known names are reused where they mean the same.
- A scope reaches the project unless the conversation gives grounds otherwise; its project, module and user come from the context, and its reason says why.
- Every source of a candidate is the source of a message in the window.

### 3.6 `Comparer`

```typescript
interface Comparer { compare(candidate: Candidate, stored: Sequence<Entry>, earlier: Sequence<Candidate>): Comparison }
```

**Parameters:**
- `candidate: Candidate` — The new rule or fact.
- `stored: Sequence<Entry>` — All similar active entries fetched for the candidate's scope, and for moved_from when present.
- `earlier: Sequence<Candidate>` — Similar earlier candidates of the same run, of those scopes.

**Returns:** `Comparison` — New, a duplicate, or a replacement, naming what it duplicates and replaces.

**Errors:**
- `Failure backend_failed` when The model fails or its answer cannot be turned into a comparison that fits what was given.

**Preconditions:**
- Every stored entry and earlier candidate has the candidate's scope key or its moved_from.

**Postconditions:**
- Every stored entry given is compared; none is left out to shorten the list.
- The result passes Comparison.require_fits for the same arguments.

### 3.7 `Comparison.require_fits`

```typescript
require_fits(candidate: Candidate, stored: Sequence<Entry>, earlier: Sequence<Candidate>): None
```

**Parameters:**
- `candidate: Candidate` — The candidate compared.
- `stored: Sequence<Entry>` — The entries it was compared with.
- `earlier: Sequence<Candidate>` — The earlier candidates it was compared with.

**Returns:** `None` — The comparison names only things it may name.

**Errors:**
- `Failure invalid_input` when It names an id not in stored or a position not in earlier; a duplicate of another scope than the candidate's; or a replacement of a scope other than the candidate's or moved_from.

**Postconditions:**
- Nothing is changed.

### 3.8 `TermWriter`

```typescript
interface TermWriter { related_terms(text: str): tuple<str> }
```

**Parameters:**
- `text: str` — The normalized text of an instruction or data point.

**Returns:** `tuple<str>` — Terms naming decisions the entry bears on (E15, E16).

**Errors:**
- `Failure invalid_input` when The text is blank.
- `Failure backend_failed` when The model fails or its answer holds no usable list.

**Postconditions:**
- Terms are not blank and not repeated.

### 3.9 `ProjectStore`

```typescript
interface ProjectStore { projects(): tuple<Project>; save_project(project: Project): None; delete_project(project: ProjectId): None }
```

**Parameters:**
- `project: Project` — For save_project, the project to save.
- `project (delete_project): ProjectId` — The project to delete.

**Returns:** `tuple<Project>` — projects returns every saved project, active or not; the other methods return nothing.

**Errors:**
- `Failure backend_failed` when The store cannot be read or written.

**Preconditions:**
- save_project and delete_project are called only by the single indexer thread.

**Postconditions:**
- save_project replaces the project of the same id.
- delete_project removes every entry whose scope key names the project, active, retired and in history, with its vectors and keyword index, and then the project record; global entries stay.
- Calling delete_project again after a failure completes it; for an unknown project it does nothing.
- Deleted data is not returned from then on, and no older table version holds it after the next compaction.
- On an overwrite the caller deletes the losing project before it saves the receiving one.

### 3.10 `EntryStore`

```typescript
interface EntryStore { checkpoint(agent: str, session_id: str): Checkpoint | None; apply(change: Change): ChangeResult; names(project: ProjectId): tuple<str>; search(eligibility: Eligibility, lookups: Sequence<Lookup>, kind: EntryKind | None, fetch_limit: int): tuple<Matches>; similar(scope: ScopeKey, lookup: Lookup, fetch_limit: int): Matches; compact(now: str, purge_after_days: int | None): CompactionResult }
```

**Parameters:**
- `change: Change` — Additions with their term vectors, retirements and the checkpoint step.
- `lookups: Sequence<Lookup>` — One per query phrase: its vector and the names that apply to it.
- `lookup: Lookup` — A new entry's text vector and its names.
- `fetch_limit: int` — The most matches in each of the two lists.

**Returns:** `tuple<Matches> | Matches` — search returns one Matches per lookup, in the order given; similar returns one.

**Errors:**
- `Failure invalid_input` when An addition is not active or uses an id already used; a vector's fingerprint differs from that of the vectors stored; or fetch_limit is below one.
- `Failure backend_failed` when The store cannot be read or written.

**Preconditions:**
- apply and compact are called only by the single indexer thread.

**Postconditions:**
- After a failure at any point, applying the same change again leaves no entry and no term stored twice, and the checkpoint advances only when every addition is stored with all its terms.
- Only a retirement changes an existing entry; additions are applied before retirements.
- Each Matches holds a list matched on entry text and a list matched on related terms, each ranked, at most fetch_limit long and holding an entry once; term matches never take places in the text list, and an entry may be in both.
- Scores are comparable across both lists and all lookups of one call, and higher is better.
- The store applies no score threshold, merges nothing and removes no entry because another list holds it.
- search returns only entries the eligibility includes; similar returns only entries whose scope key equals the one given; neither returns a retired entry.
- In the text list, a loosely matching tagged name makes an entry a candidate for the lookup that carries the name; exact name matches rank ahead of looser ones, which do not crowd out strong vector results; missing a relevant entry is worse than returning an extra one.
- Only tagged entities are keyword indexed; term text is kept with its vector.
- compact moves retired entries to history without their vectors, term vectors or keyword index, purges history older than purge_after_days when given, and removes old table versions.

### 3.11 `RetrievalSettings`

```typescript
RetrievalSettings(candidates: int = 20, max_results: int = 5, min_score: float | None = None)
```

**Parameters:**
- `candidates: int` _(optional)_ — Matches fetched on text, and on terms, for each phrase and for a comparison (Q19, C26).
- `max_results: int` _(optional)_ — Entries returned for each phrase (Q18).
- `min_score: float | None` _(optional)_ — As before; applied by the caller of storage.

**Returns:** `RetrievalSettings` — The retrieval limits.

**Errors:**
- `Failure invalid_input` when A limit is not a whole number of one or more, candidates is below max_results, or min_score is not a finite number; the loader reports it as invalid_configuration.

**Postconditions:**
- candidates is not below max_results.
- The settings file reads them as retrieval.candidates, retrieval.max_results and retrieval.min_score.

## 4. Data model changes

### 4.1 `Message, ScopeContext, Candidate, Comparison` — new

In core/common/extraction.py. Message: source, role (user or agent), text. ScopeContext: project, module paths, optional user. Candidate: kind, text, entities, sources, scope, optional moved_from, checked as an Entry checks the same fields. Comparison: outcome new, duplicate or replacement; duplicate_of or duplicate_of_earlier; replaces and replaces_earlier. New names nothing; a duplicate names exactly one it duplicates and may replace entries of moved_from; a replacement names at least one it replaces and no duplicate.

**Call sites:**
- `src/agent_pfc/core/common/entries.py`

### 4.2 `StoredVector, Term, Addition, Change, ChangeResult, CompactionResult` — new

In core/common/storage.py. StoredVector: fingerprint and values, valid for it. Term: text and its vector. Addition: an active entry, its vector and any number of terms, each pointing to that entry by being part of the addition, one entry to many terms; all of one fingerprint. Change: from and to checkpoints of one session, additions of one fingerprint with distinct ids, and retirements. ChangeResult: applied, unchanged or out of sequence, with the stored checkpoint. Entry itself does not change.

**Call sites:**
- `src/agent_pfc/core/common/entries.py`
- `src/agent_pfc/core/common/checkpoints.py`
- `src/agent_pfc/core/common/projects.py`

### 4.3 `Lookup, ScoredEntry, Matches` — new

In core/common/storage.py. Lookup: a vector and the official names that apply to it, possibly none. ScoredEntry: an entry and a finite score. Matches: the text list and the term list, each holding an entry once.

**Call sites:**
- `src/agent_pfc/core/common/entries.py`

### 4.4 `EncoderFingerprint` — field-modify

Moves to core/common/embedding.py with the Embedder protocol; model_digest and quantization become optional; model_name must be provider/model; it checks its own fields.

**Call sites:**
- `src/agent_pfc/embeddings/protocol.py`
- `tests/fake_embedder.py`

### 4.5 `require_texts, vector_fault` — invariant-change

Move to core/utils/vectors.py; a blank text raises the shared invalid_input Failure instead of ValueError.

**Call sites:**
- `src/agent_pfc/embeddings/protocol.py`
- `src/agent_pfc/embeddings/cache.py`
- `tests/fake_embedder.py`

### 4.6 `CachedEmbedder, cache_key` — invariant-change

Move to core/cache/embedding; the key also covers whether the text is a query. EmbeddingBackendError is removed in favour of the shared backend_failed Failure, and the package src/agent_pfc/embeddings is deleted with its import table entry.

**Call sites:**
- `src/agent_pfc/embeddings/cache.py`
- `src/agent_pfc/embeddings/errors.py`
- `tests/test_embedding_cache.py`
- `tests/test_architecture.py`

### 4.7 `RetrievalSettings` — field-add

Gains candidates with default 20, checked against max_results; the default of max_results changes from 20 to 5. A file that sets max_results above 20 without candidates is refused. README.md describes both limits.

**Call sites:**
- `src/agent_pfc/core/common/settings.py`
- `src/agent_pfc/core/config/loader.py`
- `tests/test_settings.py`
- `tests/test_config.py`
- `README.md`

## 5. Diagrams

- [Component dependencies](./component-dependency.html)

## 6. Interaction with shared contracts

| Contract | Role | How |
| :--- | :--- | :--- |
| `sc8` | implements | Declares the embedder and its identity in core/common and the disk cache in core/cache/embedding, with the changes approved in AMD-48baae126251975e-6. |
| `sc9` | implements | Declares the inference, extraction, comparison, term and storage interfaces and the values they carry in core/common, as amended by AMD-48baae126251975e-6. |
| `sc4` | consumes | Owned by s2. By the project owner's decision this Story changes its retrieval settings as AMD-48baae126251975e-7 states: a fetch limit is added and the result limit's default becomes 5. |
| `sc1` | consumes | Carries Entry, its parts, Retirement, Checkpoint and Failure unchanged. |
| `sc11` | consumes | Saves Project and searches by Eligibility unchanged. |
| `sc2` | consumes | Uses the table's core.cache.embedding entry and namespace and removes the entry for the package outside the core; no new allowed import. |
| `sc10` | consumes | The new definitions check their text, positions and paths with the shared checks. |

## 7. Error paths

**Error cases**

- **A text given to an embedder is blank** (recoverable)
  - Detection: require_texts finds a text with nothing but whitespace before the backend is called or the cache is touched
  - Response: invalid_input Failure naming the position, without the text
  - User impact: The caller's operation fails and nothing is cached
- **A backend returns too few rows or an invalid vector** (recoverable)
  - Detection: The cache counts the rows and checks each with vector_fault before writing any
  - Response: backend_failed Failure; nothing of the batch is written
  - User impact: The operation fails and can be retried
- **An inference model cannot answer or its answer does not parse** (recoverable)
  - Detection: The implementation finds no JSON object in what the model returned, or the call to it fails
  - Response: backend_failed Failure without the instructions or text; no other model is tried
  - User impact: The run that needed the answer fails for that input and its checkpoint does not advance
- **A model is named without its provider in an identity** (recoverable)
  - Detection: EncoderFingerprint looks for text before and after a '/' when created
  - Response: invalid_input Failure naming model_name
  - User impact: The embedder cannot be set up until it names its provider
- **A comparison names an entry it was not given, or reports a duplicate or replacement across scopes** (recoverable)
  - Detection: Comparison.require_fits checks every id and position against what was given and each named scope key against the candidate's and moved_from
  - Response: invalid_input Failure from the check; a Comparer turns it into backend_failed
  - User impact: Nothing is stored or retired from that comparison
- **Vectors of two embedding identities are put into one addition or change** (recoverable)
  - Detection: Addition and Change compare the fingerprints of all their vectors when created
  - Response: invalid_input Failure; the value cannot be created
  - User impact: Mixed vectors never reach a store
- **A change or lookup carries a vector whose identity differs from the stored vectors** (terminal)
  - Detection: The store compares the fingerprint with that of what it holds
  - Response: invalid_input Failure and nothing changes
  - User impact: A changed embedding model is reported instead of giving wrong results until the entries are embedded again
- **A stored vector's values do not fit its identity** (recoverable)
  - Detection: StoredVector checks the size, finiteness and unit length when created
  - Response: invalid_input Failure
  - User impact: A damaged vector is refused at the interface
- **The settings file sets a fetch limit below the result limit, or a result limit above 20 with no fetch limit** (recoverable)
  - Detection: RetrievalSettings compares candidates with max_results when the loader builds it
  - Response: invalid_configuration naming the file and retrieval.candidates
  - User impact: The process does not start until the file is corrected
- **Writing stops partway through a change** (recoverable)
  - Detection: The same change is applied again and the store compares it with the checkpoint and what it already holds
  - Response: No entry or term is stored twice and the checkpoint advances only when all additions and their terms are stored
  - User impact: The retry completes the change
- **Deleting a project stops partway** (recoverable)
  - Detection: The project record is still saved, because entries are removed before it
  - Response: Calling delete_project again completes the deletion
  - User impact: The overwrite can be repeated

**Edge cases**

| Input | Expected |
| :--- | :--- |
| No texts to either embedder method | No rows, of the fingerprint's size, and no backend call |
| The same text embedded as stored text and as a query | Two separate cache files |
| An addition with no terms | Accepted; the entry is found by its text |
| A search with no lookups | No Matches and no store read is required |
| A lookup with no names | Matched by vectors only |
| A lookup matching nothing | Two empty lists in its place |
| An entry matching by its text and by several terms | Once in the text list and once in the term list, by its best term |
| One entry matching two lookups | It is in the lists of both; the caller removes repeats |
| Many term matches scoring above a text match | The text match keeps its place in the text list |
| A candidates value equal to max_results | Accepted |
| A moved rule already present at its destination | A duplicate that also replaces the named entries of moved_from, which passes require_fits |
| A candidate replacing an earlier candidate not yet stored | Both are in one change: the earlier is added and retired |
| An external embedder reporting neither digest nor quantization | A valid identity, different from one that reports either |
| A model name containing more than one '/' | Accepted |
| Deleting a project that has no entries | Only its record is removed |

**Invariants to preserve**

- The core depends on no module outside it and the import table test passes with no new allowed import. [[c3]]
- A cached vector file appears whole or not at all, and a bad batch writes nothing. [[c5]]
- The definitions of s1, including Entry and its fields, are unchanged and their tests pass. [[c7]]
- No failure message repeats conversation text, entry text or a query. [[c7]]

## 8. Test strategy

**Test framework:** `pytest, with test files named test_*.py under tests/ and mypy and ruff as already used`

**Test levels**

- **unit** — Each new definition accepts its valid values and refuses invalid ones, naming the field without repeating the value.
  - Subjects: `EncoderFingerprint with and without digest and quantization, a model name with and without a provider, and its equality`, `require_texts and vector_fault in core/utils/vectors`, `Message, ScopeContext, Candidate and Comparison`, `Comparison.require_fits for every refusal and for a moved rule`, `StoredVector, Term, Addition, Change, ChangeResult, Lookup, ScoredEntry, Matches and CompactionResult`
  - Fixtures: `builders for entries, scopes and vectors`
- **unit** — The retrieval settings carry both limits.
  - Subjects: `RetrievalSettings defaults 20 and 5, each limit refused below one, and a fetch limit below the result limit refused`, `load_settings reading retrieval.candidates, and refusing a result limit above the default fetch limit with the file and setting named`
- **unit** — The moved cache keeps its behaviour and keys queries apart.
  - Subjects: `CachedEmbedder encode and encode_query: reuse, corrupt files, atomic writes, bad batches, order and empty input`, `cache_key over every identity field, absent against present, text and query`
  - Fixtures: `a fake embedder whose query vectors differ from its text vectors`
- **contract** — The interfaces can be implemented and used using only core imports.
  - Subjects: `minimal fakes of InferenceModel, Extractor, Comparer, TermWriter, ProjectStore and EntryStore that mypy accepts as the protocols`
- **unit** — Boundaries hold.
  - Subjects: `the import table without the outer embeddings package`, `the new core/common modules importing nothing but common, utils and outside libraries, with no named product`, `its example cases rewritten to show the same rules still apply`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `Fakes of every model and storage interface import only core and are accepted by mypy as those protocols`, `No module of core imports llama_cpp or lancedb` |
| `ac2` | `An addition or change holding vectors of two identities cannot be created`, `Identities differing in any one field, including an absent digest, are unequal and give different cache keys` |
| `ac3` | `require_fits refuses a duplicate of another scope and a replacement outside the candidate's scope and moved_from`, `require_fits accepts a moved rule that replaces entries of moved_from` |
| `ac4` | `The import direction test passes over the source tree with the embedding code inside core` |

## 9. Alternatives considered

### 9.1 a1: Layered models, storage returns two match lists — **CHOSEN**

The amended contracts as approved: an inference model interface beneath task interfaces, and storage fetching text and term matches separately for its caller to merge.

core/common declares Embedder with a method for queries and a provider-qualified identity, an InferenceModel that returns a structured answer, narrow Extractor, Comparer and TermWriter interfaces, and ProjectStore and EntryStore. EntryStore.search takes one lookup per phrase and returns for each the scored matches on text and on terms, each at most the fetch limit; similar returns the same two lists for one scope. RetrievalSettings gains a fetch limit and its result limit becomes 5.

### 9.2 a2: Layered models, storage returns merged lists

The same model interfaces, with storage merging text and term matches and choosing each phrase's results.

As the first shape, but search takes both limits and returns for each phrase one merged list with no entry repeated across phrases.

**Rejected because:** Violates the amended sc9, which says the store does not merge, and requirement Q18.

## 10. References

- **[[c1]]** `prior-artifact` `docs/epics/core-base-infrastructure-scopes-E2026112948baae12/HLD.md`
- **[[c2]]** `analyze-bundle` `s1 bundle: the existing embedding protocol, checks, error and cache, and their users`
- **[[c3]]** `doc` `docs/REQUIREMENTS.md`
- **[[c4]]** `stakeholder` `Project owner's decisions on 2026-12-01, written in requirements 0.12 and 0.13 and approved as AMD-48baae126251975e-6 and AMD-48baae126251975e-7`
- **[[c5]]** `code` `src/agent_pfc/embeddings/cache.py`
- **[[c6]]** `step-output` `s2 alternatives, s3 judgment, s4 contract detail, s5 error paths and s6 test strategy`
- **[[c7]]** `code` `src/agent_pfc/core/common/entries.py`
- **[[c8]]** `code` `tests/test_architecture.py`

## 11. Open questions

- For the s4 design, as the project owner decided: queries carry phrases with their names; the server merges the two match lists of all phrases and returns each entry once, under its best phrase; updates carry each entry's related terms; a duplicate-check request returns every similar entry of a scope; module paths are converted on every request; and an overwrite deletes the losing project before saving the receiving one.
- For the store design: how name matches are ordered among themselves (intended by similarity to the lookup), and how entries are embedded again after a change of embedding model (M10).
- For the model runtime design: setting up an external inference model while send_history is off is a configuration error (M14).

## Resolved questions

- `qbf0efb82` — For the s4 design, as the project owner decided: queries carry phrases with their names; the server merges the two match lists of all phrases and returns each entry once, under its best phrase; updates carry each entry's related terms; a duplicate-check request returns every similar entry of a scope; module paths are converted on every request; and an overwrite deletes the losing project before saving the receiving one.
  - **deferred**: deferred for review — User chose to defer to the s4 design. The decisions already made stay as notes for s4; none changes what s5 builds. Server structure is not settled here. _(2026-12-01T08:50:25.474Z)_
- `q04102547` — For the store design: how name matches are ordered among themselves (intended by similarity to the lookup), and how entries are embedded again after a change of embedding model (M10).
  - **deferred**: deferred for review — User chose to defer to the store design. Name-match ordering (intended by similarity to the lookup) and the method of re-embedding after an embedding-model change (M10) are settled there. _(2026-12-01T15:20:09.654Z)_
- `q322c8eaf` — For the model runtime design: setting up an external inference model while send_history is off is a configuration error (M14).
  - **deferred**: deferred for review — User chose to keep M14 as worded (setting up an external inference model without the setting fails with a configuration error that names it, and nothing is indexed) and leave the exact point of the check to the model runtime design. _(2026-12-01T15:22:28.017Z)_

## Citations

- **[[c1]]** `prior-artifact` `docs/epics/core-base-infrastructure-scopes-E2026112948baae12/HLD.md`
- **[[c2]]** `analyze-bundle` `s1 bundle: the existing embedding protocol, checks, error and cache, and their users`
- **[[c3]]** `doc` `docs/REQUIREMENTS.md`
- **[[c4]]** `stakeholder` `Project owner's decisions on 2026-12-01, written in requirements 0.12 and 0.13 and approved as AMD-48baae126251975e-6 and AMD-48baae126251975e-7`
- **[[c5]]** `code` `src/agent_pfc/embeddings/cache.py`
- **[[c6]]** `step-output` `s2 alternatives, s3 judgment, s4 contract detail, s5 error paths and s6 test strategy`
- **[[c7]]** `code` `src/agent_pfc/core/common/entries.py`
- **[[c8]]** `code` `tests/test_architecture.py`
