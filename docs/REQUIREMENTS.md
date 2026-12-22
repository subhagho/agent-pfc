# agent-pfc requirements

Version 0.16. 22 December 2026.

This document says what the system must do. Design is done separately, one module at a time.

**Status** of each requirement:

- **Agreed:** stated or confirmed by the project owner.
- **Proposed:** suggested during discussion and not yet confirmed. Do not design against it as settled.

## 1. Purpose

agent-pfc keeps the instructions given to a coding agent and returns the relevant ones when the agent asks, as efficiently as possible.

General memory is served adequately by reading files or by ordinary vector lookup. This project is about recalling the instructions that bear on what an agent is about to decide. "Do not paginate customer records" is an instruction the agent needs when it decides how to display tabular output.

## 2. Scope

| ID | Requirement | Status |
|---|---|---|
| S1 | Persist and recover instructions and data points for coding agents. | Agreed |
| S2 | Run as a standalone system, not embedded in insrc. | Agreed |
| S3 | Be written in Python. | Agreed |
| S4 | Install and run on a local machine. | Agreed |
| S5 | Support three deployments: local, server, and server plus local (section 16). Which ship first is open (question 9). | Agreed |

Not in scope:

- A general-purpose inference or reasoning engine.
- Controls on destructive actions, such as deleting data or pushing code. These belong in the agent harness.
- Organization features (accounts, sharing between people) may wait for a later version; open question 9.

## 3. Memory entries

| ID | Requirement | Status |
|---|---|---|
| E1 | Each entry is an **instruction** (how something must be done, including design decisions) or a **data point** (a fact about the project or its environment). The two are kept distinct. | Agreed |
| E2 | Entries are short, normalized rules or facts, not verbose statements. An entry's text is at most 500 characters. | Agreed |
| E3 | Every entry has a scope: it reaches globally, to one project or to one module, and can also be personal to a user. | Agreed |
| E4 | An entry keeps its scope, negation and conditions through normalization. | Agreed |
| E5 | One entry holds one rule or fact. | Agreed |
| E6 | An entry records its source (agent, session, session file, position and time) and the models that produced it, each named with its provider. The original wording is not stored. | Agreed |
| E7 | An entry is created only from what the user states or accepts. An agent's unaccepted proposal is not an entry. | Agreed |
| E8 | A newer decision replaces the outdated entry of the same scope. The old one is retired, and the time is recorded. An entry can also be retired with no replacement. A retired entry is not reactivated. | Agreed |
| E9 | A rule fully equivalent in meaning and conditions to one already stored in the same scope is not stored again. When in doubt it is stored. | Agreed |
| E10 | A retired entry is moved to history without its embeddings, including those of its related terms, or its keyword index. History is never purged; only an explicit deletion, such as P8, removes it. | Agreed |
| E11 | A global entry applies to all registered repos. In server mode that means all repos registered with the organisation's server. | Agreed |
| E12 | A module is any directory of a project, identified as `project:relative/path`. A module entry also covers its subdirectories. | Agreed |
| E13 | A scope's reasoning is one sentence of at most 200 characters. It does not quote the user and is not searched. | Proposed |
| E14 | Entries of a module whose directory was renamed or removed are reported. | Proposed |
| E15 | An instruction has related terms naming decisions it bears on. Each term is a phrase in the search index (L2), embedded, and points to the instruction. | Agreed |
| E16 | Data points get related terms in the same way. | Agreed |
| E17 | Normalization states a rule in standard engineering terms and keeps every entity, condition and negation. | Agreed |
| E18 | A trial decision is one the user states as something to try, not to settle ("start with X"). It is stored as a personal entry (D4) marked as a trial. It stays on the user's machine and is returned only to that user, labelled as a trial (Q7). It never replaces, retires or hides an established entry and is never part of the conflict filter (L14), so a trial and an established entry that disagree are both returned. A settled decision on the same matter replaces the trial (E8); the reverse never happens. When the parser is in doubt whether the user meant a trial, it stores the entry as a trial. | Agreed |

