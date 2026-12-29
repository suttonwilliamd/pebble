#!/usr/bin/env python3
"""Pure planner tests and real Git disposable known-break differential.

Only this trusted harness executes commands, on repositories it creates.
It never runs a test script originating from any repository's contents.
"""
import argparse
import copy
import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
import sys
from hunt_plan import plan,Invalid,digest

def require(ok,detail):
    if not ok:raise AssertionError(detail)

def fake_id(n):return f"{n:040x}"
def fake_graph(edges):
    return {"schema":1,"nodes":[{"id":fake_id(n),"parents":[fake_id(p) for p in ps]} for n,ps in edges]}
def fake_evidence(bad,goods,records):
    config=digest({"fixed":"fixture-config"})
    return {"schema":1,"config_sha256":config,"bad_tip":fake_id(bad),"good_bounds":[fake_id(x) for x in goods],
            "observations":[{"revision":fake_id(n),"result":s,"config_sha256":config,"evidence_sha256":digest({"attempt":i,"revision":n,"result":s})} for i,(n,s) in enumerate(records)]}
def pure_tests():
    tests=[]
    def check(name,graph,evidence,status,candidates=None):
        result=plan(graph,evidence);require(result["status"]==status,(name,result))
        if candidates is not None:require(set(result["candidates"])=={fake_id(x) for x in candidates},(name,result))
        tests.append(name);return result
    chain=fake_graph([(0,[])]+[(i,[i-1]) for i in range(1,8)])
    check("unverified-bound",chain,fake_evidence(7,[0],[(0,"good")]),"bounds-unverified",[])
    check("skip-neighbor-remains",chain,fake_evidence(7,[0],[(0,"good"),(7,"bad"),(4,"good"),(5,"skipped"),(6,"bad")]),"ambiguous-no-informative-untested-candidate",[5,6])
    check("inconclusive-remains",chain,fake_evidence(7,[0],[(0,"good"),(7,"bad"),(4,"good"),(5,"inconclusive"),(6,"bad")]),"ambiguous-no-informative-untested-candidate",[5,6])
    r=check("flaky-remains-no-pruning",chain,fake_evidence(7,[0],[(0,"good"),(7,"bad"),(4,"good"),(5,"bad"),(5,"good"),(6,"bad")]),"ambiguous-no-informative-untested-candidate",[5,6])
    require(any(x["revision"]==fake_id(5) and x["state"]=="flaky" and x["attempts"]==2 for x in r["observed"]),r)
    r=check("flaky-boundary-unverified",chain,fake_evidence(7,[0],[(0,"good"),(7,"bad"),(6,"good"),(7,"good")]),"bounds-unverified",[])
    r=check("directly-tested-linear-boundary",chain,fake_evidence(7,[0],[(0,"good"),(7,"bad"),(5,"good"),(6,"bad")]),"tested-boundary-under-model",[6])
    r=check("blocked-adjacent-candidates",chain,fake_evidence(7,[0],[(0,"good"),(7,"bad"),(4,"good"),(6,"bad"),(5,"skipped")]),"ambiguous-no-informative-untested-candidate",[5,6])
    check("nonmonotone-conflicting-descendant",chain,fake_evidence(7,[0],[(0,"good"),(7,"bad"),(2,"bad"),(4,"good")]),"nonmonotone-observations",[])
    # Diamond with two independently observed bad branches and a good base
    # cannot be explained by a single shared introduction.
    dag=fake_graph([(0,[]),(1,[0]),(2,[0]),(3,[1,2])])
    check("no-single-origin",dag,fake_evidence(3,[0],[(0,"good"),(3,"bad"),(1,"bad"),(2,"bad")]),"no-single-origin-fits",[])
    r=check("conditional-exact-merge",dag,fake_evidence(3,[0],[(0,"good"),(3,"bad"),(1,"good"),(2,"good")]),"tested-boundary-under-model",[3])
    check("divergent-dag-search",dag,fake_evidence(3,[0],[(0,"good"),(3,"bad")]),"searching",[1,2,3])
    fork=fake_graph([(0,[]),(1,[0]),(2,[1]),(3,[1]),(4,[2,3])])
    r=check("unique-conditional-skipped-origin",fork,fake_evidence(4,[0],[(0,"good"),(4,"bad"),(2,"bad"),(3,"bad"),(1,"skipped")]),"unique-conditional",[1])
    require(r["next"] is None,r)
    r=check("unique-conditional-origin-suggestion",fork,fake_evidence(4,[0],[(0,"good"),(4,"bad"),(2,"bad"),(3,"bad")]),"unique-conditional",[1])
    require(r["next"]=={"revision":fake_id(1),"reason":"confirm-candidate"},r)
    parent=fake_graph([(0,[]),(1,[0]),(2,[1]),(3,[1]),(4,[2,3])])
    r=check("unique-conditional-parent-suggestion",parent,fake_evidence(4,[0,3],[(0,"good"),(3,"good"),(4,"bad"),(2,"bad")]),"unique-conditional",[2])
    require(r["next"]=={"revision":fake_id(1),"reason":"confirm-parent"},r)
    # Schema/closure/identity/receipt fail-closed tests.
    e=fake_evidence(7,[0],[(0,"good"),(7,"bad")])
    cases=[]
    g=copy.deepcopy(chain);g["nodes"][0]["parents"]=[fake_id(99)];cases.append(("missing-parent",g,e))
    g=copy.deepcopy(chain);g["nodes"][0]["parents"]=[fake_id(7)];cases.append(("cycle",g,e))
    g=copy.deepcopy(chain);g["nodes"].append(g["nodes"][0]);cases.append(("duplicate-node",g,e))
    g=copy.deepcopy(chain);g["nodes"][2]["parents"]=[fake_id(1),fake_id(1)];cases.append(("duplicate-parent",g,e))
    f=copy.deepcopy(e);f["observations"][1]["config_sha256"]="f"*64;cases.append(("mixed-test-config",chain,f))
    f=copy.deepcopy(e);f["observations"][1]["evidence_sha256"]=f["observations"][0]["evidence_sha256"];cases.append(("duplicate-receipt",chain,f))
    f=copy.deepcopy(e);f["observations"][1]["result"]="error";cases.append(("unknown-result",chain,f))
    f=copy.deepcopy(e);f["observations"][1]["revision"]=fake_id(99);cases.append(("unknown-observation",chain,f))
    g=fake_graph([(0,[]),(1,[0]),(2,[])])
    f=fake_evidence(1,[2],[(2,"good"),(1,"bad")]);cases.append(("unrelated-good-bound",g,f))
    for name,g,f in cases:
        try:plan(g,f)
        except Invalid:tests.append(name)
        else:raise AssertionError(name)
    r=plan(chain,e);g={"schema":1,"nodes":list(reversed(chain["nodes"]))}
    require(plan(g,e)==r,"DAG ordering nondeterminism");tests.append("graph-order-independent")
    return tests

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args();out=a.out.resolve();out.mkdir()
    tests=pure_tests()
    home=out/"home";home.mkdir()
    env={k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
    env.update(HOME=str(home),GIT_CONFIG_NOSYSTEM="1",GIT_AUTHOR_NAME="Fixture",GIT_AUTHOR_EMAIL="fixture@example.invalid",GIT_COMMITTER_NAME="Fixture",GIT_COMMITTER_EMAIL="fixture@example.invalid",GIT_AUTHOR_DATE="1767000000 +0000",GIT_COMMITTER_DATE="1767000000 +0000",LANG="C",LC_ALL="C")
    def run(cwd,*cmd,stdin=None,ok=(0,)):
        r=subprocess.run([str(c) for c in cmd],cwd=cwd,env=env,input=stdin,capture_output=True)
        require(r.returncode in ok,(cmd,r.returncode,r.stdout,r.stderr))
        return r
    def git(cwd,*args,**kw):return run(cwd,"git",*args,**kw)
    def text(cwd,*args,**kw):return git(cwd,*args,**kw).stdout.decode().strip()
    src=out/"fixture";src.mkdir()
    git(src,"init","-q","-b","main")
    def commit(msg,bad,parents=()):
        blob=text(src,"hash-object","-w","--stdin",stdin=b"BAD\n" if bad else b"GOOD\n")
        tree=text(src,"mktree",stdin=f"100644 blob {blob}\tflag\n".encode())
        pp=[x for rev in parents for x in ("-p",rev)]
        return text(src,"commit-tree",tree,*pp,stdin=(msg+"\n").encode())
    linear=[]
    for i in range(17):linear.append(commit(f"linear {i}",i>=9,linear[-1:]))
    # Divergent branches merge; only one side first introduces the break.
    base=commit("base",False)
    a1=commit("topic A1",False,[base]);a2=commit("topic A2 culprit",True,[a1]);a3=commit("topic A3",True,[a2])
    b1=commit("topic B1",False,[base]);b2=commit("topic B2",False,[b1])
    merge=commit("merge A+B",True,[b2,a3]);tip=commit("descendant",True,[merge])
    # A deliberately non-ancestor good branch for negative test.
    other=commit("unrelated",False)
    git(src,"update-ref","refs/heads/main",linear[-1]);git(src,"update-ref","refs/heads/dag",tip)
    git(src,"checkout","-q","main")
    (src/"flag").write_text("dirty unsaved\n");(src/"untracked").write_text("also preserve\n")
    def snapshot():
        return {str(x.relative_to(src)):(x.lstat().st_mode,hashlib.sha256(x.read_bytes()).hexdigest() if x.is_file() else "dir") for x in src.rglob("*")}
    before=snapshot()
    oracle=out/"trusted-fixture-oracle.sh"
    oracle.write_text("""#!/bin/sh
set -eu
rev=$(git rev-parse BISECT_HEAD)
printf '%s\n' "$rev" >> "$1"
if [ "$rev" = "${2:-}" ]; then exit 125; fi
value=$(git show "$rev:flag") || exit 125
if [ "$value" = GOOD ]; then exit 0; fi
if [ "$value" = BAD ]; then exit 1; fi
exit 125
""")
    oracle.chmod(0o700)
    config=digest({"fixture":"flag marker, exact bytes","oracle_sha256":hashlib.sha256(oracle.read_bytes()).hexdigest(),"git":text(src,"--version")})
    comparison=[]
    def make_graph(bad):
        rows=[]
        for line in text(src,"rev-list","--parents",bad).splitlines():
            rev,*parents=line.split();rows.append({"id":rev,"parents":parents})
        return {"schema":1,"nodes":rows}
    for label,bad,good,culprit in [("linear",linear[-1],linear[0],linear[9]),("dag",tip,base,a2)]:
        graph=make_graph(bad)
        evidence={"schema":1,"config_sha256":config,"bad_tip":bad,"good_bounds":[good],"observations":[]}
        probes=[]
        def observe(rev):
            raw=git(src,"show",f"{rev}:flag").stdout
            require(raw in (b"GOOD\n",b"BAD\n"),"unexpected fixture data")
            result="good" if raw==b"GOOD\n" else "bad"
            obs={"revision":rev,"result":result,"config_sha256":config,"evidence_sha256":digest({"revision":rev,"attempt":len(evidence["observations"]),"raw_sha256":hashlib.sha256(raw).hexdigest()})}
            evidence["observations"].append(obs)
        observe(good);observe(bad)
        while True:
            r=plan(graph,evidence)
            # Re-parse explicit immutable observations each iteration: no
            # process state is required for resume.
            require(plan(json.loads(json.dumps(graph)),json.loads(json.dumps(evidence)))==r,"resume differs")
            if r["next"] is None:break
            revision=r["next"]["revision"];probes.append(revision);observe(revision)
            require(len(probes)<=len(graph["nodes"]),"planner stalled")
        require(r["status"]=="tested-boundary-under-model" and r["candidates"]==[culprit],(label,r,culprit))
        # Strong ordinary Git baseline, no checkout or worktree mutation.
        # Only its separate disposable bare clone receives bisect refs.
        clone=out/("git-"+label);git(out,"clone","-q","--bare",str(src),str(clone))
        calls=out/(label+"-git-probes.txt")
        git(clone,"bisect","start","--no-checkout",bad,good)
        execution=git(clone,"bisect","run",str(oracle),str(calls))
        git_log=text(clone,"bisect","log")
        actual=re.search(r"# first 'bad' commit: \[([0-9a-f]+)\]",git_log)
        require(actual and actual[1]==culprit,(label,git_log,execution.stdout))
        git(clone,"bisect","reset")
        # Git's bisect run does not independently retest supplied endpoints;
        # report only post-boundary probes on both, split planner's explicit
        # confirm-parent/candidate category rather than claim a speed win.
        comparison.append({"fixture":label,"known_culprit":culprit,"git_first_bad":culprit,"planner_status":r["status"],"planner_probes_after_bounds":len(probes),"git_probes_after_bounds":len(calls.read_text().splitlines()),"both_correct":True})
        for name,value in [("graph",graph),("evidence",evidence),("plan",r)]:
            (out/f"{label}-{name}.json").write_text(json.dumps(value,indent=2,sort_keys=True)+"\n")
    # Adjacent skipped commit: both systems must present an uncertainty
    # interval, not claim one of the two possible boundaries as fact.
    bad,good,skip=linear[-1],linear[0],linear[9]
    graph=make_graph(bad)
    skip_config=digest({"base_test_config":config,"explicit_skip_revision":skip})
    evidence={"schema":1,"config_sha256":skip_config,"bad_tip":bad,"good_bounds":[good],"observations":[]}
    def observe_skip(rev):
        raw=git(src,"show",f"{rev}:flag").stdout
        state="skipped" if rev==skip else ("good" if raw==b"GOOD\n" else "bad")
        evidence["observations"].append({"revision":rev,"result":state,"config_sha256":skip_config,"evidence_sha256":digest({"revision":rev,"attempt":len(evidence["observations"]),"result":state,"raw_sha256":hashlib.sha256(raw).hexdigest(),"reason":"explicit skip fixture" if state=="skipped" else "marker outcome"})})
    observe_skip(good);observe_skip(bad)
    while True:
        result=plan(graph,evidence)
        if result["next"] is None:break
        observe_skip(result["next"]["revision"])
    expected={linear[9],linear[10]}
    require(result["status"]=="ambiguous-no-informative-untested-candidate" and set(result["candidates"])==expected,result)
    clone=out/"git-skipped";git(out,"clone","-q","--bare",str(src),str(clone))
    calls=out/"skipped-git-probes.txt"
    git(clone,"bisect","start","--no-checkout",bad,good)
    execution=git(clone,"bisect","run",str(oracle),str(calls),skip,ok=(2,))
    log=text(clone,"bisect","log")
    reported=set(re.findall(r"# possible first 'bad' commit: \[([0-9a-f]+)\]",log))
    require(reported==expected,(log,execution.stdout,reported,expected))
    git(clone,"bisect","reset")
    checked_skip={"fixture":"adjacent-skip","candidate_ids":sorted(expected),"planner_status":result["status"],"git_possible_first_bad_exact":True,"git_probes_after_bounds":len(calls.read_text().splitlines()),"planner_probes_after_bounds":len(evidence["observations"])-2}
    for name,value in [("graph",graph),("evidence",evidence),("plan",result)]:
        (out/f"skipped-{name}.json").write_text(json.dumps(value,indent=2,sort_keys=True)+"\n")
    require(snapshot()==before,"source metadata or dirty worktree changed")
    report={"pure_cases_passed":len(tests),"pure_cases":tests,"known_break_comparisons":comparison,"skipped_comparison":checked_skip,"dirty_source_bytes_unchanged":True,"git_version":text(src,"--version"),"timings_claimed":False,"scope":"Synthetic Git-created graph fixture + independent read-only data planner; no native Pebble graph exporter or runner."}
    (out/"report.json").write_text(json.dumps(report,indent=2)+"\n");print(json.dumps(report,indent=2))
if __name__=="__main__":main()
