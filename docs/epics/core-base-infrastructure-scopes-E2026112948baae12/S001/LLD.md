<!-- insrc:artifact LLD-48baae126251975e-s1 -->

# LLD: STORY-48baae126251975e-s1 — Define memory entries, their scope and shared failures

## Summary

**Epic:** `core-base-infrastructure-scopes`
**HLD base run:** `wf-1795946575257-si57if`
**HLD effective hash:** `f82108d6a0fa...`

This story gives every module the definitions of what is remembered and how far it reaches. Each entry now carries a scope with the reasoning behind it, and new project and eligibility definitions say which scopes apply to a piece of work. It builds on the existing failure type, checks, entries and checkpoints.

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

**Does not apply**: This is the Epic's first Story and no Story of this Epic has an approved build.

## 2. HLD context

> See **HLD-48baae126251975e** § 2. Framework summary

**Rollout phase:** Phase A: definitions and layout
**Owns:** `sc1` (Memory definitions, scope, checkpoints and failures), `sc11` (Project and eligibility definitions), `sc2` (Core layout and import table), `sc10` (Definition checks)

**Adjacent scope (owned by other stories — do NOT implement here):**
- `s2`: Per-platform location rules, the configuration file format and its validation, including the compaction interval default, and how activity is written and rotated. Session archiving itself belongs to a later module. — owns `sc3`, `sc4`, `sc5`
- `s3`: How paths are made canonical on each platform, which project contains a location when registered paths are nested, what removing one of several registrations of a project does, and what registering an ID for a path already registered without one does. The last three touch requirements that are still proposed and are put to the project owner in this design. — owns `sc6`
- `s4`: Wire encoding, endpoint layout, version compatibility rule, time limits, the HTTP library, how failures map to shared kinds, and what a query naming an inactive project receives, given that the project's entries are never returned. — owns `sc7`
- `s5`: The move of the embedding protocol into core/common, of its checks into core/utils and of its cache into core/cache/embedding, and the exact method signatures of the interfaces. The local model's instructions belong to the parser design and the calling agent's steering to the MCP adapter design. The loose matching technique, the ranking, the meaning of a score, how projects and history are laid out and how compaction works are left to the store design, and starting compaction on schedule to the memory server design. — owns `sc8`, `sc9`

## 3. Contract details

**Surface level:** internal-shared

### 3.1 `Failure`

```typescript
class Failure(Exception): __init__(self, kind: FailureKind, message: str); kind: FailureKind; message: str; __reduce__(self)  # copyable and picklable
```

**Parameters:**
- `kind: FailureKind` — Lets a caller tell failures apart; the seven kinds are unchanged.
- `message: str` — What went wrong, in words a user can act on.

**Returns:** `Failure` — The one exception modules raise for shared failures.

**Errors:**
- `TypeError` when kind is not a FailureKind; a programming error.
- `ValueError` when message is blank; a programming error.

**Postconditions:**
- str(failure) equals the message.
- A shallow copy, a deep copy and a pickle round trip each give a Failure with the same kind, message, text and added attributes.

### 3.2 `requireRelativePath`

```typescript
require_relative_path(field: str, value: object) -> str
```

**Parameters:**
- `field: str` — Name used in the failure message.
- `value: object` — A path inside a project.

**Returns:** `str` — The accepted path, unchanged.

**Errors:**
- `Failure(invalid_input)` when Not a string, or blank; starts with '/'; contains a backslash or a NUL character; starts with a drive letter and a colon; or has an empty, '.' or '..' part, which includes a trailing '/'.

**Postconditions:**
- Nothing is read from disk and no value is normalized.
- The failure message names the field and never repeats the value.
- The existing three checks are unchanged.

### 3.3 `ScopeKey`

```typescript
class Reach(StrEnum): GLOBAL = 'global', PROJECT = 'project', MODULE = 'module'
@dataclass(frozen=True, kw_only=True) class ScopeKey: reach: Reach; project: ProjectId | None = None; module_path: str | None = None; user: str | None = None
```