E1: that design decisions count as instructions is agreed.

## 4. Capturing entries

| ID | Requirement | Status |
|---|---|---|
| C1 | The coding agent does not write memory. Entries come from parsing chat history with the configured inference model. | Agreed |
| C2 | Parsing is a batch run, started by timed triggers in the agent-pfc daemon. | Agreed |
| C3 | A run covers all available conversation histories. | Agreed |
| C4 | Each session is processed from its last checkpoint up to 5 minutes before the run. Earlier messages may be read again as context. | Agreed |
| C5 | Parsing analyses a moving window of messages, not one turn at a time. | Agreed |
| C6 | A conversational turn makes no entry by itself. One that answers a question or proposal is read with it (C23). New instructions and data points are classified and stored if required. | Agreed |
| C7 | Parsing runs in its own worker process, started by the daemon. | Agreed |
| C8 | The history of command-line coding agents is made available to the daemon. | Agreed |
| C9 | Tool output, compaction summaries, subagent traffic and injected messages are excluded. A question or approval request that the agent puts to the user through a tool, and the user's answer, are kept. Pasted text is marked as pasted. | Proposed |
| C10 | Updates are idempotent. A session's checkpoint decides which file is read and where its new turns begin, and advances only after the entries are confirmed stored. Reading earlier turns again, or submitting again without new turns, changes nothing. | Agreed |
| C11 | Only one run is active at a time. Missed triggers lead to one run, not one per missed trigger. | Proposed |
| C12 | When sessions overlap, the later message wins. | Proposed |
| C13 | Support Claude Code history first, then Codex. | Agreed |
| C14 | A history reader reports records it does not recognise instead of skipping them silently. | Proposed |
| C15 | Raw history leaves the machine only as M13 allows, or to an archive location the user or organisation configures (A5). Only entries, related terms and source references reach the memory server. | Proposed |
| C16 | The inference model breaks each turn into simple directives and facts, one per entry, each keeping the condition or scope that applies to it. A turn is not stored whole as one entry. | Agreed |
| C17 | A setting, off by default, turns on archiving of conversations (A4), so that an entry's source can be looked up and a complete reindex run after the agent deletes its history. | Agreed |
| C18 | The inference model compares each new entry with similar stored entries of the same scope, found by vector similarity and names, and with similar ones from the same run, and decides whether it is new, a duplicate or a replacement. When the user explicitly moves a rule to another scope, the old entry is retired and replaced at the new one. Entries of other overlapping scopes are linked, never dropped or replaced (L6). | Agreed |
| C19 | The inference model generates each entry's scope while classifying it. The reach is project unless stated otherwise, and the model may refine it. Its reasoning is stored with the scope. | Agreed |
| C20 | Only histories of registered repos are parsed, which narrows C3. A repo registered again resumes from its checkpoints. | Proposed |
| C21 | Image content in a prompt is not processed. The agent is expected to have processed the image, so what it showed is taken from the agent's later responses. | Agreed |
| C22 | An image's place in a message is marked. If no response in the window says what the image showed, no entry that depends on it is made. | Proposed |
| C23 | Whether the user stated or accepted something is judged from the conversation, including the agent's messages. A reply such as "yes" or "no" is read with the question or proposal it answers, and the entry states the resulting rule in full. | Agreed |
| C24 | An entry is kept only if at least one of its sources is a new turn, one after the checkpoint, so that reading earlier turns again does not bring back an old rule. | Proposed |
| C25 | The parser worker generates the related terms and the relationships (L3) and sends them with the entry. | Agreed |
| C26 | For the comparison in C18, up to 20 matches on entry text and up to 20 on phrases are fetched by default from the same scope through the search index, and all of them are compared. | Agreed |
| C27 | Parsing has two steps. The classifier takes each new turn alone, with no earlier turns, and returns a fixed record (C28). A turn larger than the model's context is truncated to it before it is sent, and the largest size sent depends on the model and is configured. Then the processor reads windows of the accepted turns, whole turns only, counted in tokens, starting at 16,000, each repeating the last turns of the one before, up to 4,000 tokens. The processor reads replies with what they answer (C23), breaks each new turn into entries (C16) and sets their scope (C19). It makes entries from the full text of a new turn. A turn over 4,000 tokens is shown by its summary when it is only context. The sizes and the 4,000-token limit are configurable and tuned by the quality story. | Agreed |
| C28 | The classifier only decides which turns go into the window for the processor. It is given every turn, the user's and the agent's, one at a time and alone, and understands no conversational context. It rejects a turn that carries no information for the conversation, such as tool output or search results. Anything presented to the user and every response by the user is accepted. It returns the same JSON record for every turn: the session and turn it belongs to, whether the turn is accepted, its kind, a reason, a summary, and whether the turn was truncated. For an accepted turn the kind is a hint for the processor, which may disagree with it: statement (the user states an instruction or a fact), response (a reply to something, such as "yes" or "the other way"), proposal (the agent puts a question or proposal to the user) or information (the agent presents information to the user). For a rejected turn the kind says why: tool_output, search_result or other. The session and turn identifiers are those the history reader gives, set by the worker and not generated by the model, so that a record can be traced to its turn when debugging. A rejected turn also carries a one-sentence reason, so that turns the classifier wrongly dropped can be found and the classifier fixed. The summary is present only for an accepted turn over 4,000 tokens, and keeps every instruction, decision and fact stated. | Agreed |
| C29 | Histories reach the parser in one of two ways. With insrc (version 2 and later), insrc stores the session files of each project in that project's own `.insrc` folder, already in the normalized session format. Earlier versions kept them under the user's `~/.insrc` folder, which is not read. Used directly with an agent, the agent keeps its own files in its own location and format, so each supported agent has a handler that turns its files into the normalized session format. Everything after the handlers reads only the normalized format. agent-pfc defines that format itself, so it depends on nothing from insrc, and takes its structure from insrc's session format as the base. insrc is read through a handler like the others. | Agreed |

