<!-- insrc:artifact BUILD-9bcc3bd977813122-s1 -->

# Build (standalone trivial) — Story s1

**Size class:** trivial  ·  **Standalone:** yes  ·  **Created:** 2026-11-30T07:59:08.930Z  ·  **Updated:** 2026-11-30T07:59:51.913Z

**Commit:** fa18f97

## Scope

Reject text that cannot be encoded as UTF-8, and NUL characters, in the shared text check.

Reproduction: a repository registration whose path holds a NUL character is accepted, and a source whose agent name holds a lone surrogate (U+DCFF) is accepted and then cannot be encoded as UTF-8. Expected: both are refused when the value is created, with an invalid_input failure naming the field.

Root cause: require_text accepts any string with something other than whitespace in it.

Fix intent: the shared text check refuses text that cannot be encoded as UTF-8 and text containing a NUL character, with an invalid_input failure that names the field and does not repeat the value, so every definition, setting and request that uses it refuses both. Values are refused, not cleaned.

## Triage rationale

Triage: bugfix, small. One shared function gains two rejections; the callers need no change and the approach is decided. The owner approved building it with the trivial label, which is how insrc routes a small bug fix without a design.

## Summary

Fixes ISSUE-9bcc3bd977813122 (triaged as a small bug fix; built under the trivial label, as insrc routes it, on the owner's approval). require_text now refuses a NUL character and text UTF-8 cannot encode, naming the field without quoting the value. The separate NUL checks in the relative-path check and the log directory setting are removed as covered. Other libraries' log messages are unaffected, but a record whose event or logger name holds such a character is now refused and lost until the pending s2 revision. mypy, the whole test suite (498 tests, on both pytest installs) and ruff check pass, verified on macOS only; checked by the builder, not by an independent review.

## Tasks validated

- ✓ `s1`

**Tests:** [TESTS.md](TESTS.md) — what the gate ran for each Task, and what each test case did.

## Changes

- `src/agent_pfc/core/common/settings.py` — **insrc-build** (2026-11-30T07:59:51.913Z)
- `src/agent_pfc/core/utils/validation.py` — **insrc-build** (2026-11-30T07:59:51.913Z)
- `tests/test_config.py` — **insrc-build** (2026-11-30T07:59:51.913Z)
- `tests/test_entries.py` — **insrc-build** (2026-11-30T07:59:51.913Z)
- `tests/test_projects.py` — **insrc-build** (2026-11-30T07:59:51.913Z)
- `tests/test_validation.py` — **insrc-build** (2026-11-30T07:59:51.913Z)
