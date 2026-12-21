<!-- insrc:artifact LLD-0c58cf30008b04b8-s1 -->

# LLD: STORY-0c58cf30008b04b8-s1 — Identify the user and record who stated each entry

## Summary

**Epic:** `identify-user-record-who-stated-each`
**HLD base run:** `wf-1797844237745-ixcv30`
**HLD effective hash:** `0c58cf30008b...`

This story adds one small product-free module of user types to core/common: UserId, UserLink and a UserProvider protocol. A user id is kept exactly as detected, namespace and domain included, and two ids are equal when their lower-cased text is equal; nothing is hashed or derived and no link between users is ever guessed. The four places that held a bare user string, and the source of each entry, move onto the new types, so every source records who stated its message. A separate package outside core/common holds the default provider that reads the operating-system user.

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

## 1. HLD context

**Framework:** Standalone feature — no parent HLD. Design directly against the repo, grounded on the s1 analyze passes. There are no HLD shared contracts to honour.
**Rollout phase:** standalone

## 2. Contract details

**Surface level:** internal

### 2.1 `UserId`

```typescript
@dataclass(frozen=True) class UserId: value: str
```

**Parameters:**
- `value: str` — The user id exactly as detected, with any namespace or domain, for example DOMAIN\alice or alice@example.org.

**Returns:** `UserId` — A frozen, self-validating user id that keeps the original text and compares on lower-cased text.

**Errors:**
- `Failure(INVALID_INPUT)` when value is not text, is empty, or contains a control character; the message names the field user

**Preconditions:**
- value is any non-empty text with no control characters

**Postconditions:**
- value is stored exactly as given: never hashed, folded, trimmed or derived
- Two UserIds are equal exactly when their lower-cased text is equal, and equal ids have the same hash
- It is not held to the portable file-name rule of require_identifier: a store that needs a safe name encodes the id inside its own backend

### 2.2 `UserLink`

```typescript
@dataclass(frozen=True) class UserLink: machine: UserId; external: UserId | None = None; provider: str | None = None; @property user -> UserId
```

**Parameters:**
- `machine: UserId` — The operating-system user on this machine.
- `external: UserId | None` _(optional)_ — The organisation user the machine user is linked to, when a provider linked them.
- `provider: str | None` _(optional)_ — The name of the provider that made the link; it names no product in common, only what the provider reports.

**Returns:** `UserLink` — A machine user with an optional link to an organisation user.

**Errors:**
- `Failure(INVALID_INPUT)` when machine or external is not a UserId, or exactly one of external and provider is given; the message names the field

**Preconditions:**
- external and provider are both present or both absent

**Postconditions:**
- user is the external user when linked and the machine user otherwise
- A link is only ever made by a provider, never inferred or guessed from names

### 2.3 `UserProvider`

```typescript
@runtime_checkable class UserProvider(Protocol): def current_link(self) -> UserLink
```

**Returns:** `UserLink` — The current machine user and, when a provider links them, the organisation user.

**Errors:**
- `Failure(UNAVAILABLE)` when the provider cannot say who the user is

**Postconditions:**
- An insrc id source or an SSO login can stand in for the default provider without any change to the types

### 2.4 `MachineUserProvider`

```typescript
class MachineUserProvider: def current_link(self) -> UserLink
```

**Returns:** `UserLink` — A link whose machine user is the operating-system user exactly as detected, with no external user and no provider.

**Errors:**
- `Failure(UNAVAILABLE)` when the system gives no user name; the message does not carry a user name

**Postconditions:**
- The name is returned as the system gives it, including a domain-qualified name, with no hash and no derived id
- The same account gives equal UserIds on every call whatever the case
- It lives in its own package outside core/common because it reads the operating system

### 2.5 `ScopeKey`

```typescript
ScopeKey(level, project, module, user: UserId | None); @property is_personal -> bool
```

**Parameters:**
- `user: UserId | None` _(optional)_ — The user a personal scope belongs to; None for a shared scope.

**Returns:** `ScopeKey` — A scope key whose user is a UserId.

