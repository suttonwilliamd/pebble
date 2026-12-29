#!/usr/bin/env python3
"""Compare standalone native preview against qualified Go and real stock Git."""
import argparse, hashlib, json, os, pathlib, stat, subprocess
P=pathlib.Path
def main():
    a=argparse.ArgumentParser()
    a.add_argument("--go",type=P,required=True)
    a.add_argument("--blood",type=P,required=True)
    a.add_argument("--out",type=P,required=True)
    args=a.parse_args()
    out=args.out.resolve();out.mkdir()
    go=args.go.resolve();blood=args.blood.resolve()
    home=out/"home";home.mkdir()
    env={k:v for k,v in os.environ.items() if not k.startswith(("GIT_","PEBBLE_"))}
    env.update(HOME=str(home),GIT_CONFIG_NOSYSTEM="1",GIT_AUTHOR_NAME="Fixture",GIT_AUTHOR_EMAIL="fixture@example.invalid",GIT_COMMITTER_NAME="Fixture",GIT_COMMITTER_EMAIL="fixture@example.invalid",GIT_AUTHOR_DATE="1767000000 +0000",GIT_COMMITTER_DATE="1767000000 +0000",LANG="C",LC_ALL="C")
    def run(cmd,cwd,allowed=(0,),stdin=None):
        r=subprocess.run([str(c) for c in cmd],cwd=cwd,env=env,input=stdin,capture_output=True)
        assert r.returncode in allowed,(cmd,r.returncode,r.stdout,r.stderr)
        return r.stdout,r.stderr,r.returncode
    src=out/"git";src.mkdir()
    def git(*cmd,allowed=(0,),stdin=None):return run(["git",*cmd],src,allowed,stdin)[0]
    def text(*cmd):return git(*cmd).decode().strip()
    def files(values):
        for k,v in values.items():
            p=src/k;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(v)
    git("init","-q","-b","main")
    files({"a":b"base\n","asset":b"\0\x01\x02\x03","removed":b"gone","mode":b"hi","stable":b"unchanged"})
    git("add","-A");git("commit","-qm","base");base=text("rev-parse","HEAD")
    git("checkout","-qb","clean-topic")
    files({"topic":b"topic"});git("rm","-q","removed");git("add","-A");git("update-index","--chmod=+x","mode");git("commit","-qm","topic")
    clean_tip=text("rev-parse","HEAD")
    git("checkout","-qb","conflict-topic");files({"asset":b"\0\x08\x02\x03"});git("add","-A");git("commit","-qm","binary conflict")
    conflict_tip=text("rev-parse","HEAD")
    git("checkout","-q","main");files({"a":b"target\n","asset":b"\0\x09\x02\x03"});git("add","-A");git("commit","-qm","main")
    main_tip=text("rev-parse","HEAD")
    # Criss-cross commits created as ordinary valid Git commits with both
    # ordered parents; distinct existing tree IDs avoid ambiguous metadata.
    tree=text("rev-parse","HEAD^{tree}")
    x=git("commit-tree",tree,"-p",main_tip,"-p",clean_tip,stdin=b"cross x\n").decode().strip()
    y=git("commit-tree",tree,"-p",clean_tip,"-p",main_tip,stdin=b"cross y\n").decode().strip()
    git("branch","cross-x",x);git("branch","cross-y",y)
    git("branch","base",base)
    # Namespace collisions across valid individual branches.
    git("checkout","-qb","collision-left",base);files({"Alpha/a":b"a","file":b"leaf"});git("add","-A");git("commit","-qm","left")
    git("checkout","-qb","collision-right",base);files({"alpha/b":b"b","file/child":b"leaf"});git("add","-A");git("commit","-qm","right")
    git("checkout","-qb","unicode",base);files({"unicode-é":b"one"});git("add","-A");git("commit","-qm","unicode")
    git("checkout","-q","main")
    # Unrelated commit with a valid tree.
    other=git("commit-tree",tree,stdin=b"unrelated\n").decode().strip();git("branch","unrelated",other)
    dst=out/"pebble"
    run([go,"git","import",src,dst],out)
    (dst/"a").write_bytes(b"dirty precious");(dst/"untracked").write_bytes(b"unchanged")
    def snap():
        return {str(p.relative_to(dst)):(stat.S_IMODE(p.lstat().st_mode),hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else "dir") for p in dst.rglob("*")}
    before=snap()
    def parse(raw):
        plan={"base_candidates":[],"paths":[],"collisions":[]}
        def entry(s):
            if s=="-":return None
            ident,mode,n,h=s.split(",")
            return {"manifest":ident,"mode":mode,"length":int(n),"sha256":h}
        for line in raw.decode().splitlines():
            a=line.split("\t");kind=a[0]
            if kind=="schema":plan[kind]=int(a[1])
            elif kind=="base":plan["base_candidates"].append(a[1])
            elif kind in ("target","topic"):plan[kind+"_commit"]=a[1]
            elif kind=="path":
                assert len(a)==7,a
                plan["paths"].append(dict(path=a[1],decision=a[2],base=entry(a[3]),target=entry(a[4]),topic=entry(a[5]),selected=entry(a[6])))
            elif kind=="collision":plan["collisions"].append(dict(kind=a[1],paths=a[2:]))
            else:plan[kind]=a[1]
        return plan
    results=[];plans={}
    for t,s in [("main","clean-topic"),("main","conflict-topic"),("base","main"),("main","base"),("main","main"),("cross-x","cross-y"),("main","unrelated"),("collision-left","collision-right")]:
        cmd=[blood,"preview",dst,t,s]
        a1,err,_=run(cmd,out)
        a2,_,_=run(cmd,out)
        assert a1==a2 and not err
        n=parse(a1)
        g=json.loads(run([go,"reconcile","preview","--target",t,"--topic",s,"--json"],dst)[0])
        assert all(g[k]==v for k,v in n.items()),(t,s,n,g)
        assert snap()==before
        plans[t,s]=n;results.append({"target":t,"topic":s,"outcome":n["outcome"],"paths":len(n["paths"]),"deterministic":True,"exact_go_fields":True})
    # Real Git result tree and conflict stages, independent of Pebble oracle.
    clean=plans["main","clean-topic"]
    git_tree=text("merge-tree","--write-tree","main","clean-topic")
    lookup={p["path"]:p["selected"] for p in clean["paths"] if p["selected"] is not None}
    for entry in git("ls-tree","-rz",git_tree).split(b"\0"):
        if not entry:continue
        prefix,path=entry.split(b"\t",1);mode,typ,oid=prefix.decode().split()
        got=lookup.pop(path.decode());data=git("cat-file","blob",oid)
        assert got["mode"]==("executable" if mode=="100755" else "regular") and got["length"]==len(data) and got["sha256"]==hashlib.sha256(data).hexdigest()
    assert not lookup
    conflict=next(p for p in plans["main","conflict-topic"]["paths"] if p["path"]=="asset")
    assert conflict["decision"]=="conflict" and conflict["selected"] is None
    stages={"1":conflict["base"],"2":conflict["target"],"3":conflict["topic"]}
    for line in git("merge-tree","--write-tree","main","conflict-topic",allowed=(1,)).decode().splitlines():
        fields=line.split()
        if len(fields)==4 and fields[3]=="asset" and fields[2] in stages:
            e=stages.pop(fields[2]);data=git("cat-file","blob",fields[1])
            assert e["sha256"]==hashlib.sha256(data).hexdigest() and e["length"]==len(data)
    assert not stages
    for t,s in [("main","missing"),("main","unicode"),("HEAD~1","main")]:
        a,e,r=run([blood,"preview",dst,t,s],out,allowed=(1,))
        assert not a and e and snap()==before
    # Corrupt a reachable physical commit after success; no successful output.
    ident=plans["main","clean-topic"]["target_commit"];digest=ident.rsplit(":",1)[1]
    p=dst/".pebble"/"objects"/f"05-{digest}.obj";data=p.read_bytes();p.write_bytes(data[:-1]+bytes([data[-1]^1]));damaged=snap()
    a,e,r=run([blood,"preview",dst,"main","clean-topic"],out,allowed=(1,))
    assert not a and e and snap()==damaged
    p.write_bytes(data);assert snap()==before
    report={"native_policies":"ASCII portable paths, deterministic TSV machine output, no text/rename inference, no state writes; separate helper","cases":results,"git_clean_tree_exact":True,"git_binary_stages_exact":True,"failure_cases":4,"all_metadata_worktree_unchanged":True,"timing_claim":False}
    (out/"report.json").write_text(json.dumps(report,indent=2)+"\n");print(json.dumps(report,indent=2))
if __name__=="__main__":main()
