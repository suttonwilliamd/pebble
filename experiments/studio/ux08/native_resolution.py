"""Independent fixture oracle, not a production JSON parser or verifier."""
import hashlib,json
import reconcile_fixture as fixture

def canonical(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(",",":")).encode("utf-8")
def digest(payload):
    return hashlib.sha256(payload).hexdigest()
def facts(reverse=False):
    g=fixture.graph();ids=g["ids"];b,l,r=(ids[k] for k in ("base","left","right"))
    if reverse:l,r=r,l
    header={"base":b,"left":l,"right":r,"base_tree":g["trees"][b],"left_tree":g["trees"][l],"right_tree":g["trees"][r],"total":len(g["dispositions"]),"conflicts":3,"namespace_conflicts":4,"unchanged":2,"collision_groups":2}
    entries=[]
    for path,decision in sorted(g["dispositions"].items()):
        if reverse:decision={"take-target":"take-topic","take-topic":"take-target"}.get(decision,decision)
        old,a,z=(g["entries"][i].get(path) for i in (b,l,r))
        # Native UI v1 side property order is fixed by its browser canonical serializer.
        def side(e):
            return None if e is None else {k:e[k] for k in ("manifest","mode","kind","length","sha256")}
        candidate=None if decision in ("conflict","namespace-conflict") else z if decision=="take-topic" else a
        entries.append({"path":path,"decision":decision,"base":side(old),"left":side(a),"right":side(z),"candidate":side(candidate)})
    return header,entries
COMPLETE={"assets/mesh.bin":"left","deleted.txt":"delete","mode.txt":"right","Folder/left.txt":"left","folder/right.txt":"delete","collision":"delete","collision/child":"right"}
def artifact(choices,reverse=False):
    h,entries=facts(reverse);return artifact_from_facts(h,entries,choices)
def artifact_from_facts(h,entries,choices):
    selected=[]
    unresolved=[e for e in entries if e["decision"] in ("conflict","namespace-conflict")]
    for e in unresolved:
        p=e["path"]
        if p not in choices:continue
        choice=choices[p];s=None if choice=="delete" else e[choice]
        assert choice=="delete" or s is not None
        selected.append({"path":p,"choice":choice,"selected":s})
    assert set(choices)=={x["path"] for x in selected}
    remaining=len(unresolved)-len(selected)
    body={"schema":"pebble-studio-resolution-plan-v1",**{k:h[k] for k in ("base","left","right","base_tree","left_tree","right_tree")},"facts_sha256":digest(canonical({"header":h,"entries":entries})),"status":"partial" if remaining else "complete","remaining":remaining,"selections":selected}
    return resign(body)
def resign(body):
    body=dict(body);body.pop("digest_sha256",None);return canonical({**body,"digest_sha256":digest(canonical(body))})+b"\n"
def report(raw):
    obj=json.loads(raw)
    return ("schema\tpebble-studio-resolution-verification-v1\n"
            f"status\t{obj['status']}\nremaining\t{obj['remaining']}\nselected\t{len(obj['selections'])}\n"
            f"facts-sha256\t{obj['facts_sha256']}\ndigest-sha256\t{obj['digest_sha256']}\n").encode()