## 5. Querying

| ID | Requirement | Status |
|---|---|---|
| Q1 | The agent decides when to consult memory. Memory is never pushed into a session. | Agreed |
| Q2 | Steering text may guide when and how to consult memory. | Agreed |
| Q3 | Retrieval works for generic queries about a decision, such as "display tabular output" or "decide transaction mode". | Agreed |
| Q4 | Instructions and data points can both be queried. | Agreed |
| Q5 | Agents access memory through MCP. | Agreed |
| Q6 | A query returns global entries, the project's entries, and the entries of the modules that contain the paths the agent sends, including their parent directories. Personal entries are included at those levels. | Agreed |
| Q7 | Results are returned as stored, labelled as instruction or data point, with scope, scope reasoning, source, date and score. | Proposed |
| Q9 | The agent judges which results apply. Search is not expected to reject every irrelevant result. | Agreed |
| Q10 | While normalizing an entry, the local model replaces each named entity with its official name, keeping versions, and tags it. Only tagged entities are keyword indexed. The calling agent is steered to use official names and to send with each phrase the names that apply to it. Names are matched loosely: missing a relevant entry is worse than returning an extra one. Exact matches rank first, and loose matches do not crowd out strong vector results. Generic queries rely on vector search. | Agreed |
| Q11 | Memory retrieves by context. When two entries conflict, it returns only the preferred one (L14); the other is not returned. | Agreed |
| Q12 | Retrieved entries are ranked, and configurable count and score thresholds choose those returned for each phrase. | Agreed |
| Q13 | By default the count limit is on and the score threshold is off. The threshold has no default value: the user sets one if turning it on. A result says how many entries the limits cut. | Agreed |
| Q14 | Scope does not affect ranking. | Agreed |
| Q15 | Only registered repos can be queried. | Proposed |
| Q16 | A query searches the search index (L2): entry texts, names and phrases, and walks the graph from the direct matches to correlate meaning. It follows meaning edges and negates, so an exception comes back with the rule it limits, and never replaces. An entry is ranked by its best path, and each hop lowers the score by a factor. How far a search walks (the depth) and that factor are configurable. Their default values are decided after the accuracy tests of the quality story (section 10), which compare depths from 0 up on queries worded differently from the entries. | Agreed |
| Q17 | A query is a list of short context phrases that the calling agent prepares, such as "transaction scope guidelines" or "PostgreSQL access controls", not a prompt. Each phrase carries the official names that apply to it. | Agreed |
| Q18 | The memory server merges the matches for all phrases and returns a list for each phrase, at most 5 entries by default. An entry appears once, under the phrase where it ranked highest, and the other lists fill with their next entries. | Agreed |
| Q19 | For each phrase, up to 20 matches on entry text and up to 20 on phrases are fetched by default. Both this limit and the result limit are configurable, and the fetch limit is not below the result limit. | Agreed |

