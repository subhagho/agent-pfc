<!-- insrc:artifact SPEC-701d0e6227fe808b -->

# Spec: Linking a new rule to the related rules already stored is a core feature of agent-pfc memory.

**Category:** requirements

## Intent

Linking a new rule to the related rules already stored is a core feature of agent-pfc memory. One rebuildable global graph of phrases, names and rule texts is the search index for both adding and querying rules. The rules are the record; the graph only indexes them.

**Graph and search**

- At indexing time the local model writes search phrases and labels stated relationships. At query time the calling agent is instructed to expand its own search phrases.
- Phrase edges are shared across projects. Ordinary queries match active rules within the applicable global, project, module and personal scopes.
- Adding a rule searches a wider set than querying: every scope that overlaps the new rule's, so that a broader rule also finds the narrower rules under it.

**Relationships**

- Each edge stores one bitmap word: 8 group flag bits and 24 type flag bits, types globally unique, widening to 8 group bits and 56 type bits if needed.
- Initial groups and types: index (indexes), meaning (specializes, generalizes, same, overlaps, negates), history (replaces). Coverage plus negation gives the reading: specializes with negates is an exception, specializes alone a refinement, same with negates a competing rule.
- A common library builds and reads the word and returns group and type enums. Validity rules are expected to change and are kept separate from it.

**Rule lifecycle**

- Within one scope, the local model drops a new rule only when it is fully equivalent to an active rule, and retires an earlier rule only on a clear change of decision. When in doubt the rule is stored. Neither needs approval; the user corrects afterwards.
- The latest statement takes effect. A retired rule is kept in history with its replacement link and is no longer searched.
- Unclear contradictions between rules at the same level stay active and linked as competing. Retrieval returns only the preferred rule: the asking user's own rule first, then the latest. The other stays stored, is not returned and takes no result slot, and the conflict is logged for offline review. When only the losing rule matches a query, the preferred rule is returned in its place. This filter applies only to competing rules (same level plus negation). An exception, which is narrower than the rule it limits, is never filtered: both are returned.
- Each dropped duplicate, each replacement and each conflict is recorded in a decision log, a file outside the database that the user can review offline.

**Reindex**

- Basic: from the stored normalized rules, generating phrases and relationship labels again.
- Complete: from stored chat histories. With insrc, the histories insrc keeps; with a command-line agent and archiving off, whatever the agent still has; with archiving on, the archive plus anything on disk not yet archived.

**Conversation archive**

- Archiving is off by default. When on, conversations are compressed and stored in a configured location through a delegate storage handler (save, list, fetch), with a local folder and S3 behind it.
- Raw conversations may be archived to a configured location inside the user's or organisation's own storage boundary. There is no default remote location. Sending history to an external model stays governed by its own setting (M13).

**First step:** an experiment on labelled rule pairs, to measure how accurately the local model judges relationships and to set traversal depth and path ranking.

## Scope boundary

This spec settles what linking, search, reindex and archiving must do. It does not design the modules, fix traversal depth or path ranking, or approve any build.

**Requirements to update in docs/REQUIREMENTS.md:** Q16, Q19, C26, E15 and E16 (the graph replaces flat search over text and related terms); E10 (history is never purged; explicit deletion such as overwriting a project still deletes); C15 (history may go to a configured archive location); C17 (remote archiving); Q11 (memory now returns only the preferred rule of a conflict, so it does decide); open question 1 is answered. Module 1's store interface has to be reopened before module 4 is built.

**Proposed by the assistant and not separately confirmed:**

- Phrases that mean the same become one node, confirmed by the model; opposites are never merged; a phrase edge states what words mean, never what must be done.
- Each edge can be traced to the rules it came from and is removed when none of them is active.
- "Latest" means when the user said it, not when it was processed; a repeated statement updates a last-said date.
- The user's corrections are recorded in the decision log and reapplied by a complete reindex, and rules whose history is gone are carried over unchanged.
- Archive access keys come from the environment. The organisation is responsible for the configured location being inside its boundary.

**Decided since:** whether a reindex of a shared archive reads only the user's own conversations or everyone's is configurable. Agent-pfc is to run in local mode (one user's memory), server mode (an organisation's memory) or server plus local mode (local caches the organisation's memory and keeps the user's own memories). That is a separate spec, SPEC-343f1be645c2facd, which also settles user identity, what stays local, contradictions between users, writing and syncing, and server security.

