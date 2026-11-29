<!-- insrc:artifact LLD-48baae126251975e-s2 -->

# LLD: STORY-48baae126251975e-s2 — Load settings, locate files and record activity

## Summary

**Epic:** `core-base-infrastructure-scopes`
**HLD base run:** `wf-1795946575257-si57if`
**HLD effective hash:** `f82108d6a0fa...`

This story lets every process find agent-pfc's files, load one checked set of settings and write activity records in one shape. Files live in .agent-pfc under the user's home folder and logs under the temporary folder, settings come from an optional TOML file with built-in defaults, and logging writes JSON lines through the standard library with python-json-logger.

## Contents

1. [Epic impact analysis](#1-epic-impact-analysis)
2. [HLD context](#2-hld-context)
3. [Contract details](#3-contract-details)
4. [Data model changes](#4-data-model-changes)
5. [Interaction with shared contracts](#5-interaction-with-shared-contracts)
6. [Error paths](#6-error-paths)
7. [Test strategy](#7-test-strategy)
8. [Alternatives considered](#8-alternatives-considered)
9. [References](#9-references)

## 1. Epic impact analysis

**Stories covered:** `s1`

s1 gives the shared failure type, with an invalid_configuration kind, and the definition checks, which settings and activity records reuse unchanged. Its import test already lists core.locations, core.config and core.activity with the imports this story needs, so no table change is expected. s2 touches none of the entry, scope or project definitions. The existing tests must keep passing. s1 was verified on macOS only, so platform behaviour is still unverified on Linux and Windows.

**Sources:**
- .insrc/artifacts/BUILD-48baae126251975e-s1.json
- docs/epics/core-base-infrastructure-scopes-E2026112948baae12/S001/TESTS.md
- src/agent_pfc/core/common/failures.py
- src/agent_pfc/core/utils/validation.py
- tests/test_architecture.py
- pyproject.toml

## 2. HLD context

> See **HLD-48baae126251975e** § 2. Framework summary

**Rollout phase:** Phase B: base infrastructure, identity and interfaces
**Owns:** `sc3` (File locations), `sc4` (Settings), `sc5` (Activity record)
**Consumes:** `sc1` (Memory definitions, scope, checkpoints and failures), `sc2` (Core layout and import table), `sc10` (Definition checks)

**Adjacent scope (owned by other stories — do NOT implement here):**
- `s1`: How entries, scopes, named entities and projects are checked and represented in Python; the entries, projects, checkpoints and failures modules of core/common; the validation module of core/utils; changing the existing entry definitions to carry a scope; making failures copyable; and the import-direction test for nested packages and module cycles. — owns `sc1`, `sc11`, `sc2`, `sc10`
- `s3`: How paths are made canonical on each platform, which project contains a location when registered paths are nested, what removing one of several registrations of a project does, and what registering an ID for a path already registered without one does. The last three touch requirements that are still proposed and are put to the project owner in this design. — owns `sc6`
- `s4`: Wire encoding, endpoint layout, version compatibility rule, time limits, the HTTP library, how failures map to shared kinds, and what a query naming an inactive project receives, given that the project's entries are never returned. — owns `sc7`
- `s5`: The move of the embedding protocol into core/common, of its checks into core/utils and of its cache into core/cache/embedding, and the exact method signatures of the interfaces. The local model's instructions belong to the parser design and the calling agent's steering to the MCP adapter design. The loose matching technique, the ranking, the meaning of a score, how projects and history are laid out and how compaction works are left to the store design, and starting compaction on schedule to the memory server design. — owns `sc8`, `sc9`

## 3. Contract details

**Surface level:** internal-shared

### 3.1 `Locations`

```typescript
@dataclass(frozen=True, kw_only=True) class Locations: config_file: Path; data_dir: Path; model_dir: Path; log_dir: Path
locate(home: PurePath, temp: PurePath) -> Locations
current_locations() -> Locations
```

**Parameters:**
- `home: PurePath` — The user's home folder.
- `temp: PurePath` — The system's temporary folder.

**Returns:** `Locations` — config.toml, data and models under home/.agent-pfc, and logs under temp/.agent-pfc/logs.

**Errors:**
- `Failure(invalid_configuration)` when current_locations cannot determine the home folder, or a folder it gets is not absolute.

**Postconditions:**
- The layout is the same on every platform; only the two starting folders differ.
- Nothing is created or read.
- locate keeps the path type it is given, so every platform's form can be checked on one platform.

### 3.2 `Settings`

```typescript
ModelChoice(source: str, file: str)
ServerSettings(host: str = '127.0.0.1', port: int = 7737)
RetrievalSettings(max_results: int = 20, min_score: float | None = None)
CompactionSettings(interval_minutes: int = 360, purge_after_days: int | None = None)
LoggingSettings(directory: str, level: ActivityLevel = 'info', max_size_mb: int = 10, keep_days: int = 7)
Settings(embedding_model: ModelChoice, extraction_model: ModelChoice, server: ServerSettings, archive_sessions: bool, retrieval: RetrievalSettings, compaction: CompactionSettings, logging: LoggingSettings)  # all frozen dataclasses
```

**Parameters:**
- `server.host: str` _(optional)_ — Any address; not restricted to this machine.
- `server.port: int` _(optional)_ — 1 to 65535.
- `retrieval.max_results: int` _(optional)_ — At least 1.
- `retrieval.min_score: float | None` _(optional)_ — A finite number, or none for no threshold.
- `compaction.interval_minutes: int` _(optional)_ — At least 1.
- `compaction.purge_after_days: int | None` _(optional)_ — At least 1, or none for never.
- `logging.directory: str` — An absolute path.
- `logging.max_size_mb: int` _(optional)_ — At least 1.
- `logging.keep_days: int` _(optional)_ — At least 1.

**Returns:** `Settings` — One checked, unchangeable set of settings.

**Errors:**
- `Failure(invalid_input)` when A value has the wrong type or is out of range. The message starts with the setting's dotted name and does not repeat the value.

**Postconditions:**
- A boolean is not accepted as a number.
- Models are only named; nothing is downloaded or checked.

### 3.3 `ModelChoice`

```typescript
load_settings(locations: Locations) -> Settings
```

**Parameters:**
- `locations: Locations` — Names the settings file and the default log directory.

**Returns:** `Settings` — The settings of the file, with a default for everything it leaves out, including both model choices.

**Errors:**
- `Failure(invalid_configuration)` when The file exists and cannot be read, is not UTF-8 or valid TOML, has an unknown table or key, a table where a value belongs or the reverse, a model table without both source and file, or a value the settings definitions reject. The message names the file and, where there is one, the setting.

**Postconditions:**
- Recognised names are archive_sessions and the tables models.embedding, models.extraction, server, retrieval, compaction and logging.
- A missing file gives the defaults and nothing is written.
- Default embedding model: source Qwen/Qwen3-Embedding-0.6B-GGUF, file Qwen3-Embedding-0.6B-Q8_0.gguf. Default extraction model: source google/gemma-4-E2B-it-qat-q4_0-gguf, file gemma-4-E2B_q4_0-it.gguf.
- No invalid value is ever replaced by a default.

### 3.4 `ActivityRecord`

```typescript
class ActivityLevel(StrEnum): DEBUG, INFO, WARNING, ERROR  # values are the lower-case names
@dataclass(frozen=True, kw_only=True) class ActivityRecord: at: str; process: str; level: ActivityLevel; event: str; message: str
start_activity(process: str, settings: LoggingSettings) -> Activity
Activity.record(level: ActivityLevel, event: str, message: str) -> None
Activity.close() -> None
```

**Parameters:**
- `process: str` — Names the process and its files: lower-case letters, digits and hyphens, starting with a letter.
- `settings: LoggingSettings` — Directory, level, size limit and days kept.
- `event: str` — A short fixed name for what happened.
- `message: str` — Words for a person. Callers never put conversation wording or entry text in it.

**Returns:** `Activity` — The one way a process records activity until it closes it.

**Errors:**
- `Failure(invalid_input)` when start_activity is given a process name of another form.

**Preconditions:**
- A process starts activity once, before recording.

**Postconditions:**
- Each line of a file is one JSON object with exactly at, process, level, event and message; at is ISO 8601 with a UTC offset.
- Messages other libraries log through the standard library are written in the same shape, with the logger's name as event and critical recorded as error.
- An attached exception adds its type and the code locations it passed through to the message, but not its own text.
- Files are named process-date-processid.jsonl, with a number added when the size limit starts another on the same date.
- On starting and on each new date, files of the same process name dated more than keep_days days back are deleted.
- A directory or file that cannot be written, or a log directory that is a link or belongs to another user, is reported once on standard error and the process carries on.
- Nothing is written to standard output.
- close removes only what start_activity added.

## 4. Data model changes

### 4.1 `agent_pfc.core.common.locations, settings and activity` — new

Three modules of shared definitions: Locations; the settings definitions and their defaults; ActivityLevel and ActivityRecord. Each checks itself and imports only common and utils.

**Call sites:**
- `src/agent_pfc/core/common/failures.py`
- `src/agent_pfc/core/utils/validation.py`

### 4.2 `agent_pfc.core.locations` — new

Package that works the locations out from the home and temporary folders.

**Call sites:**
- `tests/test_architecture.py`

### 4.3 `agent_pfc.core.config` — new

Package that reads the TOML file with the standard library and builds Settings.

**Call sites:**
- `tests/test_architecture.py`

### 4.4 `agent_pfc.core.activity` — new

Package that sets up logging for a process: the record format, the dated and size-limited files with cleanup, and the Activity object.

**Call sites:**
- `tests/test_architecture.py`

### 4.5 `Project dependencies` — field-modify

Adds python-json-logger, version 3.2 or later, as a runtime dependency.

**Call sites:**
- `pyproject.toml`

### 4.6 `Import table` — invariant-change

No code change: the table already allows the imports of the three new packages.

**Call sites:**
- `tests/test_architecture.py`

## 5. Interaction with shared contracts

| Contract | Role | How |
| :--- | :--- | :--- |
| `sc3` | implements | Locations is defined in common and worked out by the locations package. |
| `sc4` | implements | The settings definitions carry the contract with snake_case names, plus the logging section proposed as an amendment, and the config package loads them. |
| `sc5` | implements | ActivityRecord is defined in common and written by the activity package. |
| `sc1` | consumes | Uses Failure with invalid_input in definitions and invalid_configuration in loading. |
| `sc10` | consumes | Definitions use the text check; number ranges are checked by the settings definitions. |
| `sc2` | consumes | The new packages follow the existing table. |

## 6. Error paths

**Error cases**

- **The home folder cannot be determined, or a starting folder is not absolute.** (recoverable)
  - Detection: current_locations catches the standard library's error and Locations tests each path is absolute.
  - Response: Failure with invalid_configuration, or invalid_input from the definition.
  - User impact: A process stops with a message instead of writing files in the wrong place.
- **The settings file exists but cannot be read or is not UTF-8.** (recoverable)
  - Detection: The loader catches the operating system's and the decoding errors when reading it; only a missing file is treated as absent.
  - Response: Failure with invalid_configuration naming the file.
  - User impact: Settings the user wrote are never ignored.
- **The settings file is not valid TOML.** (recoverable)
  - Detection: The standard library's parser raises a decoding error.
  - Response: Failure with invalid_configuration naming the file and the parser's line and column.
  - User impact: The user can find the mistake.
- **The file has an unknown table or key, or a table where a value belongs or the reverse.** (recoverable)
  - Detection: The loader compares each table's names with the recognised ones and tests whether each is a table.
  - Response: Failure with invalid_configuration naming the file and the dotted setting.
  - User impact: A misspelt setting is reported instead of silently doing nothing.
- **A model table has a source without a file or the reverse.** (recoverable)
  - Detection: The loader requires both keys whenever the table is present.
  - Response: Failure with invalid_configuration naming the file and the missing setting.
  - User impact: A chosen model is never mixed with half of the default.
- **A value has the wrong type or is out of range.** (recoverable)
  - Detection: The settings definitions check type and range; the loader catches their failure and adds the file.
  - Response: Failure with invalid_configuration naming the file and the setting, without the value.
  - User impact: No invalid value takes effect or is replaced by a default.
- **A process name cannot be used in a file name.** (recoverable)
  - Detection: start_activity matches the name against the allowed form.
  - Response: Failure with invalid_input naming process.
  - User impact: The mistake shows up when the process is first run.
- **The log directory cannot be created or a file cannot be opened or written.** (recoverable)
  - Detection: The file handler catches the operating system's error.
  - Response: One message on standard error; the record is dropped and later records are tried again.
  - User impact: The process keeps working without logs.
- **The log directory is a link or belongs to another user.** (recoverable)
  - Detection: Before opening files the handler inspects the directory, and the .agent-pfc folder above it when it is the default, for links and, where the platform records an owner, for ownership.
  - Response: One message on standard error and nothing is written there.
  - User impact: Another user of a shared temporary folder cannot capture or redirect logs.
- **An old log file cannot be deleted.** (recoverable)
  - Detection: The cleanup catches the operating system's error for each file.
  - Response: The file is left and cleanup continues.
  - User impact: An old file stays until a later cleanup.
- **A message or its arguments cannot be formatted.** (recoverable)
  - Detection: The standard library's handler error path is reached.
  - Response: The standard library reports it on standard error and the process carries on.
  - User impact: One record is lost.

**Edge cases**

| Input | Expected |
| :--- | :--- |
| No settings file, or an empty one. | All defaults, including both models; nothing is written. |
| A table present with no keys, other than a model table. | Accepted with that table's defaults. |
| A whole number given for retrieval.min_score. | Accepted as a number. |
| A score threshold of zero or below. | Accepted; the meaning of a score belongs to the store. |
| compaction.purge_after_days of zero. | Rejected; leaving it out means never. |
| A host that is not an address of this machine. | Accepted; the server finds out when it binds. |
| A relative logging.directory, or one starting with ~. | Rejected, since it depends on the current directory or shell. |
| Two processes with the same name at once. | Each writes its own files, named with its process ID. |
| A record that crosses the size limit. | A new numbered file starts before it; a single record larger than the limit is written whole. |
| A process running past midnight. | The next record goes to a file with the new date and old files are cleaned up. |
| Files of other processes, or files with other names, in the log directory. | Cleanup does not touch them. |
| A message containing line breaks or non-Latin text. | Written as one JSON line. |
| A Windows system, which records no owner this way. | Only the link check applies. |
| A system that clears the temporary folder while a process runs. | The directory is created again at the next file opening. |

**Invariants to preserve**

- The existing definitions, their tests and the import-direction table are unchanged. [[c14]]

## 7. Test strategy

**Test framework:** `pytest`

**Test levels**

- **unit** — Locations, settings and activity records accept valid values and reject invalid ones; the loader and logging behave as designed using temporary folders.
  - Subjects: `Location layout for POSIX and Windows path types`, `Settings defaults, ranges and types`, `Loading a missing, empty, partial, full, unreadable and malformed settings file`, `Activity record fields and the JSON line written`, `Dated and size-limited files and cleanup`, `Unwritable, linked and foreign-owned log directories`
  - Fixtures: `Temporary home and temporary folders`, `A controllable date for rotation and cleanup`
- **integration** — Two separate processes record activity into one directory.
  - Subjects: `Two processes writing at once`
- **contract** — The definitions match the approved contract and the packages follow the import table.
  - Subjects: `Field names of Locations, the settings definitions and ActivityRecord`, `The import table over the real source tree`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_locations.py: locations are under the home and temporary folders for POSIX and Windows paths`, `tests/test_locations.py: current locations use this platform's home and temporary folders` |
| `ac2` | `tests/test_config.py: model choices in the file are returned, and the defaults when it names none` |
| `ac3` | `tests/test_config.py: an unknown table or key fails naming the file and the setting`, `tests/test_config.py: a malformed file or value fails naming the file and the setting without the value`, `tests/test_settings.py: each setting rejects a wrong type or range naming the setting` |
| `ac4` | `tests/test_activity.py: two processes write records of the same shape that name their process`, `tests/test_activity.py: each line has exactly the contract's fields` |
| `ac5` | `tests/test_config.py: a file mentioning neither archiving nor purging leaves both off` |
| `ac6` | `tests/test_config.py: a count limit and a score threshold in the file are returned, with 20 and none by default` |

## 8. Alternatives considered

### 8.1 a1: Self-checking definitions with a hand-written TOML loader — **CHOSEN**

Frozen dataclasses in common check themselves; the loader reads TOML with the standard library and maps each table to them; logging uses the standard library with a JSON formatter.

Locations, settings and the activity record are frozen dataclasses in core/common that check their values with the shared checks, like the existing definitions. core/locations works the locations out from a home and a temporary directory it is given, and core/config reads the TOML file, rejects unknown tables and keys, applies defaults and turns any failure into an invalid_configuration failure naming the file and the setting.

core/activity sets up the standard library's logging for one process: python-json-logger writes each record in the shared shape, and a small handler starts a new file each day or at a size limit. The user's decisions on locations, defaults and logging are built in.

### 8.2 a2: Settings as validation-library models

Settings are declared as models of a validation library that reads types, defaults and unknown keys from the declarations.

The settings definitions become models of a third-party validation library, which applies defaults, rejects unknown keys and reports type errors. The loader reads TOML and hands the result to the models, translating their errors into invalid_configuration failures.

Locations and activity records are handled as in the first alternative.

**Rejected because:** Adds a dependency nobody asked for, declares settings unlike every other definition and bypasses the shared checks.

## 9. References

- **[[c1]]** `analyze-bundle` `s1` — "No definitions for configuration, logging or file locations were found in the source search."
- **[[c14]]** `code` `src/agent_pfc/core/common/entries.py:88`