## 6. Projects and registration

| ID | Requirement | Status |
|---|---|---|
| P1 | An API registers and removes repos. When agent-pfc is tied to insrc, insrc's daemon calls it as projects are added or removed. | Agreed |
| P2 | Registration takes a path and an optional repo ID. The repo ID identifies the project when present, and the path does otherwise. | Agreed |
| P3 | Removing a repo keeps its entries but deactivates them: they are not returned or added to. Registering it again activates them. Global entries learned there stay active. | Agreed |
| P4 | The API offers register, remove, overwrite and list. It requires an absolute path to an existing directory outside system directories. | Proposed |
| P5 | Paths registered with the same repo ID share memory. Removing one removes only that path; the project is deactivated when its last path is removed. Adding an ID that no project uses to a repo registered by path alone keeps its memory. | Agreed |
| P6 | A location belongs to the registered repo with the longest path containing it. If that repo has been removed, the location is unknown; it does not fall to an outer repo. | Agreed |
| P7 | Registering a path held by an active project with an ID that points elsewhere is refused with an error asking the user to resolve it. This covers another project's ID, and a new ID where the path already has a different one. After the path is removed, a normal registration with the new ID is accepted and the earlier entries are kept. Registering a path that has an ID again without one changes nothing. | Agreed |
| P8 | Overwrite moves such a path to the new ID's project. If that takes the earlier project's last path, its project, module and personal entries are deleted, including history; global entries learned there stay. Otherwise nothing is deleted. The deletion cannot be undone. | Agreed |
| P9 | The memory server converts the module paths it receives to their names on disk, so that stored and queried paths match. A path to a folder that no longer exists is kept as given. | Agreed |

## 7. Service and storage

| ID | Requirement | Status |
|---|---|---|
| V1 | A local HTTP memory server serves queries and updates. The MCP side and the daemon use it over HTTP. | Agreed |
| V2 | There is one store, in LanceDB, owned by agent-pfc and not shared with insrc. | Agreed |
| V3 | Two threads, both managed by the memory server, write: the indexer thread, which makes every change to entries, and the compaction thread (V8). Only one of them writes at a time; the other waits its turn. There are no external writes. | Agreed |
| V4 | The work is split across processes so that parsing does not overload the daemon. | Agreed |
| V5 | In local mode the server listens only on loopback, requires a token and checks request origins. Server mode is D7 and D8. | Proposed |
| V6 | The HTTP API is versioned. | Agreed |
| V7 | A user can list and retire entries, through the server. | Proposed |
| V8 | A compaction job runs on a schedule, on its own thread and in batches. It moves retired entries to history and removes their search data, deletes the active-store row of a moved entry once the purge period has passed (7 days by default), and removes old table versions. Reads continue throughout. While a batch runs the indexer thread's writes wait, and they go ahead between batches. Until a retired entry is moved, search skips it. | Agreed |
| V9 | The store accepts a new entry only as active and with an unused ID. Only a retirement changes an existing entry. | Agreed |

