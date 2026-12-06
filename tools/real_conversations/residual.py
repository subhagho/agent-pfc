"""Look at what the filter keeps: long user messages and the kept Codex sessions."""

import collections
import json
import os
import statistics

from filter_run import AUTOMATED_FIRST, READERS, claude, codex


def sh(t):
    l=t.lstrip().split("\n",1)[0]; return l[:36] if l[:1] in "#<[{" else "plain"
big: collections.Counter[str] = collections.Counter()
bigdirs: collections.Counter[str] = collections.Counter()
sizes: list[int] = []
for p in READERS["claude"][1]:
    cwd,rows,sid=claude(p)
    first=next((r["text"] for r in rows if r["role"]=="user" and not r["drop"]),None)
    if first is None or first.lstrip().startswith(AUTOMATED_FIRST): continue
    for r in rows:
        if r["drop"] or r["role"]!="user" or len(r["text"])<=20000: continue
        big[sh(r["text"])]+=1; bigdirs[os.path.basename(os.path.dirname(p))[-22:]]+=1; sizes.append(len(r["text"]))
print("claude user >20k:",dict(big),dict(bigdirs),"sizes",sorted(sizes)[:3],sorted(sizes)[-3:])
for p in READERS["codex"][1]:
    cwd,rows,sid=codex(p)
    first=next((r["text"] for r in rows if r["role"]=="user" and not r["drop"]),None)
    if first is None or first.lstrip().startswith(AUTOMATED_FIRST): continue
    pl=json.loads(open(p,errors="replace").readline())["payload"]
    meta=(pl.get("originator"),str(pl.get("source"))[:40],str(pl.get("thread_source")))
    u=[r for r in rows if not r["drop"] and r["role"]=="user"]; a=[r for r in rows if not r["drop"] and r["role"]=="agent"]
    print("codex kept session:",meta,"user",len(u),"agent",len(a),"user shapes",collections.Counter(sh(r["text"]) for r in u).most_common(4))
for p in READERS["codex"][1]:
    cwd,rows,sid=codex(p)
    u=[r["text"] for r in rows if not r["drop"] and r["role"]=="user"]
    if len(u)>100:
        print("long exec session: user msgs",len(u),"distinct",len(set(u)),"median chars",int(statistics.median(map(len,u))),"max",max(map(len,u)),"cwd",cwd)
        print(" most repeated count:",collections.Counter(u).most_common(1)[0][1], "| share starting with a lowercase word:", sum(1 for t in u if t[:1].islower())/len(u))
