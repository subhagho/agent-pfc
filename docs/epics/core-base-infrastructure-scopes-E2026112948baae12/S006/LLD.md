<!-- insrc:artifact LLD-48baae126251975e-s6 -->

# LLD: STORY-48baae126251975e-s6 — Configure local or external inference and embedding models

## Summary

**Epic:** `core-base-infrastructure-scopes`
**HLD base run:** `wf-1795946575257-si57if`
**HLD effective hash:** `3177b8bb55fc...`
**Tracker:** [subhagho/agent-pfc#12](https://github.com/subhagho/agent-pfc/issues/12)

The settings file names an inference model and an embedding model, each local or external with a provider and a model, and a setting that allows conversation history to be sent to an external model, off by default. A local choice also names the file to download. The loader reads, defaults and rejects these; nothing calls or downloads a model.

## Contents

1. [Epic impact analysis](#1-epic-impact-analysis)
2. [HLD context](#2-hld-context)
3. [Contract details](#3-contract-details)
4. [Data model changes](#4-data-model-changes)
5. [Error paths](#5-error-paths)
6. [Test strategy](#6-test-strategy)
7. [Alternatives considered](#7-alternatives-considered)
8. [References](#8-references)

## 1. Epic impact analysis

**Stories covered:** `s1`, `s2`, `s3`

s2: s6 replaces the model part of the settings contract sc4 that s2 built (ModelChoice, the two Settings fields, the models tables, the defaults), as the approved amendment AMD-48baae126251975e-4 now describes, and must keep its loader rules: every failure is invalid_configuration naming the file and setting without repeating a value, unknown names are rejected, a missing file gives all defaults, and a half choice is never completed from the default. Its tests of the old model tables will change. s1: s6 uses its Failure type, text check and relative path check unchanged; Provenance field names are not touched. s3: nothing consumed; its import table and file access rules in tests/test_architecture.py must keep passing. s3's build record shows t5 failed and was approved by override, which s6 does not depend on.

**Sources:**
- .insrc/artifacts/BUILD-48baae126251975e-s1.json
- .insrc/artifacts/BUILD-48baae126251975e-s2.json
- .insrc/artifacts/BUILD-48baae126251975e-s3.json
- .insrc/artifacts/AMD-48baae126251975e-4.json
- docs/epics/core-base-infrastructure-scopes-E2026112948baae12/S002/LLD.md
- src/agent_pfc/core/config/loader.py
- src/agent_pfc/core/common/settings.py

## 2. HLD context

> See **HLD-48baae126251975e** § 2. Framework summary

**Rollout phase:** <not in any phase>

**Adjacent scope (owned by other stories — do NOT implement here):**
- `s1`: How entries, scopes, named entities and projects are checked and represented in Python; the entries, projects, checkpoints and failures modules of core/common; the validation module of core/utils; changing the existing entry definitions to carry a scope; making failures copyable; and the import-direction test for nested packages and module cycles. — owns `sc1`, `sc11`, `sc2`, `sc10`
- `s2`: Per-platform location rules, the configuration file format and its validation, including the compaction interval default, and how activity is written and rotated. Session archiving itself belongs to a later module. — owns `sc3`, `sc4`, `sc5`
- `s3`: How paths are made canonical on each platform, which project contains a location when registered paths are nested, what removing one of several registrations of a project does, and what registering an ID for a path already registered without one does. The last three touch requirements that are still proposed and are put to the project owner in this design. — owns `sc6`
- `s4`: Wire encoding, endpoint layout, version compatibility rule, time limits, the HTTP library, how failures map to shared kinds, and what a query naming an inactive project receives, given that the project's entries are never returned. — owns `sc7`
- `s5`: The move of the embedding protocol into core/common, of its checks into core/utils and of its cache into core/cache/embedding, and the exact method signatures of the interfaces. The local model's instructions belong to the parser design and the calling agent's steering to the MCP adapter design. The loose matching technique, the ranking, the meaning of a score, how projects and history are laid out and how compaction works are left to the store design, and starting compaction on schedule to the memory server design. — owns `sc8`, `sc9`

## 3. Contract details

**Surface level:** internal-shared

### 3.1 `ModelChoice`

```typescript
ModelChoice(mode: ModelMode, provider: str, model: str, file: str | None = None)
```

**Parameters:**
- `mode: ModelMode` — Whether the model runs locally or externally.
- `provider: str` — Who supplies the model; for a local model, where it is downloaded from.
- `model: str` — The provider's name of the model.
- `file: str | None` _(optional)_ — The file of a local model.

**Returns:** `ModelChoice` — A checked, frozen choice that names a model and loads nothing.

**Errors:**
- `Failure invalid_input` when mode is not a ModelMode, provider or model is not usable text, a local choice has no file or has a model or file that is not a relative path, or an external choice has a file. The message starts with the field name and repeats no value.

**Postconditions:**
- A local choice has a file; an external one has none.
- The model and file of a local choice pass require_relative_path.
- The provider is not checked against a list of known providers.

### 3.2 `load_settings`

```typescript
load_settings(locations: Locations) -> Settings
```

**Parameters:**
- `locations: Locations` — Where the settings file is and the default log folder.

**Returns:** `Settings` — The settings of the file, with a default for everything it leaves out, including inference_model, embedding_model and send_history.

**Errors:**
- `Failure invalid_configuration` when As before, and when models holds a table other than inference and embedding, a model table has a key it does not allow, a choice lacks mode, provider or model, file does not match the mode, or send_history is not true or false. The message names the file and the setting and repeats no value.

**Postconditions:**
- A table that is absent gives that whole default choice, whatever the other table says.
- The inference default is local, huggingface, google/gemma-4-E2B-it-qat-q4_0-gguf with gemma-4-E2B_q4_0-it.gguf; the embedding default is local, huggingface, Qwen/Qwen3-Embedding-0.6B-GGUF with Qwen3-Embedding-0.6B-Q8_0.gguf.
- A choice stated in part is rejected, never completed from the default.
- A models.inference table holding only send_history keeps the default inference choice.
- An empty model table is rejected.
- send_history is accepted in either mode and only in models.inference; it is false unless set.
- The earlier models.extraction table is rejected as unknown.

## 4. Data model changes

### 4.1 `ModelMode` — new

A string enumeration in core/common/settings with the values local and external.

**Call sites:**
- `src/agent_pfc/core/common/settings.py`
- `src/agent_pfc/core/config/loader.py`

### 4.2 `ModelChoice` — field-modify

source and file are replaced by mode, provider, model and an optional file, as AMD-48baae126251975e-4 states.

**Call sites:**
- `src/agent_pfc/core/common/settings.py`
- `src/agent_pfc/core/config/loader.py`
- `tests/test_config.py`
- `tests/test_settings.py`

### 4.3 `Settings` — field-modify

extraction_model is renamed to inference_model and send_history, a boolean, is added; the settings file names them models.inference, models.embedding and models.inference.send_history.

**Call sites:**
- `src/agent_pfc/core/common/settings.py`
- `src/agent_pfc/core/config/loader.py`
- `tests/test_config.py`
- `tests/test_settings.py`

## 5. Error paths

**Error cases**

- **A model choice names a mode other than local or external.** (recoverable)
  - Detection: The loader converts the text only when it is one of the two values, and ModelChoice refuses anything that is not a ModelMode.
  - Response: Failure invalid_configuration naming the file and models.<role>.mode, without the value.
  - User impact: The process does not start until the mode is corrected.
- **A model table states a choice but lacks mode, provider or model, or is empty.** (recoverable)
  - Detection: The loader checks the three required keys before building the choice.
  - Response: Failure invalid_configuration naming the missing setting.
  - User impact: A chosen model is never mixed with part of the default.
- **A local choice has no file, or an external choice has one.** (recoverable)
  - Detection: ModelChoice compares file with the mode.
  - Response: Failure invalid_configuration naming models.<role>.file.
  - User impact: The user adds or removes the file setting.
- **A local model or file is an absolute path or leaves its folder.** (recoverable)
  - Detection: ModelChoice applies require_relative_path to both for a local choice.
  - Response: Failure invalid_configuration naming the setting, without the value.
  - User impact: The file cannot make a later download write outside the model folder.
- **provider, model or file is blank or not text.** (recoverable)
  - Detection: ModelChoice applies the shared text check.
  - Response: Failure invalid_configuration naming the setting.
  - User impact: The user corrects the value.
- **The file holds a table or key the models section does not allow, including models.extraction, source, or send_history outside models.inference.** (recoverable)
  - Detection: The loader rejects every name not allowed at that place.
  - Response: Failure invalid_configuration naming the unknown setting.
  - User impact: An old or misplaced setting is reported rather than ignored.
- **send_history is not true or false.** (recoverable)
  - Detection: Settings requires a boolean.
  - Response: Failure invalid_configuration naming models.inference.send_history, without the value.
  - User impact: History is never allowed by a value that only looks true.

**Edge cases**

| Input | Expected |
| :--- | :--- |
| No file, or a file with no models section. | Both local defaults and send_history false. |
| A models section with no tables. | Both local defaults and send_history false. |
| A models.inference table holding only send_history = true. | The default inference choice with send_history true. |
| A local inference choice with send_history = true. | Accepted; it only matters once inference is external. |
| An external inference choice with no send_history. | Accepted with send_history false; refusing extraction belongs to the model runtime. |
| Only models.embedding given. | Inference stays the local default and send_history false. |
| An external model name holding '/' or ':'. | Accepted as given. |
| A local model of the form owner/repository. | Accepted, as it is a relative path. |

## 6. Test strategy

**Test framework:** `pytest`

**Test levels**

- **unit** — Prove the definitions check every model choice and the history flag.
  - Subjects: `tests/test_settings.py: local and external model choices, a missing or surplus file, unsafe local names, wrong types and the history flag`
- **integration** — Prove the loader reads, defaults and rejects the model settings from a real file.
  - Subjects: `tests/test_config.py: no model settings give the local defaults and no history`, `tests/test_config.py: external inference leaves embedding at its default`, `tests/test_config.py: setting only embedding leaves inference unaffected`, `tests/test_config.py: sending history is reported when allowed, alone or with a choice`, `tests/test_config.py: bad, partial and misplaced model settings are refused naming the setting and no value`, `tests/test_config.py: the earlier extraction table is refused as unknown`
  - Fixtures: `The temporary configuration files the existing loader tests write`
- **contract** — Keep the package boundaries and the earlier stories passing.
  - Subjects: `tests/test_architecture.py: the import table and no-cycle test`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_config.py: no model settings give the local defaults and no history` |
| `ac2` | `tests/test_config.py: external inference leaves embedding at its default` |
| `ac3` | `tests/test_config.py: setting only embedding leaves inference unaffected` |
| `ac4` | `tests/test_config.py: sending history is reported when allowed, alone or with a choice` |
| `ac5` | `tests/test_config.py: bad, partial and misplaced model settings are refused naming the setting and no value`, `tests/test_settings.py: local and external model choices, a missing or surplus file, unsafe local names, wrong types and the history flag` |
| `ac6` | `tests/test_config.py: the earlier extraction table is refused as unknown` |

## 7. Alternatives considered

### 7.1 a1: One choice shape, flag on Settings — **CHOSEN**

ModelChoice gains mode and provider and an optional file; Settings holds inference_model, embedding_model and send_history.

ModelChoice(mode, provider, model, file) serves both roles: file is required for a local choice and refused for an external one. Settings renames extraction_model to inference_model and gains send_history. The file format keeps the project owner's choice: [models.inference] and [models.embedding], with send_history inside the inference table, which the loader reads into Settings.

### 7.2 a2: Inference choice carries the flag

A second definition for inference extends the model choice with send_history.

ModelChoice(mode, provider, model, file) as in the first shape, plus InferenceChoice, a ModelChoice with send_history. Settings holds an InferenceChoice and a ModelChoice, so code mirrors the tables of the file exactly.

**Rejected because:** Meets every criterion but departs from the amended contract and adds a definition for one boolean.

### 7.3 a3: A definition for each mode

LocalModel and ExternalModel are separate definitions chosen by the mode in the file.

The file is written as the project owner chose, but the loader builds a LocalModel(provider, model, file) or an ExternalModel(provider, model). Settings holds either for each role, plus send_history.

**Rejected because:** Only partial on ac2, departs from the amended contract and makes every reader of a choice branch on the type.

## 8. References

- **[[c1]]** `prior-artifact` `docs/epics/core-base-infrastructure-scopes-E2026112948baae12/HLD.md`
- **[[c2]]** `analyze-bundle` `s1 bundle: what depends on the model settings`
- **[[c3]]** `doc` `docs/REQUIREMENTS.md`
- **[[c4]]** `stakeholder` `Project owner's decisions on 2026-11-30: one model shape with a file for local choices, send_history under models.inference, and one descriptive amendment`
- **[[c5]]** `step-output` `s2 alternatives and s3 judgment`
- **[[c6]]** `step-output` `s4 contract detail, s5 error paths and s6 test strategy`
- **[[c7]]** `code` `src/agent_pfc/core/common/settings.py`
- **[[c8]]** `code` `src/agent_pfc/core/config/loader.py`

## Citations

- **[[c1]]** `prior-artifact` `docs/epics/core-base-infrastructure-scopes-E2026112948baae12/HLD.md`
- **[[c2]]** `analyze-bundle` `s1 bundle: what depends on the model settings`
- **[[c3]]** `doc` `docs/REQUIREMENTS.md`
- **[[c4]]** `stakeholder` `Project owner's decisions on 2026-11-30: one model shape with a file for local choices, send_history under models.inference, and one descriptive amendment`
- **[[c5]]** `step-output` `s2 alternatives and s3 judgment`
- **[[c6]]** `step-output` `s4 contract detail, s5 error paths and s6 test strategy`
- **[[c7]]** `code` `src/agent_pfc/core/common/settings.py`
- **[[c8]]** `code` `src/agent_pfc/core/config/loader.py`