## 8. Models and installation

| ID | Requirement | Status |
|---|---|---|
| M1 | Two models are used, one for inference and one for embeddings. Each may be local or external. | Agreed |
| M2 | The local inference choice is Gemma 4 E2B. A 17 GB model is not needed. | Agreed |
| M3 | The local embedding choice is Qwen3 Embedding 0.6B. | Agreed |
| M4 | Both models are chosen by configuration. A local model is downloaded if not present. | Agreed |
| M5 | No dependency on Ollama. | Agreed |
| M6 | The memory service installer installs llama.cpp, used as a Python library. | Agreed |
| M7 | Support Linux, macOS and Windows. | Agreed |
| M8 | First targets: macOS on Apple silicon, Linux x64 and ARM64, Windows x64. | Proposed |
| M9 | Downloads are pinned to a revision and verified by checksum. A failure never substitutes another model. | Agreed |
| M10 | Entries embedded by different embedding models are never mixed. Changing the model means re-embedding. | Agreed |
| M11 | Model calls go through interfaces that name no provider. Configuration routes each call to a local or external model. | Agreed |
| M12 | Inference and embedding are configured separately, each with its own mode, provider and model. All inference work uses the one inference setting. | Agreed |
| M13 | Conversation history is sent to an external model only when a separate setting, off by default, allows it. | Agreed |
| M14 | Without that setting, setting up an external inference model fails with a configuration error that names it, and nothing is indexed. | Agreed |
| M15 | Both default to local models. Keys for external providers come from the environment and never appear in the configuration file or logs. A failed model is never replaced by another. | Proposed |

## 9. Engineering constraints

| ID | Requirement | Status |
|---|---|---|
| N1 | Separation of concerns and modularity are the prime directive, in code and in package structure. | Agreed |
| N2 | Model runtime, storage and history formats sit behind interfaces so each can be replaced. | Proposed |
| N3 | A core, built first, provides the domain types, service contract and base infrastructure that the other modules share. | Agreed |
| N4 | The core is a set of packages with one responsibility each. It depends on no other module. | Agreed |
| N5 | Base infrastructure covers configuration, logging, error types, file locations, project identity and shared interfaces. | Agreed |
| N6 | The core includes the HTTP client for the memory server, used by every module that calls it. | Agreed |
| N7 | Process lifecycle is a separate module with its own design, outside the core. | Agreed |
| N8 | Process lifecycle covers startup, shutdown, health checks and single-instance locking for the server, daemon and worker. | Proposed |
| N9 | Shared code goes in `common` and `utils` packages, organized into modules by subject. | Agreed |
| N10 | Each long-running process (the memory server, the daemon and the worker) is started, stopped and checked through one platform-neutral interface held in the core. It names no platform. The installer registers each process with the platform's own service manager: launchd on macOS, systemd on Linux and a Windows service on Windows. | Agreed |

## 10. Quality targets

These are initial targets, agreed on 20 December 2026. Quality is an iterative process, owned by a separate quality story (not yet started). It builds the labelled sets and a repeatable measurement, records a baseline, and revises these numbers with data. A module is accepted against the targets in force when it is accepted.

Only the retrieval targets have evidence behind them, from the early tests in section 11 and the experiment of L18, both on short, easy rules. The others are judgment, and the baseline may move them. Parsing in particular may not be reachable with the default inference model. If the baseline shows that, the choice is a larger local model, a review step for the user, or lower targets. It is the user's to make.

