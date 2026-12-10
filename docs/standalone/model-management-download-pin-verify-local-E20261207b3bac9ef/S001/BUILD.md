<!-- insrc:artifact BUILD-b3bac9ef0125bb29-s1 -->

# Build (standalone) — Story s1

**Standalone:** yes  ·  **Created:** 2026-12-07T13:43:16.112Z  ·  **Updated:** 2026-12-09T14:54:24.602Z

**Commit:** 0d8d7f7

## Summary

Packaging check (2026-12-08): `uv build --offline --wheel` succeeded and dist/agent_pfc-0.1.0-py3-none-any.whl (git-ignored) lists agent_pfc/core/models/manifest.toml. PIN REPORT, from response headers only (2026-12-08T14:27Z). Qwen/Qwen3-Embedding-0.6B-GGUF: x-repo-commit 370f27d7550e0def9b39c1f16d3fbaa13aa67728 EQUALS the manifest revision; x-linked-etag 06507c7b42688469c4e7298b0a1e16deff06caf291cf0a5b278c308249c3e439 EQUALS the manifest sha256. google/gemma-4-E2B-it-qat-q4_0-gguf: x-repo-commit 675cff42a74c774d6cb76f76d8eacb49b48c9b93 EQUALS the manifest revision; x-linked-etag fa401b55b07ee70a54c6dae3903c783a6e65064312529ea57175cb5f8dec6634 EQUALS the manifest sha256. For this header comparison the bytes of NEITHER file were downloaded or hashed. SEPARATE, EXTRA CHECK authorised by the owner in chat on 2026-12-09 ("yes, do both", answering a proposal to run one real Qwen download through this code): the Qwen3 Embedding file was downloaded through the shipped manifest, LocalModelStore and HttpxFetcher into a temporary folder: 639150592 bytes in 16.3 s; an independent `shasum -a 256` gave 06507c7b42688469c4e7298b0a1e16deff06caf291cf0a5b278c308249c3e439, equal to the pin; a second ensure re-hashed it in 0.2 s with no download. The Gemma bytes have still never been downloaded or hashed. This machine's TLS-intercepting proxy needed SSL_CERT_FILE pointed at its CA bundle for that run (certificate checking stayed on); without it the fetcher reports "the connection to the host failed". Reading of the LLD's "requests the URL of the pinned revision only": the fetcher asks huggingface.co for that URL and no other; the host serves a large file by a 302 to its content server, followed over HTTPS only with no credentials or cookie; a non-HTTPS redirect is refused and never requested; a same-host HTTPS redirect, if sent, would also be followed (looser than the LLD's wording). Other notes: (2) the store takes a lock file `<file>.lock` the LLD does not name; (3) the Windows branch of the lock has not been run; (4) ManifestEntry is in core/common, a placement the LLD left open; (5) ruff was not run (certificate error). Follow-ups from a self-review on 2026-12-09: the store checks the file again once the lock is held; the fetcher turns an unsupported proxy, a proxy missing its package and a missing certificate file into backend_failed; each has a test that fails without the change. Whole suite 1723 passed, 2 skipped; mypy clean.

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

- `src/agent_pfc/core/common/models.py` — **insrc-build** (2026-12-09T14:54:24.602Z)
- `tests/test_models_manifest.py` — **insrc-build** (2026-12-09T14:54:24.602Z)
- `src/agent_pfc/core/models/__init__.py` — **insrc-build** (2026-12-09T14:54:24.602Z)
- `src/agent_pfc/core/models/manifest.py` — **insrc-build** (2026-12-09T14:54:24.602Z)
- `src/agent_pfc/core/models/packaged.py` — **insrc-build** (2026-12-09T14:54:24.602Z)
- `tests/test_architecture.py` — **insrc-build** (2026-12-09T14:54:24.602Z)
- `src/agent_pfc/core/models/manifest.toml` — **insrc-build** (2026-12-09T14:54:24.602Z)
- `src/agent_pfc/core/models/store.py` — **insrc-build** (2026-12-09T14:54:24.602Z)
- `tests/test_models_store.py` — **insrc-build** (2026-12-09T14:54:24.602Z)
- `src/agent_pfc/core/models/lock.py` — **insrc-build** (2026-12-09T14:54:24.602Z)
- `src/agent_pfc/core/client/httpx_transport.py` — **insrc-build** (2026-12-09T14:54:24.602Z)
- `src/agent_pfc/core/models/httpx_fetcher.py` — **insrc-build** (2026-12-09T14:54:24.602Z)
- `tests/test_models_fetcher.py` — **insrc-build** (2026-12-09T14:54:24.602Z)
