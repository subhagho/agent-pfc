<!-- insrc:artifact PLAN-5579d26c8d62e65f-s1 -->

# Plan: STORY-5579d26c8d62e65f-s1

## Summary

**Epic:** `keep-memory-durable-searchable-store`
**LLD run:** `wf-1797958366150-t632ta`
**LLD effective hash:** `1f56ef3cc616...`

This story gives the memory its durable home. It first splits the storage protocols and adds the pure rules for applying a change, the keys and filters, and a fair write lock, each testable with no store; then an in-memory store and one shared contract test fix the behaviour; and last a LanceDB backend in its own package implements the same behaviour on disk, so the contract test and the integration tests hold both stores to the same rules. It needs lancedb installed, which the user must allow, and its LanceDB tests run here on macOS only.

## Contents

1. [Epic impact analysis](#1-epic-impact-analysis)
2. [Tasks](#2-tasks)
3. [Test-strategy coverage](#3-test-strategy-coverage)
4. [References](#4-references)

## 1. Epic impact analysis

**Does not apply**: S001 is the first Story of the Epic to be built, so no other Story has built state to read against.

## 2. Tasks

| # | Task | Size | Status | Depends on | Tests | Derived from |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | **`t1`** Add the storage libraries and the architecture rule for them | S | draft r2 | — | unit: tests/test_architecture.py::test_backend_libraries_hold_llama_cpp_lancedb_and_pyarrow; unit: tests/test_architecture.py::test_only_store_lancedb_may_import_lancedb_or_pyarrow; unit: tests/test_dependencies.py::test_lancedb_is_a_declared_dependency_with_a_minimum_version; unit: tests/test_dependencies.py::test_lancedb_and_pyarrow_import_in_the_project_environment | [[c2]] [[c5]] [[c6]] |
| 2 | **`t2`** Split the entry and project protocols and teach the protocol checks about bases | M | approved r1 | — | unit: tests/test_storage_interfaces.py::test_entry_store_is_the_writer_the_lookup_and_the_rest; unit: tests/test_storage_interfaces.py::test_project_store_keeps_every_member; unit: tests/test_protocol_checks.py::test_assert_matches_and_assert_implements_follow_bases; unit: tests/test_protocol_checks.py::test_assert_implements_allows_extra_members_and_refuses_a_missing_one; unit: tests/test_storage_definitions.py::test_change_has_no_graph_field | [[c1]] [[c2]] [[c3]] [[c6]] |
| 3 | **`t3`** Add StoreMode and StoreSettings | S | draft r2 | — | unit: tests/test_store_mode.py::test_accepts_personal_for_each_mode; unit: tests/test_store_mode.py::test_write_wait_seconds_defaults_to_60_and_refuses_bad_values; unit: tests/test_store_mode.py::test_mode_must_be_a_store_mode; unit: tests/test_settings.py::test_compaction_settings_still_refuse_a_bad_count_after_the_checker_moved | [[c1]] [[c2]] [[c4]] [[c6]] |
| 4 | **`t4`** Write the pure change rules: plan_change, change_key and the stored-entry types | L | draft r2 | — | unit: tests/test_change_rules.py::test_unchanged_and_out_of_sequence_come_before_the_pin_and_the_pin_before_ids_scopes_and_mode; unit: tests/test_change_rules.py::test_repeated_change_skips_what_its_own_key_wrote_or_retired; unit: tests/test_change_rules.py::test_used_id_refused; unit: tests/test_change_rules.py::test_non_active_addition_refused; unit: tests/test_change_rules.py::test_retirement_of_a_missing_or_another_changes_entry_refused; unit: tests/test_change_rules.py::test_entry_added_and_retired_in_one_change_is_planned_once; unit: tests/test_change_rules.py::test_personal_entry_refused_when_accepts_personal_is_false; unit: tests/test_change_rules.py::test_equal_checkpoints_give_equal_change_keys; unit: tests/test_change_rules.py::test_the_module_imports_only_the_core_and_the_standard_library | [[c1]] [[c2]] [[c4]] [[c5]] |
| 5 | **`t5`** Write the keys and the filter builders | M | approved r1 | — | unit: tests/test_store_keys.py::test_safe_key_and_exact_key_reversible; unit: tests/test_store_keys.py::test_safe_key_lower_cases_and_exact_key_does_not; unit: tests/test_store_keys.py::test_key_text_refuses_a_non_hex_key_and_an_odd_length; unit: tests/test_store_keys.py::test_visibility_filter_equals_includes; unit: tests/test_store_keys.py::test_id_filter_doubles_quotes_selects_nothing_for_an_empty_list_and_refuses_a_non_identifier | [[c1]] [[c4]] [[c5]] [[c6]] |
| 6 | **`t6`** Write the fair, blocking write lock in core/utils | M | approved r1 | — | unit: tests/test_write_lock.py::test_waiters_go_ahead_in_arrival_order; unit: tests/test_write_lock.py::test_holder_that_asks_again_queues_behind_waiters; unit: tests/test_write_lock.py::test_waiter_past_its_timeout_fails_leaves_the_queue_and_the_rest_keep_their_places; unit: tests/test_write_lock.py::test_request_from_the_holding_thread_fails_at_once; unit: tests/test_write_lock.py::test_leaving_by_an_exception_releases_the_lock_for_the_next_waiter; unit: tests/test_write_lock.py::test_a_turn_and_a_timeout_together_never_lose_the_lock | [[c1]] [[c2]] [[c4]] [[c5]] |
| 7 | **`t7`** Build the in-memory store | M | approved r1 | `t2`, `t3`, `t4` | unit: tests/test_memory_store.py::test_memory_store_satisfies_the_three_protocols; unit: tests/test_memory_store.py::test_memory_store_stores_what_plan_change_plans; unit: tests/test_memory_store.py::test_a_refusal_leaves_the_memory_store_as_it_was | [[c1]] [[c4]] [[c5]] |
| 8 | **`t8`** Write the shared write-contract test and run it against the in-memory store | M | approved r1 | `t7` | unit: tests/test_store_contract.py::test_added_entry_found_by_id; unit: tests/test_store_contract.py::test_refusal_changes_nothing; unit: tests/test_store_contract.py::test_retirement_changes_only_retirement_fields; unit: tests/test_store_contract.py::test_retired_entry_not_in_active_entries; unit: tests/test_store_contract.py::test_same_change_twice_is_unchanged_and_a_wrong_checkpoint_is_out_of_sequence; unit: tests/test_store_contract.py::test_entry_and_active_entries_return_only_what_the_eligibility_includes; unit: tests/test_store_contract.py::test_user_id_round_trips_exactly | [[c1]] [[c4]] [[c5]] |
| 9 | **`t9`** Define the table shapes and the entry record codec | M | approved r1 | `t1`, `t5` | unit: tests/test_store_records.py::test_entry_round_trips_through_the_record_codec; unit: tests/test_store_records.py::test_stored_json_is_ascii_and_no_name_holds_a_user_id; unit: tests/test_store_records.py::test_table_shapes_have_the_stated_columns_and_a_null_vector; unit: tests/test_store_records.py::test_bad_json_or_an_unknown_format_fails_naming_entry_json | [[c2]] [[c4]] [[c5]] |
| 10 | **`t10`** Open the LanceDB store and implement its reads | M | approved r1 | `t1`, `t3`, `t5`, `t6`, `t9` | integration: tests/test_store_lancedb.py::test_open_store_creates_format_1_in_an_empty_folder_and_refuses_an_unknown_format; integration: tests/test_store_lancedb.py::test_a_network_share_is_refused_before_anything_is_made; integration: tests/test_store_lancedb.py::test_entry_returns_none_alike_for_a_missing_id_and_a_hidden_entry; integration: tests/test_store_lancedb.py::test_active_entries_are_in_id_text_order; integration: tests/test_store_lancedb.py::test_a_read_does_not_take_the_write_lock | [[c1]] [[c2]] [[c4]] [[c5]] |
| 11 | **`t11`** Implement apply and save_project under the write lock | L | approved r1 | `t4`, `t6`, `t10` | integration: tests/test_store_lancedb.py::test_apply_then_entry_finds_the_new_entry; integration: tests/test_store_lancedb.py::test_a_refused_change_writes_nothing; integration: tests/test_store_lancedb.py::test_retirement_changes_only_the_retirement_fields_on_disk; integration: tests/test_store_lancedb.py::test_the_same_change_twice_is_unchanged_on_disk; integration: tests/test_store_lancedb.py::test_save_project_replaces_the_project_of_the_same_id; integration: tests/test_store_lancedb.py::test_write_methods_table_lists_apply_and_save_project | [[c1]] [[c3]] [[c4]] [[c5]] |
| 12 | **`t12`** Run the shared contract and the integration tests against the LanceDB store | L | approved r1 | `t8`, `t11` | integration: tests/test_store_contract.py::test_added_entry_found_by_id; integration: tests/test_store_lancedb.py::test_entry_found_after_reopen; integration: tests/test_store_lancedb.py::test_part_failure_then_repeat_stores_nothing_twice; integration: tests/test_store_lancedb.py::test_reader_sees_whole_change_or_none; integration: tests/test_store_lancedb.py::test_reader_not_blocked_by_write_lock; integration: tests/test_store_lancedb.py::test_write_methods_take_the_lock; integration: tests/test_store_lancedb.py::test_second_write_waits_then_goes_ahead; integration: tests/test_store_lancedb.py::test_a_wait_past_the_limit_fails_naming_store_writer_and_the_write_in_progress_completes; integration: tests/test_store_lancedb.py::test_a_write_that_fails_inside_the_lock_releases_it; integration: tests/test_store_lancedb.py::test_no_table_or_path_holds_a_user_id; integration: tests/test_store_lancedb.py::test_history_terms_and_store_meta_have_the_stated_columns_and_a_null_vector; integration: tests/test_store_keys.py::test_visibility_filter_equals_includes_on_the_real_table | [[c4]] [[c5]] |
| 13 | **`t13`** Check the interfaces and the architecture of the finished story | S | approved r1 | `t2`, `t6`, `t11`, `t12` | unit: tests/test_storage_interfaces.py::test_lance_store_implements_the_split_protocols; unit: tests/test_architecture.py::test_write_lock_module_imports_no_store_library_or_project_package; unit: tests/test_architecture.py::test_core_common_imports_nothing_outside_common_and_utils | [[c1]] [[c5]] [[c6]] |

### 2.1 TASK-5579d26c8d62e65f-s1-t1 — Add the storage libraries and the architecture rule for them

Add lancedb to the dependencies of pyproject.toml with a minimum version, the one the build installs and tests (pyarrow comes with it and is named in the architecture rule), regenerate uv.lock and install it, because lancedb is not installed now. This changes the user's environment and needs the network, so the build asks the user before it installs or regenerates anything and records the answer in the BUILD summary; the user's consent is a rule of the build, held by the human at BUILD approval, and is not an acceptance check the gate can read from the repository. In tests/test_architecture.py add pyarrow to BACKEND_LIBRARIES and let the new package src/agent_pfc/core/store_lancedb import lancedb and pyarrow, as the llama modules of core/runtime may import llama_cpp; no other module of the core may import either. Create the package with an empty __init__.py so the rule has something to check. s9 lists the same BACKEND_LIBRARIES line; building it here first leaves s9 nothing to change there.

**Acceptance checks:**
- pyproject.toml names lancedb with a minimum version and uv.lock was regenerated
- import lancedb and import pyarrow work in the project environment on this machine (macOS), shown by a test
- BACKEND_LIBRARIES holds llama_cpp, lancedb and pyarrow, and the import-form example tests run for all three
- A module of core/store_lancedb importing lancedb or pyarrow passes the architecture test, and the same import in core/common, core/utils or any other package fails it

### 2.2 TASK-5579d26c8d62e65f-s1-t2 — Split the entry and project protocols and teach the protocol checks about bases

In core/common/storage.py add EntryWriter (checkpoint, apply), EntryLookup (entry, active_entries) and ProjectRegistry (projects, save_project); EntryStore inherits EntryWriter and EntryLookup and keeps names, search, similar and compact; ProjectStore inherits ProjectRegistry and keeps delete_project. Every member and every documented postcondition stays; the 'called only by the single indexer thread' preconditions are replaced with the write-lock wording of the LLD (the indexer thread and the compaction thread write, one at a time). entry takes an entry id and an Eligibility. Change gets no graph field. In tests/protocol_checks.py make assert_matches follow a protocol's bases and add assert_implements, which follows the bases, requires every member with the same signature and allows extra members. Update tests/test_storage_interfaces.py so the fakes match the split.

**Acceptance checks:**
- EntryStore has exactly the members it had plus entry and active_entries, and ProjectStore keeps projects, save_project and delete_project, so no member or postcondition is dropped
- A class with every member of EntryWriter, EntryLookup and the rest satisfies EntryStore under assert_matches
- assert_implements accepts a class with extra members such as close and refuses one with a missing member or a different signature
- Change has no graph field, and Addition, Retirement, ChangeResult and Checkpoint are unchanged

### 2.3 TASK-5579d26c8d62e65f-s1-t3 — Add StoreMode and StoreSettings

New module core/common/store_mode.py: StoreMode as a StrEnum of local, server and server_plus_local, and StoreSettings as a frozen kw_only dataclass with mode, write_wait_seconds (60 by default) and the computed property accepts_personal (true for local and server_plus_local, false for server). It refuses a mode that is not a StoreMode and a write_wait_seconds that is not a whole number of at least 1, a boolean included, with an invalid_input Failure naming the field and not repeating the value. The whole-number checker that CompactionSettings uses moves, unchanged in behaviour, to core/utils/validation.py as a shared check that settings.py and store_mode.py both call, so store_mode.py need not import settings.py (s9 later imports StoreSettings into settings.py and a cycle must not form). The module names no product and does no I/O. Settings.store and the loader name are s9's and are not touched.

**Acceptance checks:**
- accepts_personal is true for local and server_plus_local and false for server
- write_wait_seconds defaults to 60 and refuses 0, a negative number, a fraction and a boolean, naming write_wait_seconds, with the value not repeated
- A mode that is not a StoreMode is refused naming mode
- tests/test_settings.py and tests/test_config.py still pass after the checker moved, and the build maps both files to the test that names the move

### 2.4 TASK-5579d26c8d62e65f-s1-t4 — Write the pure change rules: plan_change, change_key and the stored-entry types

New module core/common/change_rules.py, pure, importing only core/common, core/utils and the standard library (json and hashlib, and the dataclasses and collections.abc its own types need), with no input or output: StoredEntry (an Entry, written_by, retired_by), PlannedEntry (an Addition and the Retirement that applies to it in the same change, or none), ChangePlan (change_key, pin, additions, retirements), plan_change(change, held, stored, pinned, accepts_personal) and change_key(checkpoint), a fixed-length text from the canonical ASCII JSON of the checkpoint. plan_change decides in one fixed order: unchanged when to_checkpoint equals held, out_of_sequence when from_checkpoint differs from held, both before anything else; then the identity pin; then ids, retirements, scopes and mode, all checked before the plan is returned. An entry written or retired by this same change key is skipped, so a repeated change completes; an id used by another change, a retirement of a missing entry or one retired by another change (also of an entry this change added), another identity and a personal entry when accepts_personal is false are invalid_input Failures that name the field and never repeat a value. An entry added and retired by one change is planned once, already retired.

**Acceptance checks:**
- unchanged and out_of_sequence are decided from the checkpoints alone, before the pin, the ids and the mode, so a change already applied is unchanged even when its vectors are of a replaced identity
- A change repeated after a part write plans only what its own key did not write or retire, and an id written by another change is refused naming entries.id
- A retirement of a missing entry or of one retired by a different change is refused, also for an entry the same change added; an entry added and retired in one change is planned once with both keys set
- A personal addition is refused naming entry.scope when accepts_personal is false; another identity is refused naming vector.fingerprint; neither failure repeats a value
- Equal checkpoints give equal change keys of one fixed length and no user id is hashed
- plan_change reads and writes nothing, and the module imports only core/common, core/utils and the standard library (json, hashlib, dataclasses, collections.abc), with no I/O

### 2.5 TASK-5579d26c8d62e65f-s1-t5 — Write the keys and the filter builders

Plan decision: the LLD names no module for these, and they go in the new package core/store_lancedb because the filters are the backend's own filter language and the keys are its column values; the pure rules that both stores share stay in core/common. They import no library. safe_key (hex of the UTF-8 of the lower-cased text with surrogates passed through, never a hash), exact_key (the same hex with no case folding), key_text (reverses both, refusing a character outside 0-9 and a-f or an odd number of digits), visibility_filter(eligibility) (fixed words, quoted project ids with single quotes doubled, exact hex module keys and lower-cased hex user keys, selecting exactly what Eligibility.includes accepts) and id_filter(ids) (each id checked with require_identifier, quotes doubled, an empty list selecting nothing). No user id becomes part of a table or file name.

**Acceptance checks:**
- key_text reverses safe_key and exact_key for namespaced ids, mixed case and a lone surrogate, and refuses a non-hex key or an odd length
- safe_key('Alice') equals safe_key('alice') and exact_key keeps two module paths that differ only in case apart
- visibility_filter selects the same entries as Eligibility.includes over a table of scope keys, including two module paths differing only in case and a project id holding a single quote
- id_filter doubles quotes, selects nothing for an empty list and refuses an id that is not a validated identifier naming ids
- The filters hold no raw user text

### 2.6 TASK-5579d26c8d62e65f-s1-t6 — Write the fair, blocking write lock in core/utils

New module core/utils/write_lock.py with WriteLock and hold(timeout_seconds) as a context manager: one lock, first come first served, a wait limit, not re-entrant. Waiters get the lock in the order they asked and a holder that releases and asks again queues behind the waiters already there; a waiter past its timeout leaves the queue, holds nothing and does not disturb the holder or the waiters behind it; a request from the thread that holds the lock fails at once; leaving the context by an exception releases it. A failed wait or a second request is a Failure(backend_failed) naming store.writer with no value. It knows no store, does no I/O and imports no library, store type or project package. Its call sites are the new tests/test_write_lock.py and, in t12, tests/test_store_lancedb.py.

**Acceptance checks:**
- Three threads asking in order A, B, C while A holds it go ahead in the order B, C, then A when A asks again
- A waiter past its timeout fails, leaves the queue and holds nothing, and the waiters behind it keep their places
- A request from the holding thread fails at once and the holder is not disturbed
- Leaving the context by an exception releases the lock for the next waiter
- A waiter whose turn and timeout coincide either holds the lock or fails, never both and never loses the lock
- The module imports no library, store or project package
- No test depends on timing: threads are ordered with events

### 2.7 TASK-5579d26c8d62e65f-s1-t7 — Build the in-memory store

tests/memory_store.py: an in-memory EntryWriter, EntryLookup and ProjectRegistry that follows plan_change and uses Eligibility.includes directly, holding StoredEntry records, the pin, the checkpoints and the projects. It is the fake that the shared contract test of t8 holds to the same rules as the LanceDB store. A direct test shows that it satisfies the three protocols under assert_matches and that it applies a change by the plan plan_change returns.

**Acceptance checks:**
- The in-memory store satisfies EntryWriter, EntryLookup and ProjectRegistry under assert_matches
- It stores what plan_change plans and nothing else, and a refusal leaves its entries, pin and checkpoint as they were
- It returns an entry only when Eligibility.includes accepts its scope key

### 2.8 TASK-5579d26c8d62e65f-s1-t8 — Write the shared write-contract test and run it against the in-memory store

tests/test_store_contract.py: one contract test written once and parameterised over a store factory, run here against the in-memory store and extended with the LanceDB store in t12, so both stores are held to the same rules. It covers apply of a new entry found by entry(id, eligibility), the refusals writing nothing, a retirement changing only status, retired_by and the retired fields and leaving active_entries, the same change twice being unchanged, a wrong checkpoint being out_of_sequence, entry and active_entries returning only what the eligibility includes, and every user id coming back exactly as detected. Fixtures: tests/fake_embedder.py and entries of each scope with namespaced, mixed-case and lone-surrogate user ids.

**Acceptance checks:**
- Every case of the contract test passes against the in-memory store
- A refusal leaves the entries and the checkpoint exactly as they were
- A personal entry is returned only to its user compared on lower-cased text, and a user id comes back exactly as detected, including a lone surrogate
- Adding a store to the factory list is the only change needed to run the same cases against it

### 2.9 TASK-5579d26c8d62e65f-s1-t9 — Define the table shapes and the entry record codec

In core/store_lancedb: the Arrow schemas of the entries, terms, history, checkpoints, projects and store_meta tables exactly as the LLD gives them, with fixed table names, and the record codec. An entry is one row: entry_json is the ASCII-escaped JSON of the entry from the encoder and decoder core/common already has (contract_codec) with a format number, and only the columns a filter needs are real columns: status, reach, project, module_key (exact_key), user_key (safe_key), written_by, retired_by, and a fixed-size vector column of the pinned dimension and type that may be null. history has the same scope columns and retired_at and no vector; terms is keyed by (entry_id, term_key) with term_json and its vector; store_meta holds the keys format, pin, generation, index_format and last_compacted. Decoding refuses bad JSON or an unknown format number with Failure(backend_failed) naming entry_json and never repeating the text.

**Acceptance checks:**
- An entry round-trips through the record codec equal to the original, including every user id exactly as detected and a lone surrogate
- The stored JSON is pure ASCII and no table name, column name or path holds a user id
- The history, terms and store_meta shapes have the stated columns and keys, and the vector column accepts a null
- A record with bad JSON or an unknown format number fails naming entry_json without the text

### 2.10 TASK-5579d26c8d62e65f-s1-t10 — Open the LanceDB store and implement its reads

core/store_lancedb: LanceStore and open_store(directory, settings: StoreSettings), which opens a folder given as a local path, creates it when absent, writes format 1 into store_meta, refuses an unknown format number with Failure(backend_failed) naming store_meta.format and leaves the folder unchanged, creates the one WriteLock from settings.write_wait_seconds, and wraps every library call so that library errors become backend_failed with the cause chained. It passes the library a path, never text, so that text is never read as a URI. It refuses a Windows UNC share (a path of the form \\server\share or //server/share, also the extended \\?\UNC and \\.\ forms), judged as given and as made absolute, with an invalid_input Failure naming directory, before the library is called or anything is made. It does not claim to detect a mapped drive letter or a cloud location: those are the caller's choice, and a store on remote storage for a central server is opened by its own call from settings, in story s9. Implement the reads checkpoint, entry(id, eligibility), active_entries(eligibility) ordered by id as text, and projects(). Reads never take the write lock and read the last committed table version. The mode check, the process lock and close are s5's and s9's and are not added here.

**Acceptance checks:**
- open_store creates an empty folder with format 1 and refuses a format it does not know, leaving the folder unchanged
- open_store refuses a Windows UNC share, as given or once made absolute, with an invalid_input Failure before anything is made, and does not take a drive-letter path or a relative name for a share
- entry returns None alike for a missing id and for an entry the eligibility does not include
- active_entries returns only active entries the eligibility includes, in order of id text
- A read does not take the write lock

### 2.11 TASK-5579d26c8d62e65f-s1-t11 — Implement apply and save_project under the write lock

LanceStore.apply and save_project hold the WriteLock for the whole call (wait limit from the settings). apply loads the stored records the change names (entries and history ids), calls plan_change, then writes in a repeatable order: the terms of the additions first, the entries in one merge so a reader sees all of the change or none, the retirements in the same table version, the pin into store_meta with the first additions, and the checkpoint last. A failure part-way becomes backend_failed with the cause chained, releases the lock and leaves the checkpoint behind. A lock wait past write_wait_seconds is backend_failed naming store.writer. save_project replaces the project of the same id in one table version. The wrapper over the table calls that injects failures and holds a write open belongs to t12, with the concurrency and failure cases.

**Acceptance checks:**
- apply of a new entry is found by entry(id, eligibility), and a refusal writes nothing
- A retirement changes only status, retired_by and the retired fields of that entry
- The same change applied twice is unchanged, and a change from the wrong checkpoint is out_of_sequence, writing nothing
- save_project keeps a project in one table version and replaces one of the same id
- The WRITE_METHODS table in the store test lists apply and save_project so each later story adds a row

### 2.12 TASK-5579d26c8d62e65f-s1-t12 — Run the shared contract and the integration tests against the LanceDB store

Add the LanceDB store to the contract test of t8 with a temporary directory, so both stores pass the same cases. tests/test_store_lancedb.py owns the wrapper over the table calls and every concurrency and failure case: close and reopen finds an applied entry by id; a failure injected between the derived rows, the entries and the checkpoint, then the same change again stores nothing twice and advances the checkpoint; a reader sees all of a change or none and is not blocked while another thread holds the write lock; a second write waits then goes ahead for every row of the WRITE_METHODS table; a wait past write_wait_seconds fails naming store.writer, writes nothing and lets the write in progress complete; a failure inside the lock releases it for the next waiter; no table name or path holds a user id; the history, terms and store_meta shapes and a null vector; open_store on an empty folder and on an unknown format. tests/test_store_keys.py holds the equality of visibility_filter with Eligibility.includes against the real table. Threads are ordered with events, never with sleeps.

**Acceptance checks:**
- Every case of the contract test passes against both stores
- An applied entry is found after close and reopen
- A change repeated after a failure injected between the terms, the entries and the checkpoint stores nothing twice
- A reader thread sees all of a change or none of it, and is not blocked while another thread holds the write lock
- A write that waits past write_wait_seconds fails with backend_failed naming store.writer and the write in progress completes; a write that fails inside the lock releases it and the next waiter goes ahead
- No test depends on timing and each runs repeatedly without a failure
- The directory listing and table names after a write with user ids Alice and a lone surrogate hold no encoded user id

### 2.13 TASK-5579d26c8d62e65f-s1-t13 — Check the interfaces and the architecture of the finished story

tests/test_storage_interfaces.py: the fakes match the split protocols and LanceStore passes assert_implements for EntryWriter, EntryLookup and ProjectRegistry. tests/test_architecture.py: only core/store_lancedb imports lancedb or pyarrow, core/common imports nothing outside core/common and core/utils, and core/utils/write_lock.py imports no store, library or project package. Run the whole suite and mypy on the new and changed modules, and record in the BUILD summary what was and was not run (the LanceDB tests run on macOS here; testing on Linux and Windows is the user's).

**Acceptance checks:**
- LanceStore satisfies the three protocols under assert_implements
- The architecture tests pass with the new package and the new module of core/utils
- The whole test suite and mypy pass on macOS, and the BUILD says so and names what was not run

## 3. Test-strategy coverage

| LLD strategy item | Covered by |
| :--- | :--- |
| plan_change: unchanged and out_of_sequence are decided before the identity pin, and the pin before ids, scopes and mode | `t4` |
| plan_change: a change repeated after a part write skips what its own key wrote or retired, and refuses an id used by another change | `t4` |
| plan_change: a personal entry is refused when accepts_personal is false | `t4` |
| change_key: equal checkpoints give equal keys | `t4` |
| safe_key lower-cases and exact_key does not; key_text reverses both, including a lone surrogate, and refuses a non-hex key | `t5` |
| visibility_filter equals Eligibility.includes over a table of scope keys, including two module paths that differ only in case and a project id holding a single quote | `t5`, `t12` |
| id_filter: quotes doubled, empty list selects nothing, a non-identifier refused | `t5` |
| StoreSettings.accepts_personal for each mode; write_wait_seconds refuses 0, a negative number, a fraction and a boolean, and defaults to 60 | `t3` |
| WriteLock: three threads that ask in order A, B, C go ahead in that order while A holds it | `t6` |
| WriteLock: a holder that releases and asks again queues behind the waiters already there | `t6` |
| WriteLock: a waiter past its timeout fails, leaves the queue and does not hold the lock, and the waiters behind it keep their places | `t6` |
| WriteLock: a request from the thread that holds the lock fails at once | `t6` |
| WriteLock: leaving the context by an exception releases the lock for the next waiter | `t6` |
| assert_matches and assert_implements follow bases, and assert_implements allows extra members | `t2` |
| apply of a new active entry, found by entry(id) with an Eligibility | `t8`, `t11`, `t12` |
| apply refuses a used id, a non-active addition, another identity and a personal entry in server mode, and writes nothing | `t8`, `t11`, `t12` |
| retirement changes status, retired_by and the retired fields only, and the entry leaves active_entries | `t8`, `t11`, `t12` |
| the same change twice is unchanged; a change from the wrong checkpoint is out_of_sequence | `t8`, `t11`, `t12` |
| entry and active_entries return only what the Eligibility includes, equal for both stores | `t8`, `t10`, `t12` |
| every user id comes back exactly as detected | `t8`, `t9`, `t12` |
| close and reopen: an applied entry is found by id | `t12` |
| a failure injected between the derived rows, the entries and the checkpoint, then the same change applied again: nothing stored twice and the checkpoint advances | `t12` |
| a reader thread reading while a change is applied sees all of the change or none | `t12` |
| a reader is not blocked while another thread holds the write lock: it returns the last committed version at once | `t10`, `t12` |
| a second write during a write waits and then goes ahead, for every method in the WRITE_METHODS table | `t11`, `t12` |
| a write that waits longer than write_wait_seconds fails with backend_failed naming store.writer and writes nothing, and the write in progress completes | `t12` |
| a write that fails inside the lock releases it, and a waiting writer then goes ahead | `t12` |
| no table name or path holds a user id: table names are a fixed set and the directory holds no encoded user id | `t9`, `t12` |
| history, terms and store_meta have the stated columns and keys; entries.vector accepts a null | `t9`, `t12` |
| open_store refuses an unknown format number and creates format 1 in an empty folder | `t10` |
| tests/test_architecture.py: only core/store_lancedb imports lancedb or pyarrow, core/common imports nothing outside core/common and core/utils, and the write lock module in core/utils imports no store, library or project package | `t1`, `t13` |
| tests/test_storage_interfaces.py: the fakes match the split protocols; the LanceDB store implements them | `t2`, `t13` |
| tests/test_settings.py and tests/test_config.py when a settings field changes | `t3` |

## 4. References

- **[[c1]]** `prior-artifact` `LLD 5579d26c8d62e65f s1 contract details (2.1 to 2.19): apply, checkpoint, entry, active_entries, projects, save_project, ProjectStore, EntryStore, plan_change, change_key, StoreSettings, WriteLock.hold, Eligibility.includes, visibility_filter, id_filter, safe_key, exact_key, key_text and open_store`
- **[[c2]]** `prior-artifact` `LLD 5579d26c8d62e65f s1 data model changes (3.1 to 3.10): the protocol split, StoreMode and StoreSettings, StoredEntry and ChangePlan, the entries, terms, history, checkpoints, projects and store_meta tables, the write lock, the protocol checks and BACKEND_LIBRARIES`
- **[[c3]]** `prior-artifact` `LLD 5579d26c8d62e65f s1 interaction with shared contracts: sc1 implemented and reopened once, sc2 implemented with no new Visibility type`
- **[[c4]]** `prior-artifact` `LLD 5579d26c8d62e65f s1 error paths, edge cases and invariants to preserve`
- **[[c5]]** `prior-artifact` `LLD 5579d26c8d62e65f s1 test strategy and acceptance mapping (ac1 to ac5)`
- **[[c6]]** `prior-artifact` `LLD 5579d26c8d62e65f s1 resolved questions and plan-time decisions: the process lock lives in s9; the HLD wording differences stand in docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/CORRECTIONS.md; the 60 second write_wait_seconds default stays; dm1 and cd1 are closed in this plan; Change has no graph field; the keys and filters live in core/store_lancedb; lancedb must be installed with the user's agreement`
