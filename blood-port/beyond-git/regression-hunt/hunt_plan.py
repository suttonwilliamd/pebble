#!/usr/bin/env python3
"""Read-only experimental, single-origin monotone regression planner.

Consumes explicit DAG and observation JSON only. Never reads or executes a
repository, materializes revisions, or writes a session. Inputs must come from
a separately verified graph/exporter and a trusted test evidence producer.
"""
import argparse
from collections import defaultdict
import hashlib
import heapq
import json
import re
from pathlib import Path

MAX_NODES=4096
MAX_EDGES=32768
MAX_OBSERVATIONS=8192
MAX_INPUT=8<<20
ID=re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64}|pv2:commit:sha256:[0-9a-f]{64})\Z")
DIGEST=re.compile(r"[0-9a-f]{64}\Z")
RESULTS={"good","bad","skipped","inconclusive","flaky"}

class Invalid(ValueError):
    pass

def require(cond,msg):
    if not cond: raise Invalid(msg)

def strict_pairs(pairs):
    d={}
    for k,v in pairs:
        require(k not in d,"duplicate JSON key")
        d[k]=v
    return d

def load(path):
    with path.open("rb") as f: raw=f.read(MAX_INPUT+1)
    require(len(raw)<=MAX_INPUT,"input-byte-limit")
    try:return json.loads(raw,object_pairs_hook=strict_pairs,parse_constant=lambda _: (_ for _ in ()).throw(Invalid("non-finite number")))
    except (json.JSONDecodeError,RecursionError,UnicodeDecodeError) as exc:raise Invalid("invalid JSON") from exc

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()

def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()

def valid_id(x):return isinstance(x,str) and ID.fullmatch(x) is not None
def valid_hash(x):return isinstance(x,str) and DIGEST.fullmatch(x) is not None

def graph_index(graph):
    require(isinstance(graph,dict) and set(graph)=={"schema","nodes"} and type(graph["schema"]) is int and graph["schema"]==1,"graph-schema")
    rows=graph["nodes"]
    require(isinstance(rows,list) and 1<=len(rows)<=MAX_NODES,"graph-node-limit")
    parents={}
    children=defaultdict(list)
    edges=0
    for row in rows:
        require(isinstance(row,dict) and set(row)=={"id","parents"},"node-schema")
        rev,ps=row["id"],row["parents"]
        require(valid_id(rev) and rev not in parents,"invalid/duplicate revision")
        require(isinstance(ps,list) and len(ps)<=64 and all(valid_id(p) for p in ps),"parent-schema")
        require(len(set(ps))==len(ps),"duplicate-parent")
        edges+=len(ps);require(edges<=MAX_EDGES,"graph-edge-limit")
        parents[rev]=tuple(ps)
        for p in ps:children[p].append(rev)
    require(all(p in parents for p in children),"missing-parent")
    # Parent-first Kahn ordering with stable lexical tie-breaking. A cyclic
    # or incomplete graph is not acceptable, including disconnected input.
    pending={rev:len(ps) for rev,ps in parents.items()}
    queue=[rev for rev,n in pending.items() if n==0];heapq.heapify(queue)
    order=[]
    while queue:
        rev=heapq.heappop(queue);order.append(rev)
        for child in children[rev]:
            pending[child]-=1
            if pending[child]==0:heapq.heappush(queue,child)
    require(len(order)==len(parents),"graph-cycle")
    bits={rev:1<<i for i,rev in enumerate(order)}
    ancestors={}
    for rev in order:
        mask=bits[rev]
        for p in parents[rev]:mask|=ancestors[p]
        ancestors[rev]=mask
    return parents,order,bits,ancestors

def aggregate(outcomes):
    result=set(outcomes)
    if "flaky" in result or {"good","bad"}<=result:return "flaky"
    if "good" in result:return "good"
    if "bad" in result:return "bad"
    if "inconclusive" in result:return "inconclusive"
    if "skipped" in result:return "skipped"
    return "untested"

