<!-- insrc:artifact LLD-5579d26c8d62e65f-s1 -->

# LLD: STORY-5579d26c8d62e65f-s1 — Keep entries and retire them

## Summary

**Epic:** `keep-memory-durable-searchable-store`
**HLD base run:** `wf-1797861148076-xr2ig4`
**HLD effective hash:** `1f56ef3cc616...`
**Tracker:** [subhagho/agent-pfc#42](https://github.com/subhagho/agent-pfc/issues/42)

This story makes the memory durable. A LanceDB backend keeps each entry as one row, so a new entry is stored only when it is active and its id is unused, and a retirement changes only that entry. The rules for what a change may do, and for applying the same change again after a failure, are pure functions in core/common that both the LanceDB store and an in-memory test store follow, in one fixed order of checks. User ids are never put into a table or file name: an entry is kept as ASCII-escaped JSON, and only a reversible hex key of the lower-cased user id and of the exact module path are columns. Two threads write the store, the indexer thread and the compaction thread of s7, and one fair blocking write lock, a small primitive in core/utils held by the LanceDB store, lets only one write at a time and lets waiting writers go ahead in arrival order; readers never take it and always see a whole committed change. The story also fixes the shape that later stories rely on: history with its scope columns, a vector column that may be null in a blank stub, one list of store_meta keys, and a filter builder for a list of ids.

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
- `change: Change` — One step of a session: additions with their vectors, terms and links, retirements, and the checkpoint it leaves the session at.

**Returns:** `ChangeResult` — applied with the new checkpoint; unchanged with the checkpoint held, when this change was applied before; out_of_sequence with the checkpoint held (absent when the store holds none for the session). Nothing is written for the last two.

**Errors:**
- `Failure(invalid_input)` when An addition names an id already used by a different change (active, retired or in history); a retirement names an entry that is not stored or is already retired by a different change; the first vector's fingerprint differs from the one the store pinned; or an entry is personal and the store's mode does not accept personal entries. The message starts with the field at fault and never repeats a value. Nothing is written.
- `Failure(backend_failed)` when The library cannot read or write, or the write lock was not obtained within write_wait_seconds because another write held it. No half change is visible; applying the same change again completes it.

**Preconditions:**
- Called by the indexer thread; the compaction thread of s7 is the only other writer, and the write lock keeps their writes apart, so the caller does not coordinate.
- The change was built by its constructor, so it holds only active additions with distinct ids, one embedding identity and distinct retirements.

**Postconditions:**
- Takes the write lock for the whole call and waits for its turn when another write holds it; waiters go ahead in arrival order.
- The checks run in one fixed order: first unchanged or out_of_sequence, decided from the checkpoints alone, then the identity pin, then ids, scopes and mode. So a change already applied is unchanged even when its vectors are of an identity the store has since replaced.
- Additions are applied before retirements, so a change may retire an entry it adds.
- The entries table changes in one table version: a reader sees every row of the change or none.
- Only a retirement changes a stored row, and it changes only status, retired_by and the retired fields (retired_at, replaced_by) held inside that entry's record.
- Rows that other stories derive are written before the entries, the entries in one merge, and the checkpoint last; every write is repeatable, so after a failure at any point applying the same change again stores nothing twice.
- The first change with additions pins the embedding identity; a later one with another identity is refused.
- A change is identified by its to_checkpoint alone: a different change that carries an applied to_checkpoint is treated as the same change.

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
- A read; it does not take the write lock and does not wait for a write.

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
- A read; it does not take the write lock.

### 2.4 `EntryLookup.active_entries`

```typescript
def active_entries(self, eligibility: Eligibility) -> tuple[Entry, ...]
```

**Parameters:**
- `eligibility: Eligibility` — Whose view this is.

**Returns:** `tuple[Entry, ...]` — Every active entry the eligibility includes, ordered by entry id as text, none retired.

**Errors:**
- `Failure(backend_failed)` when The entries table cannot be read.

**Postconditions:**
- Reads the last committed version of the entries table once, so the result is all of a change or none of it, also while a write holds the lock.
- A personal entry is returned only for the user it belongs to, compared on lower-cased text.

### 2.5 `ProjectRegistry.projects`

```typescript
def projects(self) -> tuple[Project, ...]
```

**Returns:** `tuple[Project, ...]` — Every saved project, active or not, ordered by id.

**Errors:**
- `Failure(backend_failed)` when The projects table cannot be read.

**Postconditions:**
- A read; it does not take the write lock.

### 2.6 `ProjectRegistry.save_project`

```typescript
def save_project(self, project: Project) -> None
```

**Parameters:**
- `project: Project` — The project to keep; one of the same id is replaced.

**Returns:** `None` — The project is kept in one table version.

**Errors:**
- `Failure(backend_failed)` when The projects table cannot be written, or the write lock was not obtained within write_wait_seconds.

**Preconditions:**
- Called by the indexer thread; the write lock keeps its write apart from the compaction thread's.

**Postconditions:**
- Takes the write lock for the whole call and waits for its turn.
- The project record round-trips exactly as the Project definition admits it; every text in it is text that UTF-8 can encode, as the definitions require.

### 2.7 `ProjectStore`

```typescript
class ProjectStore(ProjectRegistry, Protocol): def delete_project(self, project: ProjectId) -> None
```

**Returns:** `None` — Unchanged by this story; delete_project and its postconditions stay on ProjectStore for s8, which adds the method to the LanceDB store and changes its return type.

**Postconditions:**
- ProjectStore keeps every member and every documented postcondition it has today; only projects and save_project move to ProjectRegistry.

### 2.8 `EntryStore`

```typescript
class EntryStore(EntryWriter, EntryLookup, Protocol): names / search / similar / compact
```

**Returns:** `None` — Unchanged for the members s3, s5 and s7 build; checkpoint, apply and their postconditions move to EntryWriter.

**Postconditions:**
- A class that has every member of the parts satisfies EntryStore.
- The protocol check has two forms: assert_matches, for a fake, follows a protocol's bases and requires exactly the protocol's members; assert_implements, for a backend class, follows the bases and requires every member with the same signature but allows extra members such as close or private helpers.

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
- A change whose to_checkpoint equals held is unchanged; one whose from_checkpoint differs from held is out of sequence; both are decided before the pin and the entries are examined.
- An entry written, or retired, by this same change is skipped, which is what makes a repeated change complete and not fail on its own earlier writes.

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
@dataclass(frozen=True, kw_only=True) class StoreSettings: mode: StoreMode; write_wait_seconds: int = 60; @property accepts_personal -> bool
```

**Parameters:**
- `mode: StoreMode` — local, server or server_plus_local; for server_plus_local this is the machine-side store.
- `write_wait_seconds: int` _(optional)_ — How long a write waits for the write lock before it fails; a whole number of at least 1, 60 by default.

**Returns:** `StoreSettings` — accepts_personal is true for local and server_plus_local and false for server; it is computed, so the two cannot disagree.

**Errors:**
- `Failure(invalid_input)` when mode is not a StoreMode, or write_wait_seconds is not a whole number of at least 1 (a boolean is refused).

**Postconditions:**
- A settings value read from the configuration, not a constant of the store.

### 2.12 `WriteLock.hold`

```typescript
def hold(self, timeout_seconds: float) -> ContextManager[None]
```

**Parameters:**
- `timeout_seconds: float` — The longest the caller waits for its turn.

**Returns:** `ContextManager[None]` — A context in which the caller is the only holder; leaving it, by return or by an exception, releases the lock.

**Errors:**
- `Failure(backend_failed)` when The turn did not come within timeout_seconds; the waiter leaves the queue and nothing was held.

**Preconditions:**
- The caller does not already hold the lock; it is not re-entrant, so a write method that needs another write method's work calls its inner locked method.

**Postconditions:**
- First come first served: waiters get the lock in the order they asked, and a holder that releases and asks again queues behind the waiters already there.
- Holds no store knowledge, does no I/O and names no product; one WriteLock is created per store by open_store.
- A reader never calls it.

### 2.13 `Eligibility.includes`

```typescript
def includes(self, key: ScopeKey) -> bool
```

**Parameters:**
- `key: ScopeKey` — The scope key of an entry.

**Returns:** `bool` — The visibility rule of sc2, unchanged: personal keys only for the same user compared in lower case, global always, otherwise own project and, for a module key, a listed module compared as exact text.

**Postconditions:**
- Used as it is by the in-memory store; the LanceDB store builds the same rule as a filter, and the contract test holds the two equal, including for two module paths that differ only in case.

### 2.14 `visibility_filter`

```typescript
def visibility_filter(eligibility: Eligibility) -> str
```

**Parameters:**
- `eligibility: Eligibility` — Whose view this is.

**Returns:** `str` — A filter expression for the entries table made only of fixed words, quoted tokens of validated identifiers and hex keys; no raw user text.

**Postconditions:**
- Selects exactly the rows whose scope key Eligibility.includes accepts.
- Every literal in it is a project id with single quotes doubled, an exact hex module key or a lower-cased hex user key.

### 2.15 `id_filter`

```typescript
def id_filter(ids: Sequence[str]) -> str
```

**Parameters:**
- `ids: Sequence[str]` — Entry ids to select; each a validated identifier.

**Returns:** `str` — A filter expression selecting the rows whose id is in the list, built from fixed words and quoted tokens with single quotes doubled.

**Errors:**
- `Failure(invalid_input)` when An id is not a validated identifier text.

**Postconditions:**
- Used by every read that takes a list of ids; an id holding a single quote cannot end the quoted token.
- An empty list selects nothing.

### 2.16 `safe_key`

```typescript
def safe_key(text: str) -> str
```

**Parameters:**
- `text: str` — A user id.

**Returns:** `str` — The hex of the UTF-8 of the lower-cased text with surrogates passed through; reversible by key_text; its alphabet is 0-9 and a-f.

**Postconditions:**
- Lower-casing is value.lower(), the rule UserId already compares on, so two ids that are equal give one key.
- Never a hash and never part of a table or file name.

### 2.17 `exact_key`

```typescript
def exact_key(text: str) -> str
```

**Parameters:**
- `text: str` — A module path.

**Returns:** `str` — The hex of the UTF-8 of the text exactly as given, with no case folding; its alphabet is 0-9 and a-f.

**Postconditions:**
- Two module paths that differ only in case give two keys, as Eligibility.includes treats them as two modules.

### 2.18 `key_text`

```typescript
def key_text(key: str) -> str
```

**Parameters:**
- `key: str` — A key made by safe_key or exact_key.

**Returns:** `str` — The text the key was made from, in the case the key holds; surrogates passed through.

**Errors:**
- `Failure(invalid_input)` when The key holds a character outside 0-9 and a-f or an odd number of digits.

**Postconditions:**
- Used by tests and diagnostics; no read of the store depends on it.

### 2.19 `open_store`

```typescript
def open_store(directory: str, settings: StoreSettings) -> LanceStore
```

**Parameters:**
- `directory: str` — The folder holding the store; it is created when absent.
- `settings: StoreSettings` — The mode of this store and the write wait limit.

**Returns:** `LanceStore` — A store implementing EntryWriter, EntryLookup and ProjectRegistry, holding what an earlier open of the folder kept.

**Errors:**
- `Failure(backend_failed)` when The folder cannot be opened, or holds a stored format this version does not know.

**Postconditions:**
- Opens no network connection and holds no credentials.
- Tables named for fixed words only; the directory is the only path the caller supplies.
- Creates the one WriteLock of the store, with the wait limit of settings.write_wait_seconds.
- s5 adds the mode check and s9 adds the process lock and close to this function; neither changes what is described here.

## 3. Data model changes

### 3.1 `EntryStore, ProjectStore and the new protocols` — invariant-change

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

A new module core/common/store_mode.py. StoreMode is a StrEnum of local, server and server_plus_local. StoreSettings holds the mode and the write wait limit and computes accepts_personal. It names no product and does no I/O.

```
+ StoreMode: LOCAL='local' | SERVER='server' | SERVER_PLUS_LOCAL='server_plus_local'
+ StoreSettings(mode: StoreMode, write_wait_seconds: int = 60); accepts_personal -> bool
```

**Call sites:**
- `src/agent_pfc/core/common/settings.py`

### 3.3 `StoredEntry and ChangePlan` — new

A new module core/common/change_rules.py with StoredEntry (an Entry and the keys of the changes that wrote and retired it), PlannedEntry, ChangePlan, plan_change and change_key. Pure: it imports only core/common and core/utils and the standard library's json and hashlib.

```
+ StoredEntry(entry, written_by: str, retired_by: str | None)
+ PlannedEntry(addition: Addition, retirement: Retirement | None)
+ ChangePlan(change_key, pin: EncoderFingerprint | None, additions: tuple[PlannedEntry, ...], retirements: tuple[Retirement, ...])
```

**Call sites:**
- `src/agent_pfc/core/common/storage.py`
- `src/agent_pfc/core/common/entries.py`

### 3.4 `entries table` — new

One row per entry, active or retired, until compaction moves a retired one to history (s7). The entry is kept as ASCII-escaped JSON with a format number, built by the encoder and decoder core/common already has. Only keys a filter needs are columns: module_key is the exact hex of the module path, user_key the lower-cased hex of the personal scope user. The vector column is a fixed-size list of the pinned dimension and type and may be null, which only a blank stub of s7 has. s3 adds its own name columns to this table.

```
entries(id string, status string, reach string, project string?, module_key string?, user_key string?, entry_json string, written_by string, retired_by string?, vector fixed_size_list<float16|float32|float64>[dimension]?)
```

**Call sites:**
- `src/agent_pfc/core/common/contract_codec.py`
- `src/agent_pfc/core/common/entries.py`
- `src/agent_pfc/core/common/users.py`

### 3.5 `terms table` — new

One row per related term of an entry, kept with its vector because Addition carries terms. Written before the entries, so a term of an entry not yet stored is never read. s2 keeps this table as the record of an entry's related terms and derives its phrases from it.

```
terms(entry_id string, term_key string, term_json string, vector fixed_size_list[dimension])  -- keyed by (entry_id, term_key)
```

**Call sites:**
- `src/agent_pfc/core/common/storage.py`

### 3.6 `history table` — new

Created empty with the entries' scope columns, so that s5 can read user_key, s7 can write it and s8 can delete by project without any of them changing the table. It has no vector and no name columns. s1 only reads it, to refuse an id that compaction has moved there; s7 writes it and keeps written_by and retired_by.

```
history(id string, status string, reach string, project string?, module_key string?, user_key string?, entry_json string, written_by string, retired_by string?, retired_at string)
```

**Call sites:**
- `src/agent_pfc/core/common/entries.py`
- `src/agent_pfc/core/common/users.py`

### 3.7 `checkpoints, projects and store_meta tables` — new

checkpoints holds one row per agent and session. projects holds one row per project as JSON. store_meta holds one list of keys for all stories: format (the stored format number, 1), pin (the pinned embedding identity) from s1, generation from s6, index_format from s2 and last_compacted from s7.

```
checkpoints(agent, session_id, checkpoint_json)
projects(id, project_json, active bool)
store_meta(key, value)  -- keys: format, pin, generation, index_format, last_compacted
```

**Call sites:**
- `src/agent_pfc/core/common/checkpoints.py`
- `src/agent_pfc/core/common/projects.py`
- `src/agent_pfc/core/common/embedding.py`

### 3.8 `write lock (the writer guard of the other LLDs)` — new

A small primitive WriteLock in a new module core/utils/write_lock.py: one lock, first come first served, with a wait limit, that holds no store knowledge and does no I/O. open_store creates one per store from settings.write_wait_seconds, and every writing method of the LanceDB store holds it for the whole call. s1 gives it to apply and save_project; later stories add rebuild_from_entries (s2), replace_vectors (s6), compact (s7) and delete_project (s8) and list each in the table WRITE_METHODS of the store test. The two writer threads are the indexer thread and the compaction thread; the lock keeps their writes apart and neither has to know of the other. It is not re-entrant: a write method that needs the work of another writes through that method's locked inner function. Reads never take it. Other LLDs call this the writer guard; it is the same object, now blocking and fair instead of failing at once.

```
+ WriteLock.hold(timeout_seconds) -> ContextManager[None]  -- fair, blocking, with a wait limit
+ WRITE_METHODS: apply, save_project (s1); rebuild_from_entries (s2); replace_vectors (s6); compact (s7); delete_project (s8)
```

**Call sites:**
- `tests/test_store_lancedb.py`
- `tests/test_write_lock.py`

### 3.9 `protocol checks` — field-add

tests/protocol_checks.py gains assert_implements and a helper that collects a protocol's members through its bases; assert_matches follows the bases too. The test that lists the store's writing methods is a table, so a story that adds one adds a row.

```
+ assert_implements(cls, protocol): every member of the protocol and its bases with the same signature; extra members allowed
~ assert_matches(fake, protocol): follows the bases
```

**Call sites:**
- `tests/protocol_checks.py`
- `tests/test_storage_interfaces.py`

### 3.10 `BACKEND_LIBRARIES` — field-modify

The architecture test's list of backend libraries gains pyarrow beside llama_cpp and lancedb, so that only core/store_lancedb may import Arrow, as the HLD states.

```
- BACKEND_LIBRARIES = (llama_cpp, lancedb)
+ BACKEND_LIBRARIES = (llama_cpp, lancedb, pyarrow)
```

**Call sites:**
- `tests/test_architecture.py`

## 4. Interaction with shared contracts

| Contract | Role | How |
| :--- | :--- | :--- |
| `sc1` | implements | s1 reopens the write definitions once: it splits EntryStore and ProjectStore into the parts named above, adds the pure rules that both stores follow, and implements them in the LanceDB store. It keeps Change, Addition, Retirement, ChangeResult and Checkpoint as they are. The sc1 sketch lists an optional graph field on Change; s2 puts an entry's links on Addition instead, so Change has no graph field, and this is raised as an HLD proposal. entry(id) takes an eligibility, so a personal entry cannot be read by another user. The order of checks in apply is fixed here. The sketch's precondition that apply is called only by the indexer thread is replaced: the indexer thread and the compaction thread both write, and the write lock of this story keeps their writes apart, as requirements 0.16 V3 now says. |
| `sc2` | implements | Eligibility.includes is the rule and stays as it is; there is no new Visibility type. s1 adds StoreMode and StoreSettings, and the LanceDB store builds the same rule as visibility_filter, which the contract test holds equal to Eligibility.includes over the same entries, module paths compared as exact text. Every read of this story takes an Eligibility. |

## 5. Error paths

**Error cases**

- **An addition names an id that is already stored, whether active, retired or moved to history, by a different change** (recoverable)
  - Detection: plan_change looks the id up in the stored entries it is given, which include the history table's ids, and finds a record whose written_by differs from this change's key
  - Response: Failure(invalid_input) naming the field entries.id, without the id value; nothing is written
  - User impact: The change is rejected whole and the session checkpoint stays where it was, so the caller sees the refusal and can rebuild the change
- **An addition is not active, or a retirement names an entry that is not stored or is retired by a different change** (recoverable)
  - Detection: The Change constructor refuses a non-active addition; plan_change finds no stored record, or one whose retired_by differs from this change's key
  - Response: Failure(invalid_input) naming the field; nothing is written
  - User impact: The change is rejected whole
- **A change carries vectors of an embedding identity other than the one the store pinned** (recoverable)
  - Detection: plan_change compares the change's identity with the pinned one, after the unchanged and out_of_sequence decision
  - Response: Failure(invalid_input) naming the field vector.fingerprint, without the fingerprint; nothing is written
  - User impact: Entries of another model never mix; the model change has to go through s6's replace-all step
- **A personal entry arrives at a store whose mode does not accept personal entries** (recoverable)
  - Detection: plan_change checks the reach of each addition against accepts_personal
  - Response: Failure(invalid_input) naming the field entry.scope; nothing is written
  - User impact: The change is rejected whole; a server-mode store never holds a personal entry
- **The library fails, or the disk is full, part way through a change** (recoverable)
  - Detection: The backend wraps every library call and catches its exceptions at the method boundary, inside the write lock
  - Response: Failure(backend_failed) with the cause chained; the write lock is released on the way out so the next waiting writer goes ahead; the checkpoint was not advanced, and the derived rows and entries already written are keyed so that applying the same change again overwrites them
  - User impact: Nothing is lost and nothing is stored twice; the change is applied again on the next run, and a writer waiting behind it is not held up by the failure
- **A write waits for the write lock longer than write_wait_seconds because another write, such as a compaction batch or a long replace-all, still holds it** (recoverable)
  - Detection: WriteLock.hold leaves the queue when its timeout passes without its turn coming
  - Response: Failure(backend_failed) naming the field store.writer, with no value; nothing was held, nothing is written, and the write in progress is not disturbed
  - User impact: The caller sees a retryable failure after the limit instead of waiting without end; the change is applied again later with the same result, and writers behind it keep their places
- **A write method asks for the write lock while the same thread already holds it (a write method called from inside another write method)** (terminal)
  - Detection: WriteLock.hold records the thread that holds the lock and refuses a second request from it
  - Response: Failure(backend_failed) naming the field store.writer at once, instead of waiting for its own timeout; the holder is not disturbed
  - User impact: A mistake in the store's own code shows up in the first test run and not as a hung write; callers cannot cause it
- **The folder holds a stored format number this version does not know** (terminal)
  - Detection: open_store reads store_meta.format and compares it with the numbers it supports
  - Response: Failure(backend_failed) naming the field store_meta.format; the folder is not changed
  - User impact: The store does not open, so an older program cannot damage a newer store
- **A stored record cannot be decoded** (terminal)
  - Detection: The record decoder refuses the JSON or its format number
  - Response: Failure(backend_failed) naming the field entry_json, without the text
  - User impact: The read fails; the store is not repaired silently
- **A filter would be built from an id that is not a validated identifier** (recoverable)
  - Detection: id_filter checks each id with the identifier rule before it quotes it
  - Response: Failure(invalid_input) naming the field ids
  - User impact: No query is built from raw text
- **write_wait_seconds is not a whole number of at least 1 in the settings** (recoverable)
  - Detection: StoreSettings checks the field with the whole-number checker that CompactionSettings uses
  - Response: Failure(invalid_input) naming the field write_wait_seconds; the store does not open
  - User impact: A bad setting stops at start-up and not in the middle of a write

**Edge cases**

| Input | Expected |
| :--- | :--- |
| The same change is applied twice with no failure between | The second call returns unchanged with the held checkpoint and writes nothing |
| A change is applied again after a failure that stored its terms and some of its entries but not its checkpoint | The entries written by this change's key are skipped, the others are written, the checkpoint advances, and no row is stored twice |
| A change that was already applied is applied again after the store's embedding identity was replaced | unchanged, because the checkpoint comparison runs before the identity pin |
| A change adds an entry and retires it in the same change | The entry is stored once, already retired, with written_by and retired_by both set to the change's key |
| A change with no additions and no retirements | applied; only the checkpoint advances |
| A user id such as 'Alice' and 'alice' | One user_key, the lower-cased hex; the entry still comes back with the user id exactly as detected |
| A user id holding a lone surrogate | The ASCII-escaped record holds it and user_key is the hex of its surrogate-passing UTF-8; reading back returns the same user id |
| Two module paths that differ only in case | Two module keys; a caller eligible for one sees only that module's entries, as Eligibility.includes does |
| A project id holding a single quote | The filter doubles the quote, so it cannot end the quoted token |
| An empty list of ids | id_filter selects nothing |
| A store folder that does not exist | open_store creates it and writes format 1 into store_meta |
| A store that holds no entries and no pin | The first change with additions pins the identity of its first vector |
| A read starts while a write holds the lock | The read returns the last committed table version at once, all of the earlier change and none of the one in progress, and does not wait |
| Three writers ask in the order A, B, C while A holds the lock, and A then asks again | B goes first, then C, then A; a holder that releases and asks again queues behind the waiters already there |
| A writer's turn comes at the same moment its wait limit passes | Either it holds the lock and writes, or it leaves the queue and fails; never both, and the lock is never lost |

**Invariants to preserve**

- Only the indexer thread and the compaction thread write, one at a time, and no external write path exists. [[c1]]
- Everything that touches the storage library stays in the one backend package; the write lock primitive in core/utils imports no library and no store type. [[c10]]

## 6. Test strategy

**Test framework:** `pytest`

**Test levels**

- **unit** — The pure rules and the lock primitive, with no store: the order of checks, the repeat of a change, the keys, the filters and the order in which waiting writers go ahead.
  - Subjects: `plan_change: unchanged and out_of_sequence are decided before the identity pin, and the pin before ids, scopes and mode`, `plan_change: a change repeated after a part write skips what its own key wrote or retired, and refuses an id used by another change`, `plan_change: a personal entry is refused when accepts_personal is false`, `change_key: equal checkpoints give equal keys`, `safe_key lower-cases and exact_key does not; key_text reverses both, including a lone surrogate, and refuses a non-hex key`, `visibility_filter equals Eligibility.includes over a table of scope keys, including two module paths that differ only in case and a project id holding a single quote`, `id_filter: quotes doubled, empty list selects nothing, a non-identifier refused`, `StoreSettings.accepts_personal for each mode; write_wait_seconds refuses 0, a negative number, a fraction and a boolean, and defaults to 60`, `WriteLock: three threads that ask in order A, B, C go ahead in that order while A holds it`, `WriteLock: a holder that releases and asks again queues behind the waiters already there`, `WriteLock: a waiter past its timeout fails, leaves the queue and does not hold the lock, and the waiters behind it keep their places`, `WriteLock: a request from the thread that holds the lock fails at once`, `WriteLock: leaving the context by an exception releases the lock for the next waiter`, `assert_matches and assert_implements follow bases, and assert_implements allows extra members`
  - Fixtures: `tests/fake_embedder.py`, `tests/fixtures: entries of each scope, user ids with namespace, mixed case and a lone surrogate`, `threads started with events so no test depends on timing`
- **contract** — One shared test of the write contract run against the in-memory store and the LanceDB store, so both are held to the same rules.
  - Subjects: `apply of a new active entry, found by entry(id) with an Eligibility`, `apply refuses a used id, a non-active addition, another identity and a personal entry in server mode, and writes nothing`, `retirement changes status, retired_by and the retired fields only, and the entry leaves active_entries`, `the same change twice is unchanged; a change from the wrong checkpoint is out_of_sequence`, `entry and active_entries return only what the Eligibility includes, equal for both stores`, `every user id comes back exactly as detected`
  - Fixtures: `in-memory store in tests/memory_store.py`, `a temporary directory for the LanceDB store`
- **integration** — The LanceDB backend on disk: durability, atomic visibility, the write lock under two writer threads, failures part way, and the shape of the tables.
  - Subjects: `close and reopen: an applied entry is found by id`, `a failure injected between the derived rows, the entries and the checkpoint, then the same change applied again: nothing stored twice and the checkpoint advances`, `a reader thread reading while a change is applied sees all of the change or none`, `a reader is not blocked while another thread holds the write lock: it returns the last committed version at once`, `a second write during a write waits and then goes ahead, for every method in the WRITE_METHODS table`, `a write that waits longer than write_wait_seconds fails with backend_failed naming store.writer and writes nothing, and the write in progress completes`, `a write that fails inside the lock releases it, and a waiting writer then goes ahead`, `no table name or path holds a user id: table names are a fixed set and the directory holds no encoded user id`, `history, terms and store_meta have the stated columns and keys; entries.vector accepts a null`, `open_store refuses an unknown format number and creates format 1 in an empty folder`
  - Fixtures: `lancedb installed`, `a temporary directory`, `fault injection through a wrapper over the table calls`, `events that hold a write inside a wrapped table call so the overlap is certain`
- **unit** — The architecture and the protocols hold.
  - Subjects: `tests/test_architecture.py: only core/store_lancedb imports lancedb or pyarrow, core/common imports nothing outside core/common and core/utils, and the write lock module in core/utils imports no store, library or project package`, `tests/test_storage_interfaces.py: the fakes match the split protocols; the LanceDB store implements them`, `tests/test_settings.py and tests/test_config.py when a settings field changes`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_store_contract.py::test_added_entry_found_by_id (both stores)`, `tests/test_store_lancedb.py::test_entry_found_after_reopen` |
| `ac2` | `tests/test_change_rules.py::test_used_id_refused`, `tests/test_change_rules.py::test_non_active_addition_refused`, `tests/test_store_contract.py::test_refusal_changes_nothing (both stores)` |
| `ac3` | `tests/test_store_contract.py::test_retirement_changes_only_retirement_fields (both stores)`, `tests/test_store_contract.py::test_retired_entry_not_in_active_entries (both stores)` |
| `ac4` | `tests/test_store_lancedb.py::test_reader_sees_whole_change_or_none`, `tests/test_store_lancedb.py::test_reader_not_blocked_by_write_lock`, `tests/test_store_lancedb.py::test_write_methods_take_the_lock (every row of WRITE_METHODS)`, `tests/test_store_lancedb.py::test_second_write_waits_then_goes_ahead`, `tests/test_write_lock.py::test_waiters_go_ahead_in_arrival_order`, `tests/test_write_lock.py::test_holder_that_asks_again_queues_behind_waiters`, `tests/test_store_lancedb.py::test_part_failure_then_repeat_stores_nothing_twice` |
| `ac5` | `tests/test_store_contract.py::test_user_id_round_trips_exactly (both stores; namespace, mixed case, lone surrogate)`, `tests/test_store_lancedb.py::test_no_table_or_path_holds_a_user_id`, `tests/test_store_keys.py::test_safe_key_and_exact_key_reversible`, `tests/test_store_keys.py::test_visibility_filter_equals_includes` |

## 7. Alternatives considered

### 7.1 a1: Whole entry as one encoded record, shared write rules, narrow ports, one fair blocking write lock — **CHOSEN**

As approved, except the writer guard becomes a fair blocking lock from core/utils that every writing method of the LanceDB store takes.

Each entry is one row holding the entry as ASCII-escaped JSON plus filter columns; pure rules in core/common decide every change; the protocols are split. One small lock primitive in core/utils, first come first served, with a wait limit, is created once per store and taken by every writing method for the whole call, so the indexer thread and the compaction thread never write together and a waiting writer goes ahead of a holder that asks again. Readers never take it and read the last committed table version.

### 7.2 a2: Every entry field as its own column

The entries table has a typed column for every field of the entry, including nested lists as Arrow structs, with a lock as in a1.

The table mirrors Entry: text, kind, status, reach, project, module path, retired_at, replaced_by, provenance, and lists of structs for sources and named entities. A user id is a column wherever it occurs. The rules for applying a change stay inside the backend against the table rows and the fake repeats them. The existing protocols are left whole. The write lock is the same as in a1.

**Rejected because:** Partial on ac2, ac5, sc1, k11 and k12: it keeps the lock of a1 but repeats the rules in the backend and the fake, and a user id column still needs an encoded form.

### 7.3 a3: Smallest: one record per entry, rules inside the backend, protocols unsplit, a plain lock

The same record shape with the rules in the backend, EntryStore unsplit and a plain threading lock that is not first come first served.

One LanceDB class implements the existing EntryStore as it is. Methods that belong to later stories are present and raise a Failure saying they are not built. The rules of apply are written inside the class against the table, and the fake in tests repeats them. Every writing method takes one ordinary lock of the standard library, which does not decide who goes next when several wait.

**Rejected because:** Partial on ac2, ac4, sc1, k4, k6 and k11: two copies of the rules, stubs that later stories must replace, no history shape for s7, and an ordinary lock that is not fair, so the indexer thread's write can wait through every compaction batch.

### 7.4 a4: One writer thread that runs every write from a queue

The store owns a single writer thread; the indexer and compaction threads hand write jobs to it and wait for the result.

The shape of a1 for the records and rules, but the LanceDB store starts one internal writer thread with a job queue. apply, save_project and each later writing method put a job on the queue and wait for its result; compaction submits each batch as a job. Order is the order of the queue and only one thread ever writes.

**Rejected because:** Partial on k2 and k6: a single hidden writer thread with a job queue adds a thread, job types, cross-thread exceptions and shutdown for the same mutual exclusion a fair lock gives, and requirements 0.16 V3 now has two writer threads write, one at a time.

## 8. References

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-service-and-storage`
- **[[c5]]** `doc` `docs/REQUIREMENTS.md#16-deployment`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c7]]** `code` `src/agent_pfc/core/common/users.py`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c13]]** `analyze-bundle` `src/agent_pfc/core/common/projects.py:73-82`
- **[[c14]]** `analyze-bundle` `src/agent_pfc/core/utils/validation.py:44-48`
- **[[c15]]** `analyze-bundle` `tests/protocol_checks.py`
- **[[c16]]** `analyze-bundle` `tests/test_architecture.py:514`
- **[[c17]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- **[[c18]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/HLD.md`
- **[[c19]]** `step-output` `design.story s1 run, steps s1 to s8`
- **[[c20]]** `code` `src/agent_pfc/core/models/lock.py`

## 9. Open questions

- Where does the process lock for a second process on the same folder live? It is handed to s9, which also moves the file lock from core/models to core/utils so both can share the folder.
- Departures from the sc1 text that an amendment cannot express: entry(id) takes an Eligibility, and delete_project stays on ProjectStore. The HLD still shows them in the old form until it is corrected; this LLD is the record.
- The HLD still says in its sc1 sketch that apply is called only by the indexer thread, and names the compaction call through the indexer thread (the s7 boundary line, sc5 and the durability line). Requirements 0.16 V3 and V8 supersede both and this LLD follows the requirements; the HLD text is to be corrected in the HLD clean-up after the story re-runs, and s7's run records the compaction part.
- A write that waits longer than write_wait_seconds (60 by default) fails and is repeated by its caller. s6's replace-all holds the lock for its whole run and so can outlast the limit for a waiting write; s6 and s7 size their own holds, and the limit is a setting that can be raised.
- dm1 and cd1 are partial: the call sites of write_lock.py and test_write_lock.py are new files, and plan_change, change_key, id_filter, exact_key and WriteLock are new names this story owns.
- The HLD proposal to remove the graph field from sc1 was raised in the first run of this story; confirm that an amendment record exists before the HLD is treated as corrected.

## Resolved questions

- `q4c4d2850` — Where does the process lock for a second process on the same folder live? It is handed to s9, which also moves the file lock from core/models to core/utils so both can share the folder.
  - **resolved**: Shared folder-lock utility — User chose this; matches the approved s9 LLD (store.lock in the store folder, file lock in core/utils). _(2026-12-28T06:50:46.316Z)_
- `q75b43eab` — Departures from the sc1 text that an amendment cannot express: entry(id) takes an Eligibility, and delete_project stays on ProjectStore. The HLD still shows them in the old form until it is corrected; this LLD is the record.
  - **resolved**: Proceed from the Story s1 LLD — User chose to keep the corrections note (CORRECTIONS.md, AMD-2/5/8 approved) rather than rewrite the approved HLD. _(2026-12-28T06:52:10.110Z)_
- `q41555451` — The HLD still says in its sc1 sketch that apply is called only by the indexer thread, and names the compaction call through the indexer thread (the s7 boundary line, sc5 and the durability line). Requirements 0.16 V3 and V8 supersede both and this LLD follows the requirements; the HLD text is to be corrected in the HLD clean-up after the story re-runs, and s7's run records the compaction part.
  - **resolved**: Proceed with the story re-runs — User chose to proceed; CORRECTIONS.md section 1 records the apply and compaction wording. The story re-runs are done. _(2026-12-28T06:53:18.774Z)_
- `qec5aa519` — A write that waits longer than write_wait_seconds (60 by default) fails and is repeated by its caller. s6's replace-all holds the lock for its whole run and so can outlast the limit for a waiting write; s6 and s7 size their own holds, and the limit is a setting that can be raised.
  - **resolved**: Keep the default and rely on retries — User chose to keep the 60-second default; s6 and s7 size their own holds and the setting can be raised. _(2026-12-28T06:54:18.818Z)_
- `q9f76e58b` — dm1 and cd1 are partial: the call sites of write_lock.py and test_write_lock.py are new files, and plan_change, change_key, id_filter, exact_key and WriteLock are new names this story owns.
  - **resolved**: Resolve in the plan — User chose to close the dm1/cd1 gaps in the plan: record the new-file call sites and the five names s1 owns. _(2026-12-28T06:55:07.175Z)_
- `qaff98c7f` — The HLD proposal to remove the graph field from sc1 was raised in the first run of this story; confirm that an amendment record exists before the HLD is treated as corrected.
  - **ignored**: left to implementer judgment — No amendment record exists for removing sc1 Change.graph (insrc made none); the approved s1 LLD governs and CORRECTIONS.md section 2 records the removal. The plan builds Addition without Change.graph. _(2026-12-28T06:55:47.311Z)_

## Citations

- **[[c1]]** `doc` `docs/REQUIREMENTS.md#7-service-and-storage`
- **[[c5]]** `doc` `docs/REQUIREMENTS.md#16-deployment`
- **[[c6]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c7]]** `code` `src/agent_pfc/core/common/users.py`
- **[[c10]]** `convention` `CLAUDE.md#coding-guidelines-non-negotiable`
- **[[c13]]** `analyze-bundle` `src/agent_pfc/core/common/projects.py:73-82`
- **[[c14]]** `analyze-bundle` `src/agent_pfc/core/utils/validation.py:44-48`
- **[[c15]]** `analyze-bundle` `tests/protocol_checks.py`
- **[[c16]]** `analyze-bundle` `tests/test_architecture.py:514`
- **[[c17]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/S001/LLD.md`
- **[[c18]]** `prior-artifact` `docs/epics/keep-memory-durable-searchable-store-E202612215579d26c/HLD.md`
- **[[c19]]** `step-output` `design.story s1 run, steps s1 to s8`
- **[[c20]]** `code` `src/agent_pfc/core/models/lock.py`
