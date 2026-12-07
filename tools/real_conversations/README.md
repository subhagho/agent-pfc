# Real-conversation checks

Read-only scripts that run the core's conversation definitions over the chat transcripts of this machine. They print counts only, never conversation text, and write nothing. The results of a run go to `docs/real-conversation-feedback.md`.

They read `~/.claude/projects`, `~/.codex/sessions` and `~/.vibe/logs/session/unified`. They are not part of the package and are not run by the tests.

Run each with `uv run python tools/real_conversations/<script>.py`:

| Script | What it does |
|---|---|
| `baseline.py` | No filter. Builds a `Source`, `Message` and `Checkpoint` for every record with a role and checks the identity code on every working directory. |
| `prefixes.py` | Counts the kinds of markup that user and agent texts start with, to find harness text. |
| `filter_run.py` | Applies the candidate harness-text rules (see the feedback log) and repeats the checks on what is kept. |
| `residual.py` | Looks at what the filter keeps: long user messages and the kept Codex sessions. |
| `export_run.py <file>` | Runs the core over one exported chat (JSON with a `history` list), drops harness text, and checks resuming from a checkpoint cut after every message. Takes the path as an argument; nothing from the export is stored in the repo. |