**Errors:**
- `Failure(INVALID_INPUT)` when user is a plain string or any value other than a UserId or None; the message names user

**Postconditions:**
- is_personal is true exactly when user is not None

### 2.6 `Source`

```typescript
Source(agent, session_id, file, position, spoken_at, stated_by: UserId)
```

**Parameters:**
- `stated_by: UserId` — Who stated the message this source points to.

**Returns:** `Source` — One message with the user who stated it.

**Errors:**
- `Failure(INVALID_INPUT)` when stated_by is missing or is not a UserId; the message names stated_by

**Postconditions:**
- An Entry keeps the speaker of each of its sources, so a server-merged entry keeps every speaker

### 2.7 `PhraseQueryRequest`

```typescript
PhraseQueryRequest(..., user: UserId | None)
```

**Parameters:**
- `user: UserId | None` _(optional)_ — The asking user.

**Returns:** `PhraseQueryRequest` — A query whose user is a UserId.

**Errors:**
- `Failure(INVALID_INPUT)` when user is a plain string; the message names user

### 2.8 `Eligibility`

```typescript
Eligibility(..., user: UserId | None); includes(key: ScopeKey) -> bool
```

**Parameters:**
- `user: UserId | None` _(optional)_ — The user whose personal entries are eligible.

**Returns:** `Eligibility` — An eligibility whose includes() compares UserId to UserId.

**Errors:**
- `Failure(INVALID_INPUT)` when user is a plain string; the message names user

**Postconditions:**
- A personal entry is included only for the same user, compared on lower-cased text

### 2.9 `ScopeContext`

```typescript
ScopeContext(..., user: UserId | None)
```

**Parameters:**
- `user: UserId | None` _(optional)_ — The user a conversation belongs to.

**Returns:** `ScopeContext` — A context whose user is a UserId.

**Errors:**
- `Failure(INVALID_INPUT)` when user is a plain string; the message names user

## 3. Data model changes

### 3.1 `UserId` — new

Frozen dataclass in a new core/common users module (not named identity, which already means project identity). Imports only core/utils.

**Call sites:**
- `src/agent_pfc/core/common/identity.py`

### 3.2 `UserLink` — new

Machine user with an optional external user and provider, both present or both absent.


### 3.3 `ScopeKey` — field-modify

user changes from str to UserId; is_personal added. No longer validated with require_identifier.

```
user: str | None -> user: UserId | None
```

**Call sites:**
- `src/agent_pfc/core/common/entries.py:63`
- `src/agent_pfc/core/common/entries.py:82-83`

### 3.4 `PhraseQueryRequest` — field-modify

user changes from str to UserId.

```
user: str | None -> user: UserId | None
```

**Call sites:**
- `src/agent_pfc/core/common/contract_query.py:52`
- `src/agent_pfc/core/common/contract_query.py:68-69`

### 3.5 `Eligibility` — field-modify

user changes from str to UserId; includes() compares UserId to UserId.

```
user: str | None -> user: UserId | None
```

**Call sites:**
- `src/agent_pfc/core/common/projects.py:61`
- `src/agent_pfc/core/common/projects.py:70-75`

### 3.6 `ScopeContext` — field-modify

user changes from str to UserId.

```
user: str | None -> user: UserId | None
```

**Call sites:**
- `src/agent_pfc/core/common/extraction.py:59`
- `src/agent_pfc/core/common/extraction.py:68-69`

### 3.7 `Source` — field-add

Required stated_by of type UserId. It sits on Source rather than Entry because a server-merged entry has sources from several users and L14 needs each speaker. The update wire carries it through the generic codec.

```
+ stated_by: UserId
```

**Call sites:**
- `src/agent_pfc/core/common/entries.py:112-127`
- `src/agent_pfc/core/common/contract_update.py:47`
- `src/agent_pfc/core/common/contract_codec.py:19-30`

## 4. Diagrams

- [ER model](./er-model.html)

## 5. Error paths

**Error cases**

- **A user id is empty, is not text, or contains a control character** (recoverable)
  - Detection: UserId.__post_init__ checks the value's type, length and each character before the id exists
  - Response: Raise Failure(INVALID_INPUT) naming the field user
  - User impact: The caller learns the user id is malformed; no id is created