| Measure | Applies to | Initial target | How measured |
|---|---|---|---|
| Relevant entry found within the first few results | Retrieval | In the top 5 for at least 90% of queries, and in the top 3 for at least 80% | At least 100 real queries over at least 500 entries |
| Entries wrongly hidden by the conflict filter (L14) | Retrieval | No exception hidden, and at most 2% of other entries | The labelled pairs of L18, grown over time |
| Instructions and data points missed | Parsing | At most 20% of the expected entries | Against `data/parser_eval/session_v1/expected.md`, then more sessions |
| Entries wrongly added | Parsing | At most 10% of the entries produced | Same |
| Entries distorted: scope, negation or condition changed (E4, E17) | Parsing | At most 5% | Same |
| Replacements not applied, and entries retired wrongly | Parsing | At most 20% of replacements missed, and at most 5% of retirements wrong | Same |
| Query response time | Server | Median at most 300 ms and 95th percentile at most 1 s, for up to 5 phrases over 10,000 entries, including embedding | Timed over repeated queries |
| Query response time while parsing runs | Server | 95th percentile at most 2 s | Same, during a parsing run |
| Run time and memory use | Parsing worker | One day of history in at most 60 minutes, within 8 GB resident | A timed run on a sample day |

Draft expected entries for measuring the parser are in `data/parser_eval/session_v1/expected.md`.

## 11. What early tests showed

Small, throwaway tests on one Apple M3 Pro. They are indications, not acceptance results.

- On 40 short rules and 40 queries, vector search with the Qwen model put the intended rule in the top 3 for 35 queries. Keyword search managed 9.
- A similarity score threshold did not reliably separate relevant from irrelevant queries.
- Gemma 4 E2B and the Qwen embedding model both load through the llama.cpp Python library (0.3.38).
- On a four-message example, Gemma 4 E2B labelled a fact as an instruction when run without its reasoning step. The labels had not been defined in the prompt.
- Setting the thread count explicitly matters on a loaded machine.
- Linux and Windows are untested.
- The llama.cpp Python release checked had no ready-built package for Intel Macs or Windows ARM64.
- Claude Code deletes old transcripts after 30 days by default, so they must be parsed before then.

## 12. Open questions

1. Answered in 0.14: exceptions are linked to the rules they limit (L1, L8).
2. Answered in 0.15: whole turns, sized in tokens, starting at 16,000 with 4,000 overlap; see C27.
3. Answered in 0.15: see C29 for how, and C13 for the order.
4. Answered in 0.14: see D3.
5. Answered in 0.15: none by default; see Q13. The quality story measures whether any value works.
6. Answered in 0.15: see E18.
7. Answered in 0.15: initial targets are in section 10, revised by the quality story.
8. Answered in 0.15: see N10. How the MCP adapter is started is left to its module (7).
9. Answered in 0.15: all three are designed together and built in phases; see D12.
10. Answered in 0.15: starting values of 50 entries or 5 minutes, tuned after measurement; see D6.
11. Answered in 0.15: phrases are matched by text or close embeddings and their links and edges are joined; see D9.
12. Answered in 0.15: depth and the score factor per hop are configurable, with defaults decided after the accuracy tests; see Q16.

## 13. Modules to design

Proposed breakdown and order. Each gets its own design.

Module 1 is tracked as insrc Epic `48baae126251975e` (`docs/epics/core-base-infrastructure-scopes-E2026112948baae12/`). It supersedes Epics `690f38931e7d3b57` and `3b5f9aa550b6fe9d`, whose documents are history and must not be designed against.

Module 1 comes first because the others build on it. It is reopened, as tracked work, for the link types and relationship library (L7 to L9), and the user identity (D3). It also needs the record of who stated an entry (D10), now agreed. Its contents are:

| Part | Responsibility |
|---|---|
| Domain types | Entries, kinds, scopes, sources, projects and checkpoints |
| Service contract | Request and response types of the memory server API, and its version |
| HTTP client | The one client for the memory server, built on the service contract |
| Configuration | Loading and validating settings, including model selection |
| Logging | One logging setup for every process |
| Errors | Shared error types |
| File locations | Where configuration, data, models and logs live on each platform |
| Project identity | Deciding which project a session or query belongs to |
| Interfaces | The protocols through which modules depend on the model runtime and store |

