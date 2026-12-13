<!-- insrc:artifact BUILD-e82383a5aef06ae7-s1 -->

# Build (standalone trivial) — Story s1

**Size class:** trivial  ·  **Standalone:** yes  ·  **Created:** 2026-12-10T09:00:43.528Z  ·  **Updated:** 2026-12-10T09:15:15.487Z

**Commit:** 4fc853a

## Scope

Download model files in ranged chunks so a large file gets through a buffering proxy: HttpxFetcher.fetch downloads as ranged requests with per-chunk resume and bounded retries, checks Content-Range and the total size, falls back to the whole body when the host answers 200, stays HTTPS-only and credential-free; and the manifest.toml header comment says both files were downloaded and hashed against the pins (no pin changed). ModelFetcher protocol and the store are unchanged.

## Triage rationale

A defect in approved module 2 code: one streamed GET never answers behind a buffering proxy for a 3.3 GB file; one method in one module plus tests; protocol and store unchanged.

## Summary

Module 2 fix (issue e82383a5aef06ae7), commits abca37f, 2bbfc17 and the retry-bound commit after it: HttpxFetcher.fetch now downloads in ranged requests instead of one streamed GET. It asks for 64 MiB at a time (Range: bytes=a-b, Accept-Encoding identity, no credentials, HTTPS-only as before), appends each answer to the destination, and when a range times out, drops, or ends early it asks again from the last byte written. RETRIES ARE BOUNDED FOR EACH RANGE, as the issue says: every failed attempt counts against its range whatever it wrote, up to retries (default 3) more attempts, and only a range that is written whole starts the count again for the next; 2 s wait between attempts. (An earlier version reset the count whenever a byte arrived; the validation gate found that unbounded within a range and it was changed.) It checks every 206 against the range asked for (Content-Range must start where asked, end no later than asked, stay inside the size), refuses a body longer than its range, and when the host answers 200 (no range support) it writes the whole body from the start. The size of the file is kept as soon as the first answer states it, so a range asked for again after an interrupted first answer is held to it and a changed size is refused. Other statuses fail as before (401/403 refused, others by code); no message repeats the cause. Constructor gained range_bytes, retries and retry_wait (refused when not positive or negative). The manifest.toml header comment now says both files were downloaded and their SHA-256 equals the pin; no pin changed. The ModelFetcher protocol, the store and its tests are untouched. Tests (tests/test_models_fetcher.py, 48): ranges asked and file whole, exact multiple of the range, file smaller than a range, host ignoring ranges, timeout retried, break-off resumed from the last byte written, early end retried, attempts bounded with the waits asked for, count kept for each range, an attempt that wrote bytes still counts (new, fails on the earlier code), eight kinds of wrong Content-Range refused, size change refused, size stated by an interrupted first answer still holds, over-long body refused, later 200 restarts the file, 500 not retried, bad options refused. Mutation checks: removing each guard fails or hangs a test. Live, on this machine behind its TLS-intercepting proxy, with the default HttpxFetcher() (30 s timeout, 64 MiB ranges) into a fresh folder through LocalModelStore.ensure, run after the size-holding commit and before the retry-bound commit (which changes only the failure path): the 639,150,592-byte Qwen3 file in 17 s and the 3,349,516,256-byte Gemma file in 112 s, each accepted by the store's check against its pin; this is the case that failed after 30 s and after 300 s before the fix. Full suite 1885 passed, 2 skipped; mypy clean. Not done: the proxy-buffering cause was not confirmed on the proxy; the Windows lock branch; resuming a download that died in an earlier process (the store still restarts a .part), outside this issue's scope.

## Tasks validated

- ✓ `s1`

**Tests:** [TESTS.md](TESTS.md) — what the gate ran for each Task, and what each test case did.

## Changes

- `src/agent_pfc/core/models/httpx_fetcher.py` — **insrc-build** (2026-12-10T09:15:15.487Z)
- `src/agent_pfc/core/models/manifest.toml` — **insrc-build** (2026-12-10T09:15:15.487Z)
- `tests/test_models_fetcher.py` — **insrc-build** (2026-12-10T09:15:15.487Z)
