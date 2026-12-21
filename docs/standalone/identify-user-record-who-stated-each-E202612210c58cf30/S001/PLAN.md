<!-- insrc:artifact PLAN-0c58cf30008b04b8-s1 -->

# Plan: STORY-0c58cf30008b04b8-s1

## Summary

**Epic:** `identify-user-record-who-stated-each`
**LLD run:** `wf-1797844237745-ixcv30`
**LLD effective hash:** `0c58cf30008b...`

Building this story adds one small product-free module of user types to core/common, a separate machine-user provider package that reads the operating-system user, and then moves the four user fields and the entry source onto the new types. A user id is kept exactly as detected, namespace included, and two ids are equal when their lower-cased text is equal; nothing is hashed and no link between users is ever guessed. Most of the work is updating the tests and builders that passed plain strings, finishing with the architecture tests, mypy and the full suite.

## Contents

1. [Tasks](#1-tasks)
2. [Test-strategy coverage](#2-test-strategy-coverage)
3. [References](#3-references)

## 1. Tasks

| # | Task | Size | Status | Depends on | Tests | Derived from |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | **`t1`** Add the users module to core/common | M | — | — | unit: tests/test_users.py::test_user_id_keeps_text_as_detected_including_a_namespace; unit: tests/test_users.py::test_user_id_refuses_empty_non_text_and_control_characters_naming_user; unit: tests/test_users.py::test_user_ids_differing_only_in_case_are_equal_and_hash_alike; unit: tests/test_users.py::test_user_id_keeps_the_original_text_when_compared_in_lower_case; unit: tests/test_users.py::test_user_link_user_is_the_external_user_when_linked_else_the_machine_user; unit: tests/test_users.py::test_user_link_refuses_an_external_user_without_a_provider_and_the_reverse; unit: tests/test_users.py::test_a_provider_that_links_users_can_stand_in_for_the_default; unit: tests/test_users.py::test_the_users_module_imports_only_core_utils_and_names_no_product | [[c1]] [[c3]] |
| 2 | **`t2`** Add the machine-user provider outside core/common | S | — | `t1` | unit: tests/test_machine_user.py::test_machine_user_provider_returns_the_system_user_as_detected_with_no_link; unit: tests/test_machine_user.py::test_machine_user_provider_keeps_a_domain_qualified_name; unit: tests/test_machine_user.py::test_machine_user_provider_gives_equal_ids_for_one_account_in_any_case; unit: tests/test_machine_user.py::test_machine_user_provider_raises_unavailable_without_a_user_name; unit: tests/test_architecture.py::test_real_source_tree_follows_table_and_has_no_module_cycle | [[c1]] [[c3]] [[c5]] |
| 3 | **`t3`** Take UserId in the four user fields and add is_personal | M | — | `t1` | unit: tests/test_scopes.py::test_scope_key_takes_a_user_id_and_refuses_a_plain_string; unit: tests/test_scopes.py::test_scope_key_is_personal_exactly_when_it_has_a_user; unit: tests/test_projects.py::test_eligibility_returns_a_personal_entry_only_to_the_same_user_in_any_case; unit: tests/test_contract_requests.py::test_phrase_query_request_takes_a_user_id_and_refuses_a_plain_string; unit: tests/test_extraction_definitions.py::test_scope_context_takes_a_user_id_and_refuses_a_plain_string; unit: tests/test_identifier_sites.py::test_every_user_site_refuses_a_plain_string_and_a_control_character | [[c2]] [[c3]] [[c4]] [[c5]] |
| 4 | **`t4`** Record who stated each source with a required stated_by | M | — | `t3` | unit: tests/test_entries.py::test_source_refuses_a_missing_or_plain_string_stated_by; unit: tests/test_entries.py::test_an_entry_keeps_the_stated_by_of_each_of_its_sources; unit: tests/test_contract_wire.py::test_an_update_keeps_stated_by_through_the_wire_codec; unit: tests/test_contract_wire.py::test_an_update_request_still_takes_only_global_or_project_entries_whoever_stated_them | [[c2]] [[c3]] [[c4]] [[c5]] |
| 5 | **`t5`** Prove the whole change | S | — | `t2`, `t4` | unit: tests/test_architecture.py::test_common_imports_only_utils; unit: tests/test_architecture.py::test_no_module_of_the_core_imports_a_model_runtime_or_store_library | [[c4]] [[c5]] |

### 1.1 TASK-0c58cf30008b04b8-s1-t1 — Add the users module to core/common

Add UserId, UserLink and the UserProvider protocol in a new module of core/common, named so it does not clash with project identity, importing only core/utils. UserId holds any non-empty text with no control characters, exactly as detected and namespace included, and is not held to require_identifier's portable file-name rule. The original text is kept, and two UserIds are equal and hash alike when their lower-cased text is equal. UserLink keeps a machine user and an optional external user and provider that are both present or both absent, with a user property that is the external user when linked, else the machine user. A link is only ever made by a provider, never inferred.

**Acceptance checks:**
- UserId refuses empty text, non-text and text with a control character, naming the field user, and accepts DOMAIN\alice and alice@example.org as given
- UserIds that differ only in case are equal and have the same hash, and the original text is kept
- UserLink.user is the external user when linked and the machine user otherwise, and a half-made link is refused
- A provider that links a machine user to an organisation user satisfies UserProvider without any change to the types
- The module imports only core/utils and names no product

### 1.2 TASK-0c58cf30008b04b8-s1-t2 — Add the machine-user provider outside core/common

Add a package outside core/common with MachineUserProvider, which reads the operating-system user name as detected, namespace and domain included, and returns a UserLink with that user as the machine user and no external user or provider. No hash and no derived id. It raises a Failure of kind UNAVAILABLE when the system gives no user name, and never returns a guess. The operating-system lookup is replaced by a stub in its tests. The builder picks the package name from the layout in tests/test_architecture.py, adds the package to its import table, and records the name in the BUILD record.

**Acceptance checks:**
- The provider returns the machine user exactly as the system gives it, including a domain-qualified name, with no external user and no provider
- The same account gives equal UserIds every call, whatever the case
- No user name from the system raises a Failure of kind UNAVAILABLE
- core/common does not import the new package, and the new package imports core/common and core/utils only

### 1.3 TASK-0c58cf30008b04b8-s1-t3 — Take UserId in the four user fields and add is_personal

Change the user field of ScopeKey, PhraseQueryRequest, ScopeContext and Eligibility from str to UserId, validated as a UserId with the field name first, and add ScopeKey.is_personal. Eligibility.includes() compares UserId to UserId, so a personal entry reaches only the same user by the lower-case comparison. Update every test and builder that passed a plain string. In test_identifier_sites take user out of the store-name sites, since a user id is no longer held to the portable file-name rule, and keep a test of the same shape for user: each of the four types refuses a plain string and a control character in its user.

**Acceptance checks:**
- Each of the four types accepts a UserId or None and refuses a plain string, naming the field user
- ScopeKey.is_personal is true exactly when the key has a user
- Eligibility returns a personal entry only to the same user, matching case-insensitively
- test_identifier_sites no longer lists a user site, and still checks every other identifier site
- A test of the same shape as the identifier-site test covers the user of all four types
- The existing scope, project, request and extraction tests pass with UserId values

### 1.4 TASK-0c58cf30008b04b8-s1-t4 — Record who stated each source with a required stated_by

Add the required stated_by field of type UserId to Source, checked in its own post-init with the field name first, so an Entry keeps the speaker of each of its sources. The update wire carries it through the existing generic codec, so add a round-trip test instead of codec code. Update every test and builder that makes a Source: test_contract_requests, test_contract_wire, test_entries, test_extraction_definitions, test_identifier_sites and test_model_interfaces.

**Acceptance checks:**
- Source refuses a missing stated_by and a plain string, naming stated_by
- An Entry keeps a different stated_by on each of its sources
- An update carrying sources round-trips through the wire codec with stated_by intact, namespace and case as given
- UpdateRequest still accepts only entries that are global or of the request's project, and does not look at the user

### 1.5 TASK-0c58cf30008b04b8-s1-t5 — Prove the whole change

Run the architecture tests, mypy over the whole project and the full test suite, confirm core/common still imports only core/utils and names no product, and check that every acceptance check of t1 to t4 has a test that runs. The full suite also catches any Source or user builder that an earlier task missed.

**Acceptance checks:**
- tests/test_architecture.py passes with the new module and the new package
- mypy reports no errors over the whole project
- The full pytest run passes

## 2. Test-strategy coverage

| LLD strategy item | Covered by |
| :--- | :--- |
| UserId | `t1` |
| UserLink | `t1` |
| UserProvider | `t1` |
| MachineUserProvider | `t2` |
| ScopeKey | `t3` |
| ScopeKey.is_personal | `t3` |
| Source | `t4` |
| PhraseQueryRequest | `t3` |
| Eligibility | `t3` |
| ScopeContext | `t3` |
| UpdateRequest codec round trip | `t4` |
| NewEntry sources | `t4` |
| tests/test_architecture.py | `t2`, `t5` |
| core/common imports only core/utils | `t1`, `t5` |
| no product names in core | `t1`, `t5` |

## 3. References

- **[[c1]]** `prior-artifact` `LLD 0c58cf30008b04b8 s1 contract details: UserId, UserLink, UserProvider and MachineUserProvider`
- **[[c2]]** `prior-artifact` `LLD 0c58cf30008b04b8 s1 data model changes: the four user fields, is_personal and Source.stated_by`
- **[[c3]]** `prior-artifact` `LLD 0c58cf30008b04b8 s1 error paths, edge cases and invariants to preserve`
- **[[c4]]** `prior-artifact` `LLD 0c58cf30008b04b8 s1 test strategy and acceptance mapping`
- **[[c5]]** `prior-artifact` `LLD 0c58cf30008b04b8 s1 migration steps and backward compatibility`
