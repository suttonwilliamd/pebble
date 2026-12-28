#!/usr/bin/env python3
"""Actual native init -> capability enable -> pack -> staged index -> original Go."""
import argparse,fcntl,hashlib,importlib.util,json,os,pathlib,select,shutil,subprocess,tempfile
ROOT=pathlib.Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("stage",ROOT.parent/"staging/check_staging.py");stage=importlib.util.module_from_spec(spec);spec.loader.exec_module(stage)
spec=importlib.util.spec_from_file_location("stage_writer",ROOT.parent/"stage-writer/test_integration.py");sw=importlib.util.module_from_spec(spec);spec.loader.exec_module(sw)
FS=b"pebble-format 2\nrequires filesystem-v1\n";STFS=FS+b"requires staging-v1\n"
def run(bin,cwd,*args,env=None):return subprocess.run([str(bin),*map(str,args)],cwd=cwd,env=env,capture_output=True,timeout=90)
must=stage.must
def main():
    p=argparse.ArgumentParser();p.add_argument("--go-pebble",type=pathlib.Path,required=True);p.add_argument("--binary",type=pathlib.Path,default=ROOT/"pebble-native-add");p.add_argument("--init",type=pathlib.Path,default=ROOT.parent/"repo-foundation/pebble-repo");p.add_argument("--first",type=pathlib.Path,default=ROOT.parent/"pack-writer/pebble-packwriter");p.add_argument("--report",type=pathlib.Path);a=p.parse_args()
    go,binary,init,first=[getattr(a,k).resolve(strict=True) for k in ("go_pebble","binary","init","first")]
    results=[]
    with tempfile.TemporaryDirectory(prefix="pebble-native-add-") as tmp:
        t=pathlib.Path(tmp);home=t/"home";home.mkdir()
        env={**os.environ,"HOME":str(home),"XDG_CONFIG_HOME":str(home),"PEBBLE_AUTHOR":"Fixture","PEBBLE_EMAIL":"fixture@example.invalid"}
        def g(repo,*args):return run(go,repo,*args,env=env)
        def c(repo,*args):return run(binary,repo,*args)
        def fmt(repo):return repo/".pebble/format"
        def idx(repo):return repo/".pebble/index"
        def fixture(name):
            r=t/name;r.mkdir();must(run(init,r,"init"));assert fmt(r).read_bytes()==FS and not idx(r).exists()
            (r/"a").write_bytes(b"version A\0\xff");(r/"b").write_text("other")
            (r/"run").write_text("#!/bin/sh\n");(r/"run").chmod(0o701)
            (r/"link").symlink_to("a");(r/"untracked").write_text("not selected")
            return r
        def idir(name):
            d=t/("intent-"+name);d.mkdir();return d
        def record(name,ok,detail=""):results.append({"name":name,"pass":bool(ok),"detail":str(detail)})
        def add(repo,d,*params):return c(repo,"add",repo,d,*params)
        def res(repo,d,*flags):return c(repo,"resume",repo,d,*flags)
        def pack_snap(repo):return {p.name:(p.stat().st_ino,p.read_bytes()) for p in (repo/".pebble").glob("pack-*")}
        def marker_snap(repo):return (fmt(repo).stat().st_ino,fmt(repo).read_bytes(),idx(repo).stat().st_ino if idx(repo).exists() else None,idx(repo).read_bytes() if idx(repo).exists() else None)
        def pause(repo,*args,label):
            proc=subprocess.Popen([str(binary),*map(str,args),"--pause="+label],cwd=repo,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            ready,_,_=select.select([proc.stdout],[],[],30);assert ready,(label,proc.poll())
            line=proc.stdout.readline();assert line==f"PAUSED {label}\n".encode(),(label,line,proc.poll())
            return proc
        def unpause(proc):
            out,err=proc.communicate(b"x",timeout=30);return proc.returncode,out,err
        # No staged marker/index fixture preparation. Both are actual native init.
        repo=fixture("native");oracle=t/"oracle";shutil.copytree(repo,oracle,symlinks=True)
        d=idir("native");r=add(repo,d,"--file","a","--file","b","--file","run","--file","link")
        must(g(oracle,"add","a","b","run","link"))
        record("actual native init to add exact Go marker and staged index",r.returncode==0 and fmt(repo).read_bytes()==fmt(oracle).read_bytes()==STFS and idx(repo).read_bytes()==idx(oracle).read_bytes(),r.stdout.decode()+r.stderr.decode())
        record("Go staged status exact, untracked omitted",must(g(repo,"status","--staged"))==must(g(oracle,"status","--staged")))
        record("Go fsck verifies raw packed-only store",g(repo,"fsck").returncode==0 and not list((repo/".pebble/objects").iterdir()))
        snapshot=marker_snap(repo);r=c(repo,"enable",repo);record("already enabled marker/index byte and inode unchanged",r.returncode==0 and marker_snap(repo)==snapshot,r.stdout.decode())
        # Stage A then edit B; exact retry may acknowledge but must not recapture.
        (repo/"a").write_bytes(b"working B");packs=pack_snap(repo);old=idx(repo).read_bytes();r=res(repo,d)
        record("exact external intent retry preserves staged A and working B",r.returncode==0 and b"reaffirmed=true" in r.stdout and idx(repo).read_bytes()==old and pack_snap(repo)==packs and (repo/"a").read_bytes()==b"working B",r.stdout.decode())
        (oracle/"a").write_bytes(b"working B");(oracle/"b").unlink();(repo/"b").unlink()
        d2=idir("second");r=add(repo,d2,"--file","a","--delete","b");must(g(oracle,"add","a","b"))
        record("second native explicit stage merge/deletion exact Go",r.returncode==0 and idx(repo).read_bytes()==idx(oracle).read_bytes(),r.stdout.decode()+r.stderr.decode())
        (repo/"a").write_bytes(b"working C")
        must(g(repo,"commit","-m","native add consumed by original Go"))
        record("old Go commit consumes Blood index; A/B stage independent of C",idx(repo).read_bytes()==stage.NEUTRAL and must(g(repo,"show","HEAD","--","a"))==b"working B" and (repo/"a").read_bytes()==b"working C" and g(repo,"fsck").returncode==0)
        # Capability transition fault matrix: neutral must be durable before marker.
        for point in ["neutral-write","neutral-sync","neutral-close","neutral-before-publish","neutral-visible","neutral-durable","marker-write","marker-sync","marker-close","marker-before-publish","marker-visible","marker-durable"]:
            repo=fixture("enable-"+point);rc=c(repo,"enable",repo,"--fail="+point)
            before_marker=fmt(repo).read_bytes();neutral=idx(repo).read_bytes() if idx(repo).exists() else None
            safe=(before_marker==FS and neutral in (None,stage.NEUTRAL)) or (before_marker==STFS and neutral==stage.NEUTRAL)
            r=c(repo,"enable",repo)
            record("capability crash boundary "+point,rc.returncode in (1,3) and safe and r.returncode==0 and fmt(repo).read_bytes()==STFS and idx(repo).read_bytes()==stage.NEUTRAL and g(repo,"fsck").returncode==0,rc.stderr.decode())
        for point in ["neutral-visible","marker-visible","marker-durable"]:
            repo=fixture("enable-kill-"+point);proc=pause(repo,"enable",repo,label=point);proc.kill();proc.communicate(timeout=10)
            before_marker=fmt(repo).read_bytes();neutral=idx(repo).read_bytes() if idx(repo).exists() else None;r=c(repo,"enable",repo)
            record("capability SIGKILL "+point,(before_marker==FS or before_marker==STFS and neutral==stage.NEUTRAL) and r.returncode==0 and fmt(repo).read_bytes()==STFS and idx(repo).read_bytes()==stage.NEUTRAL)
        # Existing non-neutral without staging is never rewritten as neutral.
        repo=fixture("bad-index");idx(repo).write_bytes(b"unknown");before=marker_snap(repo);r=c(repo,"enable",repo)
        record("unadvertised nonneutral index preserved",r.returncode==1 and marker_snap(repo)==before,r.stderr.decode())
        repo=fixture("already-missing");fmt(repo).write_bytes(STFS);r=c(repo,"enable",repo);record("enabled but missing index is not recreated",r.returncode==1 and not idx(repo).exists(),r.stderr.decode())
        repo=fixture("already-neutral");idx(repo).write_bytes(stage.NEUTRAL);ino=idx(repo).stat().st_ino;r=c(repo,"enable",repo)
        record("interrupted neutral-only marker retry retains same neutral inode",r.returncode==0 and idx(repo).stat().st_ino==ino and fmt(repo).read_bytes()==STFS)
        # Test verified raw inventory enablement on a pre-existing no-staging store.
        repo=fixture("raw-before-enable");wire=b"PB2\0\1"+(3).to_bytes(8,"big")+b"abc";batch=t/"preexisting.batch";batch.write_bytes(sw.raw_batch([wire]));must(run(first,repo,"pack",repo,batch));packs=pack_snap(repo);r=c(repo,"enable",repo)
        record("enable on existing raw valid inventory preserves packs",r.returncode==0 and pack_snap(repo)==packs and g(repo,"fsck").returncode==0,r.stderr.decode())
        repo=fixture("raw-missing-closure")
        payload=(1).to_bytes(4,"big")+b"\1"+b"\x01"*32+(1).to_bytes(8,"big")
        wire=b"PB2\0\2"+len(payload).to_bytes(8,"big")+payload;batch=t/"broken.batch";batch.write_bytes(sw.raw_batch([wire]));must(run(first,repo,"pack",repo,batch));r=c(repo,"enable",repo)
        record("invalid unreachable raw graph blocks capability enablement",r.returncode==1 and fmt(repo).read_bytes()==FS and not idx(repo).exists(),r.stderr.decode())
        # Full workflow failure boundaries and exact resume.
        for point in ["after-enable","after-transport","bundle-write","bundle-sync","bundle-close","bundle-before-publish"]:
            repo=fixture("preintent-"+point);d=idir("preintent-"+point);rc=add(repo,d,"--file","a","--fail="+point);r=add(repo,d,"--file","a")
            record("pre-intent failure can retry fresh "+point,rc.returncode==1 and r.returncode==0 and (d/"intent.bin").is_file() and g(repo,"fsck").returncode==0,rc.stderr.decode())
        for point in ["bundle-visible","bundle-durable","after-bundle","before-pack","after-pack","before-stage","after-stage"]:
            repo=fixture("postintent-"+point);d=idir("postintent-"+point);rc=add(repo,d,"--file","a","--fail="+point)
            intent=(d/"intent.bin").read_bytes()
            if point=="after-stage":(repo/"a").write_text("new edit")
            r=res(repo,d)
            record("durable exact intent resume "+point,rc.returncode in (1,3) and r.returncode==0 and (d/"intent.bin").read_bytes()==intent and g(repo,"fsck").returncode==0,rc.stderr.decode()+r.stdout.decode())
        for flag in ["--pack-fail=pack-write","--pack-fail=pack-visible","--pack-fail=catalog-visible","--stage-fail=metadata-write","--stage-fail=visible"]:
            repo=fixture("downstream-"+flag.replace("=","-"));d=idir("downstream-"+flag.replace("=","-"));rc=add(repo,d,"--file","a",flag);r=res(repo,d)
            record("downstream exact retry "+flag,rc.returncode in (1,3) and r.returncode==0 and g(repo,"fsck").returncode==0,rc.stderr.decode()+r.stdout.decode())
        for point in ["bundle-visible","after-pack","after-stage"]:
            repo=fixture("workflow-kill-"+point);d=idir("workflow-kill-"+point);proc=pause(repo,"add",repo,d,"--file","a",label=point);proc.kill();proc.communicate(timeout=10)
            r=res(repo,d);record("workflow SIGKILL exact resume "+point,r.returncode==0 and g(repo,"fsck").returncode==0,r.stderr.decode())
        repo=fixture("race-file");d=idir("race-file");proc=pause(repo,"add",repo,d,"--file","a",label="after-pack");(repo/"a").write_text("raced");rc,out,err=unpause(proc)
        ok=rc!=0 and idx(repo).read_bytes()==stage.NEUTRAL and (d/"intent.bin").is_file()
        refuse=res(repo,d);(repo/"a").write_bytes(b"version A\0\xff");retry=res(repo,d)
        record("stale working content after pack refuses index; exact intent retry only",ok and refuse.returncode!=0 and retry.returncode==0 and g(repo,"fsck").returncode==0,err.decode())
        repo=fixture("race-index");d=idir("race-index");proc=pause(repo,"add",repo,d,"--file","a",label="after-pack")
        competing=idir("race-competing");must(add(repo,competing,"--file","b"));before=idx(repo).read_bytes();rc,out,err=unpause(proc);retry=res(repo,d)
        record("concurrent native add changes index; prior intent preserves newer stage",rc!=0 and retry.returncode!=0 and idx(repo).read_bytes()==before and g(repo,"fsck").returncode==0,err.decode())
        repo=fixture("inside");inside=repo/"bad-intent";inside.mkdir();r=add(repo,inside,"--file","a")
        record("external intent required before mutation",r.returncode==1 and fmt(repo).read_bytes()==FS and not idx(repo).exists(),r.stderr.decode())
        repo=fixture("intent-symlink");d=idir("intent-symlink-real");alias=t/"alias-to-intent-dir";alias.symlink_to(d,target_is_directory=True);r=add(repo,alias,"--file","a")
        record("symlink external intent path rejected before capability mutation",r.returncode==1 and fmt(repo).read_bytes()==FS and not idx(repo).exists(),r.stderr.decode())
        repo=fixture("intent-file-symlink");d=idir("intent-file-symlink");(d/"intent.bin").symlink_to(repo/"a");r=add(repo,d,"--file","a")
        record("intent filename symlink rejected without overwriting target",r.returncode==1 and (repo/"a").read_bytes()==b"version A\0\xff" and fmt(repo).read_bytes()==FS,r.stderr.decode())
        repo=fixture("intent-existing");d=idir("intent-existing");(d/"intent.bin").write_bytes(b"unrelated");r=add(repo,d,"--file","a")
        record("intent no-clobber preserves existing bytes",r.returncode==1 and (d/"intent.bin").read_bytes()==b"unrelated" and fmt(repo).read_bytes()==FS,r.stderr.decode())
        repo=fixture("wrong-repo");d=idir("wrong-repo");r=add(repo,d,"--file","a","--fail=after-bundle");other=fixture("other-repo");rc=res(other,d)
        record("intent bound to original repo identity",r.returncode!=0 and rc.returncode==1 and fmt(other).read_bytes()==FS,rc.stderr.decode())
        raw=(d/"intent.bin").read_bytes();(d/"intent.bin").write_bytes(raw[:-1]+bytes([raw[-1]^1]));rc=res(repo,d)
        record("tampered durable intent rejected",rc.returncode==1 and idx(repo).read_bytes()==stage.NEUTRAL,rc.stderr.decode())
        repo=fixture("lock");d=idir("lock");proc=pause(repo,"enable",repo,label="neutral-before-publish")
        def locked(p):
            with open(p,"a+b") as f:
                try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);return False
                except BlockingIOError:return True
        held=locked(repo/".pebble/worktree.guard") and locked(repo/".pebble/write.guard");rc,out,err=unpause(proc)
        record("capability transition holds both Go-compatible guards",held and rc==0,err.decode())
        repo=fixture("capability-lock-contention")
        with open(repo/".pebble/write.guard","a+b") as ws:
            fcntl.flock(ws,fcntl.LOCK_EX|fcntl.LOCK_NB);r=c(repo,"enable",repo)
            with open(repo/".pebble/worktree.guard","a+b") as wt:fcntl.flock(wt,fcntl.LOCK_EX|fcntl.LOCK_NB)
            record("capability writer contention releases worktree lock",r.returncode==1 and fmt(repo).read_bytes()==FS and not idx(repo).exists(),r.stderr.decode())
        repo=fixture("capability-stale-marker");proc=pause(repo,"enable",repo,label="marker-before-publish");fmt(repo).write_bytes(b"pebble-format 2\n");rc,out,err=unpause(proc)
        record("capability exact marker CAS preserves external replacement",rc!=0 and fmt(repo).read_bytes()==b"pebble-format 2\n" and idx(repo).read_bytes()==stage.NEUTRAL,err.decode())
    if a.report:a.report.write_text(json.dumps(results,indent=2)+"\n")
    for r in results:print("PASS" if r["pass"] else "FAIL",r["name"],r["detail"].strip())
    print(f"{sum(r['pass'] for r in results)}/{len(results)} passed");return 0 if all(r["pass"] for r in results) else 1
if __name__=="__main__":raise SystemExit(main())
