<!-- insrc:artifact PLAN-48baae126251975e-s5 -->

# Plan: STORY-48baae126251975e-s5

## Summary

**Epic:** `core-base-infrastructure-scopes`
**LLD run:** `wf-1796107042983-78hdu4`
**LLD effective hash:** `966bd0489fbc...`

Building this Story means moving the existing embedding code into the core and changing it as designed, adding the fetch limit to the retrieval settings, and declaring the model and storage interfaces with the checked values they carry. It ends with tests that hold the core free of any model runtime or store library. No model is called and nothing is stored.

## Contents

1. [Epic impact analysis](#1-epic-impact-analysis)
2. [Tasks](#2-tasks)
3. [Test-strategy coverage](#3-test-strategy-coverage)
4. [References](#4-references)

## 1. Epic impact analysis

**Stories covered:** `s1`, `s2`, `s3`, `s6`

s1: the new interfaces carry its Entry, ScopeKey, Source, NamedEntity, Retirement, Checkpoint, Project, Eligibility and Failure unchanged; its import table and boundary examples in tests/test_architecture.py must be edited to remove the outer embeddings package while every one of its rules stays tested. s2: its RetrievalSettings gains candidates and its max_results default changes from 20 to 5, as AMD-48baae126251975e-7 states, so assertions in tests/test_settings.py and tests/test_config.py change; its generic section reader needs no change and its failure rules are kept. s3: no file changes; storage must save projects and delete one project's entries so that its overwrite result can be carried out, and its test of core/identity imports is not affected. Its BUILD record lists t5 as failed while every test run passed, from an earlier plan state; nothing here depends on it. s6: its model settings are consumed as they are; recorded model names include the provider; its tests and the README model section stay as they are.

**Sources:**
- src/agent_pfc/core/common/entries.py
- src/agent_pfc/core/common/settings.py
- src/agent_pfc/core/common/identity.py
- tests/test_architecture.py
- docs/epics/core-base-infrastructure-scopes-E2026112948baae12/S001/BUILD.md
- docs/epics/core-base-infrastructure-scopes-E2026112948baae12/S002/BUILD.md
- docs/epics/core-base-infrastructure-scopes-E2026112948baae12/S003/BUILD.md
- docs/epics/core-base-infrastructure-scopes-E2026112948baae12/S006/BUILD.md

## 2. Tasks

| # | Task | Size | Status | Depends on | Tests | Derived from |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | **`t1`** Move the embedding code into the core | M | — | — | unit: tests/test_embedding.py: an identity is valid with and without digest and quantization, refuses invalid fields without the value, and differs in any field; unit: tests/test_embedding.py: blank texts and invalid vectors are refused; unit: tests/test_embedding_cache.py: both methods reuse stored rows, keep order and give no rows for no texts; unit: tests/test_embedding_cache.py: the cache key covers every identity field, absent against present, and text against query; integration: tests/test_embedding_cache.py: corrupt files are computed again, writes are atomic and a bad batch writes nothing; unit: tests/test_architecture.py: the source tree follows the import table without the outer embeddings package, and its examples still show every rule | [[c1]] [[c2]] |
| 2 | **`t2`** Add the fetch limit to the retrieval settings | S | — | — | unit: tests/test_settings.py: retrieval defaults are 20 and 5, and bad limits or a fetch limit below the result limit are refused; integration: tests/test_config.py: both retrieval limits are read, and a result limit above the default fetch limit is refused naming the file and setting | [[c1]] [[c3]] |
| 3 | **`t3`** Declare the model interfaces and what they carry | M | — | — | unit: tests/test_extraction_definitions.py: messages, scope context, candidates and comparisons accept valid values and refuse invalid ones without the value; unit: tests/test_extraction_definitions.py: require_fits refuses what was not given and other scopes, and accepts a moved rule; unit: tests/test_model_interfaces.py: fakes using only core imports are accepted as the four model protocols | [[c1]] [[c2]] |
| 4 | **`t4`** Declare the storage interfaces and what they carry | M | — | `t1` | unit: tests/test_storage_definitions.py: vectors, terms, additions and changes refuse invalid values and mixed identities; unit: tests/test_storage_definitions.py: results, lookups and matches refuse invalid values and an entry twice in one list; unit: tests/test_storage_interfaces.py: fakes using only core imports are accepted as the two storage protocols | [[c1]] [[c2]] |
| 5 | **`t5`** Hold the new interfaces to their boundaries | S | — | `t3`, `t4` | unit: tests/test_architecture.py: no module of the core imports a model runtime or store library; unit: tests/test_architecture.py: examples of each import form of those libraries are found | [[c1]] |

### 2.1 TASK-48baae126251975e-s5-t1 — Move the embedding code into the core

Move the embedder protocol and EncoderFingerprint to core/common/embedding.py, require_texts and vector_fault to core/utils/vectors.py, and the cache to the package core/cache/embedding (with the namespace package core/cache). Apply the design's changes in the move: encode_query, optional model_digest and quantization, a provider/model name checked by the identity itself, queries keyed apart from stored text, and the shared Failure. Delete src/agent_pfc/embeddings and its import table entry, rewriting the boundary examples that used it, and update the fake embedder so its query vectors differ from its text vectors. The move is one Task because deleting the old package breaks its users until they all follow.

**Acceptance checks:**
- EncoderFingerprint is valid with and without digest and quantization; it refuses a blank required or present optional text, a model name without text before and after a '/', a dimension below one and a dtype that is not floating, naming the field without repeating the value; identities differing in any field, absent against present included, are unequal.
- A blank text raises invalid_input naming its position and never the text, before the backend is called or the cache touched.
- vector_fault in core/utils/vectors reports a wrong size, a wrong type, non-finite values and a vector not of unit length.
- CachedEmbedder offers encode and encode_query with the inner fingerprint; the same text as stored text and as a query uses two cache files; no texts give no rows and no backend call.
- A corrupt cached file is computed again, a file appears whole or not at all, and a batch with too few or invalid rows raises backend_failed and writes nothing.
- The Embedder docstring states its errors and postconditions: all rows or none, vectors of both methods comparable under one fingerprint, the implementation adding whatever a query needs, and a change in what is added changing text_convention.
- src/agent_pfc/embeddings no longer exists, the import table has no entry for it, and every rule the boundary tests held before is still tested.
- mypy and the whole test suite pass.

### 2.2 TASK-48baae126251975e-s5-t2 — Add the fetch limit to the retrieval settings

Give RetrievalSettings candidates with default 20, change the default of max_results to 5 and refuse a candidates value below max_results. The loader's section reader reads the new key unchanged. Update the assertions of the settings tests and describe both limits in README.md.

**Acceptance checks:**
- The defaults are candidates 20, max_results 5 and no min_score.
- Each limit below one or not a whole number is refused, as is candidates below max_results; equal values are accepted.
- A settings file reads retrieval.candidates; a max_results above 20 without candidates fails as invalid_configuration naming the file and retrieval.candidates, without values.
- README.md describes both limits and their defaults.
- mypy and the whole test suite pass.

### 2.3 TASK-48baae126251975e-s5-t3 — Declare the model interfaces and what they carry

Add the InferenceModel protocol in core/common/inference.py, and in core/common/extraction.py the values Message, ScopeContext, Candidate and Comparison with Comparison.require_fits and the protocols Extractor, Comparer and TermWriter. Their docstrings state the design's errors and postconditions that an implementation must keep.

**Acceptance checks:**
- Each value accepts valid fields and refuses invalid ones with invalid_input naming the field without repeating the value; Candidate checks kind, text, entities, sources and scope as Entry does.
- A Comparison of outcome new names nothing; a duplicate names exactly one thing it duplicates and may replace; a replacement names at least one thing it replaces and no duplicate.
- require_fits refuses an id or position not given, a duplicate of another scope than the candidate's and a replacement outside the candidate's scope and moved_from; it accepts a moved rule that replaces entries of moved_from; it changes nothing.
- The docstring of each of InferenceModel, Extractor, Comparer and TermWriter states its errors and postconditions as the design gives them, including that no failure message repeats text, that a failure is never answered by another model, and that a Comparer reports a comparison that does not fit as backend_failed.
- Minimal fakes of the four protocols import only the core and mypy accepts them as the protocols.
- The definitions of core/common/entries are unchanged.
- mypy and the whole test suite pass.

### 2.4 TASK-48baae126251975e-s5-t4 — Declare the storage interfaces and what they carry

Add core/common/storage.py with StoredVector, Term, Addition, Change, ChangeResult, CompactionResult, Lookup, ScoredEntry and Matches, and the protocols ProjectStore and EntryStore. Their docstrings state the guarantees every store must keep, which the store design implements; this Story stores nothing.

**Acceptance checks:**
- StoredVector refuses values of the wrong size or type, non-finite or not of unit length.
- An Addition holds an active entry, its vector and any number of terms, including none; vectors of two identities cannot be put into one Addition or one Change.
- A Change holds checkpoints of one session and additions with distinct ids; ChangeResult, CompactionResult, Lookup, ScoredEntry and Matches refuse invalid values, and each list of Matches holds an entry once.
- Minimal fakes of ProjectStore and EntryStore import only the core and mypy accepts them as the protocols.
- The docstrings of ProjectStore and EntryStore state every error, precondition and postcondition the design gives for them.
- mypy and the whole test suite pass.

### 2.5 TASK-48baae126251975e-s5-t5 — Hold the new interfaces to their boundaries

Extend the boundary tests: no module of the core imports a model runtime or store library, shown with example sources, and the import direction test passes over the new modules.

**Acceptance checks:**
- A test fails if any module of the core imports llama_cpp or lancedb, in any import form, shown by example sources.
- A search of the new core modules finds no definition that names a model provider, runtime or store; the builder reports the search and its result, as the test enforces only the library imports.
- The import direction test passes over the source tree with no new allowed import.
- mypy and the whole test suite pass.

## 3. Test-strategy coverage

| LLD strategy item | Covered by |
| :--- | :--- |
| EncoderFingerprint with and without digest and quantization, a model name with and without a provider, and its equality | `t1` |
| require_texts and vector_fault in core/utils/vectors | `t1` |
| Message, ScopeContext, Candidate and Comparison | `t3` |
| Comparison.require_fits for every refusal and for a moved rule | `t3` |
| StoredVector, Term, Addition, Change, ChangeResult, Lookup, ScoredEntry, Matches and CompactionResult | `t4` |
| RetrievalSettings defaults 20 and 5, each limit refused below one, and a fetch limit below the result limit refused | `t2` |
| load_settings reading retrieval.candidates, and refusing a result limit above the default fetch limit with the file and setting named | `t2` |
| CachedEmbedder encode and encode_query: reuse, corrupt files, atomic writes, bad batches, order and empty input | `t1` |
| cache_key over every identity field, absent against present, text and query | `t1` |
| minimal fakes of InferenceModel, Extractor, Comparer, TermWriter, ProjectStore and EntryStore that mypy accepts as the protocols | `t3`, `t4` |
| the import table without the outer embeddings package | `t1` |
| the new core/common modules importing nothing but common, utils and outside libraries, with no named product | `t5` |
| its example cases rewritten to show the same rules still apply | `t1` |

## 4. References

- **[[c1]]** `prior-artifact` `LLD s5 contract details, data model, error paths and test strategy (LLD-48baae126251975e-s5)`
- **[[c2]]** `prior-artifact` `LLD s5 shared contracts sc8 and sc9 as changed by AMD-48baae126251975e-6`
- **[[c3]]** `prior-artifact` `LLD s5 retrieval settings change under sc4, AMD-48baae126251975e-7`
