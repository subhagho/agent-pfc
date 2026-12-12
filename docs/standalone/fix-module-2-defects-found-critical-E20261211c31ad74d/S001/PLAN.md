<!-- insrc:artifact PLAN-c31ad74db5d9b235-s1 -->

# Plan: STORY-c31ad74db5d9b235-s1

## Summary

**Epic:** `fix-module-2-defects-found-critical`
**LLD run:** `wf-1797055408208-zxsklc`
**LLD effective hash:** `6ddf11e15c53...`

The build changes five source files in small steps: the manifest revision rule, the lock, the fetcher's retry, then its resume, then the store that ties them together. After that it adds a local HTTPS server for the tests, the redirect rule in the code and its tests, and a built-wheel check, and ends with the whole suite. Each step ends with its own named tests, and the last one proves nothing was dropped.

## Contents

1. [Epic impact analysis](#1-epic-impact-analysis)
2. [Tasks](#2-tasks)
3. [Test-strategy coverage](#3-test-strategy-coverage)
4. [References](#4-references)

## 1. Epic impact analysis

**Does not apply**: Standalone Story; no other Story of this Epic has an approved BUILD.

## 2. Tasks

| # | Task | Size | Status | Depends on | Tests | Derived from |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | **`t1`** Accept only a full commit hash as a revision | S | approved r1 | — | unit: ManifestEntry accepts only a 40 lowercase hexadecimal revision, and the error never repeats it | [[c1]] [[c2]] [[c4]] |
| 2 | **`t2`** Let try_lock wait, and report only contention as held | M | approved r1 | — | unit: try_lock waits for a holder up to its wait and then yields False; wait 0 tries once; unit: The Windows lock classifier counts EACCES, EDEADLK and winerror 33 as contention and nothing else | [[c1]] [[c3]] [[c4]] |
| 3 | **`t3`** Retry a range after 429 and 5xx answers | M | approved r1 | — | unit: The Retry-After reader accepts whole seconds, caps them, and falls back to the plain wait | [[c1]] [[c2]] [[c3]] |
| 4 | **`t4`** Continue a download from the bytes already on disk | M | approved r1 | `t3` | unit: ModelFetcher docstring states the continue rule | [[c1]] [[c2]] [[c3]] [[c4]] |
| 5 | **`t5`** Keep the part file, wait for the lock, and refetch once on a failed check | M | approved r1 | `t2`, `t4` | unit: LocalModelStore keeps a .part, hands it to the fetcher, refetches once from zero when a continued part fails the check, and fails when a fetch from zero fails it; integration: Two processes call ensure for an absent model and the second waits and gets the file | [[c1]] [[c2]] [[c3]] [[c4]] |
| 6 | **`t6`** Add the host parameter and test resume, retry and bad bodies against a local HTTPS server | M | approved r1 | `t3`, `t4` | integration: HttpxFetcher resumes a partial file from its size against a local server that honours ranges; integration: HttpxFetcher retries 429 and 503 and honours Retry-After against a local server; integration: HttpxFetcher with a short body, a body compressed against Accept-Encoding identity, and a redirect that carries a Range | [[c1]] [[c2]] [[c3]] [[c5]] |
| 7 | **`t7`** State and test the redirect rule against a local HTTPS server | M | approved r1 | `t6` | integration: A cookie set while redirecting is not sent back: the test fails when the cookie line is replaced with pass; integration: HttpxFetcher with a short body, a body compressed against Accept-Encoding identity, and a redirect that carries a Range | [[c1]] [[c2]] [[c3]] [[c5]] |
| 8 | **`t8`** Check the built wheel, then the whole suite | S | approved r1 | `t1`, `t2`, `t3`, `t4`, `t5`, `t6`, `t7` | integration: A built wheel holds manifest.toml and load_packaged_manifest reads it; integration: tests/: the whole test suite passes | [[c1]] [[c4]] [[c5]] |

### 2.1 TASK-c31ad74db5d9b235-s1-t1 — Accept only a full commit hash as a revision

Make ManifestEntry refuse any revision that is not 40 lowercase hexadecimal characters, naming the field and never the value, and move the tests that used another revision to a hash.

**Acceptance checks:**
- A revision of a branch name, a short hash, 'refs/pr/1', '..' or 40 uppercase hexadecimal characters is refused with invalid_configuration naming revision, and the message never repeats the value
- Both packaged revisions still load, and the manifest loader reports a bad revision under its entry
- The existing tests that used revision 'abc123' and 'refs/pr/1' use a 40 character hash and still test what they tested

### 2.2 TASK-c31ad74db5d9b235-s1-t2 — Let try_lock wait, and report only contention as held

Give try_lock the wait and poll parameters, defaulting to one try, and make the Windows lock treat only contention errors as held by another; the classifier is a function that can be tested on any system.

**Acceptance checks:**
- try_lock(path) with no wait tries once, as before, and yields False when another holder has the lock
- try_lock with a wait keeps trying every poll seconds, yields True when the holder lets go within the wait, and yields False when the wait runs out
- A negative wait or poll is refused
- The Windows classifier counts errno EACCES, EDEADLK and winerror 33 as contention and every other OSError as an error that is raised
- The lock is released when the block ends

### 2.3 TASK-c31ad74db5d9b235-s1-t3 — Retry a range after 429 and 5xx answers

Make HttpxFetcher ask again for a range answered 429 or a 5xx status, a bounded number of times, waiting the Retry-After seconds up to a cap and the plain retry wait otherwise, and add the max_retry_after parameter; update the test that pinned a 503 failing at once.

**Acceptance checks:**
- A range answered 429 or 503 is asked for again up to retries times, then the fetch fails with backend_failed naming the status
- A Retry-After of whole seconds is waited, cut to max_retry_after, and any other value falls back to the plain retry wait; 0 asks again at once and still counts
- A status that is no answer to a range, such as 404, is still not asked for again
- max_retry_after is refused when negative; the constructor's other parameters and defaults are unchanged

### 2.4 TASK-c31ad74db5d9b235-s1-t4 — Continue a download from the bytes already on disk

Make HttpxFetcher open a destination that holds a prefix of the file for append, ask for the range from its size, and start again from byte 0 when the host answers 416 or 200; state the continue rule in the ModelFetcher docstring in common.

**Acceptance checks:**
- A destination of N bytes makes the first request ask for bytes=N- and the bytes written after it make the whole file
- A destination of 0 bytes behaves as an absent one
- A 416 to the continuing range, or a 200 to a range, truncates the destination and takes the file from byte 0
- The ModelFetcher docstring says a fetcher continues after the bytes it finds or starts again from zero, and the protocol's signature is unchanged

### 2.5 TASK-c31ad74db5d9b235-s1-t5 — Keep the part file, wait for the lock, and refetch once on a failed check

Make LocalModelStore keep a .part instead of deleting it, wait for the lock with a bounded wait before it looks at the file again, and, when a continued part fails the SHA-256 check, remove it and fetch once from byte 0; rewrite the two store tests whose behaviour the LLD reverses.

**Acceptance checks:**
- A .part left by an interrupted download is handed to the fetcher with its bytes, not deleted
- A second ensure that runs in a second thread while the first holds the lock waits, hashes the file again, and returns it, and the fetcher is called once; when the wait runs out it raises backend_failed 'has a download in progress'
- A continued part that fails the check is removed and fetched once from zero; a file that fails after a fetch from zero is refused with 'was downloaded with the wrong checksum' and not fetched a third time
- The final name is taken only through os.replace after the check, and a failed download leaves what was at the path

### 2.6 TASK-c31ad74db5d9b235-s1-t6 — Add the host parameter and test resume, retry and bad bodies against a local HTTPS server

Give HttpxFetcher the host parameter and add a test fixture of a local HTTPS server with a certificate made by openssl, then prove resume, retry, a short body and a body compressed against Accept-Encoding identity against it.

**Acceptance checks:**
- HttpxFetcher(host=...) sends its requests to that host, and the default is the Hugging Face URL
- Against the local server a fetch resumes from the size of a partial file, and retries a 429 and a 503 honouring Retry-After
- Against the local server a short body and a body compressed against Accept-Encoding identity each end in a backend failure or a whole file, as the fetcher's rules say, and never a silent partial file
- The tests are skipped, and say why, when openssl is not on the path

### 2.7 TASK-c31ad74db5d9b235-s1-t7 — State and test the redirect rule against a local HTTPS server

Reword the httpx_fetcher.py module docstring to state the redirect rule (HTTPS only, only Range and Accept-Encoding are sent, the SHA-256 is the safeguard), and add the redirect-with-Range, header and cookie tests; the cookie test must fail when the cookie-stripping line is replaced with pass.

**Acceptance checks:**
- A redirect to another HTTPS host carries the Range header and only the Range and Accept-Encoding headers, with no cookie and no credential
- Replacing the cookie-stripping line in the redirect guard with pass makes the cookie test fail
- A redirect to a URL that is not HTTPS is refused and not requested
- The module docstring states the redirect rule and says the SHA-256 is the safeguard for where the bytes come from

### 2.8 TASK-c31ad74db5d9b235-s1-t8 — Check the built wheel, then the whole suite

Add a test that builds the wheel with uv build and checks manifest.toml is in it and that the manifest loads from it, skipped with a stated reason when the build cannot run, and run the whole suite, mypy and the line limit.

**Acceptance checks:**
- A wheel built into a tmp_path holds agent_pfc/core/models/manifest.toml and the manifest read from it equals the packaged manifest
- The test is skipped, and says why, when uv build cannot run
- The new test modules (test_models_lock.py, test_models_packaging.py and the local-server tests) are collected by pytest, and the run on this machine reports how many of them were skipped
- The whole test suite passes, mypy reports no issues, and no line in src/ or tests/ is longer than 88 characters
- The architecture test still holds: only the fetcher module imports httpx and the models package depends on common and utils only

## 3. Test-strategy coverage

| LLD strategy item | Covered by |
| :--- | :--- |
| ManifestEntry accepts only a 40 lowercase hexadecimal revision, and the error never repeats it | `t1` |
| try_lock waits for a holder up to its wait and then yields False; wait 0 tries once | `t2` |
| The Windows lock classifier counts EACCES, EDEADLK and winerror 33 as contention and nothing else | `t2` |
| The Retry-After reader accepts whole seconds, caps them, and falls back to the plain wait | `t3` |
| LocalModelStore keeps a .part, hands it to the fetcher, refetches once from zero when a continued part fails the check, and fails when a fetch from zero fails it | `t5` |
| ModelFetcher docstring states the continue rule | `t4` |
| HttpxFetcher resumes a partial file from its size against a local server that honours ranges | `t6` |
| HttpxFetcher retries 429 and 503 and honours Retry-After against a local server | `t6` |
| HttpxFetcher with a short body, a body compressed against Accept-Encoding identity, and a redirect that carries a Range | `t6`, `t7` |
| A cookie set while redirecting is not sent back: the test fails when the cookie line is replaced with pass | `t7` |
| Two processes call ensure for an absent model and the second waits and gets the file | `t5` |
| A built wheel holds manifest.toml and load_packaged_manifest reads it | `t8` |
| tests/: the whole test suite passes | `t8` |

## 4. References

- **[[c1]]** `prior-artifact` `LLD s1 contractDetails: the API of ManifestEntry, try_lock, HttpxFetcher.fetch, LocalModelStore.ensure and ModelFetcher`
- **[[c2]]** `prior-artifact` `LLD s1 dataModelChanges: the revision rule, the part file rule and the HttpxFetcher parameters`
- **[[c3]]** `prior-artifact` `LLD s1 errorPaths: the error cases, edge cases and invariants to preserve`
- **[[c4]]** `prior-artifact` `LLD s1 migration: the five migration steps and the backward compatibility note`
- **[[c5]]** `prior-artifact` `LLD s1 testStrategy: the test levels and the acceptance mapping ac1 to ac8`
