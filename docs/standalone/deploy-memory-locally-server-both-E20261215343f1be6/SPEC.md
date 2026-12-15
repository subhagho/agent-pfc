<!-- insrc:artifact SPEC-343f1be645c2facd -->

# Spec: agent-pfc memory can be deployed in three modes.

**Category:** requirements

## Intent

agent-pfc memory can be deployed in three modes. It builds on the phrase-graph linking spec SPEC-701d0e6227fe808b.

**Modes**

- Local: the memory belongs to one user and is built only from that user's histories.
- Server: the memory is an organisation's memory, built from its users' histories.
- Server plus local: the local installation caches the organisation's memory and also keeps the user's own memories.

**Identity**

- A user is the machine user locally. In an organisation the machine user is linked to an SSO user. insrc already has repo ID and machine user constructs, and the missing piece is the SSO user.
- agent-pfc stays standalone: its own default is the machine user, and insrc IDs or an SSO login are providers behind one interface that names no product.
- A reindex of a shared archive reads either only the requesting user's conversations or everyone's, as configured.

**Scope**

- The scope taxonomy is unchanged: reach is global, project or module, and any reach can be marked personal to a user. Personal entries live in the same index and are never sent to the server.
- A shared global rule applies to all repositories registered with the organisation's server (E11). A global rule marked personal stays on the user's device.

**Writing and syncing in server plus local mode**

- Shared changes are committed locally first. Parsing, deduplication, keyword expansion and the other indexing work run on the local machine.
- Changes are synchronised to the server in batches. A batch is sent when a fixed size is reached or a fixed time has passed, whichever comes first, and both are configurable. Server updates reach the cache on the same schedule.

**Conflicts between rules**

- Contradicting rules, including those of two users in the same scope, are both kept and linked as competing. Neither is retired.
- Retrieval returns only the preferred rule. The asking user's own rule comes first, then the latest. The losing rule is not returned and takes no result slot. When only the losing rule matches a query, the preferred rule is returned in its place.
- Every such conflict is logged for the user to review offline.

**Network**

- The connection is picked from configuration: the server endpoint, TLS settings and credentials. The design fixes no network layout.

**Archive:** as in the linking spec. Raw conversations are archived only to a location the user or organisation configures, inside the organisation's own storage boundary.

## Scope boundary

This spec settles what the three deployments must do. It does not design the server, the sync protocol, the module changes or any build.

**Requirements to update in docs/REQUIREMENTS.md:** open question 4 (identity) is answered; E11 (global scope in server mode); Q11 (memory now returns only the preferred rule of a conflict, so it does decide); V5 (loopback only applies to local mode, and the server listens elsewhere only when configured); C15 and C17 (archive location). The conflict filter also contradicts two decisions in the linking spec, SPEC-701d0e6227fe808b, which return both rules; that spec needs a correction before approval.

**Differences from insrc's recorded summary,** which follow what the user said: the network layout is not fixed, so the recorded "private network endpoint" choice and its three non-goals (public exposure, gateway, internet-reachable endpoint) do not apply; the sync trigger is size or time, not time alone; and a conflict returns the preferred rule only, not both.

**Proposed by the assistant and not separately confirmed:**

- Shared entries record who stated them, which the own-rule preference needs.
- The server merges batches from many users, since one machine cannot see another user's duplicates or conflicts, and all machines use one pinned embedding model (M10).
- The server authenticates clients itself, whatever sits in front of it, and listens beyond loopback only when explicitly configured.
- A manual sync-now works alongside the schedule.

**Not yet decided:** the default batch size and interval, and how the server merges phrase graphs from different machines.

## Non-goals

- Archiving raw conversations outside the organisation's storage boundary.
- Uploading personal memory entries to the server or syncing them across devices in server plus local mode.
- Automatically replacing a contradictory shared rule with the most recent rule.
- Requiring users to manually initiate routine reconciliation and cache updates.
- Applying organisation-wide shared rules to repositories that are registered only locally or with another organisation's server.
- Server-managed identity
- Allow users to opt in to private server sync
- Sync all personal entries to private server storage
- Use the latest rule
- Require an organisation reviewer
- Commit shared changes on the server
- Automatically as changes arrive and on reconnect
- Only when the user requests sync
- Only repositories the organisation explicitly includes
- Only repositories the current user is authorised to access

## Decisions

- **Organisation-issued identity** — Both options support local-only use. The identity model determines how an archive reindex selects only one user's conversations and how a personal memory profile is associated with an organisation account.
  - Ruled out: _Server-managed identity_
- **Keep personal entries on their originating device** — The organisation-issued identity establishes who owns an entry. This decision governs storage for derived personal memory entries, while raw conversation archiving follows the existing archive configuration.
  - Ruled out: _Allow users to opt in to private server sync_, _Sync all personal entries to private server storage_
- **Keep and link both rules** — This decision applies to rules admitted to shared organisational memory. Personal memory entries stay on their originating device in server plus local mode.
  - Ruled out: _Use the latest rule_, _Require an organisation reviewer_
- **Commit shared changes locally and reconcile with the server** — Personal entries already stay on their originating device. This decision applies to shared entries and determines when a local cache can show a shared change as committed.
  - Ruled out: _Commit shared changes on the server_
- **Automatically in batches, when a fixed size is reached or a fixed time interval has passed** — Shared changes are committed locally first. This decision sets when those changes are reconciled and when the cache receives server updates. The user asked for batches because syncing every change causes too much churn in large organisations.
  - Ruled out: _Automatically as changes arrive and on reconnect_, _Only when the user requests sync_
- **Connection picked from configuration** — The user decided the network layout is not fixed by the design. insrc offered only three layouts and recorded the first, so this entry replaces that record; no layout is excluded.
- **All repositories registered with the organisation's server** — E11 defines global scope as all registered repositories. The deployment spec needs to establish which repositories count when organisational memory is shared through the private server and its local caches.
  - Ruled out: _Only repositories the organisation explicitly includes_, _Only repositories the current user is authorised to access_

## Citations

- **[[c1]]** `step-output` `s1`
- **[[c2]]** `prior-artifact` `SPEC-701d0e6227fe808b`
- **[[c3]]** `stakeholder` `User in chat: insrc already has repo ID and machine user constructs; the only piece missing is an SSO user`
- **[[c4]]** `stakeholder` `User in chat: scope already defines global, repo and local; personal entries are in the same index, scoped as local`
- **[[c5]]** `stakeholder` `User in chat: conflicts are marked for offline attention; the user's own rules take precedence over the latest rule; the memory filters rather than returning both`
- **[[c6]]** `stakeholder` `User in chat: commit locally first, do deduplication and keyword expansion on the local machine, and sync to the server in batches of fixed size or time`
- **[[c7]]** `stakeholder` `User in chat: the connection is picked from configuration`
- **[[c8]]** `stakeholder` `User in chat: a shared global rule applies to all registered repos`
- **[[c9]]** `doc` `docs/REQUIREMENTS.md`
