<!-- insrc:artifact HLD-48baae126251975e -->

# HLD: core-base-infrastructure-scopes

## Summary

Everything the later modules share lives under one core: shared definitions in common, shared functions in utils, and one package for each job. Every memory entry has a scope, and the memory server holds the one record of which repositories are registered, so it alone decides what applies to a query. The local model proposes entries with their scope, compares them only within a scope, and retired entries move to history on a schedule.

## Contents

1. [Problem context](#1-problem-context)
2. [Framework summary](#2-framework-summary)
3. [Architecture shape](#3-architecture-shape)
4. [Diagrams](#4-diagrams)
5. [Shared contracts](#5-shared-contracts)
6. [Story boundaries](#6-story-boundaries)
7. [Non-functional targets](#7-non-functional-targets)
8. [Rollout](#8-rollout)
9. [Alternatives considered](#9-alternatives-considered)
10. [References](#10-references)

## 1. Problem context

> See **DEF-48baae126251975e** § 1. Problem

## 2. Framework summary

agent_pfc/core holds only subpackages. core/common holds the shared definitions and core/utils the shared functions, each divided into modules by subject; locations, config, activity, identity, client and cache/embedding each do one job. The memory server owns the project registry through the storage interface; the rules that match a repository to a project and list the modules containing a path are pure functions in core/identity. An import table enforced by test keeps dependencies pointing one way.

## 3. Architecture shape

Packages under agent_pfc/core and what each may import from the project. common: utils. utils: common. locations, identity and cache.embedding: common, utils. config: common, utils, locations. activity: common, utils, locations, config. client: common, utils, config, activity. common and utils may import each other as packages, never in a cycle between modules, and the import-direction test checks both rules. Modules of common are entries (with scope), projects, checkpoints and failures (s1), locations, settings and activity shapes (s2), server contract (s4), and embedding, extraction and storage interfaces (s5). utils begins with the validation module that the definitions use (s1). core and core.cache are namespaces with no code of their own. Nothing under core may import anything in the project outside core. Later modules sit beside core.

The existing embeddings package is dissolved: its protocol and fingerprint move to common's embedding module, its checks to utils, its error becomes the backend failure kind, and its disk cache moves to cache/embedding with unchanged behaviour.

Scope. An entry's scope is a key plus the reasoning behind it. The key holds the reach (global, project or module), the project and module path that reach needs, and the user when the entry is personal. Two entries are in the same scope when their keys are equal. The user is an identifier the caller passes in; nothing in the core derives it.

Projects. Registration carries a path and an optional repository ID. A project has its own identifier, assigned when first registered, so entries never hold a path or a repository ID. Removing a repository marks the project inactive and keeps it. A caller asks the server which project a location belongs to, then names that project in queries and updates, with paths relative to it. The server turns the paths into the eligible modules.

Entries hold normalized text of at most 500 characters and a source reference; the original wording is not stored. Adding a rule takes two model steps: the extractor turns a window into candidates, each with its scope, choosing only among the modules and the user it is given; the caller fetches similar entries of the same scope; the extractor then decides whether a candidate is new, a duplicate or a replacement. When the user explicitly moves a rule, the candidate names the scope it moves from, and entries of that scope may also be replaced.

A query is answered from global entries, the project's entries and the entries of the eligible modules, with personal ones only for the user named. The store ranks them, and the configured count limit (20 unless set) and score threshold (off unless set) choose those returned. Nothing resolves conflicts between returned rules.

A retired entry records when it was retired. The store takes new entries only as active with an unused identifier and never returns retired ones. A scheduled compaction, written by the single indexer thread, moves retired entries to history without their embedding or keyword index, purges those older than the configured period, which is off by default, and removes old table versions.

## 4. Diagrams

- [ER model](./er-model.html)

## 5. Shared contracts

### 5.1 sc1: Memory definitions, scope, checkpoints and failures

**Owner Story:** `s1`
**Consumed by:** `s2`, `s3`, `s4`, `s5`

**Purpose:** One definition of entries and their scope and named entities, sources, retirements, session checkpoints and the failures modules raise.

**Interface sketch (type-level):**

```
type EntryKind = 'instruction' | 'data_point'; type EntryStatus = 'active' | 'retired'; type Reach = 'global' | 'project' | 'module';
interface ProjectId { value: string }
// project is present for reach project and module, modulePath only for module; neither for global. user present means personal.
// modulePath is relative to the project root, uses '/', and has no empty, '.' or '..' part.
// Two entries are in the same scope when their keys are equal.
interface ScopeKey { reach: Reach; project?: ProjectId; modulePath?: string; user?: string }
// reason: why this scope was chosen; required.
interface Scope { key: ScopeKey; reason: string }
// A reference to where an entry came from. The original wording is not stored.
interface Source { agent: string; sessionId: string; file: string; position: number; spokenAt: string }
interface Provenance { extractionModel: string; embeddingModel: string }
// An official name in an entry's text. Valid only if text equals the entry text from start up to, not including, end.
interface NamedEntity { text: string; start: number; end: number }
// text is normalized, uses official names and is at most 500 characters.
interface Entry { id: string; scope: Scope; kind: EntryKind; text: string; entities: NamedEntity[]; sources: Source[]; provenance: Provenance; status: EntryStatus; retiredAt?: string; replacedBy?: string; retire(retiredAt: string, replacedBy?: string): void }
// retire changes this entry, once, recording the time its caller gives; nothing else about an entry changes. A retired entry is never reactivated.
// Entries compare by value. An empty kind or scope is invalid input naming the field.
interface Retirement { entryId: string; retiredAt: string; replacedBy?: string }
interface Checkpoint { agent: string; sessionId: string; file: string; position: number; lastMessageId: string; lastMessageAt: string }
type FailureKind = 'invalid_input' | 'invalid_configuration' | 'unknown_project' | 'server_unreachable' | 'incompatible_version' | 'request_failed' | 'backend_failed';
// A failure can be copied and passed between processes without losing its kind or message.
interface Failure { kind: FailureKind; message: string }
```

**Assumptions cited:** [[c14]]

### 5.2 sc11: Project and eligibility definitions

**Owner Story:** `s1`
**Consumed by:** `s3`, `s4`, `s5`

**Purpose:** One shape for a registration, a project and the set of scopes that apply to a piece of work.

**Interface sketch (type-level):**

```
// path is absolute. repoId is opaque text supplied by the caller.
interface Registration { path: string; repoId?: string }
// id is assigned at first registration and never changes. registrations are those currently held; an inactive project keeps its last ones.
interface Project { id: ProjectId; registrations: Registration[]; active: boolean }
// The scopes that apply to a piece of work. includes is true for a global key, for a project key of this project, and for a module key of this project whose modulePath is listed;
// a personal key is included only when its user equals this user, so none is included when user is absent.
interface Eligibility { project: ProjectId; modules: string[]; user?: string; includes(key: ScopeKey): boolean }
```

### 5.3 sc2: Core layout and import table

**Owner Story:** `s1`
**Consumed by:** `s2`, `s3`, `s4`, `s5`

**Purpose:** Which core packages exist and what each may import.

**Interface sketch (type-level):**

```
interface ImportTable { [packagePath: string]: string[] }
// 'core.common': ['core.utils']; 'core.utils': ['core.common']
// 'core.locations', 'core.identity', 'core.cache.embedding': ['core.common','core.utils']
// 'core.config': ['core.common','core.utils','core.locations']
// 'core.activity': ['core.common','core.utils','core.locations','core.config']
// 'core.client': ['core.common','core.utils','core.config','core.activity']
// No cycle between modules.
```

### 5.4 sc10: Definition checks

**Owner Story:** `s1`
**Consumed by:** `s2`, `s3`, `s4`, `s5`

**Purpose:** One implementation of each check that definitions, settings and requests apply to their values.

**Interface sketch (type-level):**

```
// Module core.utils.validation. Each check returns the accepted value or raises an invalid_input Failure naming the field.
interface Validation { requireText(field: string, value: unknown): string; requirePosition(field: string, value: unknown): number; requireOffsetTime(field: string, value: unknown): string; requireRelativePath(field: string, value: unknown): string }
```

### 5.5 sc3: File locations

**Owner Story:** `s2`
**Consumed by:** `s4`

**Purpose:** Where configuration, data, models and logs live on the current platform.

**Interface sketch (type-level):**

```
interface Locations { configFile: string; dataDir: string; modelDir: string; logDir: string }
```

### 5.6 sc4: Settings

**Owner Story:** `s2`
**Consumed by:** `s4`

**Purpose:** Validated settings, including model choices, the server address, session archiving, retrieval limits and the compaction schedule.

**Interface sketch (type-level):**

```
interface ModelChoice { source: string; file: string }
// maxResults is 20 when not set. minScore is null, meaning no threshold, when not set.
interface RetrievalSettings { maxResults: number; minScore: number | null }
// intervalMinutes: how often compaction runs; its default is set by the s2 design. purgeAfterDays is null, meaning never purged, when not set.
interface CompactionSettings { intervalMinutes: number; purgeAfterDays: number | null }
// archiveSessions is false when not set.
interface Settings { embeddingModel: ModelChoice; extractionModel: ModelChoice; server: { host: string; port: number }; archiveSessions: boolean; retrieval: RetrievalSettings; compaction: CompactionSettings }
```

### 5.7 sc5: Activity record

**Owner Story:** `s2`
**Consumed by:** `s4`

**Purpose:** One shape for what every process records.

**Interface sketch (type-level):**

```
interface ActivityRecord { at: string; process: string; level: 'debug' | 'info' | 'warning' | 'error'; event: string; message: string }
```

### 5.8 sc6: Project identity rules

**Owner Story:** `s3`
**Consumed by:** `s4`

**Purpose:** The rules, free of input and output, that decide how registration and removal change projects, which project a location belongs to and which modules contain a set of paths.

**Interface sketch (type-level):**

```
type RegisterOutcome = 'created' | 'reactivated' | 'unchanged';
type RemoveOutcome = 'removed' | 'unchanged';
interface Located { project: ProjectId; relativePath: string }
// A registration matches a project by repoId when it has one, and by path otherwise. newId is used only when a project is created.
// locate raises unknown_project when no active project contains the location; it never guesses. location and registered paths are given already made absolute and canonical by the caller.
// modulesContaining returns, for every given path, the directories containing it up to but excluding the project root, without repeats; no sibling or child directory.
interface ProjectRules { register(known: Project[], registration: Registration, newId: ProjectId): { project: Project; outcome: RegisterOutcome }; remove(known: Project[], registration: Registration): { project: Project | null; outcome: RemoveOutcome }; locate(known: Project[], location: string): Located; modulesContaining(relativePaths: string[]): string[] }
```

### 5.9 sc7: Memory server contract and client

**Owner Story:** `s4`

**Purpose:** The versioned requests and answers of the memory server and the one way to send them, with idempotent updates.

**Interface sketch (type-level):**

```
interface ContractVersion { major: number; minor: number }
interface RegisterRequest { version: ContractVersion; registration: Registration }
interface RegisterResponse { version: ContractVersion; project: Project; outcome: RegisterOutcome }
interface RemoveRequest { version: ContractVersion; registration: Registration }
interface RemoveResponse { version: ContractVersion; project: Project | null; outcome: RemoveOutcome }
interface ResolveRequest { version: ContractVersion; location: string }
interface ResolveResponse { version: ContractVersion; located: Located }
// paths are relative to the project and may be empty, which makes only global and project entries eligible. user absent: no personal entries.
interface QueryRequest { version: ContractVersion; project: ProjectId; paths: string[]; user?: string; text: string; entities: string[]; kind?: EntryKind }
// Results are in rank order, chosen by the server's retrieval settings, and never include retired entries. Each entry carries its scope, reason and sources.
interface QueryResult { entry: Entry; score: number }
interface QueryResponse { version: ContractVersion; results: QueryResult[] }
interface NamesRequest { version: ContractVersion; project: ProjectId }
interface NamesResponse { version: ContractVersion; names: string[] }
interface CheckpointRequest { version: ContractVersion; agent: string; sessionId: string }
interface CheckpointResponse { version: ContractVersion; checkpoint: Checkpoint | null }
// project is the session's project. An added entry's scope is global or belongs to it.
interface UpdateRequest { version: ContractVersion; project: ProjectId; from: Checkpoint | null; to: Checkpoint; add: Entry[]; retire: Retirement[] }
type UpdateOutcome = 'applied' | 'unchanged' | 'out_of_sequence';
interface UpdateResponse { version: ContractVersion; outcome: UpdateOutcome; checkpoint: Checkpoint | null; added: string[]; retired: string[] }
// Decided in this order against the stored checkpoint of the session:
// 'unchanged'       to.position is at or before the stored position
// 'applied'         from equals the stored checkpoint (both null for a new session); the stored checkpoint becomes to
// 'out_of_sequence' anything else; nothing changes and the stored checkpoint is returned
// An unknown project is unknown_project. An update for an inactive project changes nothing and is unknown_project.
// An update that would apply but adds an entry that is not active, has a used id or belongs to another project is invalid_input and nothing changes.
// Additions are applied before retirements.
interface MemoryClient { register(request: RegisterRequest): RegisterResponse; remove(request: RemoveRequest): RemoveResponse; resolve(request: ResolveRequest): ResolveResponse; query(request: QueryRequest): QueryResponse; names(request: NamesRequest): NamesResponse; checkpoint(request: CheckpointRequest): CheckpointResponse; update(request: UpdateRequest): UpdateResponse }
```

### 5.10 sc8: Embedding interface and cache

**Owner Story:** `s5`

**Purpose:** Turning text into vectors that say which model produced them, with an optional disk cache offering the same interface.

**Interface sketch (type-level):**

```
interface EncoderFingerprint { modelName: string; modelDigest: string; quantization: string; backendName: string; backendVersion: string; dimension: number; textConvention: string; dtype: string }
interface Embedder { fingerprint: EncoderFingerprint; encode(texts: string[]): number[][] }
interface CachedEmbedder extends Embedder { }
```

**Assumptions cited:** [[c5]]

### 5.11 sc9: Extraction and storage interfaces

**Owner Story:** `s5`

**Purpose:** Turning conversation messages into candidate entries with their scope, comparing them within a scope, and keeping, finding and compacting entries, projects and checkpoints, without naming a runtime or store.

**Interface sketch (type-level):**

```
// text is the original wording, read while parsing and not stored.
interface Message { source: Source; role: 'user' | 'agent'; text: string }
// What a scope may be chosen from: the session's project, the module paths the window worked in with their parents, and the user when known.
interface ScopeContext { project: ProjectId; modules: string[]; user?: string }
// movedFrom is present only when the user explicitly moves an existing rule to this candidate's scope.
interface Candidate { kind: EntryKind; text: string; entities: NamedEntity[]; sources: Source[]; scope: Scope; movedFrom?: ScopeKey }
// replaces: ids of entries in stored. replacesEarlier: positions in earlier. A duplicate names the one it duplicates.
interface Comparison { outcome: 'new' | 'duplicate' | 'replacement'; duplicateOf?: string; duplicateOfEarlier?: number; replaces: string[]; replacesEarlier: number[] }
interface Extractor { modelName: string; extract(window: Message[], knownNames: string[], context: ScopeContext): Candidate[]; compare(candidate: Candidate, stored: Entry[], earlier: Candidate[]): Comparison }
// Each candidate holds one directive or fact, with the condition that applies to it; one message may give several.
// Candidate text uses official names, keeping versions, and reuses a known name where it means the same thing.
// A scope's reach is project unless the conversation gives grounds for another; its project, module and user come from the context; its reason says why.
// Every implementation returns only entities that appear in the candidate text, with their positions, and no text over 500 characters.
// The caller gives compare the similar active entries and earlier candidates of the candidate's scope, and also of movedFrom when present.
// A duplicate is always of the candidate's own scope and is not added. Only entries of the candidate's scope or of movedFrom are replaced.
// A moved rule already present at its destination is a duplicate, and the entries of movedFrom it names are still replaced.
// A replaced earlier candidate not yet stored is added and retired in the same change, so history keeps it.
interface StoredVector { fingerprint: EncoderFingerprint; values: number[] }
interface Change { from: Checkpoint | null; to: Checkpoint; add: { entry: Entry; vector: StoredVector }[]; retire: Retirement[] }
interface ChangeResult { outcome: 'applied' | 'unchanged' | 'out_of_sequence'; checkpoint: Checkpoint | null }
interface CompactionResult { moved: number; purged: number }
interface ProjectStore { projects(): Project[]; saveProject(project: Project): void }
interface EntryStore { checkpoint(agent: string, sessionId: string): Checkpoint | null; apply(change: Change): ChangeResult; names(project: ProjectId): string[]; search(eligibility: Eligibility, vector: StoredVector, entities: string[], kind: EntryKind | null, limit: number, minScore: number | null): { entry: Entry; score: number }[]; similar(scope: ScopeKey, vector: StoredVector, entities: string[], limit: number): Entry[]; compact(now: string, purgeAfterDays: number | null): CompactionResult }
// Guarantees required of every implementation:
// after a failure at any point, submitting the same change again leaves no entry stored twice;
// an added entry is accepted only if it is active and its id is used by no active or history entry;
// only a retirement changes an existing entry; additions are applied before retirements;
// search returns only entries the eligibility includes; similar returns only entries whose scope key equals the one given; neither returns a retired entry, whether or not compaction has run;
// search returns at most limit results in rank order, none scoring under minScore when one is given;
// compact moves retired entries to history without their vector or keyword index, removes from history those retired more than purgeAfterDays before now (none when null), and removes old table versions;
// apply, saveProject and compact are called only by the single indexer thread;
// only tagged entities are keyword indexed;
// an entry whose tagged entity loosely matches a name in the query is a search candidate even if vector search would not have returned it;
// missing a relevant entry is worse than returning an extra one;
// exact name matches rank ahead of looser ones, and looser matches do not crowd out strong vector results.
```

## 6. Story boundaries

### 6.1 Story STORY-48baae126251975e-s1

**Owns:** `sc1`, `sc11`, `sc2`, `sc10`

How entries, scopes, named entities and projects are checked and represented in Python; the entries, projects, checkpoints and failures modules of core/common; the validation module of core/utils; changing the existing entry definitions to carry a scope; making failures copyable; and the import-direction test for nested packages and module cycles.

### 6.2 Story STORY-48baae126251975e-s2

**Owns:** `sc3`, `sc4`, `sc5`
**Depends on:** `sc1`, `sc10`, `sc2`

Per-platform location rules, the configuration file format and its validation, including the compaction interval default, and how activity is written and rotated. Session archiving itself belongs to a later module.

### 6.3 Story STORY-48baae126251975e-s3

**Owns:** `sc6`
**Depends on:** `sc1`, `sc10`, `sc11`, `sc2`

How paths are made canonical on each platform, which project contains a location when registered paths are nested, what removing one of several registrations of a project does, and what registering an ID for a path already registered without one does. The last three touch requirements that are still proposed and are put to the project owner in this design.

### 6.4 Story STORY-48baae126251975e-s4

**Owns:** `sc7`
**Depends on:** `sc1`, `sc10`, `sc11`, `sc2`, `sc3`, `sc4`, `sc5`, `sc6`

Wire encoding, endpoint layout, version compatibility rule, time limits, the HTTP library, how failures map to shared kinds, and what a query naming an inactive project receives, given that the project's entries are never returned.

### 6.5 Story STORY-48baae126251975e-s5

**Owns:** `sc8`, `sc9`
**Depends on:** `sc1`, `sc10`, `sc11`, `sc2`

The move of the embedding protocol into core/common, of its checks into core/utils and of its cache into core/cache/embedding, and the exact method signatures of the interfaces. The local model's instructions belong to the parser design and the calling agent's steering to the MCP adapter design. The loose matching technique, the ranking, the meaning of a score, how projects and history are laid out and how compaction works are left to the store design, and starting compaction on schedule to the memory server design.

## 7. Non-functional targets

- **Performance:** No targets are agreed.
- **Security:** The user is whatever the caller passes and is not authenticated, so personal entries are separated for relevance, not protected from other local callers. Access token and origin checks are designed with the memory server.
- **Observability:** Every process records activity in the shape of sc5; the client records its calls through the activity package.
- **Durability:** Updates are idempotent: the session checkpoint decides whether a change is applied, unchanged or out of sequence, and a checkpoint advances only with stored entries. Removing a repository deletes nothing. The store design must keep this true across a failure between writing entries and advancing the checkpoint.

## 8. Rollout

**Phase A: definitions and layout**

**Stories:** `s1`

Every other story uses the definitions, scope, project shapes, checks, failure kinds and import table.

**Backward compat:** The existing embedding tests keep passing; the import test still rejects unlisted packages. Entry definitions change shape; nothing outside the core uses them yet.

**Phase B: base infrastructure, identity and interfaces**

**Stories:** `s2`, `s3`, `s5`

Each depends only on the shared definitions, checks and layout.

**Backward compat:** The embedding protocol and cache move with unchanged behaviour and the cache tests keep passing.

**Phase C: server contract and client**

**Stories:** `s4`

The contract and client need settings, activity records and the project rules.

**Ordering rationale:** s1 first because all stories depend on it; s2, s3 and s5 are independent of each other; s4 depends on s2 and s3 and lands last.

**Risky bits**

| Area | Why | Mitigation |
| :--- | :--- | :--- |
| Scope chosen by the local model | A rule given too wide a reach is returned in places it does not belong, and same-scope comparison then misses duplicates across scopes. | Project is the default, the model may only choose among the modules and user it is given, the reason is stored, and the parser test measures scope choices before the parser design is accepted. |
| Interrupted writes | A failure between writing entries and advancing the checkpoint could store entries twice, and one during compaction could lose entries that should be kept. | sc9 requires that resubmitting adds nothing twice; the store design must show how updates and compaction survive interruption. |
| Project identity by path | A repository without an ID that moves, or nested and duplicate registrations, can attach work to the wrong project or lose its memory. | The s3 design puts the still-proposed behaviours to the project owner, and a location is never assigned to a guessed project. |

## 9. Alternatives considered

### 9.1 a1: Server-held project registry with shared scope rules — **CHOSEN**

The memory server owns which repositories are registered; callers send a location and paths, and the server turns them into the eligible scopes using pure rules held in the core.

Core keeps the nested layout already chosen: shared definitions in core/common, shared functions in core/utils and one package per job. Scope, project and registration become shared definitions, and the rules that need no input or output, such as matching a repository to a project and listing the modules that contain a path, are pure functions in the identity package. The server contract carries registration, queries with location, paths and user, and updates whose entries carry a scope.

The registry is state of the memory server, kept through the storage interface and written only by its indexer thread. Callers do not keep their own copy: the MCP adapter and the parsing worker send what they know and are told the project, so registration, removal and eligibility are decided in one place.

**Pros:**
- One writer and one copy of the registry, so removal and reactivation take effect for every caller at once.
- Eligibility is computed in one place, so a query and a parsed session cannot disagree about a project.
- insrc's daemon needs only the registration requests.

**Cons:**
- The server must be running to learn a location's project.
- The store interface and the server contract both grow registry operations.

**Cost estimate:** M

### 9.2 a2: Registry file shared by callers

Registrations are kept in a local file that every process reads, and callers work out the project and modules themselves before calling the server.

Core keeps the nested layout and adds a registry package that reads and writes a registration file in the data location. Each caller resolves a location to a project and its modules with the same shared code and sends only resolved identifiers.

The server filters by the identifiers it is given and treats removal as a change callers observe in the file.

**Pros:**
- A location can be resolved while the server is stopped.
- The server contract carries fewer operations.

**Cons:**
- Several processes write or read one file, which needs locking on three operating systems.
- A second store of truth sits beside the memory store, against the single-writer requirement.
- Removal reaches entries only as reliably as each caller reads the file, and later remote use would need the file moved.

**Cost estimate:** M

**Rejected because:** Only partially meets repository removal and query eligibility, which depend on every caller, and cross-platform file locking.

### 9.3 a3: A separate partition per project

Each project's entries are held in their own partition, with another for global entries, and a query combines the partitions it needs.

Core keeps the nested layout, and the storage interface takes a partition for every operation. Registering creates or reopens a project's partition and removal closes it.

A query searches the project partition and the global partition and merges the two ranked lists; module and personal selection filters inside them.

**Pros:**
- Deactivating a repository is closing its partition, with no filter on entries.
- A project's data can be moved or dropped as one unit.

**Cons:**
- Ranked results from separate partitions must be merged, and their scores must be comparable.
- Moving a rule between scopes crosses partitions and cannot be one change unless the store supports it.
- The partitioning decision, which belongs to the store module, is fixed in the core interfaces.

**Cost estimate:** L

**Rejected because:** Moves and ranking cross partitions, and a store layout decision is fixed in the core.

## 10. References

- **[[c1]]** `analyze-bundle` `s1` — "Core defines entries, a project identifier, checkpoints, failures and three checks; embeddings has a protocol, cache and error type."
- **[[c5]]** `code` `src/agent_pfc/embeddings/protocol.py:26`
- **[[c14]]** `code` `src/agent_pfc/core/common/entries.py:88`
