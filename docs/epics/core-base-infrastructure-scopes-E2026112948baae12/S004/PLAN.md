<!-- insrc:artifact PLAN-48baae126251975e-s4 -->

# Plan: STORY-48baae126251975e-s4

## Summary

**Epic:** `core-base-infrastructure-scopes`
**LLD run:** `wf-1796199871737-p29yhc`
**LLD effective hash:** `f2e8f4399e22...`

The build adds the s4 contract in eight tasks, all pure values in core/common: the version and failure mapping first, then the registry, query and update values, which are independent of one another, then the wire codec in three steps that follow the same grouping, and last the architecture rules and a whole-suite check. A worker's related terms are carried as text, because a storage Term holds a vector only the server can make, and a retirement carries the scope of its entry so that module and personal entries can be refused. Each task adds its own tests and keeps the 973 earlier tests passing. Nothing reads a file, calls the network or uses an HTTP library; the client is s7's.

## Contents

1. [Epic impact analysis](#1-epic-impact-analysis)
2. [Tasks](#2-tasks)
3. [Test-strategy coverage](#3-test-strategy-coverage)
4. [References](#4-references)

## 1. Epic impact analysis

**Stories covered:** `s1`, `s2`, `s3`, `s5`, `s6`

s1: Entry parts, Scope, Source, Provenance, NamedEntity, Retirement, Checkpoint, Registration, Project, Eligibility, Failure and its kinds are used unchanged; Entry needs a non-blank embedding model, so NewEntry carries none and the server builds the Entry. s2: Settings and RetrievalSettings are read by the server, not the contract; the import table already allows core.client for s7. s3: RegisterOutcome, RemoveOutcome, Located and the overwrite result are reused; canonical_path stays in core/identity, so path conversion is the server's. Its digest lists task t5 as failed although 5 of 5 task test runs passed; nothing here relies on that task. s5: Change, ChangeStatus, ChangeResult, Candidate and Matches are reused; its storage Term holds a vector, so a worker's related terms are text and the server builds the Term. s6: the settings loader and model choices are not touched. The 973 earlier tests must keep passing, and tests/test_architecture.py is extended only where the new modules need it.

**Sources:**
- .insrc/artifacts/BUILD-48baae126251975e-s1.json
- .insrc/artifacts/BUILD-48baae126251975e-s2.json
- .insrc/artifacts/BUILD-48baae126251975e-s3.json
- .insrc/artifacts/BUILD-48baae126251975e-s5.json
- .insrc/artifacts/BUILD-48baae126251975e-s6.json

## 2. Tasks

| # | Task | Size | Status | Depends on | Tests | Derived from |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | **`t1`** Contract version and failure mapping | S | approved r1 | — | unit: tests/test_contract_version.py: versions with different majors are incompatible whichever side is newer; unit: tests/test_contract_version.py: a lower minor on the sender is compatible and a higher one is not, and the failure names both versions; unit: tests/test_contract_failures.py: failure_for_status keeps a named shared kind such as unknown_project and maps anything else to request_failed; unit: tests/test_contract_failures.py: failure_for_status never raises for any status or message | [[c1]] [[c2]] |
| 2 | **`t2`** Registry requests and answers | M | approved r1 | `t1` | unit: tests/test_contract_requests.py: register, remove and overwrite requests carry the path and repository ID unchanged; unit: tests/test_contract_requests.py: the register, remove and overwrite answers carry the outcome, the project, the earlier project and the deleted project, and refuse an answer with both earlier and deleted; unit: tests/test_contract_requests.py: an overwrite request without a repository ID is refused as invalid_input | [[c1]] [[c2]] |
| 3 | **`t3`** Query, names, duplicate-check and checkpoint values | M | approved r1 | `t1` | unit: tests/test_contract_requests.py: a query with a project, phrases and no paths is accepted and asks only for global and project entries; unit: tests/test_contract_requests.py: a query with no phrases or a blank phrase is refused; unit: tests/test_contract_requests.py: a query answer with an entry under two phrases or a retired entry is refused, and a phrase with no matches gives an empty list | [[c1]] [[c2]] |
| 4 | **`t4`** Update requests and answers | M | approved r1 | `t1` | unit: tests/test_contract_requests.py: an update answer of unchanged carries no added or retired ids; unit: tests/test_contract_requests.py: an update answer of out_of_sequence carries the stored checkpoint and no ids; unit: tests/test_contract_requests.py: an update request refuses a retirement of a module or personal entry, an addition for another project and a repeated id; unit: tests/test_contract_requests.py: a new entry carries the extraction model and a new addition holds one entry and its related terms as text, without repeats | [[c1]] [[c2]] |
| 5 | **`t5`** Wire codec core, operation paths and registry values | M | approved r1 | `t2` | unit: tests/test_contract_wire.py: every registry request and answer encodes and decodes back to an equal value; unit: tests/test_contract_wire.py: decoding data of the wrong form is refused as invalid_input; unit: tests/test_contract_wire.py: decoding a message of an incompatible version raises incompatible_version; unit: tests/test_contract_wire.py: every operation has exactly one path and no two share one | [[c1]] [[c2]] |
| 6 | **`t6`** Wire codec of the query, names, duplicate-check and checkpoint values | M | approved r1 | `t3`, `t5` | unit: tests/test_contract_wire.py: every query, names, duplicate-check and checkpoint request and answer encodes and decodes back to an equal value; unit: tests/test_contract_wire.py: query data with a blank phrase or an unknown field is refused as invalid_input | [[c1]] [[c2]] |
| 7 | **`t7`** Wire codec of the update values | M | approved r1 | `t4`, `t5` | unit: tests/test_contract_wire.py: the update request and answer encode and decode back to an equal value, with related terms and a first checkpoint of none; unit: tests/test_contract_wire.py: update data of the wrong form is refused as invalid_input | [[c1]] [[c2]] |
| 8 | **`t8`** Architecture rules and whole-suite check | S | approved r1 | `t6`, `t7` | unit: tests/test_architecture.py: the contract modules import only core.utils and no HTTP, file or backend library; unit: tests/test_architecture.py: the whole suite of the earlier stories still passes with the contract modules in core/common | [[c1]] [[c3]] |

### 2.1 TASK-48baae126251975e-s4-t1 — Contract version and failure mapping

Add ContractVersion with its compatibility rule and incompatible_version failure, and failure_for_status, each in its own core/common module by subject.

**Acceptance checks:**
- Versions with different majors are incompatible whichever side is newer
- A lower minor on the sender is compatible and a higher one is not, and the failure names both versions
- failure_for_status keeps a named shared kind and maps any other failed answer to request_failed, and never raises

### 2.2 TASK-48baae126251975e-s4-t2 — Registry requests and answers

Add the register, remove, overwrite and resolve requests and answers, reusing Registration, Project, Located and the identity outcomes.

**Acceptance checks:**
- Register, remove and overwrite requests carry the path and repository ID unchanged
- The answers carry the outcome, the project, the earlier project and the deleted project, and refuse an answer with both earlier and deleted
- An overwrite request without a repository ID is refused as invalid_input

### 2.3 TASK-48baae126251975e-s4-t3 — Query, names, duplicate-check and checkpoint values

Add QueryPhrase, the phrase query request and answer, the names, duplicate-check and checkpoint requests and answers.

**Acceptance checks:**
- A query with a project, phrases and no paths is accepted and asks only for global and project entries
- A query with no phrases or a blank phrase is refused
- A query answer with an entry under two phrases or a retired entry is refused, and a phrase with no matches gives an empty list

### 2.4 TASK-48baae126251975e-s4-t4 — Update requests and answers

Add NewEntry, NewAddition with related terms as text, UpdateRequest with scoped retirements and UpdateResponse, reusing ChangeResult and ChangeStatus. A storage Term holds a vector only the server can make, so a worker's related terms are text.

**Acceptance checks:**
- An update answer of unchanged or out_of_sequence carries no added or retired ids
- A retirement of a module or personal entry, an addition for another project and a repeated id are refused as invalid_input
- NewEntry carries the extraction model and no embedding model
- NewAddition holds one NewEntry and its related terms as text, and refuses a repeated term

### 2.5 TASK-48baae126251975e-s4-t5 — Wire codec core, operation paths and registry values

Add OPERATION_PATHS, encode_message and decode_message with the version in the body and the version check, for the registry values of t2.

**Acceptance checks:**
- Every registry request and answer encodes and decodes back to an equal value
- Data of the wrong form, with an unknown or missing field, is refused as invalid_input and never repaired
- A message of an incompatible version raises incompatible_version
- Every operation has exactly one path and no two share one

### 2.6 TASK-48baae126251975e-s4-t6 — Wire codec of the query, names, duplicate-check and checkpoint values

Extend the codec to the values of t3.

**Acceptance checks:**
- Every one of these requests and answers encodes and decodes back to an equal value
- Data of the wrong form is refused as invalid_input

### 2.7 TASK-48baae126251975e-s4-t7 — Wire codec of the update values

Extend the codec to NewEntry, NewAddition, UpdateRequest and UpdateResponse.

**Acceptance checks:**
- The update request and answer encode and decode back to an equal value, with related terms and a first checkpoint of none
- Data of the wrong form is refused as invalid_input

### 2.8 TASK-48baae126251975e-s4-t8 — Architecture rules and whole-suite check

Extend tests/test_architecture.py so the contract modules import only core.utils and no HTTP, file or backend library, and confirm the whole suite and type check pass.

**Acceptance checks:**
- The contract modules import only core.utils and no HTTP, file or backend library
- The whole suite of the earlier stories still passes and mypy is clean

## 3. Test-strategy coverage

| LLD strategy item | Covered by |
| :--- | :--- |
| ContractVersion and compatible_with | `t1` |
| the registry, query, update and failure values | `t1`, `t2`, `t3`, `t4` |
| OPERATION_PATHS, encode_message and decode_message | `t5`, `t6`, `t7` |
| tests/test_architecture.py import table and library rules | `t8` |

## 4. References

- **[[c1]]** `prior-artifact` `LLD s4 contractDetails, dataModelChanges and interactionWithShared` — "s4 defines the memory server's contract as pure values in core/common"
- **[[c2]]** `prior-artifact` `LLD s4 errorPaths`
- **[[c3]]** `prior-artifact` `LLD s4 testStrategy`