- **A plain string is passed where a UserId is required (ScopeKey, PhraseQueryRequest, Eligibility, ScopeContext, or Source.stated_by)** (recoverable)
  - Detection: Each owner's __post_init__ checks isinstance(user, UserId) for a non-None value
  - Response: Raise Failure(INVALID_INPUT) naming the field (user, or stated_by)
  - User impact: A caller that still passes a string is refused at construction, not after a wrong comparison later
- **A UserLink has an external user without a provider, or a provider without an external user** (recoverable)
  - Detection: UserLink.__post_init__ compares whether external and provider are each None
  - Response: Raise Failure(INVALID_INPUT) naming the field that is missing
  - User impact: A half-made link is never held, so a link is only ever one a provider made
- **The machine-user provider is run where the system gives no user name** (recoverable)
  - Detection: MachineUserProvider.current_link receives an empty or missing name from the operating-system lookup
  - Response: Raise Failure(UNAVAILABLE) with no user name in the message
  - User impact: The caller knows the user cannot be identified and does not record a guessed one
- **An update arrives whose source has no stated_by** (recoverable)
  - Detection: Source.__post_init__ rejects a missing or non-UserId stated_by while the generic codec decodes the request
  - Response: Raise Failure(INVALID_INPUT) naming stated_by; the update is refused
  - User impact: The sender is told who-stated is required; nothing is stored without a speaker

**Edge cases**

| Input | Expected |
| :--- | :--- |
| A Windows domain account such as DOMAIN\alice | Accepted as given with the namespace kept; it is not hashed, derived or held to the portable file-name rule |
| Two ids that differ only in case, such as Alice and alice | Equal and hash alike; the original text of each is kept |
| An id with leading or trailing spaces | Kept exactly as detected; it is not trimmed, so it is a different id from the trimmed one |
| An id that is the same user in two namespaces, such as DOMAIN\alice and alice | Different ids; no link between them is ever guessed, and only a provider can link them |
| A ScopeKey with no user | is_personal is false and the entry is shared |
| An entry whose sources were stated by different users | The entry keeps each source's stated_by; none is dropped or merged |
| A personal entry carried on the update wire | Still accepted when its scope is global or the request's project; the wire does not look at the user, and keeping it off a remote server belongs to the sync step |

**Invariants to preserve**

- core/common imports only core/utils and names no product; a new package outside it holds anything that reads the operating system [[c5]]
- Every self-validating type checks in __post_init__ and raises Failure(INVALID_INPUT) with the field name first [[c5]]
- The update wire accepts an addition whose scope is global or the request's project and does not look at the scope key's user [[c3]]
- The generic codec encodes and decodes any dataclass by its fields, so no codec code is added for UserId or stated_by [[c3]]
- An entry keeps all its sources and Provenance keeps naming models, not people [[c2]]
- Every other identifier site that a store may turn into a name stays held to require_identifier and keeps its test; only user leaves that rule [[c4]]

## 6. Test strategy

**Test framework:** `pytest, with tests/failure_checks.py (assert_invalid) for refusals, and the import-direction tests in tests/test_architecture.py`

**Test levels**

- **unit** — Prove each new and changed type in isolation: validation, equality, links and the personal-scope rule
  - Subjects: `UserId`, `UserLink`, `UserProvider`, `MachineUserProvider`, `ScopeKey`, `ScopeKey.is_personal`, `Source`, `PhraseQueryRequest`, `Eligibility`, `ScopeContext`
  - Fixtures: `a stub of the operating-system user lookup for MachineUserProvider`, `a small provider that links a machine user to an organisation user`
- **contract** — Prove stated_by survives the update wire and the wire still accepts personal entries
  - Subjects: `UpdateRequest codec round trip`, `NewEntry sources`