**Parameters:**
- `reach: Reach` — How far the rule reaches.
- `project: ProjectId | None` _(optional)_ — Required for project and module reach, absent for global.
- `module_path: str | None` _(optional)_ — Required for module reach, absent otherwise.
- `user: str | None` _(optional)_ — Present when the rule is personal.

**Returns:** `ScopeKey` — A hashable value identifying a scope.

**Errors:**
- `Failure(invalid_input)` when reach is not a Reach; project or module_path is missing where the reach needs it or present where it does not allow it; project is not a ProjectId; module_path fails require_relative_path; user is given and fails require_text. The message starts with the field name.

**Postconditions:**
- Two keys are equal exactly when reach, project, module path and user are all equal.
- Module paths are compared as written, so letter case matters.

### 3.4 `Scope`

```typescript
@dataclass(frozen=True, kw_only=True) class Scope: key: ScopeKey; reason: str
```

**Parameters:**
- `key: ScopeKey` — Which scope.
- `reason: str` — Why this scope was chosen.

**Returns:** `Scope` — A scope with its reasoning.

**Errors:**
- `Failure(invalid_input)` when key is not a ScopeKey, or reason fails require_text.

**Postconditions:**
- No length limit is placed on the reason.
- Whether two entries share a scope is decided by comparing keys, not scopes.

### 3.5 `Retirement`

```typescript
@dataclass(frozen=True, kw_only=True) class Retirement: entry_id: str; retired_at: str; replaced_by: str | None = None
```

**Parameters:**
- `entry_id: str` — The entry to retire.
- `retired_at: str` — When, as ISO 8601 with a UTC offset.
- `replaced_by: str | None` _(optional)_ — The entry that replaced it.

**Returns:** `Retirement` — A request to retire one entry.

**Errors:**
- `Failure(invalid_input)` when entry_id fails require_text, retired_at fails require_offset_time, or replaced_by is blank or equals entry_id.

**Postconditions:**
- It checks its own values only; whether the entry exists is the store's concern.

### 3.6 `Entry`

```typescript
@dataclass(frozen=True, kw_only=True) class Entry: id: str; scope: Scope; kind: EntryKind; text: str; entities: tuple[NamedEntity, ...]; sources: tuple[Source, ...]; provenance: Provenance; status: EntryStatus; retired_at: str | None = None; replaced_by: str | None = None; retire(self, retired_at: str, replaced_by: str | None = None) -> None  # compares by value, not hashable
```

**Parameters:**
- `scope: Scope` — How far the entry reaches and why; replaces the project field.
- `text: str` — Normalized rule or fact, at most 500 characters counted as Python string positions.
- `retired_at: str | None` _(optional)_ — Required when retired and absent when active.
- `replaced_by: str | None` _(optional)_ — The entry that replaced a retired one.

**Returns:** `Entry` — A checked entry that only retire can change.

**Errors:**
- `Failure(invalid_input)` when kind or scope is empty, reported before anything else; scope is not a Scope; every other check of the existing entry is unchanged.

**Postconditions:**
- retire behaves as it does now and never changes the scope.
- An entry holds no project identifier outside its scope key.

### 3.7 `Registration`

```typescript
@dataclass(frozen=True, kw_only=True) class Registration: path: str; repo_id: str | None = None
```

**Parameters:**
- `path: str` — Absolute path of the repository on the running platform.
- `repo_id: str | None` _(optional)_ — Opaque identifier from the caller.

**Returns:** `Registration` — What a caller registers.

**Errors:**
- `Failure(invalid_input)` when path fails require_text or is not absolute; repo_id is given and fails require_text.

**Postconditions:**
- The path is not resolved, normalized or looked up on disk; making it canonical is s3's.

### 3.8 `Project`

```typescript
@dataclass(frozen=True, kw_only=True) class Project: id: ProjectId; registrations: tuple[Registration, ...]; active: bool
```

**Parameters:**
- `id: ProjectId` — Assigned at first registration.
- `registrations: tuple[Registration, ...]` — Registrations held; an inactive project keeps its last ones.
- `active: bool` — False after removal.