## Non-goals

- Create phrase edges from co-occurrence alone.
- Make the graph the authoritative rule store.
- Discard superseded rules or unresolved contradictions.
- Drop duplicates or retire superseded rules across scope boundaries.
- Replay the original model-generated phrases and relationship labels during a rebuild.
- Return superseded rules or use their matches to surface replacements in ordinary queries.
- Fix traversal depth or path ranking before the labelled rule-pair experiment.
- Treat partial overlap or one-way implication as duplication.
- Require case-by-case human approval for the model's same-scope duplicate and clear supersession judgments.
- Prefer the narrower scope
- Use explicit overrides
- Allow explicit transfers across scopes
- Replay stored phrases and labels
- Current replacement only
- Current replacement with the matched history
- Store retirement status only
- Require identical normalized text
- Require user confirmation
- Require an explicit user instruction
- Return only rules that match independently
- Return both with scope and conflict
- Return both and flag the conflict

## Decisions

- **Return only the preferred rule and log the conflict** — The asking user's own rule is preferred, then the latest. The losing rule stays stored and linked as competing; it is not returned, so it takes no result slot and cannot confuse the agent, and the conflict is logged for offline review. Scope does not decide the preference. The user chose this over returning both rules. The user also decided that the filter fires only on competing rules; an exception is returned together with the rule it limits.
  - Ruled out: _Return both with scope and conflict_, _Prefer the narrower scope_, _Use explicit overrides_
- **Keep both lifecycle operations within the same scope** — Retrieval returns the preferred rule of a conflict and keeps the other stored and linked. This decision determines when a write can remove a rule from active retrieval.
  - Ruled out: _Allow explicit transfers across scopes_
- **Regenerate phrases and labels** — Both options rebuild from the authoritative rule store and preserve recorded lifecycle decisions. The choice determines whether ordinary rebuilds can change model-generated links.
  - Ruled out: _Replay stored phrases and labels_
- **Match current rules only** — Same-scope supersession already makes the latest rule current and keeps the older rule in history. This decision sets how a match on the older rule appears in ordinary retrieval.
  - Ruled out: _Current replacement only_, _Current replacement with the matched history_
- **Store the replacement link** — Retirement determines which rules ordinary queries can match. The open question is whether the identity of the replacement is also an authoritative lifecycle fact.
  - Ruled out: _Store retirement status only_
- **Require full equivalence in meaning** — The scope boundary and treatment of supersession and contradictions are settled. This decision defines what counts as a duplicate. The labelled rule-pair experiment will measure whether the local model can apply that criterion reliably.
  - Ruled out: _Require identical normalized text_
- **Apply model judgments automatically** — The same-scope and full-equivalence criteria determine which rules qualify. This decision determines who may act on a model inference, with the model's accuracy still to be measured.
  - Ruled out: _Require user confirmation_, _Require an explicit user instruction_
- **Return the preferred rule when either rule of a competing pair matches** — Same-scope contradictions remain active and linked when supersession is unclear. When only the losing rule matches a query, the preferred rule is returned in its place, found through the link.
  - Ruled out: _Return only rules that match independently_, _Return both and flag the conflict_

## Citations

- **[[c1]]** `step-output` `s1`
- **[[c2]]** `stakeholder` `User in chat: the rules are never lost and edges only index them; only detected duplicates are ignored`
- **[[c3]]** `stakeholder` `User in chat: bitmap relationship word of 8 group and 24 type bits, globally unique types, read through a common library with rules kept apart`
- **[[c4]]** `stakeholder` `User in chat: two reindex types, from the normalized rules and from stored chat histories`
- **[[c5]]** `stakeholder` `User in chat: no manual approval during indexing, retrospective corrections only, decisions logged outside the database`
- **[[c6]]** `stakeholder` `User in chat: insrc keeps histories; archiving compresses conversations to a configured location, possibly shared such as S3, through a delegate handler`
- **[[c7]]** `stakeholder` `User in chat: enterprises keep conversations inside their own storage boundary, never arbitrary locations`
- **[[c8]]** `doc` `docs/REQUIREMENTS.md`
