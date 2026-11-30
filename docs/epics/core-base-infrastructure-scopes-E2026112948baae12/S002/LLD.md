<!-- insrc:artifact LLD-48baae126251975e-s2 -->

# LLD: STORY-48baae126251975e-s2 — Load settings, locate files and record activity

## Summary

**Epic:** `core-base-infrastructure-scopes`
**HLD base run:** `wf-1795946575257-si57if`
**HLD effective hash:** `7346a32a52b3...`
**Tracker:** [subhagho/agent-pfc#3](https://github.com/subhagho/agent-pfc/issues/3)

This story lets every process find agent-pfc's files, load one checked set of settings and write activity records in one shape. Settings files live in .agent-pfc under the user's home folder and logs under a writable temporary folder, in a per-user folder where users have numeric IDs; a process stops if either starting folder cannot be found reliably. While log files cannot be written, warnings and errors go to standard error. This revision makes Linux and macOS processes agree on the temporary folder and stops records being lost for unusable logger names.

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

s1 gives the shared failure type and the definition checks. A separately approved and built bug fix made the shared text check refuse NUL characters and text that cannot be encoded as UTF-8; this revision uses the check as it now is, for record's event and for choosing a library record's event. It touches only this story's location and activity modules and their tests and changes no s1 file, shared contract signature or import table entry. The s1 tests must keep passing. Verified on macOS only so far.

**Sources:**
- .insrc/artifacts/BUILD-48baae126251975e-s1.json
- .insrc/artifacts/BUILD-9bcc3bd977813122-s1.json
- src/agent_pfc/core/common/failures.py
- src/agent_pfc/core/utils/validation.py
- tests/test_architecture.py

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
@dataclass(frozen=True, kw_only=True) class Locations: config_file: PurePath; data_dir: PurePath; model_dir: PurePath; log_dir: PurePath
locate(home: PurePath, temp: PurePath, user_id: int | None = None) -> Locations
current_locations() -> Locations
```

**Parameters:**
- `home: PurePath` — The user's home folder.
- `temp: PurePath` — The temporary folder to put logs under.
- `user_id: int | None` _(optional)_ — The user's numeric ID, where the platform has one; it only names the temporary subfolder.

**Returns:** `Locations` — config.toml, data and models under home/.agent-pfc, and logs under temp/.agent-pfc-<user_id>/logs, or temp/.agent-pfc/logs when no user ID is given.

**Errors:**
- `Failure(invalid_configuration)` when current_locations cannot determine the home folder, or gets one that is empty, relative or a filesystem root.
- `Failure(invalid_configuration)` when current_locations finds no temporary folder that is an absolute, existing, writable folder.

**Postconditions:**
- current_locations passes the effective user ID where the platform provides one (Linux and macOS) and none on Windows.
- The home folder is the one Path.home gives: HOME or, when it is unset, the folder the operating system records on Linux and macOS. It is rejected when, with . and .. parts removed textually, it is a filesystem root, which is also what an empty HOME gives there.
- Temporary folder candidates, in order. On Linux and macOS: /tmp, /var/tmp and /usr/tmp, then TMPDIR, TEMP and TMP, so processes agree whatever their environment while a usual folder is writable. On Windows: TMPDIR, TEMP and TMP, then AppData/Local/Temp under home, Temp under SystemRoot, C:/Temp and C:/Tmp. Unset, empty, relative, missing, non-folder and unwritable candidates are skipped, as is one that cannot be examined.
- Writability is asked of the operating system for writing and entering the folder, for the effective user where supported; no file is written to test it. On Windows this answer does not reflect access lists, so an unwritable folder there may only show when logging fails.
- Nothing is created or written; candidate folders are only examined.
- A process stops for an unusable temporary folder even when its settings name another log directory.
- locate stays pure and keeps the path type it is given.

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
- `logging.directory: str` — An absolute path the shared text check accepts.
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
- A byte-order mark at the start of the file is accepted.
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
- `event: str` — A short fixed name for what happened; text the shared check accepts.
- `message: str` — Words for a person, possibly empty. agent-pfc code never puts conversation wording or entry text in it.

**Returns:** `Activity` — The one way a process records activity until it closes it.

**Errors:**
- `Failure(invalid_input)` when start_activity is given a process name of another form.
- `Failure(invalid_input)` when record is given a level that is not an ActivityLevel, an event the shared text check refuses, or a message that is not text. The failure names the field.
- `Failure(invalid_configuration)` when start_activity cannot work out the current locations.

**Preconditions:**
- A process starts activity once, before recording.

**Postconditions:**
- Each line of a file is one JSON object with exactly at, process, level, event and message; at is ISO 8601 with a UTC offset.
- record checks its values whatever the set level and also after close.
- The rule that no conversation wording or entry text is logged covers agent-pfc's own records only. Messages other libraries log through the standard library are copied as written, in the same shape, with the logger's name as event, or unnamed when the shared text check refuses that name (blank, holding a NUL character or not encodable as UTF-8), and critical recorded as error; they may contain such text, at debug level above all, in files and on standard error.
- An attached exception adds its type and the code locations it passed through to the message, but not its own text.
- Files are named process-date-processid.jsonl, with a number added when the size limit starts another on the same date.
- On starting and on each new date, files of the same process name dated more than keep_days days back are deleted.
- Folders and files that logging creates, parents included, are private to their owner; the default log folder and agent-pfc's folder above it are made private if they were not, and any other existing folder keeps its permissions.
- Nothing is written through a link, into another user's folder, or into anything but a regular file of this user with one name. A write that fails part way leaves no partial line, or the next record starts a new file.
- While a record cannot be written to a file because of the file system, a warning or error record is written to standard error as the same JSON line and a debug or info record is dropped. Later records are tried in files again.
- A plain-text notice that logs cannot be written goes to standard error when a failure starts: at the first one, and at the first after a record has again been written to a file.
- What a thread logs while it is writing to standard error is not written there again, so standard error sent back into logging cannot feed itself.
- Without a usable standard error the record is lost and the process carries on.
- Nothing is written to standard output.
- close removes only what start_activity added.

## 4. Data model changes

### 4.1 `agent_pfc.core.locations` — invariant-change

On Linux and macOS the usual temporary folders come before the temporary variables.

**Call sites:**
- `src/agent_pfc/core/locations/layout.py`
- `tests/test_locations.py`
- `tests/test_activity.py`

### 4.2 `agent_pfc.core.activity` — invariant-change

record checks the event and message, and the formatter names a library logger unnamed when the shared text check refuses its name.

**Call sites:**
- `src/agent_pfc/core/activity/recorder.py`
- `src/agent_pfc/core/activity/formatting.py`
- `tests/test_activity.py`

## 5. Interaction with shared contracts

| Contract | Role | How |
| :--- | :--- | :--- |
| `sc3` | implements | The four fields are unchanged; only which temporary folder the log directory is under changes. |
| `sc4` | implements | The settings definitions carry the amended contract, including its logging section, with snake_case names, and the config package loads them. |
| `sc5` | implements | ActivityRecord is unchanged; it is written by the activity package to files or, while they fail, to standard error. |
| `sc1` | consumes | Uses Failure with invalid_input in definitions and record, and invalid_configuration in loading and locating. |
| `sc10` | consumes | Definitions and record use the text check, and the formatter asks it whether a logger's name is usable; number ranges are checked by the settings definitions. |
| `sc2` | consumes | The packages follow the existing table; the activity package may already import utils. |

## 6. Error paths

**Error cases**

- **The home folder cannot be determined, or is empty, relative or a filesystem root.** (recoverable)
  - Detection: current_locations catches the standard library's error, and tests that the folder is absolute and, with . and .. parts removed, is not its own root.
  - Response: Failure with invalid_configuration saying the home folder cannot be reliably determined.
  - User impact: A process stops instead of writing settings, data and models in the wrong place.
- **No temporary folder is usable.** (recoverable)
  - Detection: Each candidate is tested for being an absolute, existing folder that the operating system says is writable; none passes.
  - Response: Failure with invalid_configuration saying no writable temporary folder was found and naming the variables that can set one.
  - User impact: A process stops, even if its settings name another log directory.
- **A temporary folder candidate cannot be examined.** (recoverable)
  - Detection: Examining it raises an operating system error.
  - Response: The candidate is skipped and the next is tried.
  - User impact: None unless no candidate remains.
- **The settings file exists but cannot be read or is not UTF-8.** (recoverable)
  - Detection: The loader catches the operating system's and the decoding errors when reading it; only a missing file is treated as absent.
  - Response: Failure with invalid_configuration naming the file.
  - User impact: Settings the user wrote are never ignored.
- **The settings file is not valid TOML.** (recoverable)
  - Detection: The standard library's parser raises a decoding error, or fails on an over-long number or over-deep nesting.
  - Response: Failure with invalid_configuration naming the file and, where the parser gives them, the line and column.
  - User impact: The user can find the mistake.
- **The file has an unknown table or key, or a table where a value belongs or the reverse.** (recoverable)
  - Detection: The loader compares each table's names with the recognised ones and tests whether each is a table.
  - Response: Failure with invalid_configuration naming the file and the dotted setting.
  - User impact: A misspelt setting is reported instead of silently doing nothing.
- **A model table has a source without a file or the reverse.** (recoverable)
  - Detection: The loader requires both keys whenever the table is present.
  - Response: Failure with invalid_configuration naming the file and the missing setting.
  - User impact: A chosen model is never mixed with half of the default.
- **A value has the wrong type or is out of range, including text with a NUL character or that UTF-8 cannot encode.** (recoverable)
  - Detection: The settings definitions check type and range, text through the shared check; the loader catches their failure and adds the file.
  - Response: Failure with invalid_configuration naming the file and the setting, without the value.
  - User impact: No invalid value takes effect or is replaced by a default.
- **A process name cannot be used in a file name.** (recoverable)
  - Detection: start_activity matches the name against the allowed form.
  - Response: Failure with invalid_input naming process.
  - User impact: The mistake shows up when the process is first run.
- **record is given an unknown level, an event the shared check refuses, or a message that is not text.** (recoverable)
  - Detection: record tests the level's type, applies the shared text check to the event and tests the message's type, before it decides whether to write.
  - Response: Failure with invalid_input naming level, event or message; nothing is written.
  - User impact: The mistake shows up where it was made, instead of a record disappearing.
- **A library logger's name cannot be used as an event.** (recoverable)
  - Detection: The formatter's shared text check refuses the name.
  - Response: The record is written with the event unnamed.
  - User impact: The message is kept; only the logger's name is not.
- **The log directory cannot be created, or a file cannot be opened or written.** (recoverable)
  - Detection: The file handler catches the operating system's error.
  - Response: A notice on standard error when the failure starts; warning and error records are written there as JSON lines and others dropped until a file accepts a record again.
  - User impact: The process keeps working; warnings and errors are still seen where standard error is.
- **Writing to standard error logs something itself.** (recoverable)
  - Detection: The handler marks the thread that is writing to standard error and sees the mark when it is asked to write there again.
  - Response: The second write is not made.
  - User impact: A process whose standard error is sent back into logging carries on.
- **The log directory is a link or belongs to another user, for example because someone made the user's folder first.** (recoverable)
  - Detection: Before opening files the handler inspects the directory, and agent-pfc's folder above it when it is the default, for links and, where the platform records an owner, for ownership.
  - Response: Nothing is written there; the same notice and standard error lines as for any write failure.
  - User impact: Another user of a shared temporary folder cannot capture or redirect logs, only stop them reaching files.
- **A log file's name is taken by a link, a pipe or another user's file.** (recoverable)
  - Detection: The handler refuses links when opening and checks the opened file's kind, number of names and owner.
  - Response: Nothing is written into it; handled as a write failure.
  - User impact: Other files cannot be overwritten through the logs and the process does not stall.
- **A write fails part way.** (recoverable)
  - Detection: The write raises after some bytes were accepted.
  - Response: The file is cut back to its earlier size, or if that fails the next record starts a new file; handled as a write failure.
  - User impact: A broken line does not spoil later ones in a file still in use.
- **Standard error is missing or cannot be written while logs fail.** (recoverable)
  - Detection: There is no standard error stream, or writing to it raises.
  - Response: The notice and the record are given up and the process carries on.
  - User impact: The record is lost.
- **An old log file cannot be deleted.** (recoverable)
  - Detection: The cleanup catches the operating system's error for each file.
  - Response: The file is left and cleanup continues.
  - User impact: An old file stays until a later cleanup.
- **A library message or its arguments cannot be formatted.** (recoverable)
  - Detection: The standard library's handler error path is reached.
  - Response: The standard library reports it on standard error and the process carries on.
  - User impact: One record is lost.

**Edge cases**

| Input | Expected |
| :--- | :--- |
| A Linux or macOS process with TMPDIR set to a writable folder while /tmp is writable. | /tmp is used. |
| Linux or macOS with none of /tmp, /var/tmp and /usr/tmp writable. | The first usable of TMPDIR, TEMP and TMP. |
| A Windows process with TMPDIR, TEMP or TMP set. | The first usable variable is used. |
| A library logger named only with spaces, or with a NUL character or a lone surrogate in its name. | The record is written with the event unnamed. |
| A library message holding a NUL character or a lone surrogate. | Written, escaped where needed. |
| A blank message from record. | Accepted. |
| A bad event given to record below the set level, or after close. | Still rejected. |
| HOME unset on Linux or macOS. | The folder the operating system records for the user is used if it passes the same checks. |
| HOME set to the filesystem root on purpose, or written as /. or /tmp/.. | Rejected. |
| Two users sharing /tmp. | Each gets a log folder named with their own user ID. |
| A process on Windows. | No user ID in the folder name. |
| Files stay unwritable for many records. | One notice; every warning and error goes to standard error. |
| Writing recovers and later fails again. | A second notice. |
| Logs written earlier under a folder named by TMPDIR. | Left where they are; nothing reads or deletes them. |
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
| A Windows system, which records no owner this way. | Only the link and file kind checks apply. |
| A system that clears the temporary folder while a process runs. | The directory is created again at the next file opening. |

**Invariants to preserve**

- The settings definitions, their defaults and the import-direction table are unchanged, nothing is written to standard output, and locating writes nothing. [[c14]]

## 7. Test strategy

**Test framework:** `pytest`

**Test levels**

- **unit** — Locations, settings and activity records accept valid values and reject invalid ones; the loader and logging behave as designed using temporary folders.
  - Subjects: `tests/test_locations.py: on Linux and macOS the usual temporary folders come before the variables, and on Windows after them`, `tests/test_locations.py: unusable temporary folders are skipped and none usable fails`, `Location layout, user ID and home folder rules`, `Settings defaults, ranges and types`, `Loading a missing, empty, partial, full, unreadable and malformed settings file`, `Activity record fields and the JSON line written`, `Dated, size-limited, private files and cleanup`, `Linked and foreign-owned log folders and files, and partial writes`, `Standard error fallback, notices and the guard against feeding itself`, `tests/test_activity.py: record rejects an unusable event and a message that is not text, whatever the level and after close`, `tests/test_activity.py: a library logger with an unusable name is recorded as unnamed`
  - Fixtures: `Temporary home and temporary folders`, `Chosen environment variables, platform, candidate folders and writability answers`, `A controllable date for rotation and cleanup`, `Writes made to fail and recover`
- **integration** — Two separate processes record activity into one directory.
  - Subjects: `Two processes writing at once`
- **contract** — The definitions match the approved contract and the packages follow the import table.
  - Subjects: `Field names of Locations, the settings definitions and ActivityRecord`, `The import table over the real source tree`

**Acceptance mapping**

| Criterion | Proving tests |
| :--- | :--- |
| `ac1` | `tests/test_locations.py: on Linux and macOS the usual temporary folders come before the variables, and on Windows after them`, `Location layout, user ID and home folder rules` |
| `ac2` | `tests/test_config.py: model choices in the file are returned, and the defaults when it names none` |
| `ac3` | `tests/test_config.py: an unknown table or key fails naming the file and the setting`, `tests/test_config.py: a malformed file or value fails naming the file and the setting without the value`, `tests/test_settings.py: each setting rejects a wrong type or range naming the setting` |
| `ac4` | `tests/test_activity.py: two processes write records of the same shape that name their process`, `tests/test_activity.py: each line has exactly the contract's fields` |
| `ac5` | `tests/test_config.py: a file mentioning neither archiving nor purging leaves both off` |
| `ac6` | `tests/test_config.py: a count limit and a score threshold in the file are returned, with 20 and none by default` |

## 8. Alternatives considered

### 8.1 a1: Adjust the built modules — **CHOSEN**

Reorder the temporary folder candidates, check event and message in record, and name unusable library loggers in the formatter.

Keep every definition, package and signature, and the TOML loader with its built-in defaults. The layout module's candidate order puts the usual folders before the variables on Linux and macOS. Activity.record checks the event with the shared text check and the message's type beside its level check. The formatter takes 'unnamed' for a library logger whose name the shared text check refuses.

### 8.2 a2: Build the activity record in record

Make record construct the ActivityRecord itself and hand it to the formatter.

Keep the layout change and the formatter fallback of a1 and the TOML loader with its built-in defaults. Activity.record builds an ActivityRecord, whose own checks raise, and passes the built value on the logging record for the formatter to serialise instead of building its own.

**Rejected because:** Meets the same criteria but gives the formatter a second path.

## 9. References

- **[[c1]]** `analyze-bundle` `s1` — "the shared text check refuses a name that is blank, holds a NUL character or cannot be encoded as UTF-8, which loses the record the same way."
- **[[c14]]** `code` `src/agent_pfc/core/locations/layout.py`

## Citations

- **[[c1]]** `analyze-bundle` `s1` — "the shared text check refuses a name that is blank, holds a NUL character or cannot be encoded as UTF-8, which loses the record the same way."
- **[[c14]]** `code` `src/agent_pfc/core/locations/layout.py`
