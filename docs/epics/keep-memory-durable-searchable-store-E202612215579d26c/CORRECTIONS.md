# Module 4 (Store): where the approved LLDs supersede the HLD and Define text

Written 23 December 2026, after the cross review of module 4 and the redesign of
the nine story LLDs (S001 to S009), all approved.

`HLD.md` and `DEF.md` were approved before the cross review and are not changed.
Where they differ from the points below, **the approved LLD of the story named
in each row governs**, and the requirements (`docs/REQUIREMENTS.md` version 0.16
or later) govern over both. This note is a reading guide, not a design: it holds
no decision that is not already in an LLD.

The corrections that the insrc amendment mechanism can express are filed as
amendment records `AMD-5579d26c8d62e65f-1` to `-9` in `.insrc/artifacts/`. They
are **not approved**, on purpose. Approving them folds them into the effective
HLD and makes every approved LLD report stale against it, and the command that
acknowledges that (`ack-stale`) is only in the insrc CLI, which is not working
here. Approve them, and acknowledge the LLDs, when the CLI works and before the
build starts. An amendment only appends a comment line to a contract sketch; it
cannot rewrite the wording below, so this note stays after they are approved.

## 1. Writers and locks

| Where | Text in the HLD or Define | What governs | Story |
| :--- | :--- | :--- | :--- |
| `DEF.md` k2, ac4 (s1, s5) | One indexer thread is the only writer; no second writer path | Two threads write, the indexer thread and the compaction thread, one at a time. One fair, blocking write lock (`core/utils/write_lock.py`, `write_wait_seconds` default 60) lets one write at a time; readers never take it. A second process is kept out by a lock on `store.lock`. | S001, S009 |
| `DEF.md` k6, s7 FR003, s7 ac4 | Compaction writes through the indexer thread and never beside it | Compaction runs on a worker thread of its own, in short batches, each batch one hold of the write lock. Indexer writes go ahead between batches. | S007 |
| `HLD.md` sc1 sketch, sc3 `rebuildFromEntries`, sc5 `Maintenance`, sc6 `Reembedder`, s7 boundary | "called only by the indexer thread" / "indexer thread only" | Any writing thread may call; each write method takes the write lock for one pass. `rebuild_from_entries` is one long hold, so it runs before the threads start (`prepare_index`). | S001, S002, S007, S009 |
| `HLD.md` a3 text, Define `c1` quote | "One indexer thread ... is the only writer" (requirements V3) | Requirements 0.16 V3 and V8 replace it. | requirements |

## 2. Shared contracts

| Where | Text in the HLD | What governs | Story |
| :--- | :--- | :--- | :--- |
| sc1 `Change` | Has an optional `graph?: GraphChange` | Removed. An entry's phrases and links ride on `Addition`. (A `fieldRemove` proposal for this produced no amendment record, see AMD notes below.) | S001, S002 |
| sc1 / sc3 | s2 consumes sc1 only; s9 consumes sc1 and sc2 only; s4 consumes sc3 and sc4 only | s2 also consumes sc2, s4 also consumes sc1, s9 also consumes sc3 (AMD-1, AMD-7, AMD-9) | S002, S004, S009 |
| sc1 | No batch read of entries by id | `EntryLookup.entries(ids, eligibility)` (AMD-2) | S003 |
| sc1 / sc5 | `deleteProject(project): void` on `Maintenance` (sc5) | `delete_project(project, max_entries=100) -> DeletionResult` stays on `ProjectStore` (sc1), in batches, one write-lock hold each, no recorder (AMD-5, AMD-8) | S001, S008 |
| sc2 | No `require_mode_fits` | Added: refuses a directory that holds personal entries when the mode does not accept them (AMD-3) | S005 |
| sc3 | `neighbours`, `rebuildFromEntries` only | Also `phrases(keys, eligibility)` and `index_is_current`. Phrases and phrase-to-phrase edges are returned only when they lead to an entry the caller's eligibility includes. Phrases are keyed by normalized text. | S002, S005 |
| sc4 sketch | `walkDepth`, `hopFactor` fields; "defaults replaced by the quality story" | Settings are `walk_depth`, `hop_factor`, `walk_edge_budget`. The default depth is **0, the walk is off**; hop factor 0.5; edge budget 500; maximum depth 5. | S004 |
| sc4 / s3 | Results and `cutByCount`/`cutByScore` only | `Matches` and `EntryStore.similar` are kept (similar gains an eligibility); scope is an argument of `nearest_entries` and `entries_named`; the exact-name bonus is 2. | S003 |
| sc5 | `compact(now, purgeAfterDays?)` does all the work | `compact` is one batch; the job and its worker are in `core/compaction`; `tidy_versions` per table and `record_compaction` are separate (AMD-6). Default purge is 7 days; history is never removed. | S007 |
| sc6 | `replaceVectors`, "indexer thread only" | Refusal of another identity is one pure check, after the `unchanged`/`out_of_sequence` decision; the new set becomes current with one write of the metadata. `pinned()` reports the current identity (AMD-4). | S006 |

## 3. Non-functional, rollout and packages

| Where | Text in the HLD | What governs | Story |
| :--- | :--- | :--- | :--- |
| Observability (section 7), a3 | Each compaction and project deletion records counts "through the activity recorder in `core/activity`" | The store takes no recorder. Compaction and deletion return counts, and the caller (module 6) records them. | S007, S008 |
| Rollout, Phase C ("any order") and D | s3, s5, s6, s7 in any order; s4 and s8 in phase D | Build order s1, s2, s3, then s5, s6, s7, then s4, s8, then s9 | all |
| Rollout, Phase B | "Change gains an optional graph field" | See section 2, sc1 | S002 |
| s1 boundary, risks | Single-writer precondition; `lancedb` and Arrow dependencies | s1 owns the write lock and the dependencies; s9 adds `pyarrow` to the backend-only libraries in the architecture test (who adds the row is an open question in S009) | S001, S009 |
| s9 boundary | Depends on sc1 and sc2 | Uses sc3 as well; adds `core/utils/file_lock.py` (moved from `core/models/lock.py`), `[store]` settings with `mode` and `write_wait_seconds`, `close` against the write lock, `prepare_index`, a pinned stored-shape test, and `docs/store-deployment-modes.md` | S009 |

## 4. Diagrams

`er-model.html` and `component-dependency.html` in this folder, and the story
diagram files in S002, S003, S004, S006 and S008, were drawn before the
redesign and may show the old shapes. The LLDs govern. Story diagram files that
are stale are listed in the cross-review notes and are to be removed or
regenerated separately.

## 5. Amendment records

| Record | Proposal |
| :--- | :--- |
| AMD-1 | addConsumer: sc2 consumed by s2 |
| AMD-2 | methodAdd: sc1 `EntryLookup.entries` |
| AMD-3 | methodAdd: sc2 `require_mode_fits` |
| AMD-4 | methodAdd: sc6 `pinned` |
| AMD-5 | fieldRemove: sc5 `deleteProject` |
| AMD-6 | methodAdd: sc5 `tidyVersions` |
| AMD-7 | addConsumer: sc1 consumed by s4 |
| AMD-8 | methodAdd: sc1 `ProjectStore.deleteProject` |
| AMD-9 | addConsumer: sc3 consumed by s9 |

Not filed (the mechanism recorded no amendment for them, or cannot express them):
removal of `Change.graph` from sc1, the sc3 additions `phrases` and
`index_is_current`, the sc4 renames, and all rewording in sections 1 and 3. They
are covered by this note only.
