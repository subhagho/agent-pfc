<!-- insrc:artifact LLD-5579d26c8d62e65f-s1 -->

# LLD: STORY-5579d26c8d62e65f-s1 — Keep entries and retire them

## Summary

**Epic:** `keep-memory-durable-searchable-store`
**HLD base run:** `wf-1797861148076-xr2ig4`
**HLD effective hash:** `1f56ef3cc616...`
**Tracker:** [subhagho/agent-pfc#42](https://github.com/subhagho/agent-pfc/issues/42)

This story makes the memory durable. A new LanceDB package keeps each entry as one row, so a new entry is stored only when it is active and its id is unused, and a retirement changes only that entry. The rules for what a change may do, and for applying the same change again after a failure, are written once as pure functions in core/common, and both the LanceDB store and an in-memory test store follow them. User ids are never put into a table or file name: an entry is kept as ASCII-escaped JSON, so an id that UTF-8 cannot encode comes back exactly, and only a reversible hex key of the lower-cased id is a column.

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

**Rollout phase:** Phase A — Ports, backend skeleton and entries
**Owns:** `sc1` (Entry write contract), `sc2` (Store mode and visibility rule)

**Adjacent scope (owned by other stories — do NOT implement here):**
- `s2`: The phrases and edges tables, keying of phrases by normalized text, storing an entry's phrases and links in the same atomic change as the entry, the rebuild from stored entries, and the way the edge table leaves room for a provenance table later. — owns `sc3`
- `s3`: Vector search over entries and phrases, keyword search over tagged names with loose matching and exact-first ranking, the fetch limits, the result limit, the optional threshold and the cut counts. The pure core/retrieval package begins here with the limits, ranking and cut rules. — owns `sc4`
- `s4`: In core/retrieval: the walk over meaning edges with best-path score, per-hop factor and depth, the return of an exception with the rule it limits, and the preferred-only filter for competing entries (asking user's own entry first, then the latest stated). The filter is a pure function that module 6 also calls on merged results. Defaults for depth and factor are settings values, replaced after the quality story.
- `s5`: Proving every read goes through the visibility rule, including reads through shared phrase edges, the case-insensitive treatment of user ids, and the refusal of personal entries by a store whose mode does not accept them.
- `s6`: Refusal of vectors of another embedding identity on write and on search, and the replace-all step with its all-or-nothing behaviour. — owns `sc6`
- `s7`: The pure maintenance rules in core/maintenance, the move of retired entries to history without vectors and phrase links, purging, removal of old table versions, and the scheduled call to compact through the indexer thread. — owns `sc5`
- `s8`: Deleting a project's entries, history and search data in the order the maintenance rules set, removing phrases left without entries, leaving global entries and other projects untouched, and completing after a failure.
- `s9`: Opening the store for each mode from settings, the written statement of what is built first and what each later mode needs, and a check against the ports that the sync, server and quality work can be added without a change to the stored shape.

## 2. Contract details

**Surface level:** internal-shared

### 2.1 `EntryWriter.apply`

```typescript
def apply(self, change: Change) -> ChangeResult
```

**Parameters:**
- `change: Change` — One step of a session: additions with their vectors and terms, retirements, and the checkpoint it leaves the session at.

**Returns:** `ChangeResult` — applied with the new checkpoint; unchanged with the checkpoint held, when this change was applied before; out_of_sequence with the checkpoint held (absent when the store holds none for the session), when the change does not follow it. Nothing is written for the last two.

**Errors:**
- `Failure(invalid_input)` when An addition names an id already used by a different change (active, retired or in history); a retirement names an entry that is not stored or is already retired by a different change; the first vector's fingerprint differs from the one the store pinned; or an entry is personal and the store's mode does not accept personal entries. The message starts with the field at fault and never repeats a value. Nothing is written.
- `Failure(backend_failed)` when The library cannot read or write, or another write is already in progress. No half change is visible; applying the same change again completes it.

**Preconditions:**
- Called only by the single indexer thread.
- The change was built by its constructor, so it holds only active additions with distinct ids, one embedding identity and distinct retirements.

**Postconditions:**
- Additions are applied before retirements, so a change may retire an entry it adds.
- The entries table changes in one table version: a reader sees every row of the change or none.
- Only a retirement changes a stored row, and it changes only status, retired_at and replaced_by of that entry's record.
- Terms are written first, entries second and the checkpoint last, and every write is repeatable, so after a failure at any point applying the same change again stores nothing twice.
- The first change with additions pins the embedding identity; a later one with another identity is refused.

### 2.2 `EntryWriter.checkpoint`

```typescript
def checkpoint(self, agent: str, session_id: str) -> Checkpoint | None
```

**Parameters:**
- `agent: str` — The agent whose session it is.
- `session_id: str` — The session.

**Returns:** `Checkpoint | None` — Where the session was left off, or None when the store has not processed it.

**Errors:**
- `Failure(backend_failed)` when The checkpoints table cannot be read.

**Postconditions:**
- Never ahead of the entries stored: it advances only after every table of the change is written.

### 2.3 `EntryLookup.entry`

```typescript
def entry(self, entry_id: str, eligibility: Eligibility) -> Entry | None
```

**Parameters:**
- `entry_id: str` — The id of the entry.
- `eligibility: Eligibility` — Whose view this is; the entry is returned only when Eligibility.includes accepts its scope key.

**Returns:** `Entry | None` — The entry exactly as stored, active or retired, or None when no entry has the id in the entries table or the caller may not see it; the two cases cannot be told apart.

**Errors:**
- `Failure(backend_failed)` when The entries table cannot be read.

**Postconditions:**
- The returned entry equals the one added, including every user id exactly as detected.
- A retired entry is returned with its status, retired_at and replaced_by.

### 2.4 `EntryLookup.active_entries`

```typescript
def active_entries(self, eligibility: Eligibility) -> tuple[Entry, ...]
```

**Parameters:**
- `eligibility: Eligibility` — Whose view this is.

**Returns:** `tuple[Entry, ...]` — Every active entry the eligibility includes, ordered by id, none retired.

**Errors:**
- `Failure(backend_failed)` when The entries table cannot be read.

**Postconditions:**
- Reads the last committed version of the entries table once, so the result is all of a change or none of it.
- A personal entry is returned only for the user it belongs to, compared on lower-cased text.

### 2.5 `ProjectRegistry.projects`

```typescript
def projects(self) -> tuple[Project, ...]
```

**Returns:** `tuple[Project, ...]` — Every saved project, active or not, ordered by id.

**Errors:**
- `Failure(backend_failed)` when The projects table cannot be read.

### 2.6 `ProjectRegistry.save_project`

```typescript
def save_project(self, project: Project) -> None
```

**Parameters:**
- `project: Project` — The project to keep; one of the same id is replaced.

**Returns:** `None` — The project is kept in one table version.

**Errors:**
- `Failure(backend_failed)` when The projects table cannot be written, or another write is in progress.

**Preconditions:**
- Called only by the single indexer thread.

**Postconditions:**
- The project record round-trips exactly, including paths that UTF-8 cannot encode.

### 2.7 `ProjectStore`

```typescript
class ProjectStore(ProjectRegistry, Protocol): def delete_project(self, project: ProjectId) -> None
```

**Returns:** `None` — Unchanged by this story; delete_project and its postconditions stay on ProjectStore for s8, which adds the method to the LanceDB store.

**Postconditions:**
- ProjectStore keeps every member and every documented postcondition it has today; only projects and save_project move to ProjectRegistry.

### 2.8 `EntryStore`

```typescript
class EntryStore(EntryWriter, EntryLookup, Protocol): names / search / similar / compact
```

**Returns:** `None` — Unchanged for the members s3 and s7 build; checkpoint, apply and their postconditions move to EntryWriter.

**Postconditions:**
- A class that has every member of the parts satisfies EntryStore; the protocol check follows the protocol's bases, not only its own members.

### 2.9 `plan_change`

```typescript
def plan_change(change: Change, *, held: Checkpoint | None, stored: Mapping[str, StoredEntry], pinned: EncoderFingerprint | None, accepts_personal: bool) -> ChangePlan | ChangeResult
```

**Parameters:**
- `change: Change` — The change to apply.
- `held: Checkpoint | None` — What the store holds for the change's session.
- `stored: Mapping[str, StoredEntry]` — The stored entries, active, retired or in history, whose ids the change names, each with the keys of the changes that wrote and retired it.
- `pinned: EncoderFingerprint | None` — The identity the store pinned, or None when it has none.
- `accepts_personal: bool` — Whether the store's mode accepts personal entries.

**Returns:** `ChangePlan | ChangeResult` — A ChangeResult (unchanged, or out_of_sequence) when nothing is to be written; otherwise the plan: the identity to pin, the additions still to be stored (each possibly already retired by this change) and the retirements of stored entries still to be made.

**Errors:**
- `Failure(invalid_input)` when The refusals listed under EntryWriter.apply; checked in full before the plan is returned.

**Postconditions:**
- Pure: reads nothing and writes nothing.
- An entry written, or retired, by this same change is skipped, which is what makes a repeated change complete and not fail on its own earlier writes.
- A change whose to_checkpoint equals held is unchanged; one whose from_checkpoint differs from held is out of sequence; both are decided before the entries are examined.

### 2.10 `change_key`

```typescript
def change_key(checkpoint: Checkpoint) -> str
```

**Parameters:**
- `checkpoint: Checkpoint` — The change's to_checkpoint.

**Returns:** `str` — A fixed-length text identifying the change, from the canonical ASCII JSON of the checkpoint; used as written_by and retired_by.

**Postconditions:**
- Equal checkpoints give equal keys; no user id is hashed, as none is in a checkpoint.

### 2.11 `StoreSettings`

```typescript
@dataclass(frozen=True, kw_only=True) class StoreSettings: mode: StoreMode; @property accepts_personal -> bool
```

**Parameters:**
- `mode: StoreMode` — local, server or server_plus_local; for server_plus_local this is the machine-side store.

**Returns:** `StoreSettings` — accepts_personal is true for local and server_plus_local and false for server; it is computed, so the two cannot disagree.

**Errors:**
- `Failure(invalid_input)` when mode is not a StoreMode.

### 2.12 `Eligibility.includes`

```typescript
def includes(self, key: ScopeKey) -> bool
```

**Parameters:**
- `key: ScopeKey` — The scope key of an entry.

**Returns:** `bool` — The visibility rule of sc2, unchanged: personal keys only for the same user compared in lower case, global always, otherwise own project and, for a module key, a listed module.

**Postconditions:**
- Used as it is by the in-memory store; the LanceDB store builds the same rule as a filter, and the contract test holds the two equal.

### 2.13 `visibility_filter`

```typescript
def visibility_filter(eligibility: Eligibility) -> str
```

**Parameters:**
- `eligibility: Eligibility` — Whose view this is.

**Returns:** `str` — A filter expression for the entries table made only of fixed words, quoted tokens of validated identifiers and hex keys; no raw user text.

**Postconditions:**
- Selects exactly the rows whose scope key Eligibility.includes accepts.
- Every literal in it is a project id with single quotes doubled, a hex module key or a hex user key.

### 2.14 `safe_key`

```typescript
def safe_key(text: str) -> str
```

**Parameters:**
- `text: str` — A user id or a module path.

**Returns:** `str` — The hex of the UTF-8 of the lower-cased text with surrogates passed through; reversible by key_text; its alphabet is 0-9 and a-f.

**Postconditions:**
- Lower-casing is value.lower(), the rule UserId already compares on, so two ids that are equal give one key.
- Never a hash and never part of a table or file name.

### 2.15 `open_store`

```typescript
def open_store(directory: str, settings: StoreSettings) -> LanceStore
```

**Parameters:**
- `directory: str` — The folder holding the store; it is created when absent.
- `settings: StoreSettings` — The mode of this store.

**Returns:** `LanceStore` — A store implementing EntryWriter, EntryLookup and ProjectRegistry, holding what an earlier open of the folder kept.

**Errors:**
- `Failure(backend_failed)` when The folder cannot be opened, or holds a stored format this version does not know.

**Postconditions:**
- Opens no network connection and holds no credentials.
- Tables named for fixed words only; the directory is the only path the caller supplies.

## 3. Data model changes

### 3.1 `EntryStore` — invariant-change

Split into EntryWriter (checkpoint, apply), EntryLookup (entry, active_entries) and the members that stay for later stories (names, search, similar, compact). EntryStore inherits the first two, so it is every member it had plus the lookup methods; no postcondition is dropped. ProjectStore is split the same way into ProjectRegistry and delete_project.

```
+ class EntryWriter(Protocol): checkpoint, apply
+ class EntryLookup(Protocol): entry, active_entries
+ class ProjectRegistry(Protocol): projects, save_project
~ class EntryStore(EntryWriter, EntryLookup, Protocol): names, search, similar, compact
~ class ProjectStore(ProjectRegistry, Protocol): delete_project
```

**Call sites:**
- `src/agent_pfc/core/common/storage.py`
- `tests/test_storage_interfaces.py`
- `tests/protocol_checks.py`

### 3.2 `StoreMode and StoreSettings` — new

A new module core/common/store_mode.py. StoreMode is a StrEnum of local, server and server_plus_local. StoreSettings holds the mode and computes accepts_personal. It names no product and does no I/O.

```
+ StoreMode: LOCAL='local' | SERVER='server' | SERVER_PLUS_LOCAL='server_plus_local'
+ StoreSettings(mode: StoreMode); accepts_personal -> bool
```

**Call sites:**
- `src/agent_pfc/core/common/settings.py`

### 3.3 `StoredEntry and ChangePlan` — new

A new module core/common/change_rules.py with StoredEntry (an Entry and the keys of the changes that wrote and retired it), ChangePlan, plan_change and change_key. Pure: it imports only core/common and core/utils and the standard library's json and hashlib.

```
+ StoredEntry(entry, written_by: str, retired_by: str | None)
+ PlannedEntry(addition: Addition, retirement: Retirement | None)
+ ChangePlan(change_key, pin: EncoderFingerprint | None, additions: tuple[PlannedEntry, ...], retirements: tuple[Retirement, ...])
```

**Call sites:**
- `src/agent_pfc/core/common/storage.py`
- `src/agent_pfc/core/common/entries.py`

### 3.4 `entries table` — new

One row per entry, active or retired, until compaction moves a retired one to history (s7). The entry is kept as ASCII-escaped JSON with a format number, built by the encoder and decoder core/common already has, so every value is rebuilt through its own constructor. Only keys a filter needs are columns. The vector column is a fixed-size list of the pinned dimension and type.

```
entries(id string, status string, reach string, project string?, module_key string?, user_key string?, entry_json string, written_by string, retired_by string?, vector fixed_size_list<float16|float32|float64>[dimension])
```

**Call sites:**
- `src/agent_pfc/core/common/contract_codec.py`
- `src/agent_pfc/core/common/entries.py`
- `src/agent_pfc/core/common/users.py`

### 3.5 `terms table` — new

One row per related term of an entry, kept with its vector because Addition carries terms today. Written before the entries, so a term of an entry not yet stored is never read. s2 decides what happens to this table when it adds the phrase graph.

```
terms(entry_id string, term_key string, term_json string, vector fixed_size_list[dimension])  -- keyed by (entry_id, term_key)
```

**Call sites:**
- `src/agent_pfc/core/common/storage.py`

### 3.6 `history, checkpoints, projects and store_meta tables` — new

history is created empty with the entries' columns less the vector, plus retired_at; s1 only reads it, to refuse an id that compaction has moved there, and s7 writes it and must keep written_by and retired_by. checkpoints holds one row per agent and session. projects holds one row per project as JSON. store_meta holds the format number and the pinned embedding identity.

```
history(id, entry_json, written_by, retired_by, retired_at)
checkpoints(agent, session_id, checkpoint_json)
projects(id, project_json, active bool)
store_meta(key, value)
```

**Call sites:**
- `src/agent_pfc/core/common/checkpoints.py`
- `src/agent_pfc/core/common/projects.py`
- `src/agent_pfc/core/common/embedding.py`

## 4. Diagrams

- [ER model](./er-model.html)

## 5. Interaction with shared contracts

| Contract | Role | How |
| :--- | :--- | :--- |
| `sc1` | implements | s1 reopens the write definitions once: it splits EntryStore and ProjectStore into the parts named above, adds the pure rules that both stores follow, and implements them in the LanceDB store. It keeps Change, Addition, Retirement, ChangeResult and Checkpoint as they are. It does not add the graph field the sc1 sketch lists, because GraphChange is owned by s2; s2 adds an optional graph field with an empty default to Change, which changes no call. entry(id) takes an eligibility, so a personal entry cannot be read by another user. |
| `sc2` | implements | Eligibility.includes is the rule and stays as it is; there is no new Visibility type. s1 adds StoreMode and StoreSettings, and the LanceDB store builds the same rule as visibility_filter, which the contract test holds equal to Eligibility.includes over the same entries. Every read of this story takes an Eligibility. |

## 6. Error paths

**Error cases**

- **An addition uses an id that is already stored, as active, retired or in history, and was not written by this same change** (recoverable)
  - Detection: plan_change finds the id in the stored mapping with a written_by that differs from change_key(change.to_checkpoint).
  - Response: Raise Failure(invalid_input) 'additions.entry.id is already used', naming the field and not the id; write nothing.
  - User impact: The indexer reports a refused change; the session checkpoint does not advance.
- **A retirement names an entry that is not stored, or that a different change already retired** (recoverable)
  - Detection: plan_change finds no stored entry for the id, or a stored entry whose status is retired and whose retired_by differs from this change's key.
  - Response: Raise Failure(invalid_input) naming 'retirements.entry_id'; write nothing.
  - User impact: The change is refused whole; nothing else in it is applied.
- **A change carries a vector of an embedding identity other than the one the store pinned** (recoverable)
  - Detection: plan_change compares the addition's fingerprint with the pinned one and they differ.
  - Response: Raise Failure(invalid_input) naming 'additions.vector.fingerprint'; write nothing.
  - User impact: Entries embedded by another model are never mixed in; the caller must re-embed (s6).
- **A personal entry is added to a store whose mode does not accept personal entries** (recoverable)
  - Detection: plan_change sees addition.entry.scope.key.is_personal while accepts_personal is false.
  - Response: Raise Failure(invalid_input) naming 'additions.entry.scope.user'; write nothing.
  - User impact: A server store never holds a personal entry.
- **The library fails while a change is being written, after the terms but before the checkpoint, or between any two writes** (recoverable)
  - Detection: The call into the library raises an exception that is not a Failure.
  - Response: Raise Failure(backend_failed) with a message naming the table that could not be written and never repeating text from the change. The checkpoint was not advanced.
  - User impact: The caller applies the same change again: the terms are written again under the same keys, rows already written by this change are skipped, and the checkpoint advances.
- **A second write is started while one is running** (recoverable)
  - Detection: A non-blocking acquire of the store's write lock fails inside apply or save_project.
  - Response: Raise Failure(backend_failed) 'a write is already in progress'; the running write is not disturbed.
  - User impact: A caller that breaks the single-writer rule is told at once, not left to corrupt the order of checkpoints.
- **A change does not follow the session's checkpoint** (recoverable)
  - Detection: held is not None or from_checkpoint is not None, and the two are not equal.
  - Response: Return out_of_sequence with the held checkpoint; write nothing. This is a result, not a failure.
  - User impact: The caller learns where the store stands and sends the right change.
- **The folder holds a stored format number this version does not know** (terminal)
  - Detection: open_store reads store_meta and the format value is not 1.
  - Response: Raise Failure(backend_failed) 'the stored format is not known'; open nothing.
  - User impact: A store written by a newer version is not read wrongly.
- **A stored row cannot be decoded into an Entry** (terminal)
  - Detection: decode_value raises a Failure while building the entry from entry_json.
  - Response: Raise Failure(backend_failed) 'a stored entry cannot be read', naming the table and not the id or the text.
  - User impact: A damaged row stops the read that reached it and is reported; no entry is invented or repaired.
- **A vector's type cannot be held by a table column** (recoverable)
  - Detection: The dtype of the pinned fingerprint is not float16, float32 or float64 when the entries table is created.
  - Response: Raise Failure(invalid_input) naming 'additions.vector.fingerprint'; nothing is pinned and no table is created.
  - User impact: An unsupported embedding type is refused at the first write and not found later at search.

**Edge cases**

| Input | Expected |
| :--- | :--- |
| A user id of mixed case, with a namespace and a backslash, such as DOMAIN\Alice | The entry reads back with the id exactly as detected; the user_key is the hex of the lower-cased text; an eligibility for domain\alice sees it. |
| A user id holding a lone surrogate that UTF-8 cannot encode | The entry reads back with the same id; the escaped JSON and the surrogate-passing hex key never reach Arrow as raw text, so nothing is refused. |
| A user id that equals another only in case, stated by two sources of one entry | Both are kept as detected inside the entry; only the personal scope user is mirrored in user_key. |
| A module path or project id that holds a single quote | A module path is a hex key in the filter; a project id is quoted with its quote doubled, so no input can end the quoted token. |
| A change with no additions and no retirements | The checkpoint advances and the result is applied; no entry row is written. |
| A change that adds an entry and retires it in the same change | The entry is stored once, already retired, with written_by and retired_by both set to the change's key; active_entries never returns it. |
| The same change applied again after it was fully applied | The result is unchanged with the held checkpoint; nothing is written. |
| The same change applied again after the entries were written but the checkpoint was not | Every addition and retirement is recognised as this change's and skipped; the checkpoint advances; the result is applied. |
| The first change with additions, on an empty folder | The store pins the embedding identity, creates the entries and terms tables at its dimension and type, and then writes. |
| A reader opened before a change is written | It sees the earlier version until it reads again, and then sees the whole change. |
| A reopened store, read after a restart | An entry added before the restart is found by its id with every field equal to the one added. |
| An entry id that exists only in history | An addition of that id is refused as used; entry(id) returns None, as history is not read by s1. |

**Invariants to preserve**

- A new entry is stored only as active with an unused id, and only a retirement changes a stored entry. [[c1]]
- A user id is kept exactly as detected, is never hashed or derived, and is encoded into safe names by the store itself, inside its own backend. [[c7]]
- The storage library is imported only by its backend package; core/common names no product and does no I/O. [[c10]]

## 7. Test strategy

**Test framework:** `pytest`

**Test levels**

- **unit** — Prove each pure rule with plain values and no database.
  - Subjects: `plan_change and change_key in src/agent_pfc/core/common/change_rules.py, every refusal and every repeat case`, `StoreSettings.accepts_personal for each StoreMode`, `safe_key and key_text: reversible, lower-cased, safe alphabet, surrogates passed through`, `visibility_filter: fixed words and quoted tokens only, hostile project ids and module paths`, `the row builders and parsers of the backend: an Entry survives encode and decode exactly, including ids UTF-8 cannot encode`, `the protocol check, so that it follows a protocol's bases`
  - Fixtures: `tests/project_builders.py for entries, scopes, sources and checkpoints`, `tests/fake_embedder.py for vectors of one identity`
- **contract** — Hold the in-memory store and the LanceDB store to one behaviour with one set of tests.
  - Subjects: `tests/test_store_contract.py: one module whose fixture runs every test against the in-memory store and the LanceDB store`, `add and find by id, refuse a used id, refuse a non-active addition, retire, visibility for each kind of scope and for personal entries, projects round trip, checkpoint and out-of-sequence, the repeated change, the pinned identity, the mode that refuses personal entries`, `visibility_filter against Eligibility.includes over a set of entries in every scope kind`
  - Fixtures: `tests/memory_store.py: the in-memory store that implements EntryWriter, EntryLookup and ProjectRegistry through plan_change`, `tmp_path for the LanceDB folder`
- **integration** — Prove what only the real library can show: persistence across a restart, one table version per change, readers seeing whole changes, one writer, and recovery from a failure between writes.
  - Subjects: `tests/test_store_lancedb.py: close and reopen the store and read every entry again`, `a thread writes many changes while another reads, and every read equals a whole number of changes`, `a second concurrent write is refused and the first completes`, `a failure injected into each private write step in turn (terms, pin, entries, checkpoint), then the same change applied again leaves no row twice and advances the checkpoint`, `the stored files and table names contain no part of any user id`, `an unknown stored format is refused on open`
  - Fixtures: `tmp_path`, `monkeypatch of the store's private write methods`
- **unit** — Keep the architecture rules true for the new packages and the new dependency.
  - Subjects: `tests/test_architecture.py: rows for core.store_lancedb, core.retrieval and core.maintenance, each with an 'Added by' comment, and the two pinned-set tests`, `only core.store_lancedb imports lancedb or pyarrow`, `core/common/change_rules.py and store_mode.py import only core/common and core/utils and the standard library's json and hashlib`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_store_contract.py: an added active entry is found by its id with every field equal, for both stores`, `tests/test_store_lancedb.py: the store is closed, opened again and the same entry is found by its id` |
| `ac2` | `tests/test_change_rules.py: a used id and an id used only in history are refused naming additions.entry.id, and the message never holds the id`, `tests/test_store_contract.py: after each refused change both stores hold exactly what they held before, including the checkpoint`, `tests/test_storage_definitions.py: an Addition of a retired entry is refused by its own definition` |
| `ac3` | `tests/test_store_contract.py: after a retirement entry() returns the retired entry with retired_at and replaced_by and active_entries no longer holds it; every other entry equals what it was`, `tests/test_store_lancedb.py: the rewritten row differs from the old one only in status, retired_by and the retired fields of entry_json` |
| `ac4` | `tests/test_store_lancedb.py: a reader thread reading while a writer thread applies changes sees only whole changes`, `tests/test_store_lancedb.py: a second write started during a write is refused with backend_failed and the first completes`, `tests/test_store_lancedb.py: a failure injected after each write step, then the same change applied again, leaves no entry or term twice and advances the checkpoint`, `tests/test_store_lancedb.py: apply and save_project are the only methods of the store that write, found by reading the class's public members` |
| `ac5` | `tests/test_store_contract.py: an entry whose scope user and source speakers are DOMAIN\Alice, a mixed-case id and an id with a lone surrogate comes back equal, and an eligibility in another case sees the personal entry`, `tests/test_store_keys.py: safe_key is reversible, equal for ids equal in case, and uses only 0-9 and a-f`, `tests/test_store_lancedb.py: after storing such entries, no file or table name under the store's folder contains the id, its lower-cased form, its hex key or a hash of it` |

## 8. Alternatives considered

### 8.1 a1: Whole entry as one encoded record, shared write rules, narrow ports — **CHOSEN**

Each entry is one row holding the entry as ASCII-escaped JSON plus a few filter columns; the rules for applying a change are pure functions in core/common that the fake and the backend both call; the existing protocols are split into the parts s1 builds and the parts later stories build.

The entries table has one row per entry: the id, the status, the scope columns that a filter needs (reach, project, a module key, and a user key), the vector, the entry itself as JSON through the encoder that core/common already has (every character outside ASCII escaped, so text UTF-8 cannot encode survives), the key of the change that wrote it, and the key of the change that retired it. A pure function in core/common, plan_change, takes a change and what the store holds and returns either the result to give back (unchanged, out of sequence) or the rows to write; it raises the refusals. Both the in-memory store and the LanceDB store call it, so the rules exist once. Writes go to the terms table first, then to the entries table in one merge_insert that adds the new rows and rewrites the retired ones, and the checkpoint last, so a reader sees a change in the entries table all at once. The existing EntryStore is split into EntryWriter (checkpoint, apply) and EntryLookup (entry, active_entries) for this story; its search, similar, names and compact members stay for s3 and s7. ProjectStore is split the same way into ProjectRegistry (projects, save_project) and the delete that s8 adds.

The store mode is a small frozen setting in core/common whose accepts_personal is computed from the mode, so the two cannot disagree.

### 8.2 a2: Every entry field as its own column

The entries table has a typed column for each field of the entry, including nested lists of sources and entities as Arrow structs.

The table schema mirrors Entry: text, kind, status, reach, project, module path, retired_at, replaced_by, provenance, and lists of structs for sources and named entities. A user id is a column in each place it occurs: the personal user in the scope and the speaker in each source. Rules for applying a change stay inside the backend, written against the table rows, and the fake repeats them against its own dictionaries. The existing protocols are left whole.

A query can then filter or project on any field with no decoding, and the table can be read by other tools.

**Rejected because:** Every entry field as its own column still needs the user ids encoded, because Arrow refuses a lone surrogate, which brings back the encoded record. It repeats the write rules in the fake and the backend so they can drift apart, and keeping the protocols whole would make the store provide search and compact before s3 and s7 exist.

### 8.3 a3: Smallest: one record per entry, rules inside the backend, protocols unsplit

The same record shape as a1, but the rules for applying a change are written in the backend only, the fake copies them, and EntryStore stays one protocol.

One LanceDB class implements the existing EntryStore as it is. Methods that belong to later stories (search, similar, names, compact) are present and raise a Failure saying they are not built yet. The rules of apply are written inside the class against the table; the fake in tests repeats them. Nothing in core/common changes except the store mode setting.

This touches the fewest files and leaves storage.py alone.

**Rejected because:** The smallest shape leaves two copies of the write rules, one in the backend and one in the fake, and a store whose search and compact raise 'not built', so the protocol is met in name only and s3 and s7 would have to replace stubs in a class they do not own.

## 9. References

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-service-and-storage` — "V2 There is one store, in LanceDB, owned by agent-pfc and not shared with insrc. V3 One indexer thread ... is the only writer. V9 The store accepts a new entry only as active and with an unused ID."
- **[[c5]]** `doc` `docs/REQUIREMENTS.md#16-deployment` — "D4 Personal entries are marked in the same index (E3) and are never sent to the server. D12 Every module is designed for all three deployment modes (D1) ... Building is phased."
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py` — "class EntryStore(Protocol): Keeps entries with their vectors and related terms, and finds them."
- **[[c7]]** `code` `src/agent_pfc/core/common/users.py` — "A user id is kept exactly as it was detected, namespace and domain included ... It is never hashed, trimmed or derived."
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable` — "Backend-specific details, such as llama.cpp or LanceDB, stay inside their backend. Keep pure logic apart from I/O."
- **[[c13]]** `analyze-bundle` `s1 bundle 1: store-related definitions, protocols and fakes that exist; no LanceDB code yet` — "No store backend exists. core/common holds storage.py (StoredVector, Term, Addition, Change, ChangeStatus, ChangeResult, CompactionResult, Lookup, ScoredEntry, Matches, ProjectStore, EntryStore)."
- **[[c14]]** `analyze-bundle` `s1 bundle 2: the domain types an entry is made of and how a user id is compared` — "UserId (users.py) accepts any text without a control character, so a lone surrogate that UTF-8 cannot encode is allowed; two ids are equal when value.lower() is equal."
- **[[c15]]** `analyze-bundle` `s1 bundle 3: package conventions and dependency rules for a new backend package` — "tests/test_architecture.py holds the ALLOWED table, the NAMESPACES set, BACKEND_LIBRARIES = (llama_cpp, lancedb) and two pinned-set tests whose rows need an 'Added by' comment."
- **[[c16]]** `analyze-bundle` `s1 bundle 4: what LanceDB 0.42.1 does that the store design relies on, measured outside the project` — "A table add and a merge_insert each commit exactly one table version. Arrow refuses a lone-surrogate string with UnicodeEncodeError."
- **[[c17]]** `code` `src/agent_pfc/core/common/contract_codec.py` — "Decoding builds each value through its own definition, so a value that could not be built in code cannot arrive from the wire."
- **[[c18]]** `code` `src/agent_pfc/core/common/projects.py` — "def includes(self, key: ScopeKey) -> bool: Whether entries with this key apply."
- **[[c19]]** `code` `tests/protocol_checks.py` — "def assert_matches(fake: type, protocol: type) -> None: `fake` has the protocol's public members, each with the same signature."

## 10. Open questions

- Does the LanceDB store need a lock that stops a second process opening the same folder for writing? The design guards the writer inside one process only; a lock file would be opened in s9, which owns opening the store, unless you want it here.
- The terms table keeps the flat related terms Addition carries today. s2 adds the phrase graph that replaces them: should s2 stop writing terms then, or keep both? s2 decides when its LLD is designed.
- The LLD refines the HLD sketches of sc1 and sc2 in four places (entry() takes an eligibility, Change has no graph field from s1, there is no Visibility type, and the write rules live in core/common/change_rules.py). Record them as an amendment to the HLD, or accept them as LLD detail?

## Citations

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-service-and-storage` — "V2 There is one store, in LanceDB, owned by agent-pfc and not shared with insrc. V3 One indexer thread ... is the only writer. V9 The store accepts a new entry only as active and with an unused ID."
- **[[c5]]** `doc` `docs/REQUIREMENTS.md#16-deployment` — "D4 Personal entries are marked in the same index (E3) and are never sent to the server. D12 Every module is designed for all three deployment modes (D1) ... Building is phased."
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py` — "class EntryStore(Protocol): Keeps entries with their vectors and related terms, and finds them."
- **[[c7]]** `code` `src/agent_pfc/core/common/users.py` — "A user id is kept exactly as it was detected, namespace and domain included ... It is never hashed, trimmed or derived."
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable` — "Backend-specific details, such as llama.cpp or LanceDB, stay inside their backend. Keep pure logic apart from I/O."
- **[[c13]]** `analyze-bundle` `s1 bundle 1: store-related definitions, protocols and fakes that exist; no LanceDB code yet` — "No store backend exists. core/common holds storage.py (StoredVector, Term, Addition, Change, ChangeStatus, ChangeResult, CompactionResult, Lookup, ScoredEntry, Matches, ProjectStore, EntryStore)."
- **[[c14]]** `analyze-bundle` `s1 bundle 2: the domain types an entry is made of and how a user id is compared` — "UserId (users.py) accepts any text without a control character, so a lone surrogate that UTF-8 cannot encode is allowed; two ids are equal when value.lower() is equal."
- **[[c15]]** `analyze-bundle` `s1 bundle 3: package conventions and dependency rules for a new backend package` — "tests/test_architecture.py holds the ALLOWED table, the NAMESPACES set, BACKEND_LIBRARIES = (llama_cpp, lancedb) and two pinned-set tests whose rows need an 'Added by' comment."
- **[[c16]]** `analyze-bundle` `s1 bundle 4: what LanceDB 0.42.1 does that the store design relies on, measured outside the project` — "A table add and a merge_insert each commit exactly one table version. Arrow refuses a lone-surrogate string with UnicodeEncodeError."
- **[[c17]]** `code` `src/agent_pfc/core/common/contract_codec.py` — "Decoding builds each value through its own definition, so a value that could not be built in code cannot arrive from the wire."
- **[[c18]]** `code` `src/agent_pfc/core/common/projects.py` — "def includes(self, key: ScopeKey) -> bool: Whether entries with this key apply."
- **[[c19]]** `code` `tests/protocol_checks.py` — "def assert_matches(fake: type, protocol: type) -> None: `fake` has the protocol's public members, each with the same signature."
