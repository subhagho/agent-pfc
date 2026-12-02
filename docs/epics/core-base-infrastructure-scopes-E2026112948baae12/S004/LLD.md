<!-- insrc:artifact LLD-48baae126251975e-s4 -->

# LLD: STORY-48baae126251975e-s4 — Ask the memory server through one versioned contract

## Summary

**Epic:** `core-base-infrastructure-scopes`
**HLD base run:** `wf-1795946575257-si57if`
**HLD effective hash:** `f2e8f4399e22...`
**Tracker:** [subhagho/agent-pfc#20](https://github.com/subhagho/agent-pfc/issues/20)

s4 defines the memory server's contract as pure values in core/common: a version with its compatibility rule, one request and one answer for each operation (register, remove, overwrite, resolve, query by phrases, names, duplicate check, checkpoint, update with related terms), the table that maps a failed answer to the shared failure kinds, and the wire form: a JSON codec for every value and one POST path per operation. It reads no files, makes no calls and uses no HTTP library. The client that sends these, with its transport, time limits and activity records, is s7, and the server that answers them is a later module. The store decides whether an update is applied, unchanged or out of sequence; the server sets the embedding model of each stored entry, applies the score threshold and converts module paths. s4's earlier DEF text about the client (ac2, ac3 and the shared client requirement) is carried out by s7.

## Contents

1. [Epic impact analysis](#1-epic-impact-analysis)
2. [HLD context](#2-hld-context)
3. [Contract details](#3-contract-details)
4. [Data model changes](#4-data-model-changes)
5. [Interaction with shared contracts](#5-interaction-with-shared-contracts)
6. [Error paths](#6-error-paths)
7. [Test strategy](#7-test-strategy)
8. [Alternatives considered](#8-alternatives-considered)
9. [References](#9-references)
10. [Open questions](#10-open-questions)

## 1. Epic impact analysis

**Stories covered:** `s1`, `s2`, `s3`, `s5`, `s6`

s1: Entry, Scope, Source, Provenance, NamedEntity, Retirement, Checkpoint, Registration, Project, Eligibility, Failure and its kinds are used unchanged, with the stricter text check. Entry needs a non-blank embedding model name, so an input type without provenance is needed for additions. s2: Settings and RetrievalSettings (candidates, max_results, min_score) are read by the server, not by the contract; the activity record and locations are used by s7; the import table already allows core.client. s3: RegisterOutcome, RemoveOutcome, Located and the overwrite result are reused in the answers; canonical_path reads the file system, so path conversion stays in the server. The s3 digest lists task t5 as failed although 5 of 5 task test runs passed; its records were not opened and nothing here relies on that task. s5: Change, ChangeStatus, ChangeResult, Addition, Term, Candidate, Comparison and Matches are reused; Change.from_checkpoint may be None for a first change and ChangeResult.checkpoint is None only when out of sequence; tests/test_architecture.py forbids llama_cpp and lancedb in core. s6: ModelChoice and the loader are not touched. All 973 tests pass and must keep passing.

**Sources:**
- .insrc/artifacts/BUILD-48baae126251975e-s1.json
- .insrc/artifacts/BUILD-48baae126251975e-s2.json
- .insrc/artifacts/BUILD-48baae126251975e-s3.json
- .insrc/artifacts/BUILD-48baae126251975e-s5.json
- .insrc/artifacts/BUILD-48baae126251975e-s6.json
- docs/epics/core-base-infrastructure-scopes-E2026112948baae12/S005/TESTS.md

## 2. HLD context

> See **HLD-48baae126251975e** § 2. Framework summary

**Rollout phase:** Phase C: server contract and client
**Owns:** `sc7` (Memory server contract and client)
**Consumes:** `undefined` (undefined), `undefined` (undefined), `undefined` (undefined), `undefined` (undefined), `undefined` (undefined), `undefined` (undefined), `undefined` (undefined), `undefined` (undefined)

**Adjacent scope (owned by other stories — do NOT implement here):**
- `s1`: undefined — owns `sc1`, `sc11`, `sc2`, `sc10`
- `s2`: undefined — owns `sc3`, `sc4`, `sc5`
- `s3`: undefined — owns `sc6`
- `s5`: undefined — owns `sc8`, `sc9`
- `s6`: undefined
- `s7`: undefined

## 3. Contract details

**Surface level:** public

### 3.1 `ContractVersion`

```typescript
ContractVersion(major: int, minor: int)
```

**Parameters:**
- `major: int` — Changes when a request or answer stops being understood by the other side.
- `minor: int` — Changes when something is added that an older side can ignore.

**Returns:** `ContractVersion` — A frozen version value.

**Errors:**
- `Failure(invalid_input)` when major or minor is not a whole number of zero or more, or is a bool

**Postconditions:**
- compatible_with(other) is true when the majors are equal and this side's minor is not below the other's
- An incompatible pair is reported with kind incompatible_version naming both versions

### 3.2 `RegisterRequest`

```typescript
RegisterRequest(version: ContractVersion, registration: Registration)
```

**Parameters:**
- `version: ContractVersion` — The version the sender speaks.
- `registration: Registration` — Path and optional repository ID, carried as given.

**Returns:** `RegisterRequest` — A frozen request.

**Errors:**
- `Failure(invalid_input)` when a field fails its check, naming the field

**Postconditions:**
- Path and repository ID are carried unchanged; the server converts the path

### 3.3 `RegisterResponse`

```typescript
RegisterResponse(version: ContractVersion, project: Project, outcome: RegisterOutcome)
```

**Parameters:**
- `version: ContractVersion` — The server's version.
- `project: Project` — The project after the change.
- `outcome: RegisterOutcome` — created, reactivated, updated or unchanged.

**Returns:** `RegisterResponse` — What changed.

**Errors:**
- `Failure(invalid_input)` when a field fails its check

### 3.4 `RemoveRequest`

```typescript
RemoveRequest(version: ContractVersion, registration: Registration)
```

**Parameters:**
- `version: ContractVersion` — The sender's version.
- `registration: Registration` — The path, and repository ID if any, to remove.

**Returns:** `RemoveRequest` — A frozen request.

**Errors:**
- `Failure(invalid_input)` when a field fails its check

**Postconditions:**
- The server tries the path as given and then in canonical form

### 3.5 `RemoveResponse`

```typescript
RemoveResponse(version: ContractVersion, project: Project | None, outcome: RemoveOutcome)
```

**Parameters:**
- `version: ContractVersion` — The server's version.
- `project: Project | None` — The project after removal, none when nothing matched.
- `outcome: RemoveOutcome` — removed or unchanged.

**Returns:** `RemoveResponse` — What changed.

**Errors:**
- `Failure(invalid_input)` when outcome removed with no project

### 3.6 `OverwriteRequest`

```typescript
OverwriteRequest(version: ContractVersion, registration: Registration)
```

**Parameters:**
- `version: ContractVersion` — The sender's version.
- `registration: Registration` — A registration with a repository ID, naming a folder another project holds.

**Returns:** `OverwriteRequest` — A frozen request, separate from register so a move is never done by accident.

**Errors:**
- `Failure(invalid_input)` when the registration has no repository ID

**Postconditions:**
- The server refuses it when the path as given and the canonical path point to different registered projects

### 3.7 `OverwriteResponse`

```typescript
OverwriteResponse(version: ContractVersion, project: Project, outcome: str, earlier: Project | None, deleted: ProjectId | None)
```

**Parameters:**
- `version: ContractVersion` — The server's version.
- `project: Project` — The project now holding the folder.
- `outcome: str` — created, reactivated, updated or unchanged.
- `earlier: Project | None` — The losing project when it keeps other folders.
- `deleted: ProjectId | None` — The losing project when this took its last folder and its entries were deleted.

**Returns:** `OverwriteResponse` — What moved and what was deleted.

**Errors:**
- `Failure(invalid_input)` when both earlier and deleted are given, or outcome is not one of the four

### 3.8 `ResolveRequest`

```typescript
ResolveRequest(version: ContractVersion, location: str)
```

**Parameters:**
- `version: ContractVersion` — The sender's version.
- `location: str` — An absolute path to place in a project.

**Returns:** `ResolveRequest` — A frozen request.

**Errors:**
- `Failure(invalid_input)` when location is not text or is blank

**Postconditions:**
- The server converts the location; no project guess is made

### 3.9 `ResolveResponse`

```typescript
ResolveResponse(version: ContractVersion, located: Located)
```

**Parameters:**
- `version: ContractVersion` — The server's version.
- `located: Located` — The project and the relative path within it.

**Returns:** `ResolveResponse` — Where the location belongs.

**Postconditions:**
- A location in no active project is answered with an unknown_project failure, not a response

### 3.10 `QueryPhrase`

```typescript
QueryPhrase(text: str, entities: list[str])
```

**Parameters:**
- `text: str` — One short context phrase.
- `entities: list[str]` — Official names the phrase is about.

**Returns:** `QueryPhrase` — A frozen phrase.

**Errors:**
- `Failure(invalid_input)` when text is blank or an entity is blank

### 3.11 `PhraseQueryRequest`

```typescript
PhraseQueryRequest(version: ContractVersion, project: ProjectId, paths: list[str], user: str | None, phrases: list[QueryPhrase], kind: EntryKind | None)
```

**Parameters:**
- `version: ContractVersion` — The sender's version.
- `project: ProjectId` — The project asked about.
- `paths: list[str]` — Paths the work touches, relative to the project; empty means only global and project entries are eligible.
- `user: str | None` _(optional)_ — Whose personal entries are eligible; none means no personal entries.
- `phrases: list[QueryPhrase]` — Short context phrases, each with its own official names.
- `kind: EntryKind | None` _(optional)_ — Restrict the answer to instructions or data points.

**Returns:** `PhraseQueryRequest` — A frozen request.

**Errors:**
- `Failure(invalid_input)` when phrases is empty, a phrase is blank, or a path fails the relative-path check

**Postconditions:**
- With paths empty, only global and project entries are asked for

### 3.12 `PhraseQueryResponse`

```typescript
PhraseQueryResponse(version: ContractVersion, results: list[PhraseResults])
```

**Parameters:**
- `version: ContractVersion` — The server's version.
- `results: list[PhraseResults]` — One list per phrase in request order, each in rank order, of ScoredEntry values.

**Returns:** `PhraseQueryResponse` — Matches per phrase.

**Errors:**
- `Failure(invalid_input)` when an entry appears under two phrases, an entry is retired, or the lists are not one per phrase

**Postconditions:**
- Each entry appears once, under its best phrase
- No retired entry is returned
- A removed or inactive project is answered with global entries only

### 3.13 `NamesRequest`

```typescript
NamesRequest(version: ContractVersion, project: ProjectId)
```

**Parameters:**
- `version: ContractVersion` — The sender's version.
- `project: ProjectId` — The project whose official names are wanted.

**Returns:** `NamesRequest` — A frozen request.

### 3.14 `NamesResponse`

```typescript
NamesResponse(version: ContractVersion, names: list[str])
```

**Parameters:**
- `version: ContractVersion` — The server's version.
- `names: list[str]` — Official names in use in the project, without repeats.

**Returns:** `NamesResponse` — The names.

**Errors:**
- `Failure(invalid_input)` when a name is blank or repeated

### 3.15 `DuplicateCheckRequest`

```typescript
DuplicateCheckRequest(version: ContractVersion, project: ProjectId, candidate: Candidate)
```

**Parameters:**
- `version: ContractVersion` — The sender's version.
- `project: ProjectId` — The session's project.
- `candidate: Candidate` — The new entry the worker wants to compare.

**Returns:** `DuplicateCheckRequest` — A frozen request.

**Postconditions:**
- The server fetches the matches from the candidate's own scope

### 3.16 `DuplicateCheckResponse`

```typescript
DuplicateCheckResponse(version: ContractVersion, matches: Matches)
```

**Parameters:**
- `version: ContractVersion` — The server's version.
- `matches: Matches` — Text matches and term matches, separate, no merging.

**Returns:** `DuplicateCheckResponse` — What the worker sends to the inference model.

**Postconditions:**
- Up to 20 text and 20 term matches, all from one scope

### 3.17 `CheckpointRequest`

```typescript
CheckpointRequest(version: ContractVersion, agent: str, session_id: str)
```

**Parameters:**
- `version: ContractVersion` — The sender's version.
- `agent: str` — The agent whose session it is.
- `session_id: str` — The session.

**Returns:** `CheckpointRequest` — A frozen request.

**Errors:**
- `Failure(invalid_input)` when agent or session_id is blank

### 3.18 `CheckpointResponse`

```typescript
CheckpointResponse(version: ContractVersion, checkpoint: Checkpoint | None)
```

**Parameters:**
- `version: ContractVersion` — The server's version.
- `checkpoint: Checkpoint | None` — The stored checkpoint, none for a new session.

**Returns:** `CheckpointResponse` — Where processing proceeds from.

### 3.19 `NewEntry`

```typescript
NewEntry(id: str, scope: Scope, kind: EntryKind, text: str, entities: list[NamedEntity], sources: list[Source], extraction_model: str)
```

**Parameters:**
- `id: str` — The id chosen by the worker.
- `scope: Scope` — Global, or belonging to the session's project.
- `kind: EntryKind` — Instruction or data point.
- `text: str` — Normalized text of at most 500 characters.
- `entities: list[NamedEntity]` — Official names in the text.
- `sources: list[Source]` — Where it came from.
- `extraction_model: str` — The inference model that wrote it; the embedding model is set by the server.

**Returns:** `NewEntry` — An entry before the server stamps its embedding model.

**Errors:**
- `Failure(invalid_input)` when any check of Entry fails for these fields

**Postconditions:**
- The server builds the Entry from it with provenance.embedding_model set

### 3.20 `UpdateRequest`

```typescript
UpdateRequest(version: ContractVersion, project: ProjectId, from_checkpoint: Checkpoint | None, to_checkpoint: Checkpoint, additions: list[NewAddition], retirements: list[Retirement])
```

**Parameters:**
- `version: ContractVersion` — The sender's version.
- `project: ProjectId` — The session's project.
- `from_checkpoint: Checkpoint | None` — The checkpoint the worker started from, none for a new session.
- `to_checkpoint: Checkpoint` — The checkpoint after this change.
- `additions: list[NewAddition]` — Each new entry with its related terms; a NewAddition is a NewEntry and a list of Term.
- `retirements: list[Retirement]` — Entries to retire.

**Returns:** `UpdateRequest` — A frozen request.

**Errors:**
- `Failure(invalid_input)` when a retirement names a module or personal entry, an addition belongs to another project, or an id is repeated

**Postconditions:**
- The server turns it into a Change of the store contract; additions apply before retirements

### 3.21 `UpdateResponse`

```typescript
UpdateResponse(version: ContractVersion, result: ChangeResult, added: list[str], retired: list[str])
```

**Parameters:**
- `version: ContractVersion` — The server's version.
- `result: ChangeResult` — The ChangeStatus and the stored checkpoint, as the store decided.
- `added: list[str]` — Ids stored by this call.
- `retired: list[str]` — Ids retired by this call.

**Returns:** `UpdateResponse` — What the update did.

**Errors:**
- `Failure(invalid_input)` when added or retired is not empty when the status is unchanged or out_of_sequence

**Postconditions:**
- An update already applied is answered unchanged with nothing added or retired

### 3.22 `failure_for_status`

```typescript
failure_for_status(status: int, kind_name: str | None, message: str) -> Failure
```

**Parameters:**
- `status: int` — The HTTP status of a failed answer.
- `kind_name: str | None` — The failure kind the server named, if any.
- `message: str` — The server's message.

**Returns:** `Failure` — The shared failure for what the server said.

**Postconditions:**
- A kind the server names that exists is kept; any other failed answer is request_failed
- Never raises

### 3.23 `OPERATION_PATHS`

```typescript
OPERATION_PATHS: Mapping[str, str]
```

**Returns:** `Mapping[str, str]` — One POST path per operation, such as register to /v1/register, each starting with the major version.

**Postconditions:**
- Every operation has exactly one path and no two share one

### 3.24 `encode_message`

```typescript
encode_message(message: object) -> dict[str, object]
```

**Parameters:**
- `message: object` — Any request or answer of the contract.

**Returns:** `dict[str, object]` — A JSON-compatible form with the version in the body.

**Errors:**
- `Failure(invalid_input)` when the value is not a contract message

**Postconditions:**
- decode_message(operation, encode_message(m)) equals m

### 3.25 `decode_message`

```typescript
decode_message(operation: str, data: object) -> object
```

**Parameters:**
- `operation: str` — The operation and direction the data belongs to.
- `data: object` — A JSON-compatible form received from the other side.

**Returns:** `object` — The request or answer, built and checked as if constructed in code.

**Errors:**
- `Failure(invalid_input)` when the data is not of the operation's form, has an unknown or missing field, or breaks a rule of the value
- `Failure(incompatible_version)` when its version is not compatible with this side

**Postconditions:**
- Data a sender could not have built is refused, never repaired

## 4. Data model changes

### 4.1 `ContractVersion` — new

Frozen major and minor with the compatibility rule; carried in every request and answer.

**Call sites:**
- `src/agent_pfc/core/common/failures.py`

### 4.2 `Contract requests, answers and wire form` — new

A frozen request and answer for each operation in core/common modules by subject (version, registry, query, update, failures, wire), reusing Registration, Project, Located, Checkpoint, Retirement, Term, Candidate, ChangeResult, Matches and ScoredEntry without redefining them. NewEntry and NewAddition carry additions without the embedding model.

**Call sites:**
- `src/agent_pfc/core/common/storage.py`
- `src/agent_pfc/core/common/extraction.py`
- `src/agent_pfc/core/common/identity.py`
- `src/agent_pfc/core/common/entries.py`

## 5. Interaction with shared contracts

| Contract | Role | How |
| :--- | :--- | :--- |
| `sc7` | implements | Defines every request, answer, the failure mapping, the codec and the operation paths, as extended by the approved AMD-48baae126251975e-9; the MemoryClient part belongs to s7. |
| `sc1` | consumes | Entry fields, Retirement, Checkpoint and Failure are carried unchanged. |
| `sc11` | consumes | Registration, Project and ProjectId are carried unchanged. |
| `sc6` | consumes | RegisterOutcome, RemoveOutcome, Located and the overwrite outcome are reused for the answers. |
| `sc10` | consumes | Every request applies the shared checks on construction. |
| `sc2` | consumes | The definitions sit in core/common, which imports only core/utils. |
| `sc4` | consumes | The contract carries no retrieval limit or threshold; the server reads RetrievalSettings. |

## 6. Error paths

**Error cases**

- **A request is built with a missing or malformed field** (recoverable)
  - Detection: The request's own construction runs the shared checks and raises before anything is sent
  - Response: invalid_input Failure naming the field and not its value
  - User impact: The caller learns which field is wrong before a call is made
- **An answer breaks its own rules** (terminal)
  - Detection: The answer's construction checks its rules
  - Response: invalid_input Failure naming the rule
  - User impact: A broken server answer is a failure and never reaches the caller as data
- **Received data is not of the operation's form** (terminal)
  - Detection: decode_message checks each field before building the value
  - Response: invalid_input Failure naming the field; data is never repaired
  - User impact: A garbled message is a failure, not a half-built value
- **Two sides on versions that cannot work together** (terminal)
  - Detection: ContractVersion.compatible_with is false when decode_message reads the version
  - Response: incompatible_version Failure naming both versions
  - User impact: The caller is told the versions are incompatible and the client (s7) sends nothing further
- **A server answers a failed call with a status and kind the contract does not know** (recoverable)
  - Detection: failure_for_status finds no matching shared kind for the name
  - Response: request_failed Failure carrying the status and the server's message
  - User impact: The caller still gets a failure of a shared kind
- **A server names a kind that exists, such as unknown_project** (recoverable)
  - Detection: failure_for_status matches the name to a FailureKind
  - Response: A Failure of that kind with the message
  - User impact: An unknown project is told apart from a server fault
- **The server is not running** (recoverable)
  - Detection: Not detected here; the client (s7) builds a server_unreachable Failure from the transport error
  - Response: server_unreachable Failure
  - User impact: Not running is told apart from failing

**Edge cases**

| Input | Expected |
| :--- | :--- |
| A query with empty paths | Valid; only global and project entries are asked for |
| A query for a removed or inactive project | Answered with global entries only, not a failure |
| A query answer with a phrase that matched nothing | That phrase's list is empty and the answer is still valid |
| An update whose from_checkpoint is none (a new session) | Valid; the stored checkpoint is none too, so it applies |
| An update already applied, sent again | Answered unchanged with nothing added or retired, as the store decided |
| A major version higher on the server than on the client | Incompatible, whichever side is newer |
| A minor version lower on the sender than on the receiver | Compatible, since a minor change only adds what an older side can ignore |
| An overwrite request without a repository ID | Refused as invalid_input |
| A retirement of a module or personal entry | Refused as invalid_input; retirements are restricted to project and global entries |

## 7. Test strategy

**Test framework:** `pytest (tests/ at the project root, run with uv run pytest; types checked with uv run mypy src tests)`

**Test levels**

- **unit** — Each request, answer, the version rule, the failure mapping and the codec accept what the contract allows and refuse what it forbids, each refusal naming the field and not its value.
  - Subjects: `ContractVersion and compatible_with`, `the registry, query, update and failure values`, `OPERATION_PATHS, encode_message and decode_message`
  - Fixtures: `tests/project_builders.py for registrations and projects`, `an entry builder and a change builder in the tests`
- **contract** — The architecture test keeps the contract modules inside core/common: they import only core.utils, no HTTP, file or backend library.
  - Subjects: `tests/test_architecture.py import table and library rules`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_contract_requests.py: every request and answer is built from valid values and keeps each field as given`, `tests/test_contract_wire.py: every request and answer encodes and decodes back to an equal value`, `tests/test_contract_wire.py: decoding data of the wrong form is refused as invalid_input` |
| `ac2` | `tests/test_contract_version.py: versions with different majors are incompatible whichever side is newer`, `tests/test_contract_version.py: a lower minor on the sender is compatible and a higher one is not, and the failure names both versions`, `tests/test_contract_wire.py: decoding a message of an incompatible version raises incompatible_version` |
| `ac3` | `tests/test_contract_failures.py: failure_for_status keeps a named shared kind such as unknown_project and maps anything else to request_failed`, `tests/test_contract_failures.py: failure_for_status never raises for any status or message` |
| `ac4` | `tests/test_contract_requests.py: register, remove and overwrite requests carry the path and repository ID unchanged`, `tests/test_contract_requests.py: the register, remove and overwrite answers carry the outcome, the project, the earlier project and the deleted project, and refuse an answer with both earlier and deleted` |
| `ac5` | `tests/test_contract_requests.py: a query with a project, phrases and no paths is accepted and asks only for global and project entries`, `tests/test_contract_requests.py: a query with no phrases or a blank phrase is refused` |
| `ac6` | `tests/test_contract_requests.py: an update answer of unchanged carries no added or retired ids`, `tests/test_contract_requests.py: an update answer of out_of_sequence carries the stored checkpoint and no ids`, `tests/test_architecture.py: the whole suite of the earlier stories still passes with the contract modules in core/common` |

## 8. Alternatives considered

### 8.1 a1: A typed request/answer pair per operation, with a codec and path table beside them — **CHOSEN**

Frozen self-checking values per operation in core/common modules by subject, plus one codec module and one table of operation paths.

Modules by subject in core/common: version (ContractVersion and the compatibility rule), registry (register, remove, overwrite, resolve), query (phrase query, names, duplicate check), update (checkpoint, update with an input type for additions that carries no provenance), failures (failure_for_status) and wire (the JSON codec for every value, with the version in the body, and one POST path per operation). Requests check their fields on construction with the shared checks. Answers reuse ChangeStatus, ChangeResult, Matches, Located and the identity outcomes. No I/O, no HTTP library, no path conversion; s7 and the server only apply them.

### 8.2 a2: Typed values without a codec; s7 and the server each encode

Define the Python values and leave JSON and paths to the client and the server.

Define the same values and the failure mapping but no codec or path table. The client (s7) and the server write their own encoding.

**Rejected because:** Leaves the wire form to two encoders, against AMD-9; partial on ac1, sc7, sc2, k1, k3, k4 and k8.

### 8.3 a3: Smallest: the HLD sc7 sketch as first written

Define only the operations the original sketch lists, with a single-text query and UpdateOutcome.

Keep the original sketch and ignore the approved amendment AMD-9: no phrase queries, related terms, duplicate check, overwrite or wire form.

**Rejected because:** Ignores the approved AMD-9: violates ac5, sc7 and k13 and would force a breaking second version.

## 9. References

- **[[c1]]** `doc` `docs/epics/core-base-infrastructure-scopes-E2026112948baae12/HLD.md` — "Memory server contract and client"
- **[[c2]]** `doc` `docs/epics/core-base-infrastructure-scopes-E2026112948baae12/DEF.md`
- **[[c3]]** `doc` `docs/epics/core-base-infrastructure-scopes-E2026112948baae12/S007/EXT.md`
- **[[c4]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c5]]** `code` `src/agent_pfc/core/common/extraction.py`
- **[[c6]]** `code` `src/agent_pfc/core/common/identity.py`
- **[[c7]]** `code` `src/agent_pfc/core/common/entries.py`
- **[[c8]]** `code` `tests/test_architecture.py`
- **[[c9]]** `step-output` `design.story s3 alternatives.judge: winner a1`
- **[[c10]]** `prior-artifact` `.insrc/artifacts/AMD-48baae126251975e-9.json`

## 10. Open questions

- The DEF has no amendment type, so s4's DEF text that names the client (ac2, ac3 and the shared client requirement) is narrowed only by this LLD and the s7 definition.
- The call site src/agent_pfc/core/common/failures.py for ContractVersion is only where incompatible_version is defined, not a use of the version.
- The s3 digest lists task t5 as failed although 5 of 5 task test runs passed; its records have not been opened and nothing here relies on that task.
- NewAddition is named in UpdateRequest as a NewEntry with its related terms; its exact fields are fixed when the code is built.

## Resolved questions

- `qa74b8088` — The DEF has no amendment type, so s4's DEF text that names the client (ac2, ac3 and the shared client requirement) is narrowed only by this LLD and the s7 definition.
  - **resolved**: Keep downstream clarification — The DEF has no amendment type; the approved s4 LLD and the s7 definition carry the narrower client scope. _(2026-12-02T09:07:16.267Z)_
- `q02884608` — The call site src/agent_pfc/core/common/failures.py for ContractVersion is only where incompatible_version is defined, not a use of the version.
  - **resolved**: Reclassify as a definition — failures.py is where incompatible_version is defined, not a use of ContractVersion. _(2026-12-02T09:08:40.712Z)_
- `q781b8bca` — The s3 digest lists task t5 as failed although 5 of 5 task test runs passed; its records have not been opened and nothing here relies on that task.
  - **resolved**: Defer t5 reconciliation — s4 does not rely on s3 task t5; the discrepancy stays recorded. _(2026-12-02T09:09:15.192Z)_
- `qec864fd3` — NewAddition is named in UpdateRequest as a NewEntry with its related terms; its exact fields are fixed when the code is built.
  - **resolved**: Finalize fields during build — The approved LLD defines NewAddition as a NewEntry with its related terms; exact fields are fixed and tested in the build. _(2026-12-02T09:09:34.807Z)_

## Citations

- **[[c1]]** `doc` `docs/epics/core-base-infrastructure-scopes-E2026112948baae12/HLD.md` — "Memory server contract and client"
- **[[c2]]** `doc` `docs/epics/core-base-infrastructure-scopes-E2026112948baae12/DEF.md`
- **[[c3]]** `doc` `docs/epics/core-base-infrastructure-scopes-E2026112948baae12/S007/EXT.md`
- **[[c4]]** `code` `src/agent_pfc/core/common/storage.py`
- **[[c5]]** `code` `src/agent_pfc/core/common/extraction.py`
- **[[c6]]** `code` `src/agent_pfc/core/common/identity.py`
- **[[c7]]** `code` `src/agent_pfc/core/common/entries.py`
- **[[c8]]** `code` `tests/test_architecture.py`
- **[[c9]]** `step-output` `design.story s3 alternatives.judge: winner a1`
- **[[c10]]** `prior-artifact` `.insrc/artifacts/AMD-48baae126251975e-9.json`