| Order | Module | Covers |
|---|---|---|
| 1 | Core and base infrastructure | E1 to E9, E11 to E17, P2, P5 to P8, M11, M12, V6, N1 to N6, N9, N10, L7 to L9, D3, D10 |
| 2 | Model management | M1 to M4, M9 |
| 3 | Model runtime | M5, M6, M11 to M15 |
| 4 | Store | V2, V3, V8, V9, E10, E15, E16, M10, P8, Q10 to Q14, Q16, Q19, L2, L5, L12 |
| 5 | Process lifecycle | N7, N8, N10, C11 |
| 6 | Memory server | V1, V3 to V7, P1, P3 to P9, Q15, Q18, Q19, C26, L14, D6 to D9 |
| 7 | MCP adapter | Q1 to Q7, Q9, Q17, L4 |
| 8 | History readers | C3, C8, C9, C13 to C15, C17, C22, A4 to A7 |
| 9 | Parser | C5, C6, C16, C18, C19, C21 to C28, E4, E5, E7 to E9, E13, E15 to E17, M13, M14, L3, L6, L13, A1 |
| 10 | Daemon | C2, C4, C7, C10, C12, C20 |
| 11 | Installer | M6 to M8, N10, S4 |

Requirements of sections 14 to 16 that the table does not list are allocated when the module that owns them is designed.

## 14. Linking and the search index

Designed in `docs/standalone/link-memory-rules-through-phrase-graph-E20261215701d0e62/SPEC.md`. A phrase is a short piece of text, such as "list views", that points to entries.

| ID | Requirement | Status |
|---|---|---|
| L1 | Linking a new entry to the related entries already stored is a core feature. Exceptions are linked to the rules they limit. | Agreed |
| L2 | One global graph of phrases, names and entry texts is the search index, used both when adding an entry and when querying. The graph only indexes entries and can be rebuilt from them; the entries are the record. | Agreed |
| L3 | When an entry is indexed, the local inference model writes its search phrases and states the relationships between phrases, between entries, and between a phrase and an entry. | Agreed |
| L4 | When searching, the calling agent is steered to expand its own phrases. | Agreed |
| L5 | Phrase edges are shared across projects. Entries are filtered by scope when read: global entries and the caller's own project, module and personal entries. | Agreed |
| L6 | Adding an entry searches every scope that overlaps its own, so that a broader entry also finds the narrower ones under it. Linking never drops or replaces an entry of another scope. | Agreed |
| L7 | Each edge holds one 32-bit word: 8 group flag bits and 24 type flag bits, with types unique across groups. A 64-bit word with 8 group bits and 56 type bits may replace it if needed. | Agreed |
| L8 | The first groups and types are index (indexes), meaning (specializes, generalizes, same, overlaps, negates) and history (replaces). Specializes with negates reads as an exception, specializes alone as a refinement, and same with negates as competing entries. | Agreed |
| L9 | One common library builds and reads the word and returns group and type enums. The rules for which combinations are valid are kept apart from it, because they will change. | Agreed |
| L10 | Validity rules are checked when a relationship is created, not when it is read. A word with unknown bits is refused. | Proposed |
| L11 | A phrase edge states what words mean, never what must be done. Phrases that mean the same become one node, confirmed by the model. Opposites are never merged. | Proposed |
| L12 | Each edge can be traced to the entries it came from and is removed when none of them is active. | Proposed |
| L13 | A replacement happens only on a clear change of decision, within one scope (E8, C18). The model applies duplicate and replacement decisions without approval, and the user corrects them afterwards. | Agreed |
| L14 | Entries that contradict each other at the same level stay active and linked as competing. Retrieval returns only the preferred one: the asking user's own entry first, then the latest. The other takes no result slot. When only the losing entry matches a query, the preferred one is returned in its place. The filter applies only to competing entries (same level plus negation). An exception, which is narrower than the entry it limits, is never filtered: both are returned. | Agreed |
| L15 | "Latest" means when the user stated it, not when it was processed. A repeated statement updates a last-said date. | Proposed |
| L16 | Every dropped duplicate, replacement and conflict is recorded in a decision log: a file outside the database that the user can review offline. | Agreed |
| L17 | The user's corrections are recorded in the decision log too. | Proposed |
| L18 | A throwaway experiment on labelled pairs of entries comes first. It measures how accurately the local model judges duplicates, replacements and relationships. It ran on 15 December 2026 and did not test walking the graph, so the walking depth and the score factor per hop are left to the quality story (Q16). | Agreed |

