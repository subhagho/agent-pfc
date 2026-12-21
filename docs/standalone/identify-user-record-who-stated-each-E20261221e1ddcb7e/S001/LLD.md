<!-- insrc:artifact LLD-e1ddcb7e9b738236-s1 -->

# LLD: STORY-e1ddcb7e9b738236-s1 — Identify the user and record who stated each entry

## Summary

**Epic:** `identify-user-record-who-stated-each`
**HLD base run:** `wf-1797836476867-efi508`
**HLD effective hash:** `e1ddcb7e9b73...`

This story gives agent-pfc one product-free way to name a user and to find out who the current user is. A UserId replaces the four bare user strings, a UserLink says which machine user is linked to which organisation user, and a UserProvider protocol returns the current link. Every Source records who stated its message, so shared entries keep their speakers through a server merge. A machine-user provider, which reads the operating-system user, sits outside the common package because it does I/O. The same types serve local, server and server plus local modes.

## Contents

1. [HLD context](#1-hld-context)
2. [Contract details](#2-contract-details)
3. [Data model changes](#3-data-model-changes)
4. [Diagrams](#4-diagrams)
5. [Error paths](#5-error-paths)
6. [Test strategy](#6-test-strategy)
7. [Migration](#7-migration)
8. [Alternatives considered](#8-alternatives-considered)
9. [References](#9-references)
10. [Open questions](#10-open-questions)

## 1. HLD context

**Framework:** Standalone feature — no parent HLD. Design directly against the repo, grounded on the s1 analyze passes. There are no HLD shared contracts to honour.
**Rollout phase:** standalone

## 2. Contract details

**Surface level:** internal-shared

### 2.1 `UserId`

```typescript
UserId(value: str)
```

**Parameters:**
- `value: str` — The user's portable identifier, checked by the same rule as every other name used as a file or table name.

**Returns:** `UserId` — A frozen, hashable user identifier.

**Errors:**
- `Failure(INVALID_INPUT)` when value is not text, or is empty or not portable (require_identifier); the message starts with the field name 'user'.

**Preconditions:**
- value is a str

**Postconditions:**
- Two UserIds are equal exactly when their values are equal

### 2.2 `UserLink`

```typescript
UserLink(machine: UserId, external: UserId | None = None, provider: str | None = None)
```

**Parameters:**
- `machine: UserId` — The machine user the process runs as.
- `external: UserId | None` _(optional)_ — The organisation user this machine user is linked to by a provider, when there is one.
- `provider: str | None` _(optional)_ — The name of the provider that made the link, as an identifier. It names a kind of provider, never a product the code depends on.

**Returns:** `UserLink` — A frozen link; its `user` property is the external user when linked, else the machine user (D3).

**Errors:**
- `Failure(INVALID_INPUT)` when machine or external is not a UserId, or provider is not an identifier, or exactly one of external and provider is given.

**Postconditions:**
- user == external when external is not None, else machine

### 2.3 `UserProvider.current_link`

```typescript
UserProvider.current_link(self) -> UserLink
```

**Returns:** `UserLink` — The link for the user running this process.

**Errors:**
- `Failure` when the provider cannot tell who the user is; an implementation raises a Failure and never returns a guess.

**Postconditions:**
- The same process gets the same link until its identity changes

### 2.4 `ScopeKey.is_personal`

```typescript
ScopeKey.is_personal(self) -> bool
```

**Returns:** `bool` — True when the key has a user, which is how a personal entry is marked (D4).

**Postconditions:**
- is_personal is True exactly when user is not None

### 2.5 `MachineUserProvider.current_link`

```typescript
MachineUserProvider.current_link(self) -> UserLink
```

**Returns:** `UserLink` — A link with the operating-system user as machine user and no external user: the standalone default (D3).

**Errors:**
- `Failure(UNAVAILABLE)` when the operating system gives no user name.

**Postconditions:**
- external and provider are None
- A name that is not a portable identifier, such as a Windows domain account, becomes a short stable identifier derived from it, so the same account always gives the same UserId

## 3. Data model changes

### 3.1 `UserId` — new

Frozen dataclass in a new users module of core/common, validated in __post_init__ like ProjectId. The module is not named identity, which already means project identity.

**Call sites:**
- `src/agent_pfc/core/common/entries.py:34-42`

### 3.2 `UserLink` — new

Frozen dataclass in the same module: machine (UserId), external (UserId or None), provider (identifier or None). external and provider are both present or both absent. A computed user property.

**Call sites:**
- `src/agent_pfc/core/common/entries.py:34-42`

### 3.3 `UserProvider` — new

A runtime-checkable Protocol with one method. It names no product and does no I/O. Implementations live outside core/common.

**Call sites:**
- `src/agent_pfc/core/common/entries.py:34-42`

### 3.4 `ScopeKey` — field-modify

user changes from str | None to UserId | None, validated as a UserId. A new is_personal property says the key is personal. Invariant kept: a key with a user is personal and Eligibility returns it only to that user.

```
- user: str | None = None
+ user: UserId | None = None
```

**Call sites:**
- `src/agent_pfc/core/common/entries.py:52-84`
- `src/agent_pfc/core/common/projects.py:60-80`

### 3.5 `Source` — field-add

A required stated_by: UserId records who stated the message behind the source. It sits on Source, not Entry, because one entry can have several sources from different users after a server merge, and L14 needs the speaker of each.

```
+ stated_by: UserId
```

**Call sites:**
- `src/agent_pfc/core/common/entries.py:112-127`
- `src/agent_pfc/core/common/contract_update.py:35-60`

### 3.6 `PhraseQueryRequest` — field-modify

The asking user changes from str | None to UserId | None. Invariant kept: the request validates its own fields with the field name first.

```
- user: str | None = None
+ user: UserId | None = None
```

**Call sites:**
- `src/agent_pfc/core/common/contract_query.py:68`

### 3.7 `Eligibility` — field-modify

user changes from str | None to UserId | None. includes() still compares it with key.user, now UserId to UserId. Invariant kept: a personal entry is returned only to its own user.

```
- user: str | None = None
+ user: UserId | None = None
```

**Call sites:**
- `src/agent_pfc/core/common/projects.py:60-80`

### 3.8 `ScopeContext` — field-modify

user changes from str | None to UserId | None in the extraction definitions. Invariant kept: the type validates its own fields with the field name first.

```
- user: str | None = None
+ user: UserId | None = None
```

**Call sites:**
- `src/agent_pfc/core/common/extraction.py:68`

## 4. Diagrams

- [ER model](./er-model.html)

## 5. Error paths

**Error cases**

- **A UserId is made from text that is empty, not text, or not a portable name** (recoverable)
  - Detection: UserId.__post_init__ calls require_identifier("user", value), which raises
  - Response: Failure(INVALID_INPUT) whose message starts with the field name 'user'
  - User impact: The caller sees which field was refused; nothing is stored
- **A UserLink gives an external user without a provider, or a provider without an external user** (recoverable)
  - Detection: UserLink.__post_init__ checks that external and provider are both present or both absent
  - Response: Failure(INVALID_INPUT) naming 'provider'
  - User impact: A half-made link is never used to decide who stated an entry
- **A Source is built with no stated_by, or with a plain str where a UserId is required** (recoverable)
  - Detection: Source.__post_init__ checks stated_by is a UserId
  - Response: Failure(INVALID_INPUT) naming 'stated_by'
  - User impact: No entry is made without a speaker
- **ScopeKey, PhraseQueryRequest, Eligibility or ScopeContext is given a str as its user, as before this story** (recoverable)
  - Detection: Each type's __post_init__ requires a UserId or None
  - Response: Failure(INVALID_INPUT) naming 'user'
  - User impact: An old caller fails at once, not later by a quiet mismatch
- **A provider cannot tell who the user is** (recoverable)
  - Detection: The implementation finds no user name, or the organisation login fails
  - Response: It raises a Failure; it never returns a guessed or empty link
  - User impact: Parsing and queries that need a user stop with a clear error; entries are not attributed to nobody

**Edge cases**

| Input | Expected |
| :--- | :--- |
| A Windows domain account such as a name containing a backslash, or any machine user name that require_identifier refuses | The machine-user provider derives a short, stable, portable UserId from it; the same account always gives the same UserId |
| Two names that differ only in case | They are different UserIds; no case folding |
| A machine user is later linked to an organisation user | The link's user becomes the external user. Personal entries made before the link carry the machine UserId in their scope key and no longer match. Moving them is outside this story and is raised as an open question |
| An entry whose sources were stated by different users after a server merge | Each Source keeps its own stated_by; nothing collapses them to one |
| A ScopeKey with a user | is_personal is True; a key without one is False. This story only provides the test; keeping personal entries off a remote server belongs to the sync step, and a local memory server still stores them |
| A link with no external user | user is the machine user; provider is None |

**Invariants to preserve**

- A scope key that carries a user is personal, and Eligibility returns such an entry only to that same user [[c1]]
- A type that validates its own fields does so in __post_init__, with Failure(INVALID_INPUT) and the field name first [[c4]]
- core/common imports only core/utils, and the dependency tests keep it so [[c4]]
- UpdateRequest accepts only entries whose scope is global or of the request's project; stated_by must not change that [[c3]]
- Source records where a message is, never its wording [[c2]]

## 6. Test strategy

**Test framework:** `pytest, tests/test_<subject>.py, with failure_checks.assert_invalid for refusals; mypy over the whole project`

**Test levels**

- **unit** — Prove the new user types, the provider protocol and the machine-user provider, with no I/O beyond the operating-system user lookup, which is replaced by a stub.
  - Subjects: `UserId`, `UserLink`, `UserProvider`, `MachineUserProvider`
  - Fixtures: `a stub for the operating-system user name`
- **unit** — Prove each existing type that held a user string now takes a UserId, and that Source records who stated it.
  - Subjects: `ScopeKey`, `Source`, `PhraseQueryRequest`, `Eligibility`, `ScopeContext`
  - Fixtures: `the existing entry and scope builders in the tests`
- **contract** — Prove stated_by survives the wire codec for an update, and that a personal key is recognised.
  - Subjects: `UpdateRequest codec round trip`, `ScopeKey.is_personal`
- **unit** — Prove core/common names no product and imports only core/utils.
  - Subjects: `tests/test_architecture.py`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_users.py: UserId accepts a portable name and refuses empty, non-text and non-portable values, naming the field user` |
| `ac2` | `tests/test_users.py: UserLink user is the external user when linked and the machine user otherwise`, `tests/test_users.py: UserLink refuses an external user without a provider and a provider without an external user` |
| `ac3` | `tests/test_machine_user.py: MachineUserProvider returns the machine user with no external user`, `tests/test_machine_user.py: MachineUserProvider gives the same portable UserId for a domain account every time`, `tests/test_machine_user.py: MachineUserProvider raises a Failure when the system gives no user name` |
| `ac4` | `tests/test_entries.py: Source refuses a missing or non-UserId stated_by`, `tests/test_entries.py: an Entry keeps the stated_by of each of its sources`, `tests/test_contract_wire.py: an update keeps stated_by through the wire codec` |
| `ac5` | `tests/test_scopes.py: ScopeKey takes a UserId and refuses a plain string as its user`, `tests/test_scopes.py: ScopeKey is_personal is true exactly when it has a user`, `tests/test_contract_requests.py: PhraseQueryRequest takes a UserId and refuses a plain string as its user`, `tests/test_projects.py: Eligibility returns a personal entry only to the same UserId`, `tests/test_extraction_definitions.py: ScopeContext takes a UserId and refuses a plain string as its user` |
| `ac6` | `tests/test_users.py: the users module imports only core/utils and names no product`, `tests/test_architecture.py: core/common imports only core/utils` |
| `ac7` | `tests/test_users.py: a provider that links a machine user to an organisation user can stand in for the default without any change to the types` |

## 7. Migration

**State before:** A user is a bare str checked by require_identifier in ScopeKey, PhraseQueryRequest, Eligibility and ScopeContext (bundle c1). Source records agent, session, file, position and time but not who stated the message (bundle c2). Nothing is stored yet, because the store module is not built, and nothing has been released.

**State after:** A UserId type, a UserLink and a UserProvider protocol sit in a new users module of core/common. The four user fields take a UserId. Every Source has a required stated_by. A machine-user provider sits in its own package outside core/common. stated_by crosses the update wire for shared entries.

**Zero downtime:** yes — **Data rewrite:** no

**Steps**

1. Add the users module to core/common with UserId, UserLink and the UserProvider protocol, importing only core/utils, with its tests. — ↩ rollbackable
2. Add the machine-user provider in its own package outside core/common, with a stub for the operating-system user in its tests. — ↩ rollbackable
3. Change the user field of ScopeKey, PhraseQueryRequest, Eligibility and ScopeContext from str to UserId, add ScopeKey.is_personal, and change every caller and test builder that passed a plain string. — ↩ rollbackable
4. Add the required stated_by field to Source, extend the update codec to carry it, and update every place and test builder that makes a Source. — ↩ rollbackable
5. Run the architecture tests and mypy over the whole project, and add the tests mapped in the test strategy. — ↩ rollbackable

**Backward compat:** Callers that passed a plain string as a user, and code that makes a Source without stated_by, now fail at construction with Failure(INVALID_INPUT). Nothing is stored and nothing is released, so there is no stored data to convert and no outside caller to keep working. The wire contract version is not changed here; if the contract has already been published, the Source change is a breaking field addition and needs a version decision before release.

## 8. Alternatives considered

### 8.1 a1: UserId and stated-by on Source only

Add a self-validating UserId and a stated_by field on Source; leave the four bare user strings and add no provider.

Add a frozen UserId dataclass in core/common, built like ProjectId, and a required Source.stated_by of type UserId. The bare user strings in ScopeKey, PhraseQueryRequest, Eligibility and ScopeContext stay strings. No provider interface and no link record: the machine user is read where it is needed.

**Rejected because:** Leaves half of D3 unmet (no provider, no link, no default) and two user representations, a str and a UserId.

### 8.2 a2: UserId everywhere, stated-by on Source, provider interface and link in common — **CHOSEN**

One UserId replaces the four bare strings; Source records who stated each message; a product-free provider protocol and a link record sit in common; the machine-user provider sits outside common.

core/common gets a users module (named so it does not clash with project identity) holding UserId, a UserLink that ties a machine user to an optional external user of a named provider, and a UserProvider protocol that returns the current UserLink. ScopeKey.user, PhraseQueryRequest.user, Eligibility.user and ScopeContext.user take a UserId instead of a str. Source gets a required stated_by: UserId, since a source is one message and an entry can have several sources from different users after a server merge. The default provider, which reads the operating-system user, does process I/O, so it lives in its own package outside common and implements the protocol. A scope key with a user marks a personal entry (D4); ScopeKey gets a predicate for that. The update wire is not changed to refuse personal entries, because a local memory server stores them; keeping them off a remote server is the job of the sync step between the two, which this story does not build.

### 8.3 a3: stated-by on Entry, one speaker per entry

As a2, but the record of who stated sits on Entry, one value.

Same users module, UserId replacement, provider protocol and link as a2, but the stated_by field is on Entry, as one UserId, set when the entry is made. Source is unchanged.

**Rejected because:** One speaker per entry cannot survive a server merge, and L14 needs the speaker of each statement.

### 8.4 a4: A full user record

A User record with machine name, external id, display name, groups and roles, plus stated-by on Source.

Model a User with machine user, external user, display name, email, groups and roles, and make providers return it. Source.stated_by holds the User or its id. Adds fields for future access control.

**Rejected because:** Adds names, emails, groups and roles nobody asked for, and would store personal data with entries.

## 9. References

- **[[c1]]** `code` `src/agent_pfc/core/common/entries.py:52-84` — "Where a user is named today: ScopeKey.user is a bare str checked by require_identifier, as are PhraseQueryRequest.user, Eligibility.user and ScopeContext.user."
- **[[c2]]** `code` `src/agent_pfc/core/common/entries.py:112-127` — "Source holds agent, session_id, file, position and spoken_at: where the message is, not who said it."
- **[[c3]]** `code` `src/agent_pfc/core/common/contract_update.py:117-157` — "UpdateRequest accepts additions that are global or of the request's project and does not look at the scope key's user."
- **[[c4]]** `code` `tests/test_architecture.py` — "core/common may import only core/utils; types validate themselves in __post_init__ with Failure(INVALID_INPUT) and the field name first."

## 10. Open questions

- When a machine user is later linked to an organisation user, personal entries made before the link carry the machine UserId in their scope key and stop matching. How are they moved, and by which module?
- How is a stable portable UserId derived from a machine user name that the identifier rule refuses, such as a Windows domain account? A short hash of the account name is proposed; the exact scheme is not settled.
- If the memory server contract has already been published, adding the required stated_by to Source is a breaking change that needs a contract version decision before release.
- Which module keeps personal entries off a remote server (D4, D5, D6)? The update wire must still carry them to a local memory server.

## Resolved questions

- `q5d7f6e02` — How is a stable portable UserId derived from a machine user name that the identifier rule refuses, such as a Windows domain account? A short hash of the account name is proposed; the exact scheme is not settled.
  - **resolved**: No hash and no derived id. A user id is used exactly as detected, including any namespace or domain (for example DOMAIN\alice), so a server entry can be traced to the account that stated it. UserId accepts any non-empty text with no control characters and is not held to the portable file-name rule; the original text is kept. Two UserIds compare equal when their lower-cased text is equal. A link between a machine user and an organisation user is made only by an explicit provider and is never guessed or inferred. This replaces the LLD's derived-id postcondition on the machine-user provider, its edge case on case differences, and the portable-name tests. — User decision 2026-12-21: hashes make server entries hard to trace; ids as detected including namespaces; lower-case comparison; no guessing of linked ids. _(2026-12-21T08:41:40.451Z)_
- `q286c6d98` — If the memory server contract has already been published, adding the required stated_by to Source is a breaking change that needs a contract version decision before release.
  - **resolved**: Update the current contract version: nothing has been released, so stated_by becomes required on Source in the current version and no earlier Source shape is kept. — User decision 2026-12-21: the project is not released. _(2026-12-21T08:42:29.555Z)_
- `qc0dcda89` — When a machine user is later linked to an organisation user, personal entries made before the link carry the machine UserId in their scope key and stop matching. How are they moved, and by which module?
  - **deferred**: deferred for review — User decision 2026-12-21: out of this story's scope; belongs to the module that links a machine user to an organisation user. _(2026-12-21T08:43:05.270Z)_
- `q3cae75e0` — Which module keeps personal entries off a remote server (D4, D5, D6)? The update wire must still carry them to a local memory server.
  - **deferred**: deferred for review — User decision 2026-12-21: out of this story's scope; belongs to the module that builds the local-to-remote sync. The update wire keeps carrying personal entries to a local memory server. _(2026-12-21T08:43:34.166Z)_

## Citations

- **[[c1]]** `code` `src/agent_pfc/core/common/entries.py:52-84` — "Where a user is named today: ScopeKey.user is a bare str checked by require_identifier, as are PhraseQueryRequest.user, Eligibility.user and ScopeContext.user."
- **[[c2]]** `code` `src/agent_pfc/core/common/entries.py:112-127` — "Source holds agent, session_id, file, position and spoken_at: where the message is, not who said it."
- **[[c3]]** `code` `src/agent_pfc/core/common/contract_update.py:117-157` — "UpdateRequest accepts additions that are global or of the request's project and does not look at the scope key's user."
- **[[c4]]** `code` `tests/test_architecture.py` — "core/common may import only core/utils; types validate themselves in __post_init__ with Failure(INVALID_INPUT) and the field name first."