**Returns:** `Project` — A registered repository.

**Errors:**
- `Failure(invalid_input)` when id is not a ProjectId; registrations is not a tuple of Registration or is empty; active is not a bool.

**Postconditions:**
- It cannot be changed; registration and removal produce new values by s3's rules.

### 3.9 `Eligibility`

```typescript
@dataclass(frozen=True, kw_only=True) class Eligibility: project: ProjectId; modules: tuple[str, ...]; user: str | None = None; includes(self, key: ScopeKey) -> bool
```

**Parameters:**
- `project: ProjectId` — The project the work belongs to.
- `modules: tuple[str, ...]` — Module paths that apply, already including parents; may be empty.
- `user: str | None` _(optional)_ — Whose personal entries apply.

**Returns:** `Eligibility` — Which scopes apply to a piece of work.

**Errors:**
- `Failure(invalid_input)` when project is not a ProjectId, modules is not a tuple, a module fails require_relative_path, or user is given and fails require_text.

**Preconditions:**
- includes is given a ScopeKey.

**Postconditions:**
- includes is false for a key whose user is present and differs from this user, including when this user is absent.
- Otherwise it is true for a global key, a project key of this project, and a module key of this project whose path equals a listed module.
- includes does not add parent directories; s3's rules do.

## 4. Data model changes

### 4.1 `agent_pfc.core.common.entries` — field-modify

Gains Reach, ScopeKey, Scope and Retirement beside ProjectId. Entry.project is replaced by Entry.scope. Ownership: an entry has exactly one scope, a scope exactly one key, and a key refers to at most one project by identifier. Entry.retire and Retirement share one check of the time and replacement. Source, Provenance, NamedEntity, EntryKind, EntryStatus and the 500-character limit are unchanged. Nothing outside the core uses these definitions, so no compatibility shim is kept.

**Call sites:**
- `src/agent_pfc/core/common/entries.py`
- `tests/test_entries.py`

### 4.2 `agent_pfc.core.common.projects` — new

Module holding Registration, Project and Eligibility. A project has one or more registrations. It imports the entries module, which never imports it, so there is no cycle.

**Call sites:**
- `src/agent_pfc/core/common/entries.py`

### 4.3 `agent_pfc.core.utils.validation` — field-modify

Gains require_relative_path.

**Call sites:**
- `src/agent_pfc/core/utils/validation.py`
- `tests/test_validation.py`

### 4.4 `agent_pfc.core.common.failures` — field-modify

Failure can be copied and pickled.

**Call sites:**
- `src/agent_pfc/core/common/failures.py`
- `tests/test_failures.py`

### 4.5 `agent_pfc.core.common.checkpoints` — invariant-change

No code change: the existing Checkpoint already matches the contract and is kept with its tests.

**Call sites:**
- `src/agent_pfc/core/common/checkpoints.py`
- `tests/test_checkpoints.py`

### 4.6 `Import table` — invariant-change

No code change: the existing table, namespaces and cycle check already match the approved contract and now also cover the projects module.

**Call sites:**
- `tests/test_architecture.py`

## 5. Interaction with shared contracts

| Contract | Role | How |
| :--- | :--- | :--- |
| `sc1` | implements | The entries, checkpoints and failures modules define every type in the contract with snake_case field names and tuples for lists. |
| `sc11` | implements | The projects module defines Registration, Project and Eligibility. |
| `sc2` | implements | The existing import test already enforces the table and is kept; packages of later stories are listed and created by those stories. |
| `sc10` | implements | The validation module gains the relative-path check, and the scope and eligibility definitions use it. |

## 6. Error paths

**Error cases**

- **An entry is created with an empty kind or scope.** (recoverable)
  - Detection: The entry's creation check tests both fields for no value before any other check.
  - Response: Failure with invalid_input naming the field.
  - User impact: The caller learns which value is missing; nothing is created.
