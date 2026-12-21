"""Candidate harness-text rules, run over the real transcripts. Prints counts only."""

import glob
import json
import os
import re
import statistics
from collections import Counter, defaultdict

from agent_pfc.core.common.checkpoints import Checkpoint
from agent_pfc.core.common.entries import ProjectId, Source
from agent_pfc.core.common.extraction import Message, MessageRole
from agent_pfc.core.common.failures import Failure
from agent_pfc.core.common.projects import Registration
from agent_pfc.core.common.users import UserId
from agent_pfc.core.identity.paths import canonical_path
from agent_pfc.core.identity.rules import locate, register

H = os.path.expanduser("~")
# The logs name no user, and these runs print counts only.
SPEAKER = UserId("logs")
AUTOMATED_FIRST = ("## System", "# Build validation")
CLAUDE_USER_HARNESS = ("<task-notification", "<local-command-", "<command-name>", "Caveat:", "[Request interrupted")
CODEX_USER_HARNESS = ("# AGENTS.md instructions", "<environment_context")
REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>", re.S)


def text_of(content, kinds=("text", "input_text", "output_text")):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") in kinds)
    return ""


def iso_ms(ms):
    from datetime import datetime, timezone
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat()


def claude(path):
    out, cwd = [], None
    for n, line in enumerate(open(path, encoding="utf-8", errors="replace")):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        cwd = cwd or d.get("cwd") or (d.get("attachment") or {}).get("snapshot", {}).get("workingDirectory")
        t = d.get("type")
        if t not in ("user", "assistant"):
            continue
        m = d.get("message") or {}
        text = text_of(m.get("content"))
        why = None
        if not text.strip():
            why = "no-text(tool/thinking)"
        elif t == "user" and (d.get("isCompactSummary") or d.get("isMeta") or d.get("isVisibleInTranscriptOnly")):
            why = "claude-flag(compact/meta)"
        elif t == "assistant" and (m.get("model") == "<synthetic>" or d.get("isApiErrorMessage")):
            why = "synthetic-agent"
        elif t == "user" and text.lstrip().startswith(CLAUDE_USER_HARNESS):
            why = "harness-marker"
        out.append(dict(pos=n, role="user" if t == "user" else "agent", text=text, when=d.get("timestamp"), mid=d.get("uuid"), drop=why))
    return cwd, out, os.path.basename(path)[:-6]


def codex(path):
    out, cwd, sid = [], None, os.path.basename(path)
    for n, line in enumerate(open(path, encoding="utf-8", errors="replace")):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        p = d.get("payload") or {}
        if d.get("type") == "session_meta":
            cwd, sid = p.get("cwd"), p.get("id") or sid
        if d.get("type") == "response_item" and p.get("type") == "message" and p.get("role") in ("user", "assistant"):
            text = text_of(p.get("content"))
            why = None
            if not text.strip():
                why = "no-text(tool/thinking)"
            elif p["role"] == "user" and text.lstrip().startswith(CODEX_USER_HARNESS):
                why = "harness-marker"
            out.append(dict(pos=n, role="user" if p["role"] == "user" else "agent", text=text, when=d.get("timestamp"), mid=p.get("id"), drop=why))
    return cwd, out, sid


def vibe(directory):
    out, n, cwd = [], 0, None
    try:
        cwd = json.load(open(f"{directory}/meta.json")).get("origin_directory")
    except Exception:
        pass
    for f in sorted(glob.glob(f"{directory}/journal/*.jsonl")):
        for line in open(f, encoding="utf-8", errors="replace"):
            n += 1
            try:
                d = json.loads(line)
            except ValueError:
                continue
            delta = (d.get("payload") or {}).get("delta")
            for item in delta if isinstance(delta, list) else []:
                e = item.get("entry") if isinstance(item, dict) else None
                if isinstance(e, dict) and e.get("role") in ("user", "assistant"):
                    text = text_of(e.get("content"))
                    out.append(dict(pos=n, role="user" if e["role"] == "user" else "agent", text=text,
                                    when=iso_ms(e["createdAt"]) if e.get("createdAt") else None, mid=e.get("id"),
                                    drop=None if text.strip() else "no-text(tool/thinking)"))
    return cwd, out, os.path.basename(directory)


