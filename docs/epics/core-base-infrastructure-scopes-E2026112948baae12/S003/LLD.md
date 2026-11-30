<!-- insrc:artifact LLD-48baae126251975e-s3 -->

# LLD: STORY-48baae126251975e-s3 — Register repositories and identify what a session or query concerns

## Summary

**Epic:** `core-base-infrastructure-scopes`
**HLD base run:** `wf-1795946575257-si57if`
**HLD effective hash:** `9ecf02720d0f...`
**Tracker:** [subhagho/agent-pfc#6](https://github.com/subhagho/agent-pfc/issues/6)

This Story adds the rules that decide which project a registration or a folder belongs to, which modules apply to a set of paths, and how remove and overwrite change projects. The rules read and write nothing; one separate module turns a path into its canonical form, with links resolved and each name spelled as it is stored on disk. Overwrite moves a folder to another ID's project and says which project's memory must be deleted.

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

## 1. Epic impact analysis

**Stories covered:** `s1`, `s2`

s1: s3 consumes Registration, Project, ProjectId, Eligibility, the unknown_project failure kind and the definition checks, and changes none of them. Constraints s3 must keep: a Registration path is only checked to be absolute and is neither resolved nor normalized, so making it canonical is s3's; a Project is immutable, needs at least one registration (an inactive one keeps its last), so removal builds a new value and cannot empty the tuple; Eligibility does not add parent directories, s3's rules do. A module path must pass require_relative_path, which refuses an empty path, a backslash and a leading drive letter, so the project root is not a module path (the location of the root needs its own representation) and a POSIX directory name holding a backslash or starting like a drive cannot be a module. The approved bug fix makes registration text refuse NUL and non-UTF-8 text. s2: s3 uses no settings, location or activity contract; core.identity may import only core.common and core.utils, so it can neither read settings nor record activity. s2's strict home folder check is its own and is not a shared path rule. Tasks t3 to t5 in s2's records are withdrawn history. The whole suite of both stories must keep passing, including the import table and no-cycle test.

**Sources:**
- .insrc/artifacts/BUILD-48baae126251975e-s1.json
- docs/epics/core-base-infrastructure-scopes-E2026112948baae12/S001/LLD.md
- docs/epics/core-base-infrastructure-scopes-E2026112948baae12/S001/TESTS.md
- .insrc/artifacts/BUILD-48baae126251975e-s2.json
- docs/epics/core-base-infrastructure-scopes-E2026112948baae12/S002/TESTS.md
- docs/epics/core-base-infrastructure-scopes-E2026112948baae12/HLD.md
- src/agent_pfc/core/common/projects.py
- src/agent_pfc/core/utils/validation.py
- tests/test_architecture.py

## 2. HLD context

> See **HLD-48baae126251975e** § 2. Framework summary

**Rollout phase:** Phase B: base infrastructure, identity and interfaces
**Owns:** `sc6` (Project identity rules)
**Consumes:** `sc1` (Memory definitions, scope, checkpoints and failures), `sc11` (Project and eligibility definitions), `sc2` (Core layout and import table), `sc10` (Definition checks)

**Adjacent scope (owned by other stories — do NOT implement here):**
- `s1`: How entries, scopes, named entities and projects are checked and represented in Python; the entries, projects, checkpoints and failures modules of core/common; the validation module of core/utils; changing the existing entry definitions to carry a scope; making failures copyable; and the import-direction test for nested packages and module cycles. — owns `sc1`, `sc11`, `sc2`, `sc10`
- `s2`: Per-platform location rules, the configuration file format and its validation, including the compaction interval default, and how activity is written and rotated. Session archiving itself belongs to a later module. — owns `sc3`, `sc4`, `sc5`
- `s4`: Wire encoding, endpoint layout, version compatibility rule, time limits, the HTTP library, how failures map to shared kinds, and what a query naming an inactive project receives, given that the project's entries are never returned. — owns `sc7`
- `s5`: The move of the embedding protocol into core/common, of its checks into core/utils and of its cache into core/cache/embedding, and the exact method signatures of the interfaces. The local model's instructions belong to the parser design and the calling agent's steering to the MCP adapter design. The loose matching technique, the ranking, the meaning of a score, how projects and history are laid out and how compaction works are left to the store design, and starting compaction on schedule to the memory server design. — owns `sc8`, `sc9`

## 3. Contract details

**Surface level:** internal-shared

### 3.1 `register`

```typescript
register(known: Sequence[Project], registration: Registration, new_id: ProjectId) -> Registered
```

**Parameters:**
- `known: Sequence[Project]` — Every registered project, active and inactive.
- `registration: Registration` — The canonical folder and optional repo ID.
- `new_id: ProjectId` — Used only when a project is created.

**Returns:** `Registered` — The resulting project and the outcome created, reactivated, updated or unchanged. A caller saves the project unless the outcome is unchanged.

**Errors:**
- `Failure invalid_input` when An active project holds the folder and the registration's ID differs from the one held there, or the folder is held by path alone and another project uses the ID. The message says to overwrite, or to remove the folder and register again.
- `Failure invalid_input` when A registration without an ID matches several inactive projects and not exactly one of them is registered by path alone; the message asks for a repo ID.
- `Failure invalid_input` when A project must be created and new_id already belongs to a known project.

**Preconditions:**
- registration.path and every known registration path are canonical.
- In known, a repo ID belongs to at most one project, a folder is held by at most one active project, a project's registrations either all carry one same ID or are a single one without an ID, and an inactive project holds one registration.

**Postconditions:**
- Folder held by an active project: unchanged when the registration has no ID or the ID held there; updated, attaching the ID, when it is held by path alone and no project uses the ID.
- Folder held by no active project, with an ID some project uses: an active project gains the folder (updated); an inactive one is reactivated holding only this registration.
- Folder held by no active project, with an unused ID: an inactive project holding the folder by path alone is reactivated with the ID; otherwise a project is created.
- Folder held by no active project, without an ID: the one inactive project holding it by path alone, or else the one inactive project holding it, is reactivated and keeps the registration it held, ID included; with none, a project is created.
- The preconditions on known still hold for the result.
- No argument is changed.

### 3.2 `overwrite`

```typescript
overwrite(known: Sequence[Project], registration: Registration, new_id: ProjectId) -> Overwritten
```

**Parameters:**
- `known: Sequence[Project]` — Every registered project, active and inactive.
- `registration: Registration` — The canonical folder and the repo ID it is to belong to.
- `new_id: ProjectId` — Used only when a project is created.

**Returns:** `Overwritten` — The receiving project, the outcome, the losing project if it keeps other folders, and the ID of a losing project that must be deleted with its project, module and personal entries.

**Errors:**
- `Failure invalid_input` when The registration has no repo ID.
- `Failure invalid_input` when A project must be created and new_id already belongs to a known project.

**Preconditions:**
- The preconditions of register.

**Postconditions:**
- Where register would not refuse, the result is register's, with earlier and deleted both none; repeating a completed overwrite is unchanged.
- Otherwise the folder goes to the project using the ID, reactivated if inactive, or to a new project.
- A losing project with other folders is returned as earlier without this one and nothing is deleted.
- A losing project that held only this folder is named in deleted and is not returned as a project.
- No argument is changed and nothing is deleted by the function itself.

### 3.3 `remove`

```typescript
remove(known: Sequence[Project], registration: Registration) -> Removed
```

**Parameters:**
- `known: Sequence[Project]` — Every registered project, active and inactive.
- `registration: Registration` — The canonical folder to remove; a repo ID, if given, must be the one held there.

**Returns:** `Removed` — The changed project with outcome removed, or no project with outcome unchanged when no active project holds the folder.

**Errors:**
- `Failure invalid_input` when The folder is held by an active project and the registration states an ID other than the one held there.

**Preconditions:**
- The preconditions of register.

**Postconditions:**
- A project with other folders loses only this one and stays active.
- A project losing its last folder becomes inactive and keeps that registration.
- Nothing is deleted.

### 3.4 `locate`

```typescript
locate(known: Sequence[Project], location: str) -> Located
```

**Parameters:**
- `known: Sequence[Project]` — Every registered project, active and inactive.
- `location: str` — A canonical absolute path of a session history or query.

**Returns:** `Located` — The project and the path relative to the registered folder, joined by '/', empty for the folder itself.

**Errors:**
- `Failure unknown_project` when No registered folder contains the location, or the longest one that does is held only by inactive projects.
- `Failure invalid_input` when location is blank, not absolute, or holds a '..' part.

**Preconditions:**
- location and registered paths are canonical.
- The preconditions on known of register.

**Postconditions:**
- Containment is by whole path parts, using the running platform's path comparison.
- Among registered folders containing the location the longest decides, and its active holder is returned.
- A folder removed from a project that keeps other folders is no longer registered, so the next containing folder decides.

### 3.5 `modulesContaining`

```typescript
modules_containing(relative_paths: Sequence[str]) -> tuple[str, ...]
```

**Parameters:**
- `relative_paths: Sequence[str]` — Paths relative to one project's folder, joined by '/'; empty means the folder itself.

**Returns:** `tuple[str, ...]` — The module paths that apply: for each path its parent directories and the path itself, shallowest first, without repeats.

**Errors:**
- `Failure invalid_input` when A path has an empty, '.' or '..' part, which includes a leading or trailing '/'.

**Preconditions:**
- Paths come from locate or follow the same form.

**Postconditions:**
- The project root is never listed, and no sibling or child directory is.
- The path itself is listed because it may be a directory; for a file it matches no module entry.
- A prefix that cannot be a module path (a backslash, or a drive-like start) is left out, as are the deeper prefixes containing it, and the other paths are unaffected.
- Every listed path passes require_relative_path.

## 4. Data model changes

### 4.1 `core/common/identity result definitions` — new

A new module src/agent_pfc/core/common/identity.py defines RegisterOutcome (created, reactivated, updated, unchanged), RemoveOutcome (removed, unchanged), and the frozen values Registered(project, outcome), Overwritten(project, outcome, earlier, deleted), Removed(project, outcome) and Located(project, relative_path). They are in core/common so the client may use them without importing core.identity. updated is the outcome AMD-48baae126251975e-2 added to sc6.

**Call sites:**
- `src/agent_pfc/core/common/projects.py`
- `src/agent_pfc/core/common/entries.py`

### 4.2 `core/identity canonical path function` — new

src/agent_pfc/core/identity/paths.py, the only module of the package that reads the file system: canonical_path(path: str) -> str. It refuses a relative or unusable path with invalid_input, resolves links and '..', then spells each existing part as its parent directory stores it, matching the entry by file identity and preferring an exact name, so a case-sensitive volume is unaffected. A part that does not exist, or whose parent cannot be listed, and all parts after a missing one keep the spelling given. A Windows drive letter is upper case. The result need not exist. A resolved name that fails require_text is invalid_input. Callers apply it before register, overwrite, remove and locate; it checks neither that a registered folder exists nor system directories, which belong to the proposed requirement P4.

**Call sites:**
- `src/agent_pfc/core/utils/validation.py`

### 4.3 `Project` — invariant-change

The definition is unchanged; today it requires only a non-empty tuple of registrations, which still holds. The identity rules keep these further invariants: a repo ID belongs to at most one project; a folder is held by at most one active project; a project's registrations all carry the same ID or are one registration without an ID; a project made inactive holds exactly the last folder removed.

**Call sites:**
- `src/agent_pfc/core/common/projects.py`
- `tests/test_projects.py`

## 5. Interaction with shared contracts

| Contract | Role | How |
| :--- | :--- | :--- |
| `sc6` | implements | core/identity/rules.py implements register, overwrite, remove and locate, and core/identity/modules.py implements modules_containing, all without input or output. Result values carry what the sketch returns inline, and an empty relative_path means the project folder itself. One difference from the sketch: modules_containing lists each given path itself as well as the directories containing it, so a directory sent as a path gets its own module. |
| `sc1` | consumes | Uses ProjectId and raises Failure with kinds invalid_input and unknown_project; no conflict kind is added. |
| `sc11` | consumes | Reads Registration and Project and builds new Project values; neither definition changes. Eligibility is built by a later caller from locate and modules_containing. |
| `sc2` | consumes | core/identity imports only core.common and core.utils, which the import table already allows. |
| `sc10` | consumes | Uses require_text for locations and require_relative_path to decide which prefixes can be module paths. |

## 6. Error paths

**Error cases**

- **A folder held by an active project is registered with a repo ID that points elsewhere: a different ID from the one held there, or an ID another project uses for a folder held by path alone.** (recoverable)
  - Detection: register finds the active holder of the folder, compares the ID held there with the stated one and, when none is held, looks for a project already using the stated ID.
  - Response: Failure invalid_input saying the folder belongs to another registration and to use overwrite, or to remove the folder and register again. The message repeats no path or ID and nothing changes.
  - User impact: The registration is refused until the user chooses how to resolve it; no memory moves or is lost.
- **A registration without an ID names a folder that several inactive projects held, and not exactly one of them by path alone.** (recoverable)
  - Detection: register finds no active holder, then counts the inactive holders and those among them whose registration has no ID.
  - Response: Failure invalid_input asking for the repo ID of the project meant.
  - User impact: The user registers again with an ID; no project is chosen by guess.
- **A project has to be created but the new ID given for it is already in use.** (recoverable)
  - Detection: register and overwrite compare new_id with the ID of every known project, only on the branch that creates.
  - Response: Failure invalid_input naming new_id.
  - User impact: The request fails; the caller's ID assignment is at fault and nothing changes.
- **overwrite is called without a repo ID.** (recoverable)
  - Detection: overwrite checks that registration.repo_id is present before anything else.
  - Response: Failure invalid_input naming repo_id.
  - User impact: The user states which ID the folder should belong to.
- **remove states a repo ID other than the one held for the folder, including any ID for a folder held by path alone.** (recoverable)
  - Detection: remove finds the active holder of the folder and compares the stated ID with the one held there.
  - Response: Failure invalid_input saying the folder is held under a different registration and to remove it with that ID or with none.
  - User impact: The folder stays registered until the request matches it.
- **A location is in no registered folder, or the longest registered folder containing it belongs only to inactive projects.** (recoverable)
  - Detection: locate collects every registration containing the location, takes those with the most path parts and looks for an active project among their holders.
  - Response: Failure unknown_project.
  - User impact: The session or query is reported as unknown and nothing is attributed to an outer or other project.
- **A relative, blank or unusable path is given to canonical_path or locate, or a location holding '..' to locate.** (recoverable)
  - Detection: The text check and an absolute-path test run first; locate also looks for a '..' part.
  - Response: Failure invalid_input naming the argument.
  - User impact: The caller sends a full path.
- **The resolved form of a path is not usable text, such as a name on disk that UTF-8 cannot encode.** (recoverable)
  - Detection: canonical_path applies require_text to the result before returning it.
  - Response: Failure invalid_input.
  - User impact: That folder cannot be registered or located until renamed.
- **The file system refuses a read while a path is made canonical: a parent cannot be listed, or an entry vanishes or cannot be examined.** (recoverable)
  - Detection: canonical_path catches the operating system error from examining a part or listing its parent.
  - Response: The affected part and, when it cannot be examined at all, the parts after it keep the spelling given; no failure is raised.
  - User impact: On a case-insensitive volume a differently cased path under such a folder may be reported unknown rather than matched.
- **A relative path with an empty, '.' or '..' part is given to modules_containing.** (recoverable)
  - Detection: It splits each non-empty path on '/' and tests the parts before building any prefix.
  - Response: Failure invalid_input naming relative_paths.
  - User impact: The caller sends a path in the form locate returns.

**Edge cases**

| Input | Expected |
| :--- | :--- |
| The same registration is sent twice. | The second result is unchanged and nothing needs saving. |
| A folder registered with an ID is registered again without one while active. | Unchanged; the ID stays. |
| A folder registered with an ID is removed and then registered without one. | Its project is reactivated and keeps the ID. |
| A folder registered by path alone is registered with an ID no project uses. | The same project, outcome updated when active or reactivated when inactive, now holding the ID. |
| A folder whose project is inactive under one ID is registered with a new ID. | A new project; the inactive one and its entries are untouched. |
| A folder inactive under a path-only project is registered with an ID another project uses. | The folder joins the project using the ID; the path-only project stays inactive. |
| A project removed under one folder is registered with its ID from another folder. | Reactivated holding only the new folder; the old folder is no longer registered. |
| One of two folders of a project is removed and lies inside another registered folder. | Its locations now belong to the outer project, because the folder is no longer registered. |
| The only folder of a project nested inside another is removed. | Locations in it are unknown_project; the rest of the outer folder still resolves. |
| An inner folder is active and the outer one inactive. | Locations in the inner folder resolve to the inner project and others are unknown. |
| overwrite takes the only folder of a project, including a project registered by path alone. | That project is named in deleted and is not returned. |
| overwrite takes one of several folders of a project. | The project is returned as earlier, still active, and deleted is none. |
| remove names a folder no active project holds. | Outcome unchanged with no project, whatever ID is stated. |
| A location whose name starts like a registered folder's name but is a sibling, such as app-old beside app. | Not contained, because containment is by whole path parts. |
| The location is the registered folder itself. | relative_path is empty and modules_containing lists nothing for it. |
| A path 'a/b/c.py'. | Modules 'a', 'a/b', 'a/b/c.py'; the last matches no module entry. |
| Two paths sharing parents. | Each module is listed once, in order of first appearance. |
| A directory whose name holds a backslash, or a top-level name starting like a drive. | It and everything beneath it is not listed as a module; its parents are. |
| A session history naming a folder that no longer exists. | canonical_path resolves the existing part and keeps the rest as written, and locate still applies. |
| A different case or a link spelling of a registered folder on a case-insensitive volume. | The same canonical path, so the same project. |
| Two folders differing only in case on a case-sensitive volume. | Two different canonical paths and two projects. |
| A path reaching '..' after a link. | The link is resolved first, then '..' applies to its target. |

## 7. Test strategy

**Test framework:** `pytest`

**Test levels**

- **unit** — Prove the identity rules and the module rule over values only, without touching the file system.
  - Subjects: `tests/test_identity_rules.py: every register branch and refusal, including unchanged, updated, reactivated and created, the choice among inactive holders, and a reused new_id`, `tests/test_identity_rules.py: overwrite with a refused and a not refused registration, losing one of several folders and the last one, and repetition`, `tests/test_identity_rules.py: remove of one of several folders, of the last one, of an unheld folder and with a differing ID`, `tests/test_identity_rules.py: locate with nested, inactive, forgotten and sibling-named folders and bad locations`, `tests/test_identity_rules.py: the invariants on known projects hold after each step of a sequence mixing register, overwrite and remove, and arguments are unchanged`, `tests/test_identity_modules.py: parents and the path itself, repeats, the empty path, unrepresentable names and malformed paths`, `tests/test_identity_definitions.py: the result values of core/common/identity`
  - Fixtures: `Builders for Registration and Project values with absolute paths valid on the running platform`
- **integration** — Prove canonical_path against a real file system and that it joins with the rules.
  - Subjects: `tests/test_identity_paths.py: links, '..' after a link, trailing separators, missing parts, relative and unusable input`, `tests/test_identity_paths.py: a differently cased spelling returns the stored names where the volume ignores case, and stays distinct where it does not`, `tests/test_identity_paths.py: a parent that cannot be listed or examined keeps the spelling given`, `tests/test_identity_paths.py: a session path and a query path spelled differently locate the same project`
  - Fixtures: `Temporary folder trees with links`, `A check of whether the temporary volume ignores case, to skip the case that does not apply`, `Replaced operating system calls that raise, for refusals`
- **contract** — Keep the package boundaries: core/identity imports only core.common and core.utils, the rules and module files import no file system access, and the existing suite passes.
  - Subjects: `tests/test_architecture.py: the import table and no-cycle test with core.identity present`, `tests/test_architecture.py: only the paths module of core/identity imports os`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_identity_rules.py: a removed ID registered from another path is reactivated as the same project` |
| `ac2` | `tests/test_identity_rules.py: a removed path-only repository registered again is reactivated as the same project` |
| `ac3` | `tests/test_identity_rules.py: removing the last folder marks the project inactive and keeps its registration` |
| `ac4` | `tests/test_identity_paths.py: a session path and a query path spelled differently locate the same project`, `tests/test_identity_rules.py: two locations in one registered folder locate the same project` |
| `ac5` | `tests/test_identity_rules.py: two unrelated repositories become and locate as different projects` |
| `ac6` | `tests/test_identity_rules.py: a location in no registered folder is unknown`, `tests/test_identity_rules.py: a removed inner folder is unknown and does not fall to the outer project` |
| `ac7` | `tests/test_identity_modules.py: a nested path lists its directory and parents and no sibling or child` |

## 8. Alternatives considered

### 8.1 a1: Pure rule functions beside a separate path module — **CHOSEN**

core/identity holds pure functions over tuples of projects, and one other module that makes paths canonical using the filesystem.

A rules module in core/identity offers register, remove, overwrite, locate and modules_containing as functions that take the known projects and return new values with an outcome, changing nothing. A second module makes a path canonical (absolute, links resolved, names as stored on disk) and is the only code in the package that touches the filesystem; callers apply it before calling the rules. Result definitions live in core/common. A conflicting registration raises a Failure; overwrite returns the project that receives the path, what became of the earlier one and which project's entries must be deleted, so the store does the deleting.

### 8.2 a2: Registry object holding the projects

A registry class is built from the known projects, applies each change to itself and answers lookups.

core/identity offers a registry class constructed with the known projects. Its register, remove and overwrite methods change its own collection and return outcomes; locate and modules_containing read it, with indexes by path and repository ID. The server loads it from the store and writes back what changed.

**Rejected because:** Meets the criteria but holds a second registry that can disagree with the store and leaves the shape of sc6.

### 8.3 a3: Text-only canonical paths

The pure rule functions of the first shape, with paths normalized as text only and no filesystem access at all.

core/identity is a single pure module. Paths are made canonical by removing repeated separators and '.' and '..' parts as text, folding letter case on Windows. Symbolic links are not resolved. The rules are otherwise as in the first shape.

**Rejected because:** Smallest, but a folder reached through a link is treated as a different location.

## 9. References

- **[[c1]]** `prior-artifact` `docs/epics/core-base-infrastructure-scopes-E2026112948baae12/HLD.md`
- **[[c2]]** `analyze-bundle` `s1 bundle: shared definitions and checks the project identity rules consume`
- **[[c3]]** `analyze-bundle` `s1 bundle: existing identity, path and test support`
- **[[c4]]** `stakeholder` `Project owner's decisions recorded as requirements P5 to P8 and the letter-case choice`
- **[[c5]]** `doc` `docs/REQUIREMENTS.md`
- **[[c6]]** `step-output` `s2 alternatives and s3 judgment`
- **[[c7]]** `step-output` `s4 contract detail, s5 error paths and s6 test strategy`
- **[[c8]]** `code` `src/agent_pfc/core/common/projects.py`
- **[[c9]]** `code` `src/agent_pfc/core/utils/validation.py`

## Citations

- **[[c1]]** `prior-artifact` `docs/epics/core-base-infrastructure-scopes-E2026112948baae12/HLD.md`
- **[[c2]]** `analyze-bundle` `s1 bundle: shared definitions and checks the project identity rules consume`
- **[[c3]]** `analyze-bundle` `s1 bundle: existing identity, path and test support`
- **[[c4]]** `stakeholder` `Project owner's decisions recorded as requirements P5 to P8 and the letter-case choice`
- **[[c5]]** `doc` `docs/REQUIREMENTS.md`
- **[[c6]]** `step-output` `s2 alternatives and s3 judgment`
- **[[c7]]** `step-output` `s4 contract detail, s5 error paths and s6 test strategy`
- **[[c8]]** `code` `src/agent_pfc/core/common/projects.py`
- **[[c9]]** `code` `src/agent_pfc/core/utils/validation.py`
