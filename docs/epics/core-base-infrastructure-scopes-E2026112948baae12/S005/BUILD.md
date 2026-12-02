<!-- insrc:artifact BUILD-48baae126251975e-s5 -->

# Build (plan-driven) — Story s5

**Standalone:** no  ·  **Created:** 2026-12-02T04:38:46.950Z  ·  **Updated:** 2026-12-02T05:40:08.910Z

**Commit:** de2a6e7

## Summary

Epic impact: s1's Failure, FailureKind and require_text are used unchanged (the shared Failure now replaces EmbeddingBackendError and ValueError in embedding); s2's settings and s6's model choices are not touched; s3's identity code is not touched. tests/test_architecture.py, whose import table s1 set and s3 extended, loses the embeddings entry and its boundary examples now use a worker package; every rule stays tested; the whole suite (973 passed, 2 skipped) and mypy pass. Story s5/t1 moves the embedder protocol, a self-checking EncoderFingerprint (optional digest and quantization, provider/model name), encode_query, vector checks and the cache (key also covers query vs stored text) into the core, and deletes src/agent_pfc/embeddings. A follow-up commit, from the builder's self-review, makes the identity refuse a dtype of non-native byte order and keep one canonical spelling per type, and makes require_texts refuse a non-text item with invalid_input.

## Tasks validated

- ✓ `t1`
- ✓ `t2`
- ✓ `t3`
- ✓ `t4`
- ✓ `t5`

**Tests:** [TESTS.md](TESTS.md) — what the gate ran for each Task, and what each test case did.

## Changes

- `src/agent_pfc/core/cache/__init__.py` — **insrc-build** (2026-12-02T05:40:08.910Z)
- `src/agent_pfc/core/cache/embedding/__init__.py` — **insrc-build** (2026-12-02T05:40:08.910Z)
- `src/agent_pfc/core/cache/embedding/cache.py` — **insrc-build** (2026-12-02T05:40:08.910Z)
- `src/agent_pfc/core/common/embedding.py` — **insrc-build** (2026-12-02T05:40:08.910Z)
- `src/agent_pfc/core/utils/vectors.py` — **insrc-build** (2026-12-02T05:40:08.910Z)
- `src/agent_pfc/embeddings/__init__.py` — **insrc-build** (2026-12-02T05:40:08.910Z)
- `src/agent_pfc/embeddings/errors.py` — **insrc-build** (2026-12-02T05:40:08.910Z)
- `src/agent_pfc/embeddings/protocol.py` — **insrc-build** (2026-12-02T05:40:08.910Z)
- `tests/fake_embedder.py` — **insrc-build** (2026-12-02T05:40:08.910Z)
- `tests/test_architecture.py` — **insrc-build** (2026-12-02T05:40:08.910Z)
- `tests/test_embedding.py` — **insrc-build** (2026-12-02T05:40:08.910Z)
- `tests/test_embedding_cache.py` — **insrc-build** (2026-12-02T05:40:08.910Z)
- `README.md` — **insrc-build** (2026-12-02T05:40:08.910Z)
- `src/agent_pfc/core/common/settings.py` — **insrc-build** (2026-12-02T05:40:08.910Z)
- `tests/test_config.py` — **insrc-build** (2026-12-02T05:40:08.910Z)
- `tests/test_settings.py` — **insrc-build** (2026-12-02T05:40:08.910Z)
- `src/agent_pfc/core/common/extraction.py` — **insrc-build** (2026-12-02T05:40:08.910Z)
- `src/agent_pfc/core/common/inference.py` — **insrc-build** (2026-12-02T05:40:08.910Z)
- `tests/test_extraction_definitions.py` — **insrc-build** (2026-12-02T05:40:08.910Z)
- `tests/test_model_interfaces.py` — **insrc-build** (2026-12-02T05:40:08.910Z)
- `src/agent_pfc/core/common/storage.py` — **insrc-build** (2026-12-02T05:40:08.910Z)
- `tests/test_storage_definitions.py` — **insrc-build** (2026-12-02T05:40:08.910Z)
- `tests/test_storage_interfaces.py` — **insrc-build** (2026-12-02T05:40:08.910Z)
