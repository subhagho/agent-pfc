<!-- insrc:artifact PLAN-48baae126251975e-s7 -->

# Plan: STORY-48baae126251975e-s7

## Summary

**Epic:** `core-base-infrastructure-scopes`
**LLD run:** `wf-1796212542081-8vuhxv`
**LLD effective hash:** `f2e8f4399e22...`

s7 builds in six steps. First the two small disclosed changes to earlier stories: a pure error body value in core/common and the two time limits in the settings. Then the pure parts of a new core/client package: the transport interface, the retry rule and the recorder interface. On those it builds MemoryClient, tested fully against fakes with no network and no waiting. Last it adds the httpx transport and dependency, tested against a real local server, and the architecture rules that keep httpx in that one module.

## Contents

1. [Epic impact analysis](#1-epic-impact-analysis)
2. [Tasks](#2-tasks)
3. [Test-strategy coverage](#3-test-strategy-coverage)
4. [References](#4-references)

## 1. Epic impact analysis

**Stories covered:** `s1`, `s2`, `s3`, `s4`

s1: Failure and FailureKind are used as they are; the three kinds s7 needs already exist, so no kind is added. s2: Settings has no field defaults and tests/test_config.py (lines 50, 142) and tests/test_settings.py (line 30) construct it directly, so the new client field needs a default; the loader's _TOP_NAMES, _section call and Settings(...) call change, as does the README; Activity.record raises invalid_input for a blank event or non-text message and does nothing once closed, so the client must guard it. s3: not used. s4: the nine operations, OPERATION_PATHS, encode_message and decode_message are used unchanged; failure_for_status is the base of failure_from_error_body; ErrorAnswer is a new module in core/common that must pass contract_violations and be added to the contract-module list in tests/test_architecture.py; the HLD lists the HTTP library and time limits as s4 internal, but s4 built values only, so s7 takes them and discloses it. The architecture test's BACKEND_LIBRARIES holds only llama_cpp and lancedb, so a new rule is needed that only the transport module imports httpx.

**Sources:**
- /Users/subhagho/work/projects/agent-pfc/.insrc/artifacts/BUILD-48baae126251975e-s1.json
- /Users/subhagho/work/projects/agent-pfc/.insrc/artifacts/BUILD-48baae126251975e-s2.json
- /Users/subhagho/work/projects/agent-pfc/.insrc/artifacts/BUILD-48baae126251975e-s3.json
- /Users/subhagho/work/projects/agent-pfc/.insrc/artifacts/BUILD-48baae126251975e-s4.json
- docs/epics/core-base-infrastructure-scopes-E2026112948baae12/S007/LLD.md

## 2. Tasks

| # | Task | Size | Status | Depends on | Tests | Derived from |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | **`t1`** The body of a failed answer, in core/common | M | — | — | unit: tests/test_contract_error.py: ErrorAnswer rejects a bad version, a bad kind and a blank message; unit: tests/test_contract_error.py: ErrorAnswer encodes and decodes through the contract codec; unit: tests/test_contract_error.py: failure_from_error_body gives the server's kind and message, or request_failed with the status; unit: tests/test_contract_error.py: failure_from_error_body gives incompatible_version for a version this side cannot understand and cuts a long message; unit: tests/test_contract_error.py: failure_from_error_body never raises and never repeats an invalid body; unit: tests/test_architecture.py: contract_error follows the contract module restrictions | [[c1]] [[c2]] [[c10]] [[c11]] |
| 2 | **`t2`** Time limits in the settings | M | — | — | unit: tests/test_settings.py: ClientSettings has the defaults and accepts both bounds; unit: tests/test_settings.py: ClientSettings refuses a bad limit naming the field; unit: tests/test_settings.py: Settings has a client field with a default; unit: tests/test_config.py: load_settings reads the client table and refuses unknown names; unit: tests/test_config.py: the README describes the client table and its defaults; unit: tests/test_config.py: every existing settings and loader test still passes | [[c3]] [[c11]] |
| 3 | **`t3`** The transport interface, the retry rule and the recorder interface | M | — | — | unit: tests/test_client_parts.py: TransportAnswer refuses a bad status and a body that is not bytes; unit: tests/test_client_parts.py: RetryPolicy has the defaults and refuses bad attempts and waits; unit: tests/test_client_parts.py: Unreachable and TimedOut are not Failures; unit: tests/test_client_parts.py: Activity.record and a fake both satisfy ActivityRecorder; unit: tests/test_architecture.py: core.client follows its row of the import table; unit: tests/test_architecture.py: core.client is a package whose __init__ holds only a docstring | [[c4]] [[c6]] [[c7]] [[c10]] |
| 4 | **`t4`** MemoryClient and its typed methods | L | — | `t1`, `t3` | unit: tests/test_client.py: every operation sends its request to its path and returns an answer of the defined type; unit: tests/test_client.py: a refused connection is tried again and then raises server_unreachable, and a time-out is not retried; unit: tests/test_client.py: a failure answer and an incompatible version raise the shared failure; unit: tests/test_client.py: an answer not of the defined form raises request_failed and returns no partial answer; unit: tests/test_client.py: every call writes one activity record with the operation and outcome and never the request text; unit: tests/test_client.py: a recorder that raises does not change the result of the call; unit: tests/test_client.py: a call after a failed call works | [[c8]] [[c9]] [[c11]] |
| 5 | **`t5`** The httpx transport and the dependency | L | — | `t2`, `t3`, `t4` | unit: tests/test_client_httpx.py: pyproject.toml and uv.lock both name httpx; integration: tests/test_client_httpx.py: a request sent through the httpx transport to a compatible local server returns its answer; integration: tests/test_client_httpx.py: a call to a port nobody listens on raises server_unreachable; integration: tests/test_client_httpx.py: an answer slower than the request limit raises request_failed; integration: tests/test_client_httpx.py: a too-long answer and a broken connection are request_failed; integration: tests/test_client_httpx.py: an incompatible answer and a failure answer give the shared failure | [[c3]] [[c5]] [[c9]] [[c10]] |
| 6 | **`t6`** Architecture rules for the client | S | — | `t5` | unit: tests/test_architecture.py: only the httpx transport module imports httpx; unit: tests/test_architecture.py: no other module of core.client imports a backend, HTTP or network library; unit: tests/test_architecture.py: no module of the core imports a model runtime or store library with httpx in the tree; unit: tests/test_architecture.py: the contract module rules still hold for contract_error; unit: tests/test_architecture.py: the earlier stories' suite still passes with the client modules | [[c10]] [[c11]] |

### 2.1 TASK-48baae126251975e-s7-t1 — The body of a failed answer, in core/common

Add src/agent_pfc/core/common/contract_error.py with ErrorAnswer (version, kind, message) and failure_from_error_body(status, body), which never raises. This is the disclosed change to s4's core/common and s7's first task.

**Acceptance checks:**
- ErrorAnswer rejects a version that is not a ContractVersion, a kind that is not a FailureKind and a blank message with an invalid_input Failure
- ErrorAnswer encodes and decodes through encode_value and decode_value like the other contract values
- failure_from_error_body returns the kind and message of a valid ErrorAnswer, and request_failed with the status when the body is empty, not JSON or not an ErrorAnswer
- failure_from_error_body returns incompatible_version for a body that names a version this side cannot understand, and cuts a very long message to a bound
- failure_from_error_body never raises for any status or body, and never repeats a body that is not valid in its message
- contract_error passes the contract restrictions of tests/test_architecture.py, and its name is added to the contract-module list there

### 2.2 TASK-48baae126251975e-s7-t2 — Time limits in the settings

Add ClientSettings (connect_timeout_seconds 2.0, request_timeout_seconds 30.0) to core/common/settings.py, a client field on Settings with a default, a client table in the loader that refuses unknown names, and a client section in the README. This is the disclosed extension of s2's settings.

**Acceptance checks:**
- ClientSettings has the defaults 2.0 and 30.0 and accepts a limit above zero and at most 3600, including both bounds
- ClientSettings refuses a limit that is zero, negative, above 3600, not a number, not finite or a flag, with an invalid_input Failure naming the field, as the other settings do, and load_settings reports it as invalid_configuration naming the file
- Settings has a client field whose default is ClientSettings(), so the Settings built in tests/test_config.py and tests/test_settings.py still build unchanged
- load_settings reads a client table, gives the defaults when the file has none, and refuses an unknown name in it and an unknown top-level name as before
- The README describes the client table, its two settings and their defaults
- Every existing test of the settings and the loader still passes

### 2.3 TASK-48baae126251975e-s7-t3 — The transport interface, the retry rule and the recorder interface

Create core/client with Transport, TransportAnswer, Unreachable, TimedOut, RetryPolicy and ActivityRecorder, as separate modules by subject, with no httpx and no client logic.

**Acceptance checks:**
- TransportAnswer refuses a status outside 100 to 599 and a body that is not bytes, with an invalid_input Failure
- RetryPolicy has the defaults 3 and 0.2 and refuses attempts that are not whole numbers from 1 to 10 and a wait that is not a number from 0 to 10, including flags
- Unreachable and TimedOut are exceptions of their own that the client can tell apart from a Failure
- Activity.record of core.activity satisfies ActivityRecorder, and a fake with the same method satisfies it too
- core.client imports only core.common, core.utils, core.config and core.activity, as its row of the table in tests/test_architecture.py says
- core/client/__init__.py holds only a docstring, and core.client is not added to the namespace set

### 2.4 TASK-48baae126251975e-s7-t4 — MemoryClient and its typed methods

Add MemoryClient with one generic call and the nine typed methods, over a Transport, with the retry of a refused connection and one activity record per call, tested against a fake transport, a fake recorder and a recording sleep.

**Acceptance checks:**
- Each of the nine methods encodes its request with encode_message, sends it to OPERATION_PATHS for its operation and returns the answer type of that operation
- A refused connection is tried again up to the attempts of RetryPolicy with the wait passed to sleep, and then raises server_unreachable; a time-out is never retried and raises request_failed
- A status other than 200 raises the Failure of failure_from_error_body, and an error answer of kind incompatible_version or an answer of a version this side cannot understand raises incompatible_version
- An answer that is not of the defined form, an empty body with status 200, or a query answer with a different number of lists than the phrases raises request_failed and no partial answer is returned
- Each call writes one activity record with the operation, the outcome and the duration and never the request text, and records the number of tries when there was more than one
- A recorder that raises, and one that refuses a record with invalid_input, does not change the result or the Failure of the call
- The client keeps no state between calls, so a call after a failed call works

### 2.5 TASK-48baae126251975e-s7-t5 — The httpx transport and the dependency

Add HttpxTransport as the only module that imports httpx, with the connect and request limits of ClientSettings and an answer limit, add httpx to pyproject.toml and uv.lock with uv's --system-certs flag, and test it with a standard-library HTTP server in a thread on port 0.

**Acceptance checks:**
- A test reads pyproject.toml and uv.lock and finds httpx in both, as added with uv's --system-certs flag, and the whole suite still runs
- A request sent through HttpxTransport to a compatible local server returns its status and whole body, through MemoryClient as an answer of the defined type
- A port nobody listens on raises Unreachable, and MemoryClient turns it into server_unreachable after its tries
- An answer slower than the request limit raises TimedOut, and the client turns it into request_failed
- An answer longer than max_answer_bytes is not read further and is request_failed, and a connection that breaks after it was made is request_failed
- An incompatible answer and a failure answer from the local server give incompatible_version and the kind the server named

### 2.6 TASK-48baae126251975e-s7-t6 — Architecture rules for the client

Extend tests/test_architecture.py so that only the transport module may import httpx, core.client keeps to its row of the table, and the earlier stories' rules keep holding with the new modules.

**Acceptance checks:**
- Only the httpx transport module imports httpx, and the test names any other module of the project that does, with examples of a violation and of what is allowed
- No module of core.client other than the transport imports a backend, HTTP or standard-library network library
- The whole-core test that no module imports a model runtime or store library still passes with httpx in the tree
- The rules for the contract modules of s4 still hold for contract_error
- The earlier stories' suite still passes with the client modules, the table of allowed imports unchanged

## 3. Test-strategy coverage

| LLD strategy item | Covered by |
| :--- | :--- |
| ErrorAnswer and failure_from_error_body | `t1` |
| ClientSettings and the client table of the settings file | `t2` |
| RetryPolicy and the retry of a refused connection | `t3`, `t4` |
| MemoryClient methods, failure mapping and activity records | `t4` |
| HttpxTransport against a local server | `t5` |
| tests/test_architecture.py rules for core.client and contract_error | `t1`, `t3`, `t6` |

## 4. References

- **[[c1]]** `prior-artifact` `LLD s7 ErrorAnswer`
- **[[c2]]** `prior-artifact` `LLD s7 failure_from_error_body`
- **[[c3]]** `prior-artifact` `LLD s7 ClientSettings and Settings.client`
- **[[c4]]** `prior-artifact` `LLD s7 Transport and TransportAnswer`
- **[[c5]]** `prior-artifact` `LLD s7 HttpxTransport`
- **[[c6]]** `prior-artifact` `LLD s7 RetryPolicy`
- **[[c7]]** `prior-artifact` `LLD s7 ActivityRecorder`
- **[[c8]]** `prior-artifact` `LLD s7 MemoryClient and its typed methods`
- **[[c9]]** `prior-artifact` `LLD s7 errorPaths`
- **[[c10]]** `prior-artifact` `LLD s7 testStrategy`
- **[[c11]]** `prior-artifact` `LLD s7 epicImpact`