- **unit** — Prove the import rules still hold with the new module and package
  - Subjects: `tests/test_architecture.py`, `core/common imports only core/utils`, `no product names in core`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_users.py::test_user_id_keeps_text_as_detected_including_a_namespace`, `tests/test_users.py::test_user_id_refuses_empty_non_text_and_control_characters_naming_user`, `tests/test_users.py::test_user_ids_differing_only_in_case_are_equal_and_hash_alike`, `tests/test_users.py::test_user_id_keeps_the_original_text_when_compared_in_lower_case` |
| `ac2` | `tests/test_users.py::test_user_link_user_is_the_external_user_when_linked_else_the_machine_user`, `tests/test_users.py::test_user_link_refuses_an_external_user_without_a_provider_and_the_reverse` |
| `ac3` | `tests/test_machine_user.py::test_machine_user_provider_returns_the_system_user_as_detected_with_no_link`, `tests/test_machine_user.py::test_machine_user_provider_keeps_a_domain_qualified_name`, `tests/test_machine_user.py::test_machine_user_provider_raises_unavailable_without_a_user_name` |
| `ac4` | `tests/test_entries.py::test_source_refuses_a_missing_or_plain_string_stated_by`, `tests/test_entries.py::test_an_entry_keeps_the_stated_by_of_each_of_its_sources`, `tests/test_contract_wire.py::test_an_update_keeps_stated_by_through_the_wire_codec` |
| `ac5` | `tests/test_scopes.py::test_scope_key_takes_a_user_id_and_refuses_a_plain_string`, `tests/test_scopes.py::test_scope_key_is_personal_exactly_when_it_has_a_user`, `tests/test_projects.py::test_eligibility_returns_a_personal_entry_only_to_the_same_user_in_any_case`, `tests/test_contract_requests.py::test_phrase_query_request_takes_a_user_id_and_refuses_a_plain_string`, `tests/test_extraction_definitions.py::test_scope_context_takes_a_user_id_and_refuses_a_plain_string`, `tests/test_identifier_sites.py::test_every_user_site_refuses_a_plain_string_and_a_control_character` |
| `ac6` | `tests/test_users.py::test_the_users_module_imports_only_core_utils_and_names_no_product`, `tests/test_architecture.py::test_common_imports_only_utils`, `tests/test_architecture.py::test_no_module_of_the_core_imports_a_model_runtime_or_store_library`, `tests/test_architecture.py::test_real_source_tree_follows_table_and_has_no_module_cycle` |
| `ac7` | `tests/test_users.py::test_a_provider_that_links_users_can_stand_in_for_the_default`, `tests/test_machine_user.py::test_machine_user_provider_gives_equal_ids_for_one_account_in_any_case` |

## 7. Migration

**State before:** A user is a bare string in four types (ScopeKey, PhraseQueryRequest, Eligibility, ScopeContext), each held to the portable file-name rule and compared case-sensitively. A Source records where a message is but not who stated it. There is no provider and no link between a machine user and an organisation user. Nothing is released and Source is built only in tests, so there is no stored data and no published wire contract to keep.

**State after:** One UserId type, kept exactly as detected with its namespace and compared on lower-cased text, replaces the four bare strings. A UserLink and a UserProvider protocol sit in core/common, and the machine-user provider sits in its own package. Every Source carries a required stated_by, which crosses the update wire through the generic codec. A user id is no longer a safe file or table name, so a store encodes it inside its own backend.

**Zero downtime:** yes — **Data rewrite:** no

**Steps**

1. Add the new users module to core/common with UserId, UserLink and UserProvider — ↩ rollbackable
2. Add the machine-user provider as a new package outside core/common and add the package to the architecture table — ↩ rollbackable
3. Change the user field of the four types from a string to a UserId, add the personal-scope predicate, and update the tests and builders that passed strings; take user out of the store-name checks in the identifier-site test and add an equivalent check of the user type — ↩ rollbackable
4. Add the required stated_by to Source and update every test and builder that makes a Source, then add the wire round-trip test — ↩ rollbackable
5. Run the architecture tests, mypy and the full test suite — ↩ rollbackable

**Backward compat:** Nothing is released and there is no stored data, so the current contract version is updated in place: stated_by becomes required on Source, user fields take a UserId, and no earlier Source or user shape is kept or accepted. Every caller that passed a plain string for a user is changed in the same story. A store written later must encode a user id into a safe name itself, because a user id is no longer held to the portable file-name rule. Relinking personal entries after a link, and keeping personal entries off a remote server, are left to the modules that own them.

## 8. Alternatives considered

### 8.1 a1: UserId and stated-by on Source only

Add a self-validating UserId and a stated_by field on Source; leave the four bare user strings and add no provider.

Add a frozen UserId dataclass in core/common, built like ProjectId, and a required Source.stated_by of type UserId. The bare user strings in ScopeKey, PhraseQueryRequest, Eligibility and ScopeContext stay strings. No provider interface and no link record: the machine user is read where it is needed.

**Rejected because:** Smallest, but it leaves half of D3 unmet, two user representations and a case-sensitive comparison.

### 8.2 a2: UserId everywhere, as detected with lower-case equality; stated-by on Source; provider interface and link in common — **CHOSEN**

One UserId replaces the four bare strings, keeps the id exactly as detected and compares on lower-cased text; Source records who stated each message; a product-free provider protocol and link sit in common; the machine-user provider sits outside common.

core/common gets a users module (not named identity, which already means project identity) holding UserId, a UserLink and a UserProvider protocol. UserId holds any non-empty text with no control characters, exactly as detected and with any namespace or domain kept (DOMAIN\alice), and is not held to the portable file-name rule; it keeps the original text, and two UserIds are equal and hash alike when their lower-cased text is equal. UserLink ties a machine user to an optional external user and the name of the provider that linked them, both present or both absent; a link is only made by a provider, never guessed. ScopeKey.user, PhraseQueryRequest.user, Eligibility.user and ScopeContext.user take a UserId instead of a str. Source gets a required stated_by: UserId, since a source is one message and an entry can have several sources from different users after a server merge. The default provider, which reads the operating-system user as detected, does process I/O, so it lives in its own package outside common. A scope key with a user marks a personal entry (D4), and ScopeKey gets a predicate for that. The update wire is not changed to refuse personal entries, because a local memory server stores them; keeping them off a remote server belongs to the sync step, which this story does not build. The test that treats user as a store-name site is changed, and a store encodes a user id into a safe name inside its own backend.

### 8.3 a3: stated-by on Entry, one speaker per entry

As a2, but the record of who stated sits on Entry as one value.

Same users module, UserId replacement, provider protocol and link as a2, but the stated_by field is on Entry, as one UserId, set when the entry is made. Source is unchanged.

**Rejected because:** Meets D3 and the id rules but cannot hold several speakers, which D9 merging and L14 need.

### 8.4 a4: UserId stores the lower-cased text

As a2, but a UserId keeps only the lower-cased form of the detected id.

Same shape as a2, but UserId folds its text to lower case when it is built and stores only that, so equality and hashing are plain string equality and no custom comparison is needed.

**Rejected because:** Meets the requirements but loses the detected form, which the user asked to keep for tracing.

## 9. References

- **[[c1]]** `code` `src/agent_pfc/core/common/entries.py:52-84` — "Where a user is named today: ScopeKey.user is a bare string checked by require_identifier, as are PhraseQueryRequest.user, Eligibility.user and ScopeContext.user."
- **[[c2]]** `code` `src/agent_pfc/core/common/entries.py:112-127` — "Source holds agent, session_id, file, position and spoken_at: where the message is, not who said it."
- **[[c3]]** `code` `src/agent_pfc/core/common/contract_update.py:117-157` — "UpdateRequest accepts additions that are global or of the request's project and does not look at the scope key's user; the generic codec carries any dataclass by its fields."
- **[[c4]]** `code` `src/agent_pfc/core/utils/validation.py:73-90` — "require_identifier holds a name to one portable file name; tests/test_identifier_sites.py checks every identifier a store may turn into a name."
- **[[c5]]** `code` `tests/test_architecture.py` — "core/common may import only core/utils; types validate themselves in __post_init__ with Failure(INVALID_INPUT) and the field name first."