def plan(graph,evidence):
    parents,order,bits,anc=graph_index(graph)
    require(isinstance(evidence,dict) and set(evidence)=={"schema","config_sha256","bad_tip","good_bounds","observations"} and type(evidence["schema"]) is int and evidence["schema"]==1,"evidence-schema")
    config=evidence["config_sha256"];tip=evidence["bad_tip"];bounds=evidence["good_bounds"];observations=evidence["observations"]
    require(valid_hash(config),"config-digest")
    require(valid_id(tip) and tip in parents,"bad-tip")
    require(isinstance(bounds,list) and bounds and len(bounds)<=MAX_NODES and all(valid_id(b) and b in parents for b in bounds),"good-bounds")
    require(len(set(bounds))==len(bounds) and tip not in bounds,"duplicate/inconsistent bounds")
    require(isinstance(observations,list) and len(observations)<=MAX_OBSERVATIONS,"observation-limit")
    scope=anc[tip]
    require(all(bits[b]&scope for b in bounds),"good-bound-outside-bad-tip")
    attempts=defaultdict(list)
    seen_receipts=set()
    for ob in observations:
        require(isinstance(ob,dict) and set(ob)=={"revision","result","config_sha256","evidence_sha256"},"observation-schema")
        rev=ob["revision"];result=ob["result"]
        require(valid_id(rev) and rev in parents and bits[rev]&scope,"observation-outside-tip")
        require(isinstance(result,str) and result in RESULTS,"observation-result")
        require(ob["config_sha256"]==config,"mixed-test-config")
        receipt=ob["evidence_sha256"];require(valid_hash(receipt) and receipt not in seen_receipts,"invalid/duplicate receipt")
        seen_receipts.add(receipt);attempts[rev].append(result)
    state={rev:aggregate(values) for rev,values in attempts.items()}
    obs_summary=[{"revision":rev,"state":state[rev],"attempts":len(attempts[rev])} for rev in order if rev in state]
    output={
        "schema":1,"algorithm":"single-origin-monotone-dag-v1",
        "graph_sha256":digest({"schema":1,"nodes":[{"id":r,"parents":list(parents[r])} for r in sorted(parents)]}),
        "evidence_sha256":digest(evidence),"config_sha256":config,
        "bad_tip":tip,"good_bounds":sorted(bounds),"observed":obs_summary,
        "status":"bounds-unverified","candidates":[],"next":None,
        "limitation":"Conditional on a single introduction inherited by every descendant; this planner cannot establish causality or rule out untested nonmonotonic history.",
    }
    if state.get(tip)!="bad" or any(state.get(b)!="good" for b in bounds):
        return output
    good=[r for r in order if state.get(r)=="good"]
    bad=[r for r in order if state.get(r)=="bad"]
    good_mask=0
    for r in good:good_mask|=anc[r]
    # A directly observed bad ancestor of a directly observed good revision
    # contradicts monotonicity. Never force a culprit from such evidence.
    contrad=[r for r in bad if bits[r]&good_mask]
    if contrad:
        output.update(status="nonmonotone-observations",contradicting_bad=contrad)
        return output
    candidates=scope
    for r in bad:candidates &= anc[r]
    candidates &= ~good_mask
    ids=[r for r in order if bits[r]&candidates]
    output["candidates"]=ids
    if not ids:
        output["status"]="no-single-origin-fits"
        return output
    if len(ids)==1:
        r=ids[0]
        output["status"]="unique-conditional"
        # Verification needs direct evidence at the candidate and each
        # immediate parent, not only inference from a more remote endpoint.
        if state.get(r)=="bad":
            if all(state.get(p)=="good" for p in parents[r]):
                output["status"]="tested-boundary-under-model"
                return output
            missing=[p for p in parents[r] if state.get(p,"untested")=="untested"]
            if missing:output["next"]={"revision":sorted(missing)[0],"reason":"confirm-parent"}
        elif state.get(r,"untested")=="untested":
            output["next"]={"revision":r,"reason":"confirm-candidate"}
        return output
    choices=[]
    total=len(ids)
    # A deliberately narrow policy tests candidate commits only, not
    # speculative outside-interval descendants. Pick minimax split by
    # possible origin count, deterministic lexical ID tie break.
    for r in ids:
        if state.get(r,"untested")!="untested":continue
        bad_n=(anc[r]&candidates).bit_count()
        good_n=total-bad_n
        if not bad_n or not good_n:continue
        choices.append((max(bad_n,good_n),r,bad_n,good_n))
    if choices:
        _,r,n_bad,n_good=min(choices)
        output["status"]="searching"
        output["next"]={"revision":r,"reason":"minimax","if_bad":n_bad,"if_good":n_good}
    else:
        output["status"]="ambiguous-no-informative-untested-candidate"
    return output

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--graph",required=True,type=Path)
    p.add_argument("--evidence",required=True,type=Path)
    args=p.parse_args()
    try:output=plan(load(args.graph),load(args.evidence))
    except (Invalid,OSError) as e:
        # The diagnostic gives no successful partial plan on malformed input.
        p.exit(2,f"regression-plan: {e}\n")
    print(json.dumps(output,sort_keys=True,indent=2))

if __name__=="__main__":main()
