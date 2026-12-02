<!-- insrc:artifact LLD-48baae126251975e-s7 -->

# LLD: STORY-48baae126251975e-s7 — Call the memory server through one shared client

## Summary

**Epic:** `core-base-infrastructure-scopes`
**HLD base run:** `wf-1795946575257-si57if`
**HLD effective hash:** `f2e8f4399e22...`
**Tracker:** [subhagho/agent-pfc#29](https://github.com/subhagho/agent-pfc/issues/29)

s7 builds the one client every module uses to reach the memory server: a MemoryClient in core/client with a typed method for each operation of the s4 contract, a Transport interface that sends one body to one path, and an httpx transport that is the only module importing httpx. It sends a request with the s4 codec, applies the connect and request time limits from the settings, retries only a refused connection, and turns every failure into a shared kind: server_unreachable, request_failed or incompatible_version, with no partial answer. Each call writes one activity record that never holds the request. Two small changes to earlier stories are disclosed: a pure error body value in core/common, and the two time limits in the settings.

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

**Stories covered:** `s1`, `s2`, `s3`, `s4`, `s5`, `s6`

s1: Failure and its kinds server_unreachable, request_failed and incompatible_version are used unchanged, and the client reports only these. s2: ServerSettings is read for the address; the settings loader refuses unknown names, so adding client time limits changes SettingsLoader's known names, the Settings definition, the README and its tests, which s2 and s6 built; Activity.record is used for the call records and refuses nothing but expects no request text. s3: not used; the identity answers reach the client only through s4's values. s4: the contract is used as built; it lacks a body for a failed answer, which s7 adds in core/common as its first task, and the codec has no size limit, so the client limits what it reads. s5: not used. s6: its loader tests extend to the new table. 1434 tests pass and must keep passing; the test_architecture rules for the contract modules must keep holding when a pure contract_error module is added.

**Sources:**
- .insrc/artifacts/BUILD-48baae126251975e-s1.json
- .insrc/artifacts/BUILD-48baae126251975e-s2.json
- .insrc/artifacts/BUILD-48baae126251975e-s3.json
- .insrc/artifacts/BUILD-48baae126251975e-s4.json
- .insrc/artifacts/BUILD-48baae126251975e-s5.json
- .insrc/artifacts/BUILD-48baae126251975e-s6.json
- docs/epics/core-base-infrastructure-scopes-E2026112948baae12/S004/TESTS.md

## 2. HLD context

> See **HLD-48baae126251975e** § 2. Framework summary

**Rollout phase:** <not in any phase>

**Adjacent scope (owned by other stories — do NOT implement here):**
- `s1`: undefined — owns `sc1`, `sc11`, `sc2`, `sc10`
- `s2`: undefined — owns `sc3`, `sc4`, `sc5`
- `s3`: undefined — owns `sc6`
- `s4`: undefined — owns `sc7`
- `s5`: undefined — owns `sc8`, `sc9`
- `s6`: undefined

## 3. Contract details

**Surface level:** public

### 3.1 `ErrorAnswer`

```typescript
ErrorAnswer(version: ContractVersion, kind: FailureKind, message: str)
```

**Parameters:**
- `version: ContractVersion` — The version the server speaks.
- `kind: FailureKind` — The shared failure kind the server names.
- `message: str` — A message for a person, never request text.

**Returns:** `ErrorAnswer` — The body of a failed answer, a pure value in core/common that the server writes and the client reads.

**Errors:**
- `Failure(invalid_input)` when the version is not a ContractVersion, the kind is not a FailureKind or the message is blank

**Postconditions:**
- It encodes and decodes with the s4 codec like every other message

### 3.2 `failure_from_error_body`

```typescript
failure_from_error_body(status: int, body: bytes) -> Failure
```

**Parameters:**
- `status: int` — The HTTP status of the failed answer.
- `body: bytes` — The body as received, which may be empty or not JSON.

**Returns:** `Failure` — The shared failure: the kind and message of a valid ErrorAnswer, or request_failed with the status when the body is not one.

**Postconditions:**
- Never raises, whatever the body
- A body that names a version this side cannot understand gives incompatible_version
- The message is the server's, bounded in length

### 3.3 `ClientSettings`

```typescript
ClientSettings(connect_timeout_seconds: float = 2.0, request_timeout_seconds: float = 30.0)
```

**Parameters:**
- `connect_timeout_seconds: float` _(optional)_ — How long to wait to reach the server.
- `request_timeout_seconds: float` _(optional)_ — How long to wait for an answer once connected.

**Returns:** `ClientSettings` — A frozen setting read from the client table of the settings file.

**Errors:**
- `Failure(invalid_configuration)` when a limit is not a number above zero and at most 3600, or is a flag

**Postconditions:**
- Settings gains a client field with these defaults when the file has no client table

### 3.4 `TransportAnswer`

```typescript
TransportAnswer(status: int, body: bytes)
```

**Parameters:**
- `status: int` — The HTTP status the server answered with.
- `body: bytes` — The whole body, at most the answer limit.

**Returns:** `TransportAnswer` — What came back, before it is understood.

**Errors:**
- `Failure(invalid_input)` when the status is not from 100 to 599 or the body is not bytes

### 3.5 `Transport`

```typescript
class Transport(Protocol): def send(self, path: str, body: bytes) -> TransportAnswer
```

**Parameters:**
- `path: str` — The POST path of an operation, such as /v1/register.
- `body: bytes` — The encoded request.

**Returns:** `TransportAnswer` — The status and body of the answer.

**Errors:**
- `Unreachable` when the connection was refused or the server could not be found
- `TimedOut` when a time limit passed before the answer was complete
- `Failure(request_failed)` when the answer is longer than the answer limit, or the connection broke after it was made

**Postconditions:**
- Keeps no state that one call leaves for the next
- No partial body is returned

### 3.6 `HttpxTransport`

```typescript
HttpxTransport(server: ServerSettings, client: ClientSettings, max_answer_bytes: int = 16777216)
```

**Parameters:**
- `server: ServerSettings` — The address of the memory server.
- `client: ClientSettings` — The connect and request time limits.
- `max_answer_bytes: int` _(optional)_ — The longest answer it will read.

**Returns:** `HttpxTransport` — The only module that imports httpx; a Transport.

**Postconditions:**
- Refused or unresolvable connections raise Unreachable, time limits raise TimedOut
- An answer over the limit is not read further and is request_failed

### 3.7 `RetryPolicy`

```typescript
RetryPolicy(attempts: int = 3, wait_seconds: float = 0.2)
```

**Parameters:**
- `attempts: int` _(optional)_ — How many tries a call gets in all, at least one.
- `wait_seconds: float` _(optional)_ — The pause between tries.

**Returns:** `RetryPolicy` — When a failed connection is tried again.

**Errors:**
- `Failure(invalid_input)` when attempts is not a whole number from 1 to 10 or the wait is not a number from 0 to 10

**Postconditions:**
- Only Unreachable is retried; a time-out or an answer is never retried

### 3.8 `ActivityRecorder`

```typescript
class ActivityRecorder(Protocol): def record(self, level: ActivityLevel, event: str, message: str) -> None
```

**Parameters:**
- `level: ActivityLevel` — How much the record matters.
- `event: str` — A short fixed name of what happened.
- `message: str` — Words for a person, never request text.

**Returns:** `None` — Activity.record of s2 satisfies it.

### 3.9 `MemoryClient`

```typescript
MemoryClient(transport: Transport, activity: ActivityRecorder, retry: RetryPolicy = RetryPolicy(), sleep: Callable[[float], None] = time.sleep)
```

**Parameters:**
- `transport: Transport` — How a body reaches the server.
- `activity: ActivityRecorder` — Where the record of each call goes.
- `retry: RetryPolicy` _(optional)_ — When to try a refused connection again.
- `sleep: Callable[[float], None]` _(optional)_ — Waits between tries; passed in so a test does not wait.

**Returns:** `MemoryClient` — The one way modules call the memory server.

**Postconditions:**
- Each method sends one request and returns the answer type of its operation, or raises a Failure

### 3.10 `MemoryClient.register`

```typescript
register(request: RegisterRequest) -> RegisterResponse
```

**Parameters:**
- `request: RegisterRequest` — A registration to make.

**Returns:** `RegisterResponse` — The project and what changed.

**Errors:**
- `Failure(server_unreachable)` when no connection after the tries allowed
- `Failure(request_failed)` when a time limit passed, the answer failed, was too long or was not of the defined form
- `Failure(incompatible_version)` when the server or its answer speaks a version this side cannot understand
- `Failure(unknown_project)` when the server names that kind

**Postconditions:**
- One activity record, with the operation, outcome and duration and no request text
- No partial answer is returned

### 3.11 `MemoryClient.remove`

```typescript
remove(request: RemoveRequest) -> RemoveResponse
```

**Parameters:**
- `request: RemoveRequest` — A registration to remove.

**Returns:** `RemoveResponse` — The project and what changed.

**Errors:**
- `Failure` when as register

**Postconditions:**
- As register

### 3.12 `MemoryClient.overwrite`

```typescript
overwrite(request: OverwriteRequest) -> OverwriteResponse
```

**Parameters:**
- `request: OverwriteRequest` — A folder to move to a named project.

**Returns:** `OverwriteResponse` — What moved and what was deleted.

**Errors:**
- `Failure` when as register

**Postconditions:**
- As register

### 3.13 `MemoryClient.resolve`

```typescript
resolve(request: ResolveRequest) -> ResolveResponse
```

**Parameters:**
- `request: ResolveRequest` — A location to place in a project.

**Returns:** `ResolveResponse` — The project and the path inside it.

**Errors:**
- `Failure` when as register

**Postconditions:**
- As register

### 3.14 `MemoryClient.query_phrases`

```typescript
query_phrases(request: PhraseQueryRequest) -> PhraseQueryResponse
```

**Parameters:**
- `request: PhraseQueryRequest` — The phrases to find entries for.

**Returns:** `PhraseQueryResponse` — One list per phrase, answering the request.

**Errors:**
- `Failure` when as register, and request_failed when the answer holds a different number of lists than the request has phrases

**Postconditions:**
- As register, and the answer is checked against the request with require_answer_to

### 3.15 `MemoryClient.names`

```typescript
names(request: NamesRequest) -> NamesResponse
```

**Parameters:**
- `request: NamesRequest` — The project whose names are wanted.

**Returns:** `NamesResponse` — The official names in use.

**Errors:**
- `Failure` when as register

**Postconditions:**
- As register

### 3.16 `MemoryClient.duplicate_check`

```typescript
duplicate_check(request: DuplicateCheckRequest) -> DuplicateCheckResponse
```

**Parameters:**
- `request: DuplicateCheckRequest` — The candidate to look for matches of.

**Returns:** `DuplicateCheckResponse` — Text and term matches, separate.

**Errors:**
- `Failure` when as register

**Postconditions:**
- As register

### 3.17 `MemoryClient.checkpoint`

```typescript
checkpoint(request: CheckpointRequest) -> CheckpointResponse
```

**Parameters:**
- `request: CheckpointRequest` — The session whose checkpoint is wanted.

**Returns:** `CheckpointResponse` — The stored checkpoint or none.

**Errors:**
- `Failure` when as register

**Postconditions:**
- As register

### 3.18 `MemoryClient.update`

```typescript
update(request: UpdateRequest) -> UpdateResponse
```

**Parameters:**
- `request: UpdateRequest` — What a session found and where it leaves off.

**Returns:** `UpdateResponse` — What the store decided.

**Errors:**
- `Failure` when as register

**Postconditions:**
- As register; sending it again after a failure is safe because the store decides by the session's checkpoint

## 4. Data model changes

### 4.1 `ErrorAnswer and failure_from_error_body` — new

A pure contract_error module in core/common that defines the body of a failed answer and reads one without raising. It is a change to s4's boundary, made as s7's first task and disclosed; the server will use ErrorAnswer to write errors.

**Call sites:**
- `src/agent_pfc/core/common/contract_wire.py`
- `src/agent_pfc/core/common/contract_failures.py`

### 4.2 `ClientSettings and Settings.client` — field-add

Settings gains a client field of ClientSettings with the two time limits and their defaults; the loader reads a client table and refuses unknown names in it, and the README describes it. A change to s2's settings, disclosed.

**Call sites:**
- `src/agent_pfc/core/common/settings.py`
- `src/agent_pfc/core/config/loader.py`

### 4.3 `Transport, TransportAnswer, Unreachable, TimedOut and HttpxTransport` — new

core/client modules: the transport interface and its errors, and the one module that imports httpx.

**Call sites:**
- `src/agent_pfc/core/common/settings.py`

### 4.4 `RetryPolicy, ActivityRecorder and MemoryClient` — new

core/client modules: the retry rule, the interface of the recorder and the client with its typed methods.

**Call sites:**
- `src/agent_pfc/core/activity/recorder.py`
- `src/agent_pfc/core/common/contract_wire.py`

## 5. Interaction with shared contracts

| Contract | Role | How |
| :--- | :--- | :--- |
| `sc7` | consumes | Sends and reads every request and answer of the s4 contract through encode_message, decode_message and OPERATION_PATHS; AMD-9 places MemoryClient with s7 but the HLD boundary lists no contract for s7, so ownership is an open question. |
| `sc1` | consumes | Reports only Failure kinds server_unreachable, request_failed, incompatible_version and the kind a server names. |
| `sc4` | consumes | Reads ServerSettings for the address and the new ClientSettings for the time limits; the second is a disclosed field added to s2's settings. |
| `sc5` | consumes | Writes one record per call through Activity.record, with no request text. |
| `sc2` | consumes | core.client imports only core.common, core.utils, core.config and core.activity; httpx only in the transport module. |

## 6. Error paths

**Error cases**

- **The server is not running or the address cannot be reached** (recoverable)
  - Detection: The transport raises Unreachable when httpx reports a refused or unresolvable connection; the client counts the tries against RetryPolicy
  - Response: After the last try the client raises a server_unreachable Failure naming the operation and not the request
  - User impact: The caller learns the server is not running, as distinct from one that failed
- **The server accepts the connection but does not answer within the limit** (recoverable)
  - Detection: The transport raises TimedOut when a connect or request limit of ClientSettings passes
  - Response: A request_failed Failure; no retry, since the server may have acted; no partial answer
  - User impact: The caller knows the call timed out and, for an update, may send it again safely
- **The server answers with a failure status** (recoverable)
  - Detection: The status is not 200 and failure_from_error_body reads the body as an ErrorAnswer
  - Response: A Failure of the kind and message the server named, or request_failed with the status when the body is not a valid ErrorAnswer
  - User impact: The caller sees the shared kind, for example unknown_project, not an HTTP detail
- **The server speaks an incompatible contract version** (terminal)
  - Detection: Either an ErrorAnswer of kind incompatible_version, or decode_message of the answer finds a version this side cannot understand
  - Response: An incompatible_version Failure; the request was refused before it changed anything, as the server checks the version first
  - User impact: The caller is told the versions are incompatible and nothing changed
- **The answer is not of the defined form** (terminal)
  - Detection: decode_message raises invalid_input, or the answer holds a different number of lists than the query has phrases
  - Response: A request_failed Failure; the decoded value is never returned
  - User impact: A broken server cannot hand the caller half an answer
- **The answer is longer than the answer limit** (terminal)
  - Detection: The transport counts bytes as it reads and stops past max_answer_bytes
  - Response: A request_failed Failure and the connection is closed
  - User impact: A runaway server cannot exhaust the caller's memory
- **The connection breaks after it was made** (recoverable)
  - Detection: httpx raises a read or protocol error that is neither a refusal nor a time-out
  - Response: A request_failed Failure; not retried
  - User impact: The caller is told the call failed
- **A request that the contract refuses** (recoverable)
  - Detection: The request value cannot be built, so the client is never reached
  - Response: invalid_input from the request's own checks, before anything is sent
  - User impact: The caller learns which field is wrong
- **The recorder fails or refuses a record** (recoverable)
  - Detection: ActivityRecorder.record raises
  - Response: The call's own result or Failure is returned, and the recorder error is not allowed to replace it
  - User impact: A broken log never turns a good call into a failed one

**Edge cases**

| Input | Expected |
| :--- | :--- |
| A call that succeeds on the second try after one refused connection | The answer is returned; one activity record notes two tries |
| A time-out on the first try | Not retried |
| A server error answer with an empty body | request_failed carrying the status |
| A server error answer whose body is not JSON | request_failed carrying the status; the body is not repeated in the message |
| An ErrorAnswer naming a kind of its own version that is newer | incompatible_version |
| A very long message in an ErrorAnswer | The message is cut to a bound before it becomes the Failure message |
| An answer of status 200 with an empty body | request_failed, as it is not of the defined form |
| A RetryPolicy of one attempt | No retry |
| A time limit at the boundary of the allowed range | Accepted: above zero and at most 3600 seconds |
| Calling a method after a failed call | The client keeps no state between calls, so it works |

## 7. Test strategy

**Test framework:** `pytest (tests/ at the project root, run with uv run pytest; types checked with uv run mypy src tests)`

**Test levels**

- **unit** — The error body, the settings, the retry rule and the client's mapping of every outcome to an answer or a shared failure are tested against a fake transport and a fake recorder, with no network and no waiting.
  - Subjects: `ErrorAnswer and failure_from_error_body`, `ClientSettings and the client table of the settings file`, `RetryPolicy and the retry of a refused connection`, `MemoryClient methods, failure mapping and activity records`
  - Fixtures: `a fake Transport that returns scripted answers or raises Unreachable or TimedOut`, `a fake ActivityRecorder that keeps its records`, `a sleep that records the waits`
- **integration** — HttpxTransport and the client run against a real server started in the tests on a free local port, for a compatible answer, an incompatible one, a failure answer, a slow answer, a too-long answer and a port nobody listens on.
  - Subjects: `HttpxTransport against a local server`
  - Fixtures: `a small standard-library HTTP server in a thread on port 0 that answers with scripted bodies`
- **contract** — The architecture test keeps httpx inside the one transport module, keeps core.client to its table row, and keeps the error body pure.
  - Subjects: `tests/test_architecture.py rules for core.client and contract_error`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_client.py: every operation sends its request to its path and returns an answer of the defined type`, `tests/test_client_httpx.py: a request sent through the httpx transport to a compatible local server returns its answer` |
| `ac2` | `tests/test_client.py: an error answer of kind incompatible_version and an answer of an incompatible version both raise incompatible_version`, `tests/test_contract_error.py: a body that names a version this side cannot understand gives incompatible_version` |
| `ac3` | `tests/test_client.py: a refused connection is tried again and then raises server_unreachable`, `tests/test_client_httpx.py: a call to a port nobody listens on raises server_unreachable` |
| `ac4` | `tests/test_client.py: a time-out and a failure answer raise request_failed and return no partial answer`, `tests/test_client_httpx.py: an answer slower than the request limit raises request_failed and a too-long answer is refused` |
| `ac5` | `tests/test_client.py: every call writes one activity record with the operation and outcome and never the request text`, `tests/test_client.py: a recorder that raises does not change the result of the call` |

## 8. Alternatives considered

### 8.1 a1: A client over a small transport interface, with typed methods — **CHOSEN**

One MemoryClient with a typed method for each operation, built on one generic call that works through a Transport interface; httpx sits only in the transport.

core/client holds: a Transport interface (send a body to a path with the time limits, give back the status and body, or raise an unreachable or timed-out error of its own); the HttpxTransport, the only module that imports httpx; a pure retry rule for connection failures (a count and a wait, with the wait passed in so tests do not sleep); and MemoryClient, whose one generic call encodes a request with encode_message, sends it to OPERATION_PATHS, checks the answer's status, decodes an error body with the new contract_error value and failure_for_status, or decodes the answer with decode_message, and records one activity record. Typed methods (register, remove, overwrite, resolve, query, names, duplicate_check, checkpoint, update) each fix the request and answer types. The activity recorder is passed in through a tiny interface, so the client does not need a running log. Settings supply the address and the two time limits. The error body is a pure contract_error value in core/common.

### 8.2 a2: One class using httpx directly

A MemoryClient that builds an httpx.Client itself and does the mapping inline.

A single class in core/client opens an httpx.Client with the time limits, posts the encoded message, handles the exceptions of httpx and the retry loop inline, and records activity. Typed methods call a private helper.

**Rejected because:** Couples all logic to httpx; violates k1 and is partial on ac4, k2 and k3.

### 8.3 a3: Smallest: one generic call, no typed methods

A client with one call(operation, request) that returns whatever the codec decodes, over the same transport interface.

Keep the transport interface, the retry rule and the failure mapping, but give the client a single call method and no typed methods; callers cast the answer.

**Rejected because:** Leaves callers untyped; partial on ac1, k1 and k10.

## 9. References

- **[[c1]]** `doc` `docs/epics/core-base-infrastructure-scopes-E2026112948baae12/HLD.md` — "Memory server contract and client"
- **[[c2]]** `doc` `docs/epics/core-base-infrastructure-scopes-E2026112948baae12/DEF.md`
- **[[c3]]** `doc` `docs/epics/core-base-infrastructure-scopes-E2026112948baae12/S007/EXT.md`
- **[[c4]]** `doc` `docs/epics/core-base-infrastructure-scopes-E2026112948baae12/S004/LLD.md`
- **[[c5]]** `code` `src/agent_pfc/core/common/contract_wire.py`
- **[[c6]]** `code` `src/agent_pfc/core/common/settings.py`
- **[[c7]]** `code` `src/agent_pfc/core/activity/recorder.py`
- **[[c8]]** `step-output` `design.story s3 alternatives.judge: winner a1`

## 10. Open questions

- HLD ownership of MemoryClient: AMD-9 says it belongs to s7, but the HLD boundary of s7 lists no owned or consumed contract and no dependency, so s7 consumes sc7; an amendment that adds s7 as a consumer of sc7, sc1, sc4, sc5 and sc2 is not filed here.
- ErrorAnswer is added to core/common, which s4 owns; the project owner chose on 2026-12-02 to build it as s7's first task and disclose it as a boundary change.
- ClientSettings adds a field to the settings of s2 (sc4), with a client table in the loader and README; the project owner chose this on 2026-12-02 and it is disclosed.
- httpx is a new dependency; here it installs only with uv's --system-certs flag because of a certificate error, and uv.lock must record it.
- The request size limit belongs to the server design; the client limits only what it reads, at 16 MiB by default.
- The retry count and wait are fixed defaults of RetryPolicy, not settings, as only the two time limits were asked to be settings.
- The call sites for Transport and its entities are cited by relation, not by use, as no client code exists yet.

## Resolved questions

- `qccc79684` — HLD ownership of MemoryClient: AMD-9 says it belongs to s7, but the HLD boundary of s7 lists no owned or consumed contract and no dependency, so s7 consumes sc7; an amendment that adds s7 as a consumer of sc7, sc1, sc4, sc5 and sc2 is not filed here.
  - **resolved**: s7 owns MemoryClient — Project owner chose on 2026-12-02 that s7 owns MemoryClient, as AMD-9 states. _(2026-12-02T15:11:19.002Z)_
- `q110cfcab` — ErrorAnswer is added to core/common, which s4 owns; the project owner chose on 2026-12-02 to build it as s7's first task and disclose it as a boundary change.
  - **resolved**: s7 implementation with boundary disclosure — Owner decision 2026-12-02: ErrorAnswer is s7's first task, disclosed as a change to s4's core/common. _(2026-12-02T15:12:53.420Z)_
- `q1bd7e44f` — ClientSettings adds a field to the settings of s2 (sc4), with a client table in the loader and README; the project owner chose this on 2026-12-02 and it is disclosed.
  - **resolved**: Extend ClientSettings — Owner decision 2026-12-02: time limits are settings with defaults; the field has a default so existing Settings constructors keep working. _(2026-12-02T15:14:16.629Z)_
- `q8d4f62c9` — httpx is a new dependency; here it installs only with uv's --system-certs flag because of a certificate error, and uv.lock must record it.
  - **resolved**: Use system certificates — Owner chose httpx on 2026-12-02; it installs here only with --system-certs, and uv.lock records it. _(2026-12-02T15:15:19.189Z)_
- `q40dff3dd` — The request size limit belongs to the server design; the client limits only what it reads, at 16 MiB by default.
  - **ignored**: left to implementer judgment — The request size limit and whether it is configurable are for the server design; s7 only limits what the client reads (16 MiB default). _(2026-12-02T15:16:14.422Z)_
- `qc32a29e3` — The retry count and wait are fixed defaults of RetryPolicy, not settings, as only the two time limits were asked to be settings.
  - **resolved**: Keep retry defaults fixed — Owner decision 2026-12-02: only the two time limits are settings; retries are fixed (3 attempts, 0.2 s, connection failures only). _(2026-12-02T15:16:43.083Z)_
- `q3df9d657` — The call sites for Transport and its entities are cited by relation, not by use, as no client code exists yet.
  - **resolved**: Accept relation-based evidence — s7 builds the first client code, so no call sites exist; the plan's tasks create them and the tests verify them. _(2026-12-02T15:17:09.179Z)_

## Citations

- **[[c1]]** `doc` `docs/epics/core-base-infrastructure-scopes-E2026112948baae12/HLD.md` — "Memory server contract and client"
- **[[c2]]** `doc` `docs/epics/core-base-infrastructure-scopes-E2026112948baae12/DEF.md`
- **[[c3]]** `doc` `docs/epics/core-base-infrastructure-scopes-E2026112948baae12/S007/EXT.md`
- **[[c4]]** `doc` `docs/epics/core-base-infrastructure-scopes-E2026112948baae12/S004/LLD.md`
- **[[c5]]** `code` `src/agent_pfc/core/common/contract_wire.py`
- **[[c6]]** `code` `src/agent_pfc/core/common/settings.py`
- **[[c7]]** `code` `src/agent_pfc/core/activity/recorder.py`
- **[[c8]]** `step-output` `design.story s3 alternatives.judge: winner a1`
