"""Run the core's conversation definitions over real transcripts. Prints counts only."""

import glob
import json
import os
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone

from agent_pfc.core.common.checkpoints import Checkpoint
from agent_pfc.core.common.entries import ProjectId, Source
from agent_pfc.core.common.extraction import Message, MessageRole
from agent_pfc.core.common.failures import Failure
from agent_pfc.core.common.projects import Registration
from agent_pfc.core.common.users import UserId
from agent_pfc.core.identity.paths import canonical_path
from agent_pfc.core.identity.rules import locate, register

HOME = os.path.expanduser("~")
# The logs name no user, and these runs print counts only.
SPEAKER = UserId("logs")
NOISE_PREFIXES = (
    "<system-reminder>", "<environment_context>", "# AGENTS.md", "<user_instructions>",
    "<command-name>", "<local-command", "Caveat:", "<ide_", "[Request interrupted",
    "<user-prompt-submit-hook>", "<task-notification>", "This session is being continued",
)


def iso(ms: float) -> str:
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat()


def claude_sessions():
    for path in glob.glob(f"{HOME}/.claude/projects/*/*.jsonl"):
        yield path


def read_claude(path):
    cwd, rows = None, []
    for n, line in enumerate(open(path, encoding="utf-8", errors="replace")):
        try:
            d = json.loads(line)
        except ValueError:
            rows.append(("bad-json", n, None, None, None, None))
            continue
        if cwd is None:
            cwd = d.get("cwd") or (d.get("attachment") or {}).get("snapshot", {}).get("workingDirectory")
        t = d.get("type")
        if t not in ("user", "assistant"):
            continue
        content = (d.get("message") or {}).get("content")
        if isinstance(content, str):
            text = content
        elif isinstance(content, list):
            text = "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
        else:
            text = ""
        rows.append(("msg", n, "user" if t == "user" else "agent", text, d.get("timestamp"), d.get("uuid")))
    return cwd, rows, os.path.basename(path)[:-6]


def read_codex(path):
    cwd, rows, sid = None, [], os.path.basename(path)
    for n, line in enumerate(open(path, encoding="utf-8", errors="replace")):
        try:
            d = json.loads(line)
        except ValueError:
            rows.append(("bad-json", n, None, None, None, None))
            continue
        p = d.get("payload") or {}
        if d.get("type") == "session_meta":
            cwd, sid = p.get("cwd"), p.get("id") or sid
        if d.get("type") == "response_item" and p.get("type") == "message" and p.get("role") in ("user", "assistant"):
            text = "\n".join(c.get("text", "") for c in p.get("content", []) if isinstance(c, dict))
            rows.append(("msg", n, "user" if p["role"] == "user" else "agent", text, d.get("timestamp"), p.get("id")))
    return cwd, rows, sid


def read_vibe(directory):
    rows, n = [], 0
    meta = {}
    try:
        meta = json.load(open(f"{directory}/meta.json"))
    except Exception:
        pass
    for f in sorted(glob.glob(f"{directory}/journal/*.jsonl")):
        for line in open(f, encoding="utf-8", errors="replace"):
            n += 1
            try:
                d = json.loads(line)
            except ValueError:
                rows.append(("bad-json", n, None, None, None, None))
                continue
            for item in (d.get("payload") or {}).get("delta", []) if isinstance((d.get("payload") or {}).get("delta"), list) else []:
                e = item.get("entry") if isinstance(item, dict) else None
                if not isinstance(e, dict) or e.get("role") not in ("user", "assistant"):
                    continue
                text = "\n".join(c.get("text", "") for c in e.get("content", []) if isinstance(c, dict))
                rows.append(("msg", n, "user" if e["role"] == "user" else "agent", text, iso(e["createdAt"]) if e.get("createdAt") else None, e.get("id")))
    cwd = meta.get("origin_directory") or meta.get("cwd") or meta.get("workingDirectory") or meta.get("working_directory")
    return cwd, rows, os.path.basename(directory)


