<!-- insrc:artifact ISSUE-9bcc3bd977813122 -->

# Reject text that cannot be encoded as UTF-8, and NUL characters, in the shared text check

## Reproduction

Create a repository registration whose path is '/a' followed by a NUL character and 'b': it is accepted, although no file system takes such a path. Create a source whose agent name holds a lone surrogate (U+DCFF): it is accepted, and encoding that value as UTF-8 then raises UnicodeEncodeError. Expected: both are refused when the value is created, with an invalid_input failure naming the field. Observed on macOS with Python 3.12.

## Root cause

The shared check require_text accepts any string that has something other than whitespace in it. It looks at neither the characters' encodability nor NUL. Every definition that takes text uses it, directly or through the relative-path check, so they all accept such values. The relative-path check and the log directory setting each reject NUL on their own, which the other definitions do not.

## Fix intent

The shared text check refuses text that cannot be encoded as UTF-8 and text containing a NUL character, with an invalid_input failure that names the field and does not repeat the value, so every definition, setting and request that uses it refuses both. Values are refused, not cleaned.

## Citations

- **[[c1]]** `code` `src/agent_pfc/core/utils/validation.py:13-17`
- **[[c2]]** `code` `src/agent_pfc/core/common/projects.py:21`
- **[[c3]]** `code` `src/agent_pfc/core/common/settings.py:90`
- **[[c4]]** `stakeholder` `Owner decision of 2026-11-30: reject both in the shared text check`