- **A scope key lacks a project or module path its reach needs, or carries one its reach does not allow.** (recoverable)
  - Detection: The key's creation check compares each of the two fields with what the reach requires.
  - Response: Failure with invalid_input naming project or module_path.
  - User impact: A rule cannot be stored with an unclear reach.
- **A scope has no reasoning.** (recoverable)
  - Detection: The scope applies the text check to the reason.
  - Response: Failure with invalid_input naming reason.
  - User impact: Every stored scope can be explained.
- **A module path is absolute, uses backslashes, starts with a drive letter, or has an empty, '.' or '..' part.** (recoverable)
  - Detection: The relative-path check tests the string's start and characters and each part between '/'.
  - Response: Failure with invalid_input naming the field, without repeating the path.
  - User impact: A module cannot point outside its project or be written two ways with trailing or doubled separators.
- **A value has the wrong type, such as a string for reach, a list for modules or a number for active.** (recoverable)
  - Detection: Each definition tests the type of every field it holds.
  - Response: Failure with invalid_input naming the field.
  - User impact: The caller learns which value is wrong.
- **Entry text is longer than 500 characters, or a tagged name does not match the text at its position.** (recoverable)
  - Detection: The existing entry checks measure the text and compare each tag with it.
  - Response: Failure with invalid_input naming text or entities.
  - User impact: Over-long entries and wrong tags are not stored.
- **A retired entry is retired again, or a retirement has an invalid time, a blank replacement or names the entry itself.** (recoverable)
  - Detection: retire and Retirement run the same check of time and replacement; retire also reads the status first.
  - Response: Failure with invalid_input naming status, retired_at or replaced_by; nothing changes.
  - User impact: A recorded retirement cannot be overwritten or made inconsistent.
- **A registration's path is not absolute.** (recoverable)
  - Detection: The standard library's path type for the running platform reports whether the path is absolute.
  - Response: Failure with invalid_input naming path.
  - User impact: A repository cannot be registered by a path whose meaning depends on the current directory.
- **A project has no registrations.** (recoverable)
  - Detection: The project tests that the tuple is not empty.
  - Response: Failure with invalid_input naming registrations.
  - User impact: Every project, active or not, keeps what identifies it.
- **A failure is created with a blank message or unknown kind.** (terminal)
  - Detection: The failure checks its arguments itself.
  - Response: ValueError or TypeError, since the mistake is in the code raising it.
  - User impact: The mistake shows up in tests of the raising module.
- **Modules under core import each other in a loop, or a core package imports outside the core.** (recoverable)
  - Detection: The existing import test reads every source file's imports and searches for cycles.
  - Response: The test fails naming the modules.
  - User impact: The developer fixes the dependency before it is merged.

**Edge cases**

| Input | Expected |
| :--- | :--- |
| A personal key with global reach. | Accepted, with a user and no project or module path. |
| A module path of one part, such as src. | Accepted. |
| A module path whose directory name contains spaces, dots or a colon after the first part. | Accepted as written. |
| A module path of '.' meaning the project root. | Rejected; the root is project reach. |
| Two module paths that differ only in letter case. | They are different keys; how paths are made canonical belongs to s3. |
| Two scopes with equal keys and different reasons. | The keys are equal and the scopes are not. |
| A user that differs only in surrounding spaces or letter case. | A different user; the value is opaque. |
| An eligibility with no modules. | Includes global and project keys and no module key. |
| An eligibility listing a nested module but not its parent. | Includes only the listed module; parents are not added. |
| An eligibility with no user and a personal global key. | Not included. |
| A module key of another project with a path equal to a listed module. | Not included. |
| An inactive project. | A valid value; what a query for it receives belongs to s4. |
| Entry text of exactly 500 characters. | Accepted. |
| A failure carrying an added note, then deep copied or pickled. | The copy has the same kind, message and note. |

**Invariants to preserve**

- Retiring an entry remains the only change an entry allows, and entries compare by value and cannot be hashed. [[c14]]
- The existing embedding tests and the import-direction test keep passing. [[c5]]

## 7. Test strategy

