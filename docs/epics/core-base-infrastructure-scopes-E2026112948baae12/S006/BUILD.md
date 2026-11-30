<!-- insrc:artifact BUILD-48baae126251975e-s6 -->

# Build (plan-driven) — Story s6

**Standalone:** no  ·  **Created:** 2026-11-30T17:56:03.058Z  ·  **Updated:** 2026-11-30T18:50:20.055Z

**Commit:** f9ddfa0

## Summary

Epic impact: s6 replaces the model settings s2 built and keeps s2's loader rules: every failure is invalid_configuration naming the file and setting without its value, unknown names are rejected, an absent model table gives that whole default and a partial choice is never completed. s1's Failure, text check and relative path check are used unchanged, and s1's Provenance fields, including extraction_model, are not renamed. s3 is not touched. The whole suite of the earlier stories passes.

Story s6: the settings file names an inference model and an embedding model, each local or external with a provider and a model, a local one also with a file. models.inference.send_history, off by default, allows history to go to an external inference model; once true it stays in effect when the mode or provider changes. models.extraction and the source key are no longer accepted. Nothing calls or downloads a model, and no API key setting exists, as key handling is still proposed (M15).

Stricter than the approved design, from the builder's self-review and approved by the project owner: for a local choice the provider must also be a single relative name, and no part of provider, model or file may hold ':', because on Windows such a part joined on its own can leave the download folder. Reserved Windows device names, unknown providers and surrounding spaces in a provider are still accepted and are left to the model runtime. A bad local name may be reported in the shared check's words, as needing to be a relative path inside the project. There is no setting for a model revision or checksum (M9 is proposed), and an entry's provenance does not record a provider.

Verified on macOS only: the gate ran mypy and every test file; the builder also ran ruff check, which passed. The Windows path behaviour was checked only with Python's Windows path rules. README.md and the project summary in CLAUDE.md were updated in a separate commit. Test files other than the task's own are listed under the architecture test only so the gate runs the whole suite.

## Tasks validated

- ✓ `t1`

**Tests:** [TESTS.md](TESTS.md) — what the gate ran for each Task, and what each test case did.

## Changes

- `src/agent_pfc/core/common/settings.py` — **insrc-build** (2026-11-30T18:50:20.055Z)
- `src/agent_pfc/core/config/loader.py` — **insrc-build** (2026-11-30T18:50:20.055Z)
- `tests/test_config.py` — **insrc-build** (2026-11-30T18:50:20.055Z)
- `tests/test_settings.py` — **insrc-build** (2026-11-30T18:50:20.055Z)
