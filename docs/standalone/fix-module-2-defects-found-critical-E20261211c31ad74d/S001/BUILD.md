<!-- insrc:artifact BUILD-c31ad74db5d9b235-s1 -->

# Build (standalone) — Story s1

**Standalone:** yes  ·  **Created:** 2026-12-12T08:37:22.525Z  ·  **Updated:** 2026-12-12T12:52:50.314Z

**Commit:** 936e30d

## Summary

The eight fixes of the issue are built, then three faults a self-review found are fixed (commit 936e30d): a whole .part left by a download that stopped after its last byte now takes the final name with no request; a .part is named for its pin and the parts other pins left are removed by the next download; a lock wait below 0 is refused when the store is made. A test now kills a download part way and runs it again. Differs from the design: the part is <file>.<first 16 characters of the pin's checksum>.part, not <file>.part, so a .part left by the old store is removed, not continued; a bad revision is invalid_configuration, not invalid_input. Beyond the design: a compressed answer is refused, a linked .part is removed, and the lock wait defaults to 1 hour. Known limit: a process that waits for another's download says nothing while it waits. Resume was checked once against Hugging Face, before these three fixes. Not tested on Windows or Linux. No automated code review.

## Tasks validated

- ✓ `t1`
- ✓ `t2`
- ✓ `t3`
- ✓ `t4`
- ✓ `t5`
- ✓ `t6`
- ✓ `t7`
- ✓ `t8`

**Tests:** [TESTS.md](TESTS.md) — what the gate ran for each Task, and what each test case did.

## Changes

- `src/agent_pfc/core/common/models.py` — **insrc-build** (2026-12-12T12:52:50.314Z)
- `tests/test_models_fetcher.py` — **insrc-build** (2026-12-12T12:52:50.314Z)
- `tests/test_models_manifest.py` — **insrc-build** (2026-12-12T12:52:50.314Z)
- `tests/test_models_store.py` — **insrc-build** (2026-12-12T12:52:50.314Z)
- `src/agent_pfc/core/models/lock.py` — **insrc-build** (2026-12-12T12:52:50.314Z)
- `tests/test_models_lock.py` — **insrc-build** (2026-12-12T12:52:50.314Z)
- `src/agent_pfc/core/models/httpx_fetcher.py` — **insrc-build** (2026-12-12T12:52:50.314Z)
- `src/agent_pfc/core/models/store.py` — **insrc-build** (2026-12-12T12:52:50.314Z)
- `tests/https_host.py` — **insrc-build** (2026-12-12T12:52:50.314Z)
- `tests/test_models_packaging.py` — **insrc-build** (2026-12-12T12:52:50.314Z)
- `tests/test_models_resume.py` — **insrc-build** (2026-12-12T12:52:50.314Z)
