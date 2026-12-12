<!-- insrc:artifact ISSUE-c31ad74db5d9b235 -->

# Fix the module 2 defects found by the critical review

## Reproduction

Found by a read-only review of module 2 on 2026-12-10, from the code and the tests. (1) Start a download of the 3.3 GB Gemma file, kill the process at 2.5 GB, and start it again: the store deletes the .part file and fetches the 3.3 GB again. (2) A host answering one range with 503 or 429 fails the whole download, and the test at tests/test_models_fetcher.py pins that. (3) Two processes call ensure for a model that is absent: the second raises 'has a download in progress' instead of waiting for the first. (4) A manifest entry with revision 'main' loads, so the pin rests on the SHA-256 alone. (5) The redirect guard follows a redirect to any HTTPS host. (6) On Windows any OSError from msvcrt.locking is reported as a download in progress. (7) Replacing the cookie-stripping line in the redirect guard with pass leaves all 48 fetcher tests passing (reproduced by the reviewer), and the fetcher tests use only httpx.MockTransport. (8) Whether manifest.toml is in a built wheel has not been checked.

## Root cause

(1) LocalModelStore._download unlinks any .part and creates an empty one while holding the lock, so the resume of HttpxFetcher works only inside one process. (2) HttpxFetcher._download retries only httpx.TransportError; a 429 or 5xx status is raised at once. (3) try_lock returns False when the lock is held and _download raises on it, although its comment says the process waited. (4) ManifestEntry.revision is checked as non-blank text, and the URL is built with quote(revision, safe='') which leaves dots alone. (5) The request hook _guard refuses non-HTTPS URLs only. (6) lock.py returns False for any OSError from msvcrt.locking. (7) The cookie test sets its cookie on a path the redirect does not share, so the line cannot matter; no test uses a real server. (8) Nothing builds a wheel in the tests.

## Fix intent

Keep a partly written download between runs and continue it from its size, checking the whole file against the pin at the end and starting again if the check fails. Retry a range after 429 and 5xx answers, a bounded number of times and honouring Retry-After up to a cap. Make a process that finds the lock held wait for it for a bounded time and then look at the file again, failing only if the wait runs out. Accept only a full commit hash as a revision and put it in the URL safely. Limit what a redirect may reach, or state in the design and test that the SHA-256 is the safeguard. On Windows treat only lock-contention errors as 'held by another' and report others as they are. Add tests that fail when the cookie guard is removed, and tests against a local HTTP server for a short body, a body compressed against Accept-Encoding identity, and a redirect that carries a Range. Check that manifest.toml is in a built wheel. Out of scope: letting configuration add models beyond the packaged pins, and Windows and Linux runtime verification.

## Citations

- **[[c1]]** `code` `src/agent_pfc/core/models/store.py:40-62`
- **[[c2]]** `code` `src/agent_pfc/core/models/httpx_fetcher.py:105-140`
- **[[c3]]** `code` `src/agent_pfc/core/models/lock.py:31-36`
- **[[c4]]** `code` `src/agent_pfc/core/common/models.py:44-48`
- **[[c5]]** `code` `src/agent_pfc/core/models/httpx_fetcher.py:209-213`
- **[[c6]]** `code` `tests/test_models_fetcher.py:88-105`
- **[[c7]]** `doc` `docs/REQUIREMENTS.md#13-modules-to-design`
