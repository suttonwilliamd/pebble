#!/usr/bin/env python3
"""Native guarded index publication, old Go reader/commit and crash/retry fixtures."""
import argparse,fcntl,hashlib,importlib.util,json,os,pathlib,shutil,subprocess,tempfile,select
ROOT=pathlib.Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("stage_oracle",ROOT.parent/"staging/check_staging.py");stage=importlib.util.module_from_spec(spec);spec.loader.exec_module(stage)
spec=importlib.util.spec_from_file_location("transport_oracle",ROOT.parent/"stage-transport/check_transport.py");transport=importlib.util.module_from_spec(spec);spec.loader.exec_module(transport)
STAGING_FS=b"pebble-format 2\nrequires filesystem-v1\nrequires staging-v1\n"
def run(bin,repo,*args,env=None):return subprocess.run([str(bin),*map(str,args)],cwd=repo,env=env,capture_output=True,timeout=90)
must=stage.must
def raw_batch(wires):
    rows=sorted((bytes([w[4]])+hashlib.sha256(w).digest(),w) for w in wires)
    return b"PBBATCH\0"+len(rows).to_bytes(4,"big")+b"".join(id+len(w).to_bytes(8,"big")+w for id,w in rows)
def main():
    p=argparse.ArgumentParser();p.add_argument("--go-pebble",required=True,type=pathlib.Path)
    for k,d in [("binary",ROOT/"pebble-stagewriter"),("transport",ROOT.parent/"stage-transport/pebble-stage-transport"),("first",ROOT.parent/"pack-writer/pebble-packwriter"),("append",ROOT.parent/"pack-append/pebble-packappend"),("reader",ROOT.parent/"format/pv2-codec")]:p.add_argument("--"+k,type=pathlib.Path,default=d)
    p.add_argument("--report",type=pathlib.Path);a=p.parse_args()
    go,binary,tx,first,append,reader=[getattr(a,k).resolve(strict=True) for k in ("go_pebble","binary","transport","first","append","reader")]
    results=[]
    with tempfile.TemporaryDirectory(prefix="pebble-stagewriter-") as tmp:
        tmp=pathlib.Path(tmp);home=tmp/"home";home.mkdir()
        env={**os.environ,"HOME":str(home),"XDG_CONFIG_HOME":str(home),"PEBBLE_AUTHOR":"Fixture","PEBBLE_EMAIL":"fixture@example.invalid"}
        def g(repo,*args):return run(go,repo,*args,env=env)
        def record(name,ok,detail=""):results.append({"name":name,"pass":bool(ok),"detail":str(detail)})
        def iz(repo):return repo/".pebble/index"
        def snap_meta(repo):
            m=repo/".pebble"
            return {p.relative_to(m).as_posix():(p.lstat().st_ino,p.read_bytes()) for p in m.rglob("*") if p.is_file() and not p.is_symlink() and p.name not in ("worktree.guard","write.guard") and not p.name.startswith(".pebble-tmp-")}
        def write(repo,batch,sidecar,*flags):return run(binary,repo,"publish",repo,batch,sidecar,*flags)
        def plan(repo,label,files,deletes=()):
            args=[]
            for f in files:args+=["--file",f]
            for f in deletes:args+=["--delete",f]
            r=run(tx,repo,repo,*args);raw=must(r);meta=transport.parse_sidecar(r.stderr,raw)
            b=tmp/(label+".batch");s=tmp/(label+".plan");b.write_bytes(raw);s.write_bytes(r.stderr)
            return b,s,bytes.fromhex(meta["index-wire"])
        def prepub(repo,batch,initial=True):
            must(run(first if initial else append,repo,"pack" if initial else "append",repo,batch))
        def fixture(label):
            repo=tmp/label;repo.mkdir();must(g(repo,"init"))
            (repo/".pebble/format").write_bytes(STAGING_FS);iz(repo).write_bytes(stage.NEUTRAL)
            (repo/"a").write_bytes(b"abc\0\xff");(repo/"b").write_text("prior")
            (repo/"run").write_text("#!/bin/sh\n");(repo/"run").chmod(0o701)
            (repo/"link").symlink_to("a")
            return repo
        fresh=fixture("fresh");oracle=tmp/"oracle";shutil.copytree(fresh,oracle,symlinks=True)
        batch,sidecar,want=plan(fresh,"initial",["a","b","run"]);must(g(oracle,"add","a","b","run"))
        record("transport prospective index equals actual Go stage",want==iz(oracle).read_bytes())
        prepub(fresh,batch)
        # Base fixture contains complete immutable pack but no staged index.
        base=tmp/"baseline";shutil.copytree(fresh,base,symlinks=True)
        count=0
        def clone(label):
            nonlocal count
            count+=1;r=tmp/f"{count:03d}-{label}";shutil.copytree(base,r,symlinks=True);return r
        r=write(fresh,batch,sidecar);record("actual native staged index publish",r.returncode==0 and iz(fresh).read_bytes()==want,r.stdout.decode()+r.stderr.decode())
        record("Go status exactly matches actual staged tree",must(g(fresh,"status","--staged"))==must(g(oracle,"status","--staged")))
        record("old Go fsck understands installed index",g(fresh,"fsck").returncode==0)
        (fresh/"a").write_text("edit after stage")
        r=write(fresh,batch,sidecar);record("exact retry keeps original stage despite post-stage edits",r.returncode==0 and iz(fresh).read_bytes()==want,r.stdout.decode())
        (oracle/"a").write_text("new staged");(fresh/"a").write_text("new staged")
        (oracle/"b").unlink();(fresh/"b").unlink()
        batch2,sidecar2,want2=plan(fresh,"next",["a"],["b"]);must(g(oracle,"add","a","b"));record("second prospective selected merge/deletion exact Go",want2==iz(oracle).read_bytes())
        prepub(fresh,batch2,False)
        prior_stage=tmp/"deletion-race";shutil.copytree(fresh,prior_stage,symlinks=True)
        r=write(fresh,batch2,sidecar2);record("second actual publish with existing staged state",r.returncode==0 and iz(fresh).read_bytes()==want2,r.stdout.decode()+r.stderr.decode())
        record("second staged status exact Go",must(g(fresh,"status","--staged"))==must(g(oracle,"status","--staged")))
        (fresh/"a").write_text("unstaged edit after second stage")
        must(g(fresh,"commit","-m","native stage committed by old Go"))
        record("actual Go commit consumes Blood staged index",iz(fresh).read_bytes()==stage.NEUTRAL and g(fresh,"fsck").returncode==0)
        record("actual Go show returns staged bytes despite later working edit",must(g(fresh,"show","HEAD","--","a"))==b"new staged" and (fresh/"a").read_text()=="unstaged edit after second stage")
        for fault in ["worktree-locked","writer-locked","old-file-sync","packs-barrier","metadata-write","metadata-sync","metadata-close","before-publish"]:
            repo=clone(fault);snapshot=snap_meta(repo);rc=write(repo,batch,sidecar,f"--fail={fault}")
            record("previsibility fault "+fault,rc.returncode==1 and snap_meta(repo)==snapshot and iz(repo).read_bytes()==stage.NEUTRAL and not list((repo/".pebble").glob(".pebble-tmp-*")),rc.stderr.decode())
        for fault in ["visible","durable","release"]:
            repo=clone(fault);rc=write(repo,batch,sidecar,f"--fail={fault}")
            ok=rc.returncode==3 and b"uncertain=true" in rc.stderr and iz(repo).read_bytes()==want and g(repo,"fsck").returncode==0
            repeat=write(repo,batch,sidecar);record("postvisibility fault and exact retry "+fault,ok and repeat.returncode==0 and iz(repo).read_bytes()==want,rc.stderr.decode()+repeat.stdout.decode())
        def pause(repo,stage_name,b=batch,s=sidecar):
            proc=subprocess.Popen([str(binary),"publish",str(repo),str(b),str(s),"--pause="+stage_name],cwd=repo,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            ready,_,_=select.select([proc.stdout],[],[],30)
            assert ready,(stage_name,proc.poll())
            line=proc.stdout.readline();assert line==f"PAUSED {stage_name}\n".encode(),(stage_name,line,proc.poll())
            return proc
        def unpause(proc):
            out,err=proc.communicate(b"x",timeout=30);return proc.returncode,out,err
        for point in ["before-publish","visible","durable"]:
            repo=clone("kill-"+point);proc=pause(repo,point);proc.kill();proc.communicate(timeout=10)
            expect=stage.NEUTRAL if point=="before-publish" else want
            checked=iz(repo).read_bytes()==expect and g(repo,"fsck").returncode==0
            after=write(repo,batch,sidecar);record("SIGKILL "+point+" retry",checked and after.returncode==0 and iz(repo).read_bytes()==want,after.stderr.decode())
        repo=clone("worktree-lock")
        with open(repo/".pebble/worktree.guard","a+b") as f:
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);rc=write(repo,batch,sidecar);record("contended worktree guard blocks writer",rc.returncode==1 and iz(repo).read_bytes()==stage.NEUTRAL,rc.stderr.decode())
        repo=clone("write-lock")
        with open(repo/".pebble/write.guard","a+b") as f:
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);rc=write(repo,batch,sidecar);ok=rc.returncode==1 and iz(repo).read_bytes()==stage.NEUTRAL
            with open(repo/".pebble/worktree.guard","a+b") as w:fcntl.flock(w,fcntl.LOCK_EX|fcntl.LOCK_NB)
            record("contended write guard releases worktree guard",ok,rc.stderr.decode())
        repo=clone("lock-order");proc=pause(repo,"worktree-locked")
        def busy(file):
            with open(file,"a+b") as f:
                try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);return False
                except BlockingIOError:return True
        ok=busy(repo/".pebble/worktree.guard") and not busy(repo/".pebble/write.guard")
        rc,out,err=unpause(proc);record("worktree guard is acquired before writer guard",ok and rc==0,err.decode())
        repo=clone("both-locked");proc=pause(repo,"writer-locked")
        ok=busy(repo/".pebble/worktree.guard") and busy(repo/".pebble/write.guard")
        rc,out,err=unpause(proc);record("both guards held during critical section",ok and rc==0,err.decode())
        proc=pause(prior_stage,"before-publish",batch2,sidecar2)
        (prior_stage/"b").write_text("reappeared");prior_wire=iz(prior_stage).read_bytes();rc,out,err=unpause(proc)
        record("selected tracked deletion reappears before index CAS",rc==1 and iz(prior_stage).read_bytes()==prior_wire,err.decode())
        def mutate_same_size(f):
            st=f.stat();raw=bytearray(f.read_bytes());raw[len(raw)//2]^=1;f.write_bytes(raw);os.utime(f,ns=(st.st_atime_ns,st.st_mtime_ns))
        for label,mutator in [
            ("worktree-file-race",lambda r:(r/"a").write_text("raced")),
            ("same-size-file-restored-mtime",lambda r:mutate_same_size(r/"a")),
            ("alias-added",lambda r:(r/"A").write_bytes(b"foreign")),
            ("leaf-replaced-symlink",lambda r:((r/"a").unlink(),(r/"a").symlink_to("b"))),
            ("pack-data-race",lambda r:mutate_same_size(next((r/".pebble").glob("pack-*.pack")))),
            ("worktree-mode-race",lambda r:(r/"run").chmod(0o600)),
            ("index-race",lambda r:iz(r).write_bytes(b"outside change")),
            ("head-race",lambda r:(r/".pebble/HEAD").write_bytes(b"ref: heads/else\n")),
            ("marker-race",lambda r:(r/".pebble/format").write_bytes(b"pebble-format 2\nrequires staging-v1\n")),
            ("catalog-race",lambda r:(r/".pebble/pack-catalog").write_bytes(b"outside change")),
            ("index-derived-race",lambda r:next((r/".pebble").glob("pack-*.idx")).write_bytes(b"outside change"))
        ]:
            repo=clone(label);proc=pause(repo,"before-publish");mutator(repo);snap=snap_meta(repo);rc,out,err=unpause(proc)
            record(label,rc==1 and snap_meta(repo)==snap and iz(repo).read_bytes()!=want,err.decode())
        # Distinguish stale prior and malformed intent from valid retry.
        for label,mutator in [
            ("legacy-worktree-lock",lambda r:(r/".pebble/worktree.lock").write_text("legacy")),
            ("active-worktree-recovery",lambda r:(r/".pebble/worktree-journal").mkdir()),
            ("nonempty-loose",lambda r:(r/".pebble/objects/junk").write_text("junk")),
            ("missing-index",lambda r:iz(r).unlink()),
            ("index-symlink",lambda r:(iz(r).unlink(),iz(r).symlink_to("../a"))),
            ("index-FIFO",lambda r:(iz(r).unlink(),os.mkfifo(iz(r)))),
            ("worktree-guard-symlink",lambda r:((r/".pebble/worktree.guard").unlink(missing_ok=True),(r/".pebble/worktree.guard").symlink_to("../a"))),
            ("missing-pack-index",lambda r:next((r/".pebble").glob("pack-*.idx")).unlink()),
            ("corrupt-pack",lambda r:next((r/".pebble").glob("pack-*.pack")).write_bytes(b"corrupt")),
            ("unadvertised-staging",lambda r:(r/".pebble/format").write_bytes(b"pebble-format 2\nrequires filesystem-v1\n"))
        ]:
            repo=clone(label);mutator(repo);snap=snap_meta(repo);rc=write(repo,batch,sidecar)
            record(label,rc.returncode==1 and snap_meta(repo)==snap,rc.stderr.decode())
        for label,edit in [
            ("forged-batch-hash",lambda s:s.replace(b"batch-sha256\t",b"batch-sha256\t0",1)),
            ("forged-prior-index",lambda s:s.replace(b"prior-index\t"+hashlib.sha256(stage.NEUTRAL).hexdigest().encode(),b"prior-index\t"+b"0"*64,1)),
            ("forged-capture-mode",lambda s:s.replace(b"capture\trun\t1\t",b"capture\trun\t0\t",1)),
            ("sidecar-extra",lambda s:s+b"unknown\tfoo\n"),
        ]:
            repo=clone(label);bad=tmp/(label+".sidecar");bad.write_bytes(edit(sidecar.read_bytes()));snap=snap_meta(repo);rc=write(repo,batch,bad)
            record(label,rc.returncode==1 and snap_meta(repo)==snap,rc.stderr.decode())
        repo=clone("bad-batch");bad=tmp/"bad.batch";raw=batch.read_bytes();bad.write_bytes(raw[:-1]+bytes([raw[-1]^1]));snap=snap_meta(repo);rc=write(repo,bad,sidecar);record("corrupt batch binding",rc.returncode==1 and snap_meta(repo)==snap,rc.stderr.decode())
        repo=fixture("missing-object");b,s,w=plan(repo,"missing-object",["a","b"]);entries=transport.parse_batch(b.read_bytes())
        incomplete=tmp/"incomplete";incomplete.write_bytes(raw_batch(list(entries.values())[1:]));prepub(repo,incomplete);snap=snap_meta(repo);rc=write(repo,b,s)
        record("unpublished dependency fails before index",rc.returncode==1 and snap_meta(repo)==snap and iz(repo).read_bytes()==stage.NEUTRAL,rc.stderr.decode())
        # Go-generated real prepared state in a packed-only disposable clone.
        gp=fixture("go-prepared");must(g(gp,"add","a"));must(g(gp,"commit","-m","base"));base_id=stage.ref_id(gp);oldref=stage.ref_path(gp,"heads/main").read_bytes()
        (gp/"a").write_text("changed");must(g(gp,"add","a"));old=stage.parse_index(iz(gp).read_bytes());must(g(gp,"commit","-m","prepared-next"));next_id=stage.ref_id(gp);next_ref=stage.ref_path(gp,"heads/main").read_bytes()
        prepared=stage.index_bytes(*old[:3],next_id)
        allwires=[p.read_bytes() for p in (gp/".pebble/objects").glob("*.obj")];packall=tmp/"go-prepared-all";packall.write_bytes(raw_batch(allwires))
        for status,ref in [("pending",oldref),("consumed",next_ref)]:
            r=tmp/("prepared-"+status);shutil.copytree(gp,r,symlinks=True)
            for x in (r/".pebble/objects").glob("*.obj"):x.unlink() # disposable copy only
            stage.ref_path(r,"heads/main").write_bytes(ref);iz(r).write_bytes(prepared)
            prepub(r,packall);(r/"extra").write_text("new stage")
            b,s,w=plan(r,"prepared-"+status,["extra"]);prepub(r,b,False)
            oracle_r=tmp/("oracle-"+status);shutil.copytree(gp,oracle_r,symlinks=True);stage.ref_path(oracle_r,"heads/main").write_bytes(ref);iz(oracle_r).write_bytes(prepared);(oracle_r/"extra").write_text("new stage")
            must(g(oracle_r,"add","extra"));rc=write(r,b,s)
            record("prepared "+status+" actual stage exact Go bytes",rc.returncode==0 and iz(r).read_bytes()==w==iz(oracle_r).read_bytes() and g(r,"fsck").returncode==0,rc.stderr.decode())
    if a.report:a.report.write_text(json.dumps(results,indent=2)+"\n")
    for r in results:print("PASS" if r["pass"] else "FAIL",r["name"],r["detail"].strip())
    print(f"{sum(r['pass'] for r in results)}/{len(results)} passed")
    return 0 if all(r["pass"] for r in results) else 1
if __name__=="__main__":raise SystemExit(main())
