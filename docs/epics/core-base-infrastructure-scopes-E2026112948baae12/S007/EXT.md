<!-- insrc:artifact EXT-48baae126251975e-s7 -->

# Extend: core-base-infrastructure-scopes — Call the memory server through one shared client

> **Extends Epic `core-base-infrastructure-scopes`** — this builds on existing docs + code; no new Epic was created.

**Scope:** M   ·   **New Story:** `s7`

Extends Epic `core-base-infrastructure-scopes` (48baae126251975e): splits Story s4 so that s4 keeps the versioned contract as pure definitions in core/common and a new Story s7 builds the shared client in core/client over it, building on HLD sc7 and the DEF Story s4 section, and on the code of s1, s2, s3, s5 and s6 in src/agent_pfc/core.

## Added Story

### s7: Call the memory server through one shared client

**User value:** Authors of the MCP adapter, daemon, worker and registration callers reach the memory server through one client that sends the contract's requests, applies its time limits and reports an unreachable, failing or incompatible server in the shared failure kinds.

**Acceptance criteria:**
- **ac1:** Given A request that matches the contract, when it is sent through the shared client to a server of a compatible version, then the caller receives an answer of the defined form..
- **ac2:** Given A client and a server on incompatible contract versions, when the client calls the server, then the caller is told the versions are incompatible and no change is made..
- **ac3:** Given A memory server that is not running, when a module calls it, then the caller receives a distinct unreachable failure..
- **ac4:** Given A server that does not answer within the time limit or answers with a failure, when a module calls it, then the caller receives a request failure of the shared kind and no partial answer..
- **ac5:** Given A call made through the client, when it finishes or fails, then an activity record of the call is written without the text of the request..

## Building on

- `doc` docs/epics/core-base-infrastructure-scopes-E2026112948baae12/HLD.md — Wire encoding, endpoint layout, version compatibility rule, time limits, the HTTP library, how failures map to shared kinds, and what a query naming an inactive project receives
- `doc` docs/epics/core-base-infrastructure-scopes-E2026112948baae12/DEF.md — One shared client is the way modules call the memory server.
- `code` tests/test_architecture.py — "core.client": frozenset({"core.common", "core.utils", "core.config", "core.activity"})

## Next

Proposed HLD amendment `AMD-48baae126251975e-8` (pending approval — it adds the new Story's boundary).

Approve the HLD amendment (`AMD-48baae126251975e-8`) and the updated Epic, then run `design.story` for the new Story `s7` to produce its LLD.

```
insrc_workflow_step phase=start workflow=design.story params={"epicHash":"48baae126251975e","storyId":"s7"}
```
