<!-- insrc:artifact EXT-48baae126251975e-s6 -->

# Extend: core-base-infrastructure-scopes — Configure local or external inference and embedding models

> **Extends Epic `core-base-infrastructure-scopes`** — this builds on existing docs + code; no new Epic was created.

**Scope:** S   ·   **New Story:** `s6`

Extends Epic core-base-infrastructure-scopes (48baae126251975e): builds on its approved design (settings contract sc4) and the settings code Story s2 built in src/agent_pfc/core/common/settings.py and src/agent_pfc/core/config/loader.py.

## Added Story

### s6: Configure local or external inference and embedding models

**User value:** A user can choose in the settings file whether inference and embedding each run locally or externally, and knows that conversation history is sent to an external model only if they allow it.

**Acceptance criteria:**
- **ac1:** Given no model settings in the configuration file, when settings are loaded, then inference is the local Gemma 4 E2B model, embedding is the local Qwen3 Embedding 0.6B model, and sending history to an external model is not allowed.
- **ac2:** Given a configuration file that sets inference to an external provider and model and leaves embedding unset, when settings are loaded, then inference is that external choice and embedding stays the local default, each with its own mode, provider and model.
- **ac3:** Given a configuration file that sets only the embedding choice, when settings are loaded, then the inference choice is unaffected.
- **ac4:** Given a configuration file that turns on sending history to an external model, when settings are loaded, then the setting is reported as allowed.
- **ac5:** Given a model choice with an unknown mode, a missing field or a field that does not belong to it, when settings are loaded, then they are rejected with an invalid_configuration failure that names the setting and does not repeat its value.
- **ac6:** Given the earlier models.extraction table, when settings are loaded, then it is rejected as an unknown setting rather than silently ignored.

## Building on

- `code` src/agent_pfc/core/common/settings.py — class ModelChoice:
- `code` src/agent_pfc/core/config/loader.py — _MODEL_NAMES = ("embedding", "extraction")
- `doc` docs/REQUIREMENTS.md:151 — Inference and embedding are configured separately, each with its own mode, provider and model. All inference work uses the one inference setting.
- `doc` docs/REQUIREMENTS.md:152 — Conversation history is sent to an external model only when a separate setting, off by default, allows it.

## Next

Proposed HLD amendment `AMD-48baae126251975e-3` (pending approval — it adds the new Story's boundary).

Approve the HLD amendment (`AMD-48baae126251975e-3`) and the updated Epic, then run `design.story` for the new Story `s6` to produce its LLD.

```
insrc_workflow_step phase=start workflow=design.story params={"epicHash":"48baae126251975e","storyId":"s6"}
```