## 15. Reindex and archive

| ID | Requirement | Status |
|---|---|---|
| A1 | There are two kinds of reindex. A basic one starts from the stored normalized entries and writes the phrases and relationships again. A complete one starts from the stored chat histories. | Agreed |
| A2 | With insrc, a complete reindex reads the histories insrc keeps. With a command-line agent and archiving off, it reads whatever the agent still has. With archiving on, it reads the archive and anything on disk not yet archived. | Agreed |
| A3 | A complete reindex carries over, unchanged, the entries whose history is gone, and applies the user's corrections (L17) again. | Proposed |
| A4 | When archiving is on (C17), conversations are compressed and stored in a configured location through a delegate storage handler that saves, lists and fetches. A local folder and S3 are separate backends behind it. | Agreed |
| A5 | Raw conversations are archived only to a location the user or organisation configures, inside the organisation's own storage boundary. There is no default remote location. | Agreed |
| A6 | Access keys for a remote archive come from the environment, not the configuration file. | Proposed |
| A7 | A reindex of a shared archive reads either only the requesting user's conversations or everyone's, as configured. | Agreed |

## 16. Deployment

Designed in `docs/standalone/deploy-memory-locally-server-both-E20261215343f1be6/SPEC.md`.

| ID | Requirement | Status |
|---|---|---|
| D1 | agent-pfc can be deployed in three modes: local, server, and server plus local. | Agreed |
| D2 | Local mode holds one user's memory, built from that user's histories. Server mode holds an organisation's memory, built from its users' histories. In server plus local mode the local installation caches the organisation's memory and also keeps the user's own memories. | Agreed |
| D3 | A user is the machine user locally. In an organisation the machine user is linked to an SSO user. Identity comes from a provider behind an interface that names no product. insrc's IDs and an SSO login are providers, and the machine user is the default when agent-pfc runs standalone. | Agreed |
| D4 | Personal entries are marked in the same index (E3) and are never sent to the server. | Agreed |
| D5 | In server plus local mode, shared changes are committed locally first. Parsing, deduplication and keyword expansion run on the local machine. | Agreed |
| D6 | Changes are synchronised in batches. A batch is sent when a fixed size is reached or a fixed time has passed, whichever comes first, and both are configurable. Server updates reach the cache on the same schedule. The starting values are 50 entries or 5 minutes, whichever comes first. They are placeholders, tuned once real sync use has been measured. | Agreed |
| D7 | A client takes its server endpoint, TLS settings and credentials from configuration. No network layout is fixed. | Agreed |
| D8 | The server authenticates clients itself and listens beyond loopback only when explicitly configured. | Proposed |
| D9 | The server merges batches from many users, because one machine cannot see another user's duplicates or conflicts. All machines use one pinned embedding model (M10). When merging phrase graphs, the server treats two phrases as the same when their normalized text matches or their embeddings are very close. It joins their links to entries and keeps the edges from every machine. A merge never rewrites an entry, and the conflict filter (L14) runs on the merged result. | Agreed |
| D10 | Shared entries record who stated them, which the preference in L14 needs. | Agreed |
| D11 | A manual "sync now" works alongside the schedule. | Proposed |
| D12 | Every module is designed for all three deployment modes (D1), so nothing in the design leaves one mode out. Building is phased: each design says which part is built first and which later, and the order is decided when the module is planned. A phase may leave a mode unbuilt but never makes its later addition a redesign. | Agreed |
