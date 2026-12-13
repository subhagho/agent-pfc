<!-- insrc:artifact ISSUE-6c62b823426eff6e -->

# Fix four defects found in the module 1 self-review

## Reproduction

1) PhraseQueryRequest(paths=['src/a.py','drivers/aux.c'], ...) is refused as a whole, while modules_containing(['src/a.py','drivers/aux.c']) returns ('drivers','src','src/a.py') and simply leaves the reserved name out; a module-scope rule for a folder named aux cannot be stored. 2) Checkpoint(position=10).is_at_or_after(Checkpoint(position=5000)) is False for the same history file, so UpdateRequest and Change refuse every later update after the file is rewritten in place with smaller offsets. 3) require_identifier accepts 'CON', 'a.', 'x:y', ' a' and a right-to-left override character although its docstring says an accepted value is safe as a file or table name; none is safe on Windows. 4) copy.deepcopy(StoredVector) or a pickle round trip returns a vector whose values array is writable again.

## Root cause

1) The query contract validates every path with the strict reserved-name rule, while modules_containing skips such names, so the two disagree and the contract refuses what the lookup tolerates. 2) Checkpoint.is_at_or_after compares positions in common although its docstring says only the history reader compares them. 3) require_identifier checks only separators and control characters and does not reject Windows reserved names, trailing dot or space, colon or bidirectional control characters, so it does not deliver what its docstring claims. 4) StoredVector sets its values array read-only in its constructor, and copy and pickle rebuild the array without that flag.

## Fix intent

1) Accept such paths in a query and let the module lookup skip them; keep the strict rule where a name is stored. 2) Stop refusing a checkpoint that is behind the stored one in the same file, leave order to the history reader, and correct the Checkpoint docstring. 3) Make require_identifier refuse what is unsafe as a file or table name on Windows, Linux and macOS, so it matches its docstring. 4) Keep the values array read-only after copy.deepcopy and pickle.

## Citations

- **[[c1]]** `code` `src/agent_pfc/core/common/contract_query.py:37`
- **[[c2]]** `code` `src/agent_pfc/core/identity/modules.py:9`
- **[[c3]]** `code` `src/agent_pfc/core/common/checkpoints.py:36`
- **[[c4]]** `code` `src/agent_pfc/core/utils/validation.py:59`
- **[[c5]]** `code` `src/agent_pfc/core/common/storage.py:33`