**Test framework:** `pytest`

**Test levels**

- **unit** — Each definition and check accepts valid values and rejects invalid ones with the right failure.
  - Subjects: `require_relative_path with every rejected form and accepted forms`, `ScopeKey and Scope for each reach, with and without a user`, `Retirement`, `Entry creation and retire with a scope`, `Registration, Project and Eligibility.includes for global, project, module and personal keys`, `Failure shallow copy, deep copy and pickle round trip`, `The existing tests of checks, tags, sources, provenance and checkpoints, adjusted only where entries changed`
  - Fixtures: `Absolute paths built for the running platform`
- **contract** — The definitions match the approved contract and the packages follow the import table.
  - Subjects: `Reach, entry kind, entry status and failure kind values`, `Field names of ScopeKey, Scope, Source, Entry, Retirement, Registration, Project and Eligibility`, `The import table over the real source tree and its forbidden and accepted examples`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_entries.py: an entry with an empty kind or scope raises an invalid_input failure naming it, before other faults` |
| `ac2` | `tests/test_scopes.py: a key missing what its reach needs, or carrying what it does not allow, is rejected naming the field`, `tests/test_scopes.py: a scope with a blank reason is rejected naming reason` |
| `ac3` | `tests/test_scopes.py: a module key with a path that is not a relative path within its project is rejected naming module_path`, `tests/test_validation.py: the relative-path check accepts relative paths unchanged and rejects every other form without repeating it` |
| `ac4` | `tests/test_entries.py: an entry with a personal global, project or module scope keeps its reach and user`, `tests/test_projects.py: eligibility includes a personal key only for its own user` |
| `ac5` | `tests/test_entries.py: retire changes the same entry and records the time, with and without a replacement, leaving the scope unchanged`, `tests/test_entries.py: retiring a retired entry fails and leaves it unchanged`, `tests/test_entries.py: retire with an invalid value fails and leaves the entry active`, `tests/test_entries.py: a retired entry needs a retirement time and an active entry has none`, `tests/test_entries.py: assigning a field of an entry directly is rejected` |
| `ac6` | `tests/test_entries.py: entry text with a negation, a condition and surrounding spaces is kept exactly`, `tests/test_entries.py: a source has only agent, session, file, position and time` |
| `ac7` | `tests/test_entries.py: text of 501 characters is rejected naming text and text of 500 is accepted` |
| `ac8` | `tests/test_entries.py: an entity that differs from the text at its positions is rejected naming entities` |
| `ac9` | `tests/test_architecture.py: the real source tree follows the table and has no module cycle`, `tests/test_architecture.py: examples reject forbidden imports, a namespace with code, a core import outside core and a module cycle` |

## 8. Alternatives considered

### 8.1 a1: One scope key with checked fields — **CHOSEN**

A single frozen ScopeKey with a reach and optional fields, checked when created, mirroring the approved contract.

The existing frozen, self-checking dataclasses are kept and extended. ScopeKey holds reach, project, module path and user and rejects any combination its reach does not allow; Scope pairs a key with its reason; Entry takes a Scope in place of its project identifier.

Project definitions and eligibility go in a projects module that imports from the entries module and is not imported by it, and the only new check is for relative paths. Failure gains the means to be copied.

### 8.2 a2: One key class per reach

Separate global, project and module key classes, each holding only the fields its reach has.

ScopeKey becomes a common base with three frozen subclasses, so a global key has no project field and a module key must have both a project and a path. Reach is a property of the class.

Eligibility and later storage code choose behaviour by the class of the key.

**Rejected because:** Departs from the contract's single key shape, and some wrong combinations would not fail with a failure naming the field.

## 9. References

- **[[c1]]** `analyze-bundle` `s1` — "Core defines entries, a project identifier, checkpoints, failures and three checks; embeddings has a protocol, cache and error type."
- **[[c5]]** `code` `src/agent_pfc/embeddings/protocol.py:26`
- **[[c14]]** `code` `src/agent_pfc/core/common/entries.py:88`