READERS = {
    "claude": (claude, glob.glob(f"{H}/.claude/projects/*/*.jsonl")),
    "codex": (codex, glob.glob(f"{H}/.codex/sessions/**/*.jsonl", recursive=True)),
    "vibe": (vibe, [p for p in glob.glob(f"{H}/.vibe/logs/session/unified/*") if os.path.isdir(p)]),
}


def main():
    cwds_kept = defaultdict(set)
    for agent, (reader, paths) in READERS.items():
        c = Counter()
        dropped = Counter()
        kept_len, embedded, residual = [], Counter(), Counter()
        invalid = Counter()
        for path in paths:
            cwd, rows, sid = reader(path)
            c["sessions"] += 1
            first = next((r["text"] for r in rows if r["role"] == "user" and not r["drop"]), None)
            automated = first is not None and first.lstrip().startswith(AUTOMATED_FIRST)
            if automated:
                c["sessions_automated(dropped whole)"] += 1
                dropped["whole-session"] += sum(1 for r in rows if not r["drop"])
                continue
            kept_here = 0
            last = None
            for r in rows:
                if r["drop"]:
                    dropped[r["drop"]] += 1
                    continue
                text = r["text"]
                if "\0" in text:
                    text = text.replace("\0", "")
                    c["nul_scrubbed"] += 1
                if r["role"] == "user" and "<system-reminder>" in text:
                    stripped = REMINDER.sub("", text)
                    embedded["reminder_in_user_text"] += 1
                    if not stripped.strip():
                        embedded["reminder_was_whole_text"] += 1
                try:
                    src = Source(agent=agent, session_id=sid, file=os.path.basename(path), position=r["pos"], spoken_at=r["when"] or "", stated_by=SPEAKER)
                    Message(source=src, role=MessageRole(r["role"]), text=text)
                except Failure as f:
                    invalid[f.message[:50]] += 1
                    continue
                kept_here += 1
                c[f"kept_{r['role']}"] += 1
                kept_len.append(len(text))
                last = (src, r["mid"] or f"line-{r['pos']}")
                if r["role"] == "user":
                    if len(text) > 20000:
                        residual["user_over_20k_chars"] += 1
                    if text.lstrip().startswith(("#", "{", "[")):
                        residual["user_starts_with_#_or_json"] += 1
                    if text.count("\n") > 200:
                        residual["user_over_200_lines"] += 1
            if kept_here:
                c["sessions_with_human_or_agent_text"] += 1
                if cwd:
                    cwds_kept[agent].add(cwd)
                if last:
                    try:
                        Checkpoint(agent=agent, session_id=last[0].session_id, file=last[0].file, position=last[0].position, last_message_id=last[1], last_message_at=last[0].spoken_at)
                        c["checkpoints_ok"] += 1
                    except Failure:
                        c["checkpoint_fail"] += 1
        print(f"\n== {agent} ==")
        print(dict(c))
        print("dropped:", dict(dropped))
        print("embedded system-reminder in kept user text:", dict(embedded))
        print("residual suspicious user texts:", dict(residual))
        print("invalid after filter:", dict(invalid))
        if kept_len:
            s = sorted(kept_len)
            print("kept length: median", int(statistics.median(s)), "p99", s[int(len(s) * 0.99) - 1], "max", s[-1])

    known = []
    cw = sorted({x for v in cwds_kept.values() for x in v})
    for x in cw:
        r = register(known, Registration(path=canonical_path(x) if os.path.exists(x) else x), ProjectId(f"p{len(known)}"))
        known = [p for p in known if p.id != r.project.id] + [r.project]
    ok = 0
    for x in cw:
        try:
            locate(known, canonical_path(x) if os.path.exists(x) else x)
            ok += 1
        except Failure:
            pass
    print(f"\nidentity over kept sessions: {len(cw)} directories, {len(known)} projects, {ok} located again")


if __name__ == "__main__":
    main()
