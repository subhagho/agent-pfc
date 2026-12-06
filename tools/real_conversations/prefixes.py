import glob, json, os, re, collections
H=os.path.expanduser("~")
def tx(c):
    if isinstance(c,str): return c
    if isinstance(c,list): return "\n".join(b.get("text","") for b in c if isinstance(b,dict) and b.get("type") in ("text","input_text","output_text"))
    return ""
def shape(t):
    t=t.lstrip()
    m=re.match(r"(<[A-Za-z_\-:]+|# [A-Za-z\.]+(?: [a-z]+)?|\[[A-Za-z ]{3,30}|Caveat:|This session is being|Base directory|\w+ \w+ \w+ \w+)",t)
    s=m.group(0) if m else "plain"
    return s if s[0] in "<#[CTB" else "plain"
claude: collections.Counter[str] = collections.Counter()
flags: collections.Counter[tuple[str, str]] = collections.Counter()
asst: collections.Counter[str] = collections.Counter()
for p in glob.glob(f"{H}/.claude/projects/*/*.jsonl"):
    for l in open(p,errors="replace"):
        try:d=json.loads(l)
        except:continue
        t=d.get("type")
        if t not in("user","assistant"):continue
        text=tx((d.get("message") or {}).get("content"))
        for k in("isMeta","isSidechain","isCompactSummary","isApiErrorMessage","isVisibleInTranscriptOnly","toolUseResult","sourceToolUseID"):
            if d.get(k): flags[(t,k)]+=1
        if t=="assistant" and (d.get("message") or {}).get("model")=="<synthetic>": flags[("assistant","synthetic-model")]+=1
        if not text.strip(): continue
        (claude if t=="user" else asst)[shape(text)]+=1
print("CLAUDE flags",dict(flags)); print("claude user text shapes",claude.most_common(14)); print("claude agent text shapes",asst.most_common(8))
cu: collections.Counter[str] = collections.Counter()
ca: collections.Counter[str] = collections.Counter()
roles: collections.Counter[object] = collections.Counter()
ptypes: collections.Counter[object] = collections.Counter()
for p in glob.glob(f"{H}/.codex/sessions/**/*.jsonl",recursive=True):
    for l in open(p,errors="replace"):
        try:d=json.loads(l)
        except:continue
        pl=d.get("payload") or {}
        if d.get("type")=="response_item" and pl.get("type")=="message":
            roles[pl.get("role")]+=1
            text=tx(pl.get("content"))
            if not text.strip():continue
            if pl.get("role")=="user": cu[shape(text)]+=1
            if pl.get("role")=="assistant": ca[shape(text)]+=1
        if d.get("type")=="event_msg": ptypes[pl.get("type")]+=1
print("CODEX roles",dict(roles)); print("codex user shapes",cu.most_common(10)); print("codex agent shapes",ca.most_common(6)); print("codex event types",ptypes.most_common(8))
