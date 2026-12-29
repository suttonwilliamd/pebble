#!/usr/bin/env python3
"""Disposable native graph exporter verification.

No imported repository code is executed. The test harness creates its own
source histories and runs explicitly supplied, previously built trusted CLIs.
The native CLI under test only reads exact typed commit closures.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def require(ok,msg):
    if not ok:raise AssertionError(msg)

def snapshot(root):
    out={}
    for p in root.rglob("*"):
        mode=stat.S_IMODE(p.lstat().st_mode)
        if p.is_symlink():v=("link",os.readlink(p))
        elif p.is_file():v=("file",hashlib.sha256(p.read_bytes()).hexdigest())
        elif p.is_dir():v=("dir",)
        else:v=("special",)
        out[str(p.relative_to(root))]=(mode,v)
    return out

def as_graph(mapping):
    return {"schema":1,"nodes":[{"id":i,"parents":mapping[i]} for i in sorted(mapping)]}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--exporter",type=Path,required=True)
    p.add_argument("--go",type=Path,required=True)
    p.add_argument("--native-root",type=Path,required=True,help="Trusted source checkout with already built public bundle")
    p.add_argument("--planner",type=Path,required=True,help="Trusted data-only hunt_plan.py")
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    out=a.out.resolve();out.mkdir()
    exporter=a.exporter.resolve(strict=True);go=a.go.resolve(strict=True)
    native_root=a.native_root.resolve(strict=True);planner=a.planner.resolve(strict=True)
    home=out/"home";home.mkdir()
    env={k:v for k,v in os.environ.items() if not k.startswith(("GIT_","PEBBLE_"))}
    env.update(HOME=str(home),XDG_CONFIG_HOME=str(home),GIT_CONFIG_NOSYSTEM="1",
        GIT_AUTHOR_NAME="Fixture",GIT_AUTHOR_EMAIL="fixture@example.invalid",
        GIT_COMMITTER_NAME="Fixture",GIT_COMMITTER_EMAIL="fixture@example.invalid",
        GIT_AUTHOR_DATE="1767000000 +0000",GIT_COMMITTER_DATE="1767000000 +0000",
        PEBBLE_AUTHOR="Fixture",PEBBLE_EMAIL="fixture@example.invalid",LANG="C",LC_ALL="C")
    def run(cwd,*cmd,stdin=None,ok=(0,)):
        r=subprocess.run([str(c) for c in cmd],cwd=cwd,env=env,input=stdin,
                          capture_output=True,timeout=90)
        require(r.returncode in ok,(cmd,r.returncode,r.stdout,r.stderr))
        return r
    def text(cwd,*cmd,**kw):return run(cwd,*cmd,**kw).stdout.decode().strip()
    def git(cwd,*cmd,**kw):return run(cwd,"git",*cmd,**kw)
    def gtext(cwd,*cmd,**kw):return text(cwd,"git",*cmd,**kw)
    evidence=[]
    failures=[]
    def good_export(name,repo,bad,goods,expected):
        state=snapshot(repo)
        cmd=(exporter,"export",repo,bad,*goods)
        first=run(out,*cmd);second=run(out,*cmd)
        require(not first.stderr and first.stdout==second.stdout,(name,first.stderr,second.stdout))
        parsed=json.loads(first.stdout)
        require(parsed==expected,(name,parsed,expected))
        require(snapshot(repo)==state,(name,"metadata/worktree mutated"))
        (out/f"{name}-graph.json").write_bytes(first.stdout)
        evidence.append({"fixture":name,"nodes":len(parsed["nodes"]),"ordered_parent_ids_exact":True,"deterministic":True,"unchanged":True})
        return parsed
    def refuse(name,repo,bad,goods):
        state=snapshot(repo)
        r=run(out,exporter,"export",repo,bad,*goods,ok=(1,))
        require(not r.stdout and r.stderr,(name,r.stdout,r.stderr))
        require(snapshot(repo)==state,(name,"failed export mutated repository"))
        failures.append({"fixture":name,"rule":r.stderr.decode().strip(),"unchanged":True,"no_output":True})
    def oid_path(repo,tid):
        kind,dig=tid.split(":")[1],tid.rsplit(":",1)[1]
        return repo/".pebble"/"objects"/f"{ {'commit':'05','chunk':'01'}[kind]}-{dig}.obj"

    # Actual Git-generated divergent, merge and criss-cross history. The Git
    # graph plus Go import receipt is an independent expected parent oracle.
    src=out/"git-src";src.mkdir();git(src,"init","-q","-b","main")
    def commit(msg,flag,parents=()):
        blob=gtext(src,"hash-object","-w","--stdin",stdin=flag)
        tree=gtext(src,"mktree",stdin=f"100644 blob {blob}\tflag\n".encode())
        pp=[part for rev in parents for part in ("-p",rev)]
        return gtext(src,"commit-tree",tree,*pp,stdin=(msg+"\n").encode())
    base=commit("base",b"GOOD\n")
    a1=commit("A1",b"GOOD\n",[base]);culprit=commit("A2",b"BAD\n",[a1])
    a3=commit("A3",b"BAD\n",[culprit])
    b1=commit("B1",b"GOOD\n",[base]);b2=commit("B2",b"GOOD\n",[b1])
    merge=commit("merge B+A",b"BAD\n",[b2,a3])
    tip=commit("tip",b"BAD\n",[merge])
    cross1=commit("cross1 A+B",b"BAD\n",[a3,b2]);cross2=commit("cross2 B+A",b"BAD\n",[b2,a3])
    diamond_tip=commit("criss-cross joins",b"BAD\n",[cross1,cross2])
    outside=commit("unrelated",b"GOOD\n")
    for ref,rev in [("main",tip),("topic-a",a3),("topic-b",b2),("diamond",diamond_tip),("outside",outside)]:
        git(src,"update-ref",f"refs/heads/{ref}",rev)
    git(src,"checkout","-q","main")
    src_before=snapshot(src)
    repo=out/"imported";run(out,go,"git","import",src,repo)
    require(snapshot(src)==src_before,"Go import modified original Git repo")
    receipt=json.loads((repo/".pebble"/"git-import.json").read_text())
    ids=receipt["commits"]
    require(set(ids)=={base,a1,culprit,a3,b1,b2,merge,tip,cross1,cross2,diamond_tip,outside},"incomplete mapping")
    typed=lambda rev:ids[rev]
    def expected_git(rev):
        graph={}
        for line in gtext(src,"rev-list","--parents",rev).splitlines():
            node,*parents=line.split()
            graph[typed(node)]=[typed(p) for p in parents]
        return as_graph(graph)
    run(repo,go,"fsck")
    # Dirty staged and unstaged state plus unrelated untracked content:
    # exporter must not ingest or inspect these bytes.
    (repo/"flag").write_bytes(b"staged unrelated edit\n");run(repo,go,"add","flag")
    (repo/"flag").write_bytes(b"dirty unrelated edit\n");(repo/"untracked").write_bytes(b"untouched")
    dag=good_export("git-imported-dag",repo,typed(tip),[typed(base),typed(b2)],expected_git(tip))
    good_export("git-imported-criss-cross",repo,typed(diamond_tip),[typed(base),typed(b1)],expected_git(diamond_tip))
    good_export("git-imported-subtopic",repo,typed(a3),[typed(a1)],expected_git(a3))
    refuse("unrelated-existing-bound",repo,typed(tip),[typed(outside)])
    refuse("descendant-bound",repo,typed(base),[typed(tip)])
    refuse("duplicate-good-bound",repo,typed(tip),[typed(base),typed(base)])
    refuse("tip-as-good",repo,typed(tip),[typed(tip)])
    refuse("no-good-bound",repo,typed(tip),[])
    refuse("missing-good-id",repo,typed(tip),["pv2:commit:sha256:"+"11"*32])
    refuse("missing-bad-id",repo,"pv2:commit:sha256:"+"22"*32,[typed(base)])
    refuse("noncommit-id",repo,"pv2:chunk:sha256:"+"33"*32,[typed(base)])
    refuse("symbolic-HEAD",repo,"HEAD",[typed(base)])
    refuse("revision-suffix",repo,typed(tip)+"~1",[typed(base)])
    refuse("uppercase-digest",repo,"pv2:commit:sha256:"+"AA"*32,[typed(base)])
    state=snapshot(repo)
    alias=out/"repo-alias";alias.symlink_to(repo,target_is_directory=True)
    r=run(out,exporter,"export",alias,typed(tip),typed(base),ok=(1,))
    require(not r.stdout and r.stderr and snapshot(repo)==state,("symlink-root",r.stdout,r.stderr))
    failures.append({"fixture":"symlink-root","rule":r.stderr.decode().strip(),"unchanged":True,"no_output":True})
    # Do not decode an invalid byte argument into another typed identifier
    # or a different filesystem pathname.
    r=subprocess.run([os.fsencode(exporter),b"export",os.fsencode(repo),os.fsencode(typed(tip)),b"\xff"],cwd=out,env=env,capture_output=True,timeout=90)
    require(r.returncode==1 and not r.stdout and b"hunt-invalid-utf8-argument" in r.stderr and snapshot(repo)==state,("invalid-utf8",r.returncode,r.stdout,r.stderr))
    failures.append({"fixture":"invalid-utf8-argument","rule":r.stderr.decode().strip(),"unchanged":True,"no_output":True})
    # No mutable HEAD/index/ref access at all for exact typed export. Even a
    # corrupted mutable marker unrelated to immutable ancestry must not
    # trigger implicit recovery or prevent the exact object-only read.
    for n in ("HEAD","index"):
        path=repo/".pebble"/n;old=path.read_bytes();path.write_bytes(b"deliberate malformed mutable metadata")
        good_export("ignored-mutable-"+n,repo,typed(tip),[typed(base)],expected_git(tip))
        path.write_bytes(old)
    # Missing and damaged physical ancestor in verified closure.
    ancestor=oid_path(repo,typed(a1));good=ancestor.read_bytes()
    ancestor.unlink();refuse("missing-ancestor",repo,typed(tip),[typed(base)]);ancestor.write_bytes(good)
    bad=good[:-1]+bytes([good[-1]^1]);ancestor.write_bytes(bad)
    refuse("corrupt-ancestor",repo,typed(tip),[typed(base)]);ancestor.write_bytes(good)
    # Correctly addressed but malformed commit envelope; this isn't simply
    # an absent object or an incorrect address.
    wire=b"PB2\0\x05"+(1).to_bytes(8,"big")+b"x"
    malformed="pv2:commit:sha256:"+hashlib.sha256(wire).hexdigest()
    path=oid_path(repo,malformed);path.write_bytes(wire)
    refuse("malformed-addressed-commit",repo,malformed,[typed(base)]);path.unlink()
    # Feed exported actual typed graph to the separate pure planner. Test
    # observations are trusted fixture marker reads from our Git data only.
    mapping={v:k for k,v in ids.items()}
    config=digest({"fixture":"git-imported marker bytes","procedure":"git show immutable revision:flag"})
    ev={"schema":1,"bad_tip":typed(tip),"good_bounds":[typed(base)],"config_sha256":config,"observations":[]}
    def observe(tid):
        raw=git(src,"show",f"{mapping[tid]}:flag").stdout
        require(raw in (b"GOOD\n",b"BAD\n"),"unexpected marker")
        result="bad" if raw==b"BAD\n" else "good"
        ev["observations"].append({"revision":tid,"result":result,"config_sha256":config,
            "evidence_sha256":digest({"revision":tid,"attempt":len(ev["observations"]),"exact_marker_sha256":hashlib.sha256(raw).hexdigest()})})
    observe(typed(tip));observe(typed(base))
    evpath=out/"native-planner-evidence.json";graphpath=out/"git-imported-dag-graph.json"
    for _ in range(len(dag["nodes"])+1):
        evpath.write_text(json.dumps(ev,indent=2,sort_keys=True)+"\n")
        result=json.loads(run(out,sys.executable,planner,"--graph",graphpath,"--evidence",evpath).stdout)
        if result["next"] is None:break
        observe(result["next"]["revision"])
    require(result["status"]=="tested-boundary-under-model" and result["candidates"]==[typed(culprit)],result)
    (out/"native-planner-result.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    require(snapshot(src)==src_before,"oracle source Git metadata/worktree changed")

    # Actual Go-created loose history (not just a Git conversion).
    loose=out/"go-loose";loose.mkdir();run(loose,go,"init")
    loose_ids=[]
    for i in range(3):
        (loose/"leaf").write_bytes(f"revision {i}\n".encode());run(loose,go,"add","leaf")
        run(loose,go,"commit","-m",f"revision {i}")
        current=text(loose,go,"log").splitlines()[0].split()[-1]
        require(current.startswith("pv2:commit:sha256:"),"unexpected Go log syntax")
        loose_ids.append(current)
    run(loose,go,"fsck")
    (loose/"leaf").write_bytes(b"dirty before export")
    good_export("go-loose-linear",loose,loose_ids[-1],[loose_ids[0]],as_graph({i:loose_ids[max(0,j-1):j] for j,i in enumerate(loose_ids)}))

    # Actual native writers create a packed-only three-commit history. The
    # original Go CLI independently verifies closure and parent selection.
    bundle=out/"bundle";run(out,"/bin/sh",native_root/"public-cli"/"install-bundle.sh",bundle)
    writer=bundle/"pebble-blood"
    packed=out/"native-packed";packed.mkdir();run(packed,writer,"init")
    packed_ids=[]
    for i in range(3):
        (packed/"leaf").write_bytes(f"native {i}\n".encode())
        ai=out/f"add-intent-{i}";ai.mkdir();ci=out/f"commit-intent-{i}";ci.mkdir()
        run(packed,writer,"add",packed,ai,"--file","leaf")
        meta=["Alice","alice@example.invalid","Bob","bob@example.invalid",str(i+1),"0","+0000",f"native {i}"]
        run(packed,writer,"commit",packed,ci,*meta)
        packed_ids.append(text(packed,writer,"resolve",packed,"HEAD"))
    run(packed,go,"fsck")
    logs=text(packed,go,"log")
    ordered=[line.split()[-1] for line in logs.splitlines() if line.startswith("commit ")]
    require(ordered==list(reversed(packed_ids)),("old Go history",ordered,packed_ids))
    meta=packed/".pebble";packs=list(meta.glob("pack-*.pack"))
    require(packs and not list((meta/"objects").glob("*.obj")),"fixture was not packed-only")
    (packed/"leaf").write_bytes(b"dirty packed")
    good_export("native-packed-linear",packed,packed_ids[-1],[packed_ids[0]],as_graph({i:packed_ids[max(0,j-1):j] for j,i in enumerate(packed_ids)}))
    duplicate=oid_path(packed,packed_ids[-1]);duplicate.write_bytes(b"corrupt loose copy of good packed object")
    refuse("refuses-corrupt-loose-duplicate-with-valid-pack",packed,packed_ids[-1],[packed_ids[0]]);duplicate.unlink()
    pack=packs[0];old=pack.read_bytes();pack.write_bytes(old[:-1]+bytes([old[-1]^1]))
    refuse("corrupt-physical-pack",packed,packed_ids[-1],[packed_ids[0]]);pack.write_bytes(old)
    report={"successful_cases":evidence,"refusal_cases":failures,"real_imported_git_ordered_dag_exact":True,
             "native_packed_only_old_go_fsck_and_ordered_history":True,"pure_planner_boundary_exact":result["candidates"]==[typed(culprit)],
             "planner_probes_after_bounds":len(ev["observations"])-2,"original_dirty_worktrees_and_metadata_unchanged":True,
             "timing_claim":False,"go_binary_sha256":hashlib.sha256(go.read_bytes()).hexdigest()}
    (out/"report.json").write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
    print(json.dumps(report,sort_keys=True,indent=2))
if __name__=="__main__":main()