def main():
    sources = {
        "claude": [(read_claude, p) for p in claude_sessions()],
        "codex": [(read_codex, p) for p in glob.glob(f"{HOME}/.codex/sessions/**/*.jsonl", recursive=True)],
        "vibe": [(read_vibe, p) for p in glob.glob(f"{HOME}/.vibe/logs/session/unified/*") if os.path.isdir(p)],
    }
    all_cwds = defaultdict(set)
    for agent, items in sources.items():
        stats = Counter()
        reasons = Counter()
        lengths = []
        per_session_unsorted = per_session_dupe = 0
        cp_fail = 0
        noise = Counter()
        for reader, path in items:
            try:
                cwd, rows, sid = reader(path)
            except Exception as e:  # reader problem, not a definition problem
                stats["reader_error"] += 1
                continue
            stats["sessions"] += 1
            if cwd:
                all_cwds[agent].add(cwd)
            else:
                stats["no_cwd"] += 1
            last_time, seen, last_ok = None, set(), None
            times = []
            for kind, pos, role, text, when, mid in rows:
                if kind != "msg":
                    stats["bad_json_lines"] += 1
                    continue
                stats["messages"] += 1
                stats[f"role_{role}"] += 1
                try:
                    src = Source(agent=agent, session_id=sid, file=os.path.basename(path), position=pos, spoken_at=when or "", stated_by=SPEAKER)
                    Message(source=src, role=MessageRole(role), text=text or "")
                    stats["valid"] += 1
                    lengths.append(len(text))
                    last_ok = (src, mid or f"line-{pos}")
                    if role == "user" and text.lstrip().startswith(NOISE_PREFIXES):
                        noise[text.lstrip()[:18]] += 1
                    h = hash(text)
                    if h in seen:
                        per_session_dupe += 1
                    seen.add(h)
                    times.append(when)
                except Failure as f:
                    field = f.message.split(" must")[0]
                    reasons[f"{field}: {f.message[:60]}"] += 1
                    stats["invalid"] += 1
            if times != sorted(times):
                per_session_unsorted += 1
            if last_ok:
                src, mid = last_ok
                try:
                    Checkpoint(agent=agent, session_id=src.session_id, file=src.file, position=src.position, last_message_id=mid, last_message_at=src.spoken_at)
                    stats["checkpoints_ok"] += 1
                except Failure:
                    cp_fail += 1
        print(f"\n== {agent} ==")
        print(dict(stats))
        if lengths:
            lengths.sort()
            print("text length: median", statistics.median(lengths), "p99", lengths[int(len(lengths) * 0.99) - 1], "max", lengths[-1], ">100k:", sum(1 for x in lengths if x > 100_000))
        print("invalid reasons:", dict(reasons.most_common(8)))
        print("checkpoint failures:", cp_fail, "| sessions with unsorted times:", per_session_unsorted, "| repeated texts inside a session:", per_session_dupe)
        print("user messages that are harness text:", sum(noise.values()), dict(noise.most_common(6)))

    # Identity: register every real working directory, then locate each again.
    print("\n== identity ==")
    known, n, canon_fail, canon_changed = [], 0, 0, 0
    cwds = sorted({c for s in all_cwds.values() for c in s})
    for c in cwds:
        try:
            if not os.path.isabs(c):
                canon_fail += 1
                continue
            canon = canonical_path(c) if os.path.exists(c) else c
            canon_changed += canon != c
            n += 1
            known_ids = [p for p in known]
            r = register(known_ids, Registration(path=canon), ProjectId(f"p{len(known)}"))
            known = [p for p in known if p.id != r.project.id] + [r.project]
        except Failure as f:
            canon_fail += 1
    located = unknown = 0
    for c in cwds:
        try:
            locate(known, canonical_path(c) if os.path.exists(c) else c)
            located += 1
        except Failure:
            unknown += 1
    print(f"distinct working directories: {len(cwds)}; registered projects: {len(known)}; canonical form differed: {canon_changed}; failed to register: {canon_fail}; located again: {located}; not located: {unknown}")
    print("cwds missing on disk:", sum(1 for c in cwds if not os.path.exists(c)))


main()
