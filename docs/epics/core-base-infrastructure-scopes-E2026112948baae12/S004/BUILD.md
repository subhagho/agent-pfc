<!-- insrc:artifact BUILD-48baae126251975e-s4 -->

# Build (plan-driven) — Story s4

**Standalone:** no  ·  **Created:** 2026-12-02T09:30:37.440Z  ·  **Updated:** 2026-12-02T10:45:24.859Z

**Commit:** 752c280

## Summary

Epic impact: s1's import table, validation checks, Entry, Retirement, Checkpoint, ProjectId and Failure are used unchanged; s3's Registered, Removed, Overwritten, Located and outcomes and s5's Matches, ScoredEntry, Candidate, ChangeResult and ChangeStatus are reused through their own definitions, not changed; s5's BACKEND_LIBRARIES rule is reused for the contract modules; s2 and s6 are not touched. The whole suite of the earlier stories passes (1434 passed, 2 skipped; mypy clean on 71 files), run by the gate through one case from each test file. Story s4 adds the memory server contract as pure values in core/common: the version and its compatibility rule, a request and answer for each of register, remove, overwrite, resolve, phrase query, names, duplicate check, checkpoint and update, failure_for_status, and a generic JSON codec with one POST path per operation. Deviations from the approved design, all disclosed in commits: (1) related terms are RelatedTerm text, not s5's storage Term, by the project owner's decision, and the plan was re-run and approved for it; (2) UpdateRequest carries each retirement as a ScopedRetirement with the entry's scope, so module and personal entries can be refused; (3) OverwriteResponse uses RegisterOutcome. A review of the finished contract with hostile input found two defects, fixed in their own commits under t1 and t5: a version number of thousands of digits made printing raise, so a version number is now bounded; and an Entry retired after an answer was checked could still be encoded, so encode_message now decodes what it encoded. The gate then found that the architecture guard accepted a whole-module import of pathlib, which reaches file reads; it is closed, with examples. Not done, for s7 and the server designs: the codec puts no limit on text size, so the HTTP layer must limit a body; Ruff could not run here because of a certificate error. Left out: HTTP and the client, which are s7's.

## Tasks validated

- ✓ `t1`
- ✓ `t2`
- ✓ `t3`
- ✓ `t4`
- ✓ `t5`
- ✓ `t6`
- ✓ `t7`
- ✓ `t8`

**Tests:** [TESTS.md](TESTS.md) — what the gate ran for each Task, and what each test case did.

## Changes

- `src/agent_pfc/core/common/contract_failures.py` — **insrc-build** (2026-12-02T10:45:24.859Z)
- `src/agent_pfc/core/common/contract_version.py` — **insrc-build** (2026-12-02T10:45:24.859Z)
- `tests/test_contract_failures.py` — **insrc-build** (2026-12-02T10:45:24.859Z)
- `tests/test_contract_version.py` — **insrc-build** (2026-12-02T10:45:24.859Z)
- `src/agent_pfc/core/common/contract_checks.py` — **insrc-build** (2026-12-02T10:45:24.859Z)
- `src/agent_pfc/core/common/contract_registry.py` — **insrc-build** (2026-12-02T10:45:24.859Z)
- `tests/test_contract_requests.py` — **insrc-build** (2026-12-02T10:45:24.859Z)
- `src/agent_pfc/core/common/contract_query.py` — **insrc-build** (2026-12-02T10:45:24.859Z)
- `src/agent_pfc/core/common/contract_update.py` — **insrc-build** (2026-12-02T10:45:24.859Z)
- `src/agent_pfc/core/common/contract_codec.py` — **insrc-build** (2026-12-02T10:45:24.859Z)
- `src/agent_pfc/core/common/contract_wire.py` — **insrc-build** (2026-12-02T10:45:24.859Z)
- `tests/test_contract_wire.py` — **insrc-build** (2026-12-02T10:45:24.859Z)
- `tests/test_architecture.py` — **insrc-build** (2026-12-02T10:45:24.859Z)
