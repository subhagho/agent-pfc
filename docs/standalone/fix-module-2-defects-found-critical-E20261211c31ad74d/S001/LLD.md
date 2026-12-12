<!-- insrc:artifact LLD-c31ad74db5d9b235-s1 -->

# LLD: STORY-c31ad74db5d9b235-s1 — Fix the module 2 defects found by the critical review (ISSUE-c31ad74db5d9b235)

## Summary

**Epic:** `fix-module-2-defects-found-critical`
**HLD base run:** `wf-1797055408208-zxsklc`
**HLD effective hash:** `6ddf11e15c53...`

A download that was interrupted is continued from the bytes already on disk, instead of starting from zero, and the finished file is still checked against the pin; if a continued file fails the check it is fetched once more from the start. A range that gets a 429 or 5xx answer is asked for again a bounded number of times, waiting as long as the host's Retry-After says up to a cap. A second process that finds the lock held waits for it for a bounded time and then looks at the file again. A revision must be a full commit hash. The redirect rule is stated and tested, the Windows lock reports only contention as held, and tests run against a real local HTTPS server and against a built wheel.

## Contents

1. [Epic impact analysis](#1-epic-impact-analysis)
2. [HLD context](#2-hld-context)
3. [Contract details](#3-contract-details)
4. [Data model changes](#4-data-model-changes)
5. [Error paths](#5-error-paths)
6. [Test strategy](#6-test-strategy)
7. [Migration](#7-migration)
8. [Alternatives considered](#8-alternatives-considered)
9. [References](#9-references)
10. [Open questions](#10-open-questions)

## 1. Epic impact analysis

**Does not apply**: Standalone Story; no other Story of this Epic has an approved BUILD.

## 2. HLD context

**Framework:** Standalone feature — no parent HLD. Design directly against the repo, grounded on the s1 analyze passes. There are no HLD shared contracts to honour.
**Rollout phase:** standalone

## 3. Contract details

**Surface level:** internal-shared

### 3.1 `LocalModelStore.ensure`

```typescript
def ensure(self, choice: ModelChoice) -> PurePath
```

**Parameters:**
- `choice: ModelChoice` — The local model to make present.

**Returns:** `PurePath` — The path of the file, whose SHA-256 equals its pin.

**Errors:**
- `Failure(backend_failed)` when The download fails, the lock is still held after the wait, or the file has the wrong checksum after a download that started from zero.
- `Failure(invalid_configuration)` when The choice is external or not in the manifest.

**Preconditions:**
- The choice is local and listed in the manifest.

**Postconditions:**
- On success the file at the returned path has the pinned SHA-256.
- A .part left by an interrupted download is kept and continued, not deleted.
- A .part whose continued file fails the check is removed and fetched once from the start; a file that fails after a fetch from zero is not retried.

### 3.2 `HttpxFetcher.fetch`

```typescript
def fetch(self, entry: ManifestEntry, destination: PurePath) -> None
```

**Parameters:**
- `entry: ManifestEntry` — The pinned file to fetch.
- `destination: PurePath` — Where to write. If it holds the first bytes of the file, the fetch continues after them.

**Returns:** `None` — The destination holds the whole file as the host sent it; the bytes are not checked here.

**Errors:**
- `Failure(backend_failed)` when The host refuses access, answers an unexpected status, keeps answering 429 or 5xx after the retries, or the transfer keeps failing.
- `Failure(invalid_configuration)` when The provider is not supported.

**Preconditions:**
- The destination is absent, empty, or holds a prefix of the file.

**Postconditions:**
- A host that answers 416 to the continuing range, or answers 200 to a range, makes the fetch start again from byte 0.
- A 429 or 5xx answer is retried at most `retries` times, each wait being Retry-After seconds up to a cap, or the plain retry wait when the host gives none.

### 3.3 `try_lock`

```typescript
def try_lock(path: Path, wait: float = 0.0, poll: float = 0.1) -> Iterator[bool]
```

**Parameters:**
- `path: Path` — The lock file.
- `wait: float` _(optional)_ — Seconds to keep trying while another holder has it; 0 tries once.
- `poll: float` _(optional)_ — Seconds between tries.

**Returns:** `Iterator[bool]` — True while the lock is held; False when it was still held by another after the wait.

**Errors:**
- `OSError` when The file cannot be opened, or on Windows the locking call fails for a reason other than contention.

**Preconditions:**
- wait and poll are not negative.

**Postconditions:**
- The lock is released when the block ends or the process dies.

### 3.4 `ManifestEntry`

```typescript
ManifestEntry(*, provider: str, model: str, file: str, revision: str, sha256: str)
```

**Parameters:**
- `revision: str` — A full commit hash: 40 lowercase hexadecimal characters.

**Returns:** `ManifestEntry` — A frozen pin.

**Errors:**
- `Failure(invalid_input)` when The revision is anything other than 40 lowercase hexadecimal characters, such as a branch name or '..'; the message names the field and never repeats the value.

**Postconditions:**
- A revision that is accepted needs no quoting in a URL.

### 3.5 `ModelFetcher`

```typescript
class ModelFetcher(Protocol): def fetch(self, entry: ManifestEntry, destination: PurePath) -> None
```

**Returns:** `None` — Unchanged.

**Preconditions:**
- The destination may hold the first bytes of the file.

**Postconditions:**
- Only the docstring of the protocol changes: it says a fetcher continues after the bytes it finds, or starts again from zero when it cannot.

## 4. Data model changes

### 4.1 `ManifestEntry` — invariant-change

revision is accepted only as 40 lowercase hexadecimal characters, in place of any non-blank text without whitespace. Both packaged pins already are such hashes. No field is added, removed or renamed, so the dataclass stays compatible; only a manifest that held a branch name stops loading.

```
revision: non-blank text -> 40 lowercase hex characters
```

**Call sites:**
- `src/agent_pfc/core/common/models.py:21-51`
- `src/agent_pfc/core/models/manifest.py:70-78`
- `src/agent_pfc/core/models/manifest.toml:11-20`
- `src/agent_pfc/core/models/httpx_fetcher.py:65-72`

### 4.2 `LocalModelStore part file` — invariant-change

The <file>.part is no longer removed at the start of a download. It is kept while the lock is free of other holders and while the download is interrupted, continued by the next run, and removed after a successful replace or after a continued file fails the check.

**Call sites:**
- `src/agent_pfc/core/models/store.py:46-69`
- `tests/test_models_store.py`

### 4.3 `HttpxFetcher` — field-add

Two keyword parameters are added with defaults: host (default the Hugging Face URL) so a test can aim the fetcher at a local server, and max_retry_after (seconds, default 60) for the cap on a Retry-After wait. The redirect guard keeps its HTTPS-only rule; a redirect may reach any HTTPS host and carries only the Range and Accept-Encoding headers, with no cookie and no credential, and the SHA-256 check is what makes a file from there safe to keep.

**Call sites:**
- `tests/live/check_models.py:65`
- `tests/test_models_fetcher.py`

## 5. Error paths

**Error cases**

- **The process is killed at 2.5 GB of 3.3 GB and started again** (recoverable)
  - Detection: The store finds <file>.part with a size greater than 0 after taking the lock; the fetcher opens it for append and asks for bytes=<size>-.
  - Response: The download continues from the size of the .part and the whole file is checked against the SHA-256 at the end.
  - User impact: Only the missing 0.8 GB is fetched.
- **A continued .part is wrong: an earlier run wrote bad bytes, or the file changed** (recoverable)
  - Detection: After the fetch the store's digest of the part differs from the pin and the part held bytes before the fetch began.
  - Response: The part is removed and the file is fetched once from byte 0; if that file also fails the check the store raises backend_failed 'was downloaded with the wrong checksum'.
  - User impact: One full download at most, then a clear failure.
- **The .part is complete or longer than the file** (recoverable)
  - Detection: The host answers 416 to the continuing range.
  - Response: The fetcher truncates the destination and starts from byte 0.
  - User impact: A fresh download instead of a stuck one.
- **The host answers 429 or 5xx to a range** (recoverable)
  - Detection: The status of the response is 429 or between 500 and 599 in HttpxFetcher._range.
  - Response: The range is asked for again up to `retries` times, waiting Retry-After seconds when the header is a whole number of seconds, capped at max_retry_after, or the plain retry wait otherwise; after the last retry the fetch fails with backend_failed naming the status.
  - User impact: A busy host does not fail the download at the first answer.
- **Retry-After is a date, negative, not a number, or very large** (recoverable)
  - Detection: The header does not parse as a non-negative whole number of seconds.
  - Response: The plain retry wait is used, and a number above the cap is cut to the cap.
  - User impact: No unbounded wait.
- **A second process calls ensure while the first is downloading** (recoverable)
  - Detection: try_lock returns False for the whole wait.
  - Response: try_lock waits up to the wait, polling; when it gets the lock the store hashes the file again and returns if it matches. If the wait runs out the store raises backend_failed 'has a download in progress'.
  - User impact: The second caller gets the finished file without a second download.
- **A manifest revision is a branch name, a short hash or a dotted segment** (terminal)
  - Detection: ManifestEntry.__post_init__ matches the revision against 40 lowercase hexadecimal characters.
  - Response: invalid_input naming revision, never the value; the manifest loader reports it under the entry.
  - User impact: The pin cannot rest on the SHA-256 alone.
- **On Windows msvcrt.locking fails for a reason other than contention** (terminal)
  - Detection: The OSError's errno is not EACCES or EDEADLK and its winerror is not 33.
  - Response: The OSError is raised and the store reports 'cannot be written'.
  - User impact: A real fault is not shown as a download in progress.
- **The host redirects to a different HTTPS host** (terminal)
  - Detection: The request hook sees an https URL.
  - Response: The redirect is followed with only the Range and Accept-Encoding headers, and the bytes are kept only if the SHA-256 matches; a redirect to a non-HTTPS URL is refused.
  - User impact: A wrong host cannot give a file that passes.

**Edge cases**

| Input | Expected |
| :--- | :--- |
| A .part of 0 bytes | The fetcher starts at byte 0 as for no file. |
| The host answers 200 to the continuing range | The fetcher truncates the part and takes the whole file from the start. |
| A revision of 40 uppercase hexadecimal characters | Refused: the rule is lowercase, as the host writes it. |
| A Retry-After of 0 | The range is asked for again at once and the retry still counts. |
| try_lock with wait 0 | One try, as before. |
| A manifest.toml missing from the built wheel | The wheel test fails and names the file. |

**Invariants to preserve**

- A file is accepted only when its SHA-256 equals the pin, and the check is on the whole file at the end; nothing about an earlier check is remembered. [[c2]]
- A download takes the final name only through os.replace after the part passed the check; a failure leaves what was at the path. [[c2]]
- A Failure never repeats a path, an OS error text or the value of a field. [[c2]]
- Only the fetcher module imports httpx, and the models package depends on common and utils only. [[c3]]
- The ModelFetcher protocol keeps its signature, and the existing fakes keep working. [[c1]]

## 6. Test strategy

**Test framework:** `pytest (pytest 8, with pytest-asyncio in strict mode); test files tests/test_*.py, run with .venv/bin/python -m pytest -q; mypy . for types.`

**Test levels**

- **unit** — Each rule on its own, with a mock transport, a fake fetcher and a tmp_path folder
  - Subjects: `ManifestEntry accepts only a 40 lowercase hexadecimal revision, and the error never repeats it`, `try_lock waits for a holder up to its wait and then yields False; wait 0 tries once`, `The Windows lock classifier counts EACCES, EDEADLK and winerror 33 as contention and nothing else`, `The Retry-After reader accepts whole seconds, caps them, and falls back to the plain wait`, `LocalModelStore keeps a .part, hands it to the fetcher, refetches once from zero when a continued part fails the check, and fails when a fetch from zero fails it`, `ModelFetcher docstring states the continue rule`
  - Fixtures: `tmp_path`, `httpx.MockTransport`, `a fake ModelFetcher that records the size of the destination it was given`
- **integration** — The fetcher against a real local HTTPS server, and the package against a built wheel
  - Subjects: `HttpxFetcher resumes a partial file from its size against a local server that honours ranges`, `HttpxFetcher retries 429 and 503 and honours Retry-After against a local server`, `HttpxFetcher with a short body, a body compressed against Accept-Encoding identity, and a redirect that carries a Range`, `A cookie set while redirecting is not sent back: the test fails when the cookie line is replaced with pass`, `Two processes call ensure for an absent model and the second waits and gets the file`, `A built wheel holds manifest.toml and load_packaged_manifest reads it`, `tests/: the whole test suite passes`
  - Fixtures: `A local HTTPS server in a thread with a certificate made by the openssl command and trusted through SSL_CERT_FILE; the test is skipped, and says so, when openssl is not on the path`, `uv build --wheel into a tmp_path; skipped, and says so, when the build cannot run`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_models_store.py: a killed download is continued from the .part and not started again`, `tests/test_models_fetcher.py: a fetch against a local server continues from the size of the destination`, `tests/test_models_store.py: a continued part that fails the check is fetched once from the start` |
| `ac2` | `tests/test_models_fetcher.py: a range answered 429 or 503 is asked for again, honouring Retry-After up to the cap, and fails after the retries` |
| `ac3` | `tests/test_models_lock.py: try_lock waits for a holder and yields False when the wait runs out`, `tests/test_models_store.py: a second ensure waits for the first and returns its file` |
| `ac4` | `tests/test_models_manifest.py: a revision that is not a 40 character lowercase hash is refused without repeating it` |
| `ac5` | `tests/test_models_fetcher.py: a cookie set while redirecting is not sent back`, `tests/test_models_fetcher.py: a redirect to another HTTPS host carries only the Range and Accept-Encoding headers` |
| `ac6` | `tests/test_models_lock.py: only lock contention errors are reported as held by another` |
| `ac7` | `tests/test_models_fetcher.py: a short body, a compressed body and a redirect with a Range, against a local HTTPS server` |
| `ac8` | `tests/test_models_packaging.py: a built wheel holds manifest.toml and the manifest loads from it` |

## 7. Migration

**State before:** A killed download restarts from zero because the store deletes any .part under the lock (c2). The fetcher retries only transport errors, so a 429 or 5xx fails at once. A second process that finds the lock held fails instead of waiting. A manifest revision is any non-blank text without whitespace. The redirect guard refuses non-HTTPS URLs only, and the fetcher tests use a mock transport only. The Windows lock reports any OSError as held by another. Nothing checks the built wheel (c2, c3).

**State after:** A .part is kept and continued from its size, and a continued file that fails the check is fetched once from the start. 429 and 5xx answers are retried with a capped Retry-After. A second process waits for the lock for a bounded time and then looks at the file again. A revision is a 40-character lowercase commit hash. The redirect rule is stated and tested, only lock contention is reported as held on Windows, and tests run against a local HTTPS server and a built wheel.

**Zero downtime:** yes — **Data rewrite:** no

**Steps**

1. Narrow the manifest revision to a 40-character lowercase hash and update its tests; both packaged pins already pass. — ↩ rollbackable
2. Add the bounded wait to the lock and the contention-only rule for Windows, with the wait defaulting to no wait so existing callers behave as before. — ↩ rollbackable
3. Teach the fetcher to continue from the size of the destination, to start again on a 416 or a 200 answer, to retry 429 and 5xx with a capped Retry-After, and to take a host parameter for tests; update the fetcher test that pinned a 503 failing at once. — ↩ rollbackable _(needs: `Step 1 done: the revision is safe to put in a URL unquoted`)_
4. Make the store keep the .part, wait for the lock, and fetch once from the start when a continued part fails the check; state the continue rule in the ModelFetcher docstring. — ↩ rollbackable _(needs: `Steps 2 and 3 done`)_
5. Add the local HTTPS server tests, the cookie-guard test that fails when the guard line is removed, and the built-wheel test. — ↩ rollbackable

**Backward compat:** ManifestEntry now refuses a revision that is not a 40-character lowercase hash, so a manifest that names a branch stops loading; the two packaged pins are hashes, and configuration cannot add models, so no stored data is affected. A .part left by the old store, which always started from an empty file, is a prefix of the file or empty, so the new store continues it, and the end check catches a bad one. The ModelFetcher signature, the store's ensure and the try_lock default (no wait) are unchanged, and the existing fakes keep working.

## 8. Alternatives considered

### 8.1 a1: Fix in place, protocol unchanged

Change the five modules where the defects are; the ModelFetcher protocol keeps its signature and a fetcher resumes from the size of the file at the destination.

The store stops deleting a .part and passes it to the fetcher as it is; HttpxFetcher reads the size of the destination, asks for the next range from there and keeps the size check at the end. The fetcher retries 429 and 5xx per range with a bounded count and a capped Retry-After. try_lock gains a bounded wait (a timeout and a poll interval), and the store waits, looks at the file again, and fails only when the wait runs out. ManifestEntry accepts only a 40-character lowercase hex commit. The redirect guard keeps its scheme check and the design states, with a test, that the SHA-256 is the safeguard for where the bytes come from. The Windows lock reports only contention errors as held. Tests use a local HTTP server and a mutation-proof cookie test; a test builds the wheel and looks for manifest.toml.

**Rejected because:** Meets every fix but leaves the resume rule unwritten in the shared protocol, which a second fetcher author would miss (partial on keep-protocol-compatible).

### 8.2 a2: Fix in place, protocol states the resume — **CHOSEN**

As a1, but the ModelFetcher docstring and a contract test state that the destination may hold the first bytes of the file and the fetcher continues from them.

Same changes as a1 in the store, fetcher, lock and manifest. In addition the ModelFetcher protocol's docstring in src/agent_pfc/core/common/models.py says what a fetcher does with a non-empty destination, and a protocol-level test with a fake fetcher shows the store hands over the .part it found. The signature does not change.

### 8.3 a3: Explicit offset in the protocol

The store reads the size of the .part and passes it to fetch as a start offset.

ModelFetcher.fetch gains a start parameter: the number of bytes of the file already at the destination. The store computes it from the .part and the fetcher opens the destination for append at that offset. All other changes are as in a1.

**Rejected because:** Makes the resume explicit but breaks a shared protocol that nobody asked to change (violates keep-protocol-compatible).

### 8.4 a4: Extract retry and wait into their own modules

As a2, with the retry policy and the lock wait in modules of their own.

A retry-after parser and bounded retry policy go into a utils module, and the lock wait into lock.py as its own function that the store calls. httpx_fetcher.py keeps only the HTTP calls. Behaviour is as in a2.

**Rejected because:** Satisfies everything but adds modules for a few lines of logic each and raises a question about sharing the client's retry policy that nobody asked.

## 9. References

- **[[c1]]** `code` `src/agent_pfc/core/models/store.py:21-73` — "s1 symbol.locate: LocalModelStore, HttpxFetcher, try_lock and ManifestEntry located; the graph lists no callers, grep finds the store used in tests/live/check_models.py"
- **[[c2]]** `code` `src/agent_pfc/core/models/store.py:46-69` — "_download unlinks any .part, takes the lock, checks the digest and replaces the file"
- **[[c3]]** `code` `tests/test_architecture.py:801` — "s1 test.locate: only the transport and fetcher modules import httpx; the models package depends on common and utils only"
- **[[c4]]** `step-output` `s3` — "a2 wins on five criteria"

## 10. Open questions

- dm1 partial: the call sites come from my own reading and grep; the analyzer's call graph listed no callers of LocalModelStore or try_lock, which grep contradicts.
- ep3 partial: the invariants cite c1 to c3, which rest on direct reading and grep and not on analyzer call-graph evidence.
- ts1 partial: the Story has no acceptance criteria; ac1 to ac8 are the fixes of the issue.
- alt2 partial: no Story criteria, Epic constraints or shared contracts exist to score against; the alternatives were scored against five criteria taken from the issue's fix groups and the protocol-compatibility rule.
- Should HttpxFetcher take a host parameter so tests can aim it at a local HTTPS server, or should the tests use the mock transport only? The design adds the parameter (default the Hugging Face URL), which widens the constructor by one keyword.
- The built-wheel and local-server tests need `uv build` and `openssl` on the path. When either is missing the test is skipped with a stated reason and the whole-suite test still passes: is a skip acceptable, or must the test fail when the tool is missing?

## Resolved questions

- `q043cf9d6` — dm1 partial: the call sites come from my own reading and grep; the analyzer's call graph listed no callers of LocalModelStore or try_lock, which grep contradicts.
  - **resolved**: Verify callers manually — User approved the LLD on grep evidence: store.py calls try_lock, tests/live/check_models.py builds LocalModelStore with HttpxFetcher and load_packaged_manifest. The analyzer listed no callers after a re-index attempt; the daemon log shows 236 unresolved calls (no-candidate) in the cross-file resolver. _(2026-12-12T06:38:13.159Z)_
- `qa89988bd` — ep3 partial: the invariants cite c1 to c3, which rest on direct reading and grep and not on analyzer call-graph evidence.
  - **resolved**: Narrow the invariants — User chose to go on with grep and reading evidence; the invariants claim only what direct reading and grep establish. _(2026-12-12T06:39:01.646Z)_
- `qa04821e2` — ts1 partial: the Story has no acceptance criteria; ac1 to ac8 are the fixes of the issue.
  - **resolved**: Adopt issue criteria — User chose the issue's fixes as the criteria: ac1 to ac8, each proved by its own test. _(2026-12-12T06:39:42.142Z)_
- `q20ce4d37` — alt2 partial: no Story criteria, Epic constraints or shared contracts exist to score against; the alternatives were scored against five criteria taken from the issue's fix groups and the protocol-compatibility rule.
  - **resolved**: Accept explicit proxy criteria — User chose to score only the issue's fixes; there are no Epic constraints or shared contracts for this standalone story. _(2026-12-12T06:40:08.245Z)_
- `q0afd5e8b` — Should HttpxFetcher take a host parameter so tests can aim it at a local HTTPS server, or should the tests use the mock transport only? The design adds the parameter (default the Hugging Face URL), which widens the constructor by one keyword.
  - **resolved**: Configurable host — User chose to add the host parameter, default the Hugging Face URL, so tests can use a local HTTPS server. _(2026-12-12T06:40:25.768Z)_
- `q1171cbfb` — The built-wheel and local-server tests need `uv build` and `openssl` on the path. When either is missing the test is skipped with a stated reason and the whole-suite test still passes: is a skip acceptable, or must the test fail when the tool is missing?
  - **resolved**: Allow explicit skips — User chose to skip with a stated reason when openssl or uv build is missing. _(2026-12-12T06:40:37.013Z)_

## Citations

- **[[c1]]** `code` `src/agent_pfc/core/models/store.py:21-73` — "s1 symbol.locate: LocalModelStore, HttpxFetcher, try_lock and ManifestEntry located; the graph lists no callers, grep finds the store used in tests/live/check_models.py"
- **[[c2]]** `code` `src/agent_pfc/core/models/store.py:46-69` — "_download unlinks any .part, takes the lock, checks the digest and replaces the file"
- **[[c3]]** `code` `tests/test_architecture.py:801` — "s1 test.locate: only the transport and fetcher modules import httpx; the models package depends on common and utils only"
- **[[c4]]** `step-output` `s3` — "a2 wins on five criteria"
