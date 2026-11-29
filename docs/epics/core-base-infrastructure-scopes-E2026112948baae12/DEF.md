<!-- insrc:artifact DEF-48baae126251975e -->

# Epic: core-base-infrastructure-scopes

## Summary

**Flavor:** new-capability

This Epic gives every later part of agent-pfc one shared vocabulary and one set of basics: what is remembered and how far each rule reaches, which repositories are known, how the memory server is asked for knowledge, and how settings, logs, errors and files are handled. Later modules can then be designed and tested one at a time against agreed boundaries.

## Contents

1. [Problem](#1-problem)
2. [Functional requirements](#2-functional-requirements)
3. [Non-goals](#3-non-goals)
4. [Assumptions](#4-assumptions)
5. [Constraints](#5-constraints)
6. [Stories](#6-stories)
7. [References](#7-references)
8. [Open questions](#8-open-questions)

## 1. Problem

agent-pfc is made of several separately designed modules that run in more than one process and must agree on what a memory entry and its scope are, how a repository is registered and recognised as a project, what a session source and a checkpoint are, how a request to the memory server is expressed and versioned, how settings and files are found on Linux, macOS and Windows, and how failures are reported. Most of this does not exist: the code holds entry definitions that assume every entry belongs to one project, checkpoints, a shared failure type and definition checks, an embedding interface and its cache, and a test of import direction. Without an agreed shared foundation that matches the current requirements, each later module would define these for itself, the definitions would diverge, rules could be applied to the wrong repositories or directories, and the rule that every package has one responsibility with dependencies pointing one way could not be held.

## 2. Functional requirements

- **E2026112948baae12:FR001** — The system has one definition of a memory entry that distinguishes instructions from data points and carries its scope, source reference, tagged named entities, producing models and active or retired state.
- **E2026112948baae12:FR002** — The system has one definition of scope: global, project or module reach, optionally personal to a user, with the reasoning behind it.
- **E2026112948baae12:FR003** — The system has one way to register, remove and recognise repositories, and decides consistently which project and which modules a session or a query concerns.
- **E2026112948baae12:FR004** — The system has one versioned definition of what can be asked of the memory server, including registration, queries and updates, and what it answers.
- **E2026112948baae12:FR005** — Every module that calls the memory server does so through one shared client.
- **E2026112948baae12:FR006** — Settings, including which models are used, whether sessions are archived, retrieval limits and the purging of retired entries, are loaded from configuration and rejected with a clear message when invalid.
- **E2026112948baae12:FR007** — Every process records its activity and reports failures in one consistent way.
- **E2026112948baae12:FR008** — The system finds its configuration, data, models and logs in the appropriate place on Linux, macOS and Windows.
- **E2026112948baae12:FR009** — Modules depend on the model runtime and the store only through interfaces, so each can be replaced.

**s1:**

- **E2026112948baae12:S001:FR001** — A memory entry is either an instruction or a data point and has exactly one scope.
- **E2026112948baae12:S001:FR002** — A scope reaches globally, to one project or to one module of a project, can be personal to a user, and carries the reasoning behind it.
- **E2026112948baae12:S001:FR003** — An entry carries its source reference (agent, session, session file, position and time), the named entities tagged in its text, its producing models and whether it is active or retired.
- **E2026112948baae12:S001:FR004** — Sources and session checkpoints have one shared definition.
- **E2026112948baae12:S001:FR005** — An entry can be retired, with or without a replacement, and is not reactivated.
- **E2026112948baae12:S001:FR006** — Failures raised across modules belong to shared, distinguishable kinds with a message a user can act on.

**s2:**

- **E2026112948baae12:S002:FR001** — Configuration, data, models and logs have defined locations on Linux, macOS and Windows.
- **E2026112948baae12:S002:FR002** — Settings, including the embedding and extraction models, whether sessions are archived, the retrieval count and score thresholds, and how long retired entries are kept before purging, are loaded from configuration.
- **E2026112948baae12:S002:FR003** — Invalid settings are reported clearly and are never silently replaced.
- **E2026112948baae12:S002:FR004** — Every process records its activity in one consistent way.

**s3:**

- **E2026112948baae12:S003:FR001** — A repository is registered with a path and an optional repository ID, and can be removed.
- **E2026112948baae12:S003:FR002** — A registered repository is recognised as the same project by its ID when it has one and by its path otherwise.
- **E2026112948baae12:S003:FR003** — A session history and a query are assigned to a project and to its directories by one shared rule.
- **E2026112948baae12:S003:FR004** — A location whose project cannot be determined is reported rather than assigned to another project.
- **E2026112948baae12:S003:FR005** — The modules that apply to a set of paths are the directories containing them, including parent directories.

**s4:**

- **E2026112948baae12:S004:FR001** — Requests to the memory server and its answers have one versioned definition covering registering and removing repositories, querying and updating entries.
- **E2026112948baae12:S004:FR002** — One shared client is the way modules call the memory server.
- **E2026112948baae12:S004:FR003** — A server that is unreachable, answers with a failure or speaks an incompatible version is reported as such.
- **E2026112948baae12:S004:FR004** — Updates are idempotent: a session's checkpoint decides where processing proceeds from, and submitting again without new turns changes nothing.
- **E2026112948baae12:S004:FR005** — A query names the project and can name the paths its work touches and the entities it is about alongside its text.
- **E2026112948baae12:S004:FR006** — A query answer gives ranked entries with their scope and the reasoning behind it.

**s5:**

- **E2026112948baae12:S005:FR001** — Embedding text, extracting entries with their scope, comparing them and storing entries are each reached through a shared interface that names no specific product.
- **E2026112948baae12:S005:FR002** — Vectors produced by different embedding models are distinguishable.
- **E2026112948baae12:S005:FR003** — A new entry is compared only with entries of the same scope, except when the user explicitly moves a rule to another scope.

## 3. Non-goals

- **Process startup, shutdown, health checks and single-instance locking.** — Process lifecycle is a separate module with its own design.
- **Access token and request origin checks.** — They are designed with the memory server and were left out of the core.
- **Shared test support such as fake models or an in-memory store.** — Left out of the core by the project owner.
- **Implementing model download, model runtime, store, memory server, MCP adapter, history readers, parser, daemon, installer or session archiving.** — Each belongs to a module designed after the core; the core holds only the shared definitions, settings, client and interfaces.
- **Deciding which of two conflicting rules wins.** — The project owner decided the consumer decides; memory retrieves and ranks.
- **Sharing entries between users or organization features.** — Not in the first version.
- **Changing insrc to call the registration API or to supply a repository ID.** — That change belongs to insrc and the project owner will make it later.
- **Storing the original wording of the messages an entry came from.** — The owner decided it grows the data without adding correctness.
- **A general-purpose reasoning engine or controls on destructive agent actions.** — Out of scope for the project; destructive actions belong in the agent harness.

## 4. Assumptions

- `med` The shared failure type, definition checks, checkpoints, entry definitions and import-direction test already built are reused and changed where the requirements changed. [[c14]]
- `med` The embedding interface and cache that remain may be reused, moved or replaced as part of defining the model runtime interfaces. [[c5]]
- `med` A first set of platforms of macOS on Apple silicon, Linux x64 and ARM64, and Windows x64 guides file location behaviour; only macOS can be verified on the current machine. [[c6]]
- `med` A session history file is only appended to, so a position in it keeps referring to the same message. [[c10]]
- `low` The first version has a single local user, so every personal entry belongs to that user; how a user is identified is still open. [[c15]]

## 5. Constraints

| ID | Type | Text | Source |
| :--- | :--- | :--- | :--- |
| `k1` | convention | Separation of concerns and modularity apply to code and package structure, and a violation fails review. | [[c1]] |
| `k2` | invariant | The core is a set of single-responsibility packages that depends on no other module. | [[c2]] |
| `k3` | invariant | Dependencies point one way and domain definitions depend on nothing in the project outside the common and utils packages; the existing import-direction test enforces the declared table. | [[c3]] |
| `k4` | contract | The memory server HTTP API is versioned. | [[c4]] |
| `k5` | contract | Entries are instructions or data points, short and normalized with at most 500 characters of text, one rule or fact each, keeping scope, negation and conditions; the original wording is not stored. | [[c7]] |
| `k6` | stakeholder | agent-pfc is a standalone Python system supporting Linux, macOS and Windows, with no dependency on Ollama. | [[c8]] |
| `k7` | convention | Requirements marked Proposed are not treated as settled in design. | [[c9]] |
| `k8` | stakeholder | Shared code goes in common and utils packages, organized into modules by subject. | [[c11]] |
| `k9` | contract | Every entry has a scope that reaches globally, to one project or to one module, and can also be personal. A global entry applies to all registered repositories for now. A module is any directory of a project, identified as project and relative path, and covers its subdirectories. The reach is project unless stated otherwise, the local model may refine it, and its reasoning is stored with the scope. | [[c12]] |
| `k10` | contract | A repository is registered with a path and an optional repository ID; the ID identifies the project when present and the path does otherwise. Removing a repository keeps its entries but deactivates them, and registering it again activates them; global entries learned there stay active. The same API serves insrc's daemon. | [[c13]] |
| `k11` | contract | A newer decision replaces the outdated entry of the same scope, and a rule already stored in the same scope is not stored again. Only an explicit move of a rule retires it in one scope and replaces it in another. | [[c16]] |
| `k12` | contract | A retired entry is not reactivated; it is moved to history and can be purged after a configured period, and purging is off by default. | [[c17]] |
| `k13` | contract | A query returns global entries, the project's entries and the entries of modules containing the paths the agent sends, with their parent directories, including personal ones. Results are ranked and configurable count and score thresholds choose those returned; memory does not decide which conflicting rule wins. | [[c18]] |

## 6. Stories

### 6.1 STORY-48baae126251975e-s1 — Define memory entries, their scope and shared failures

**User value:** `size: M`

Every module author works with one definition of what is remembered, how far each rule reaches, and one way of reporting failures.

**Extends:** [[c14]]

**Acceptance criteria:**

- **ac1:** Given an entry whose kind or scope is missing, when a module tries to create it, then it is rejected with a failure naming what is missing. _(operationalizes `k5`, `k9`)_
- **ac2:** Given a scope that lacks what its reach needs, names a project or module its reach does not allow, or has no reasoning, when a module tries to create it, then it is rejected with a failure naming what is wrong. _(operationalizes `k9`)_
- **ac3:** Given a module scope whose path is not a relative path within its project, when a module tries to create it, then it is rejected with a failure naming the path. _(operationalizes `k9`)_
- **ac4:** Given a personal scope with global, project or module reach, when it is held on an entry, then the entry keeps both its reach and the user it is personal to. _(operationalizes `k9`)_
- **ac5:** Given an active entry, when it is retired, with or without a replacement, then that same entry becomes retired, records when, remains available, is distinguishable from active ones and cannot be reactivated or retired again. _(operationalizes `k12`)_
- **ac6:** Given a rule with a negation and a condition, when it is held as an entry, then its text keeps both and the entry records the source it came from without the original wording. _(operationalizes `k5`)_
- **ac7:** Given an entry text longer than 500 characters, when a module tries to create the entry, then it is rejected with a failure naming the text. _(operationalizes `k5`)_
- **ac8:** Given a tagged name that does not match the entry text at its position, when a module tries to create the entry, then it is rejected with a failure naming the tagged names. _(operationalizes `k5`)_
- **ac9:** Given the shared domain definitions, when the import direction check runs, then they depend on nothing in the project outside the common and utils packages. _(operationalizes `k2`, `k3`, `k8`)_

### 6.2 STORY-48baae126251975e-s2 — Load settings, locate files and record activity

**User value:** `size: M`

An operator can configure agent-pfc and find its files and logs the same way in every process on every supported platform.

**Depends on:** `s1`

**Acceptance criteria:**

- **ac1:** Given any supported platform, when a process asks where its configuration, data, models or logs belong, then it receives the location appropriate to that platform. _(operationalizes `k6`)_
- **ac2:** Given a configuration naming the embedding and extraction models, when settings are loaded, then those choices are available to the modules that need them. _(operationalizes `k2`)_
- **ac3:** Given a configuration with an unknown or malformed setting, when settings are loaded, then loading fails with a message naming the setting and the file. _(operationalizes `k1`)_
- **ac4:** Given two different processes, when each records an event, then both records have the same shape and identify the process that wrote them. _(operationalizes `k1`)_
- **ac5:** Given a configuration that mentions neither session archiving nor purging, when settings are loaded, then session archiving is off and purging of retired entries is off. _(operationalizes `k12`)_
- **ac6:** Given a configuration setting a result count limit or a score threshold, when settings are loaded, then those limits are available to the modules that retrieve entries. _(operationalizes `k13`)_

### 6.3 STORY-48baae126251975e-s3 — Register repositories and identify what a session or query concerns

**User value:** `size: M`

A coding agent receives the knowledge that applies to the repository and directories it is working in, even after the repository is removed and registered again.

**Depends on:** `s1`

**Acceptance criteria:**

- **ac1:** Given a repository registered with an ID, then removed, when it is registered with the same ID from another path, then it is recognised as the same project and is active again. _(operationalizes `k10`)_
- **ac2:** Given a repository registered without an ID, then removed, when it is registered with the same path, then it is recognised as the same project and is active again. _(operationalizes `k10`)_
- **ac3:** Given a registered repository, when it is removed, then its project is marked inactive and what identifies it is kept. _(operationalizes `k10`)_
- **ac4:** Given a session and a query made from the same registered repository, when each is identified, then both resolve to the same project. _(operationalizes `k10`)_
- **ac5:** Given two unrelated repositories, when each is identified, then they resolve to different projects. _(operationalizes `k10`)_
- **ac6:** Given a location whose project cannot be determined, when it is identified, then the caller is told so and no entry is attributed to a guessed project. _(operationalizes `k10`)_
- **ac7:** Given a path inside a nested directory of a project, when the applicable modules are determined, then they are that directory's module and the modules of its parent directories, and no sibling or child directory. _(operationalizes `k9`, `k13`)_

### 6.4 STORY-48baae126251975e-s4 — Ask the memory server through one versioned contract

**User value:** `size: L`

Authors of the MCP adapter, daemon, worker and registration callers use the memory server in one agreed way, and the server author knows exactly what to answer.

**Depends on:** `s1`, `s2`, `s3`

**Acceptance criteria:**

- **ac1:** Given a request that matches the contract, when it is sent through the shared client, then the caller receives an answer of the defined form. _(operationalizes `k4`)_
- **ac2:** Given a client and a server on incompatible contract versions, when the client calls the server, then the caller is told the versions are incompatible and no change is made. _(operationalizes `k4`)_
- **ac3:** Given a memory server that is not running, when a module calls it, then the caller receives a distinct unreachable failure. _(operationalizes `k4`)_
- **ac4:** Given a repository to register or remove, when a caller, such as insrc's daemon, sends it through the contract, then the path and any repository ID are carried and the answer says what changed. _(operationalizes `k10`)_
- **ac5:** Given a query that names a project and no paths, when it is expressed in the contract, then it is accepted and asks only for global and project entries. _(operationalizes `k13`)_
- **ac6:** Given an update that the contract's checkpoint shows was already applied, when it is submitted again, then the answer says nothing changed. _(operationalizes `k4`, `k11`)_

### 6.5 STORY-48baae126251975e-s5 — Depend on models and storage through interfaces

**User value:** `size: M`

Authors of the model runtime and store can build and replace them without changing the modules that use them.

**Depends on:** `s1`

**Extends:** [[c5]]

**Acceptance criteria:**

- **ac1:** Given a module that needs embeddings, extraction or storage, when it is built, then it depends only on the shared interface and not on a specific runtime or store. _(operationalizes `k1`, `k3`)_
- **ac2:** Given vectors from two different embedding models, when they are presented together through the interfaces, then the difference is detectable so they are not mixed. _(operationalizes `k5`)_
- **ac3:** Given a new entry and stored entries of several scopes, when it is compared for duplicates or replacement through the interfaces, then only entries of the same scope can be reported as duplicated or replaced, unless the rule is explicitly moved. _(operationalizes `k11`)_
- **ac4:** Given the core packages, when the import direction check runs, then none of them depends on a module outside the core. _(operationalizes `k2`, `k3`)_

## 7. References

- **[[c1]]** `doc` `docs/REQUIREMENTS.md` — "Separation of concerns and modularity are the prime directive, in code and in package structure."
- **[[c2]]** `doc` `docs/REQUIREMENTS.md` — "The core is a set of packages with one responsibility each. It depends on no other module."
- **[[c3]]** `doc` `CLAUDE.md` — "Dependencies point one way. Domain models depend on nothing in the project outside `common` and `utils`; the CLI only wires parts together."
- **[[c4]]** `doc` `docs/REQUIREMENTS.md` — "The HTTP API is versioned."
- **[[c5]]** `code` `src/agent_pfc/embeddings/protocol.py:26`
- **[[c6]]** `doc` `docs/REQUIREMENTS.md` — "First targets: macOS on Apple silicon, Linux x64 and ARM64, Windows x64."
- **[[c7]]** `doc` `docs/REQUIREMENTS.md` — "Entries are short, normalized rules or facts, not verbose statements. An entry's text is at most 500 characters."
- **[[c8]]** `doc` `docs/REQUIREMENTS.md` — "Support Linux, macOS and Windows."
- **[[c9]]** `doc` `CLAUDE.md` — "Do not design against a requirement marked Proposed as if it were settled."
- **[[c10]]** `doc` `docs/REQUIREMENTS.md` — "An entry records its source (agent, session, session file, position and time) and the models that produced it."
- **[[c11]]** `doc` `docs/REQUIREMENTS.md` — "Shared code goes in `common` and `utils` packages, organized into modules by subject."
- **[[c12]]** `doc` `docs/REQUIREMENTS.md` — "Every entry has a scope: it reaches globally, to one project or to one module, and can also be personal to a user."
- **[[c13]]** `doc` `docs/REQUIREMENTS.md` — "Registration takes a path and an optional repo ID. The repo ID identifies the project when present, and the path does otherwise."
- **[[c14]]** `code` `src/agent_pfc/core/common/entries.py:88`
- **[[c15]]** `doc` `docs/REQUIREMENTS.md` — "How is a user identified, for personal entries?"
- **[[c16]]** `doc` `docs/REQUIREMENTS.md` — "A newer decision replaces the outdated entry of the same scope."
- **[[c17]]** `doc` `docs/REQUIREMENTS.md` — "A retired entry is moved to history, without its embedding or keyword index. It can be purged after a configured period; purging is off by default."
- **[[c18]]** `doc` `docs/REQUIREMENTS.md` — "Memory retrieves by context and does not decide which of two conflicting rules wins. The consumer decides."

## 8. Open questions

- How is a user identified, for personal entries?
- What are the default result count limit and score threshold?

## Resolved questions

- `qcfcaf1c8` — How is a user identified, for personal entries?
  - **resolved**: The caller passes the user as an input to the memory server API; agent-pfc treats it as a given identifier and does not derive it. insrc already derives the user from the operating system or git and passes it. — Project owner's decision on 2026-11-29: the caller already knows the user. _(2026-11-29T10:01:13.541Z)_
- `qdafc13c1` — What are the default result count limit and score threshold?
  - **resolved**: Default to at most 20 results with the score threshold off. Both are configurable. — Project owner's decision on 2026-11-29: missing a relevant entry is worse than returning an extra one. _(2026-11-29T10:02:47.717Z)_

## Citations

- **[[c1]]** `doc` `docs/REQUIREMENTS.md` — "Separation of concerns and modularity are the prime directive, in code and in package structure."
- **[[c2]]** `doc` `docs/REQUIREMENTS.md` — "The core is a set of packages with one responsibility each. It depends on no other module."
- **[[c3]]** `doc` `CLAUDE.md` — "Dependencies point one way. Domain models depend on nothing in the project outside `common` and `utils`; the CLI only wires parts together."
- **[[c4]]** `doc` `docs/REQUIREMENTS.md` — "The HTTP API is versioned."
- **[[c5]]** `code` `src/agent_pfc/embeddings/protocol.py:26`
- **[[c6]]** `doc` `docs/REQUIREMENTS.md` — "First targets: macOS on Apple silicon, Linux x64 and ARM64, Windows x64."
- **[[c7]]** `doc` `docs/REQUIREMENTS.md` — "Entries are short, normalized rules or facts, not verbose statements. An entry's text is at most 500 characters."
- **[[c8]]** `doc` `docs/REQUIREMENTS.md` — "Support Linux, macOS and Windows."
- **[[c9]]** `doc` `CLAUDE.md` — "Do not design against a requirement marked Proposed as if it were settled."
- **[[c10]]** `doc` `docs/REQUIREMENTS.md` — "An entry records its source (agent, session, session file, position and time) and the models that produced it."
- **[[c11]]** `doc` `docs/REQUIREMENTS.md` — "Shared code goes in `common` and `utils` packages, organized into modules by subject."
- **[[c12]]** `doc` `docs/REQUIREMENTS.md` — "Every entry has a scope: it reaches globally, to one project or to one module, and can also be personal to a user."
- **[[c13]]** `doc` `docs/REQUIREMENTS.md` — "Registration takes a path and an optional repo ID. The repo ID identifies the project when present, and the path does otherwise."
- **[[c14]]** `code` `src/agent_pfc/core/common/entries.py:88`
- **[[c15]]** `doc` `docs/REQUIREMENTS.md` — "How is a user identified, for personal entries?"
- **[[c16]]** `doc` `docs/REQUIREMENTS.md` — "A newer decision replaces the outdated entry of the same scope."
- **[[c17]]** `doc` `docs/REQUIREMENTS.md` — "A retired entry is moved to history, without its embedding or keyword index. It can be purged after a configured period; purging is off by default."
- **[[c18]]** `doc` `docs/REQUIREMENTS.md` — "Memory retrieves by context and does not decide which of two conflicting rules wins. The consumer decides."
