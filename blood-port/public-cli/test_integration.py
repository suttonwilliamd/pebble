#!/usr/bin/env python3
"""Native public bundle, exact durable commit replays, pinned Go oracle."""
import argparse, hashlib, json, os, pathlib, shutil, subprocess, tempfile, time, signal
ROOT=pathlib.Path(__file__).resolve().parent
META=["Alice","alice@example.invalid","Bob","bob@example.invalid","-1","123456789","-0000","message; literal $(echo not-a-shell)"]
def run(exe,cwd,*args,env=None):
    return subprocess.run([str(exe),*map(str,args)],cwd=cwd,capture_output=True,timeout=90,env=env)
def must(r):
    if r.returncode: raise AssertionError((r.args,r.returncode,r.stdout,r.stderr))
    return r.stdout
def snap(repo):
    return {str(p.relative_to(repo)):(p.lstat().st_ino,p.read_bytes() if p.is_file() and not p.is_symlink() else os.readlink(p) if p.is_symlink() else b"") for p in repo.rglob("*")}
def main():
    a=argparse.ArgumentParser();a.add_argument("--go",required=True,type=pathlib.Path);a.add_argument("--report",type=pathlib.Path);opts=a.parse_args()
    go=opts.go.resolve(strict=True); results=[]
    with tempfile.TemporaryDirectory(prefix="pebble-public-") as temp:
        t=pathlib.Path(temp);bundle=t/"bin";must(run("/bin/sh",t,ROOT/"install-bundle.sh",bundle)); b=bundle/"pebble-blood"
        home=t/"home";home.mkdir();env={**os.environ,"HOME":str(home),"XDG_CONFIG_HOME":str(home),"PEBBLE_AUTHOR":"Old Go","PEBBLE_EMAIL":"go@example.invalid"}
        def g(repo,*args):return run(go,repo,*args,env=env)
        def p(repo,cmd,*args):return run(b,repo,cmd,*([] if cmd in ("init","discover","--help") else [repo]),*args,env=env)
        def check(name,ok,detail=""):results.append({"name":name,"pass":bool(ok),"detail":str(detail)})
        def fresh(name):
            repo=t/name;repo.mkdir();must(p(repo,"init"));return repo
        def intent(name):d=t/name;d.mkdir();return d
        def stage(repo,label,files):d=intent(label);return must(p(repo,"add",d,*[a for f in files for a in ("--file",f)]))
        def commit(repo,d,*flags,meta=META):return p(repo,"commit",d,*meta,*flags)
        def equal(repo,name,*args):
            before=snap(repo);n=p(repo,*args);after=snap(repo);o=g(repo,*args)
            check(name,n.returncode==o.returncode==0 and n.stdout==o.stdout and before==after,(n.returncode,n.stdout[:300],n.stderr[:100],o.returncode,o.stdout[:300],o.stderr[:100]))
        repo=fresh("native");(repo/"a").write_bytes(b"A\n");(repo/"binary").write_bytes(b"\x00\xff\x80");(repo/"sub").mkdir();(repo/"sub/b").write_bytes(b"nested A\n")
        (repo/"run").write_text("#!/bin/sh\n");(repo/"run").chmod(0o755);(repo/"link").symlink_to("a")
        stage(repo,"stage1",["a","binary","sub/b","run","link"])
        (repo/"a").write_bytes(b"B\n")
        equal(repo,"staged status","status","--staged");equal(repo,"working status","status");equal(repo,"working diff","diff");equal(repo,"staged diff","diff","--staged")
        d1=intent("commit1")
        raw=must(run(ROOT.parent/"commit-intent/pebble-commitintent",repo,"wire",repo,*META))
        expected="pv2:commit:sha256:"+hashlib.sha256(raw).hexdigest()
        o=must(commit(repo,d1));first=must(p(repo,"resolve","HEAD")).strip().decode()
        check("exact precomputed canonical intent ID",first==expected)
        check("native stage A/work B commits only A",must(g(repo,"show","HEAD","--","a"))==b"A\n" and (repo/"a").read_bytes()==b"B\n")
        check("binary stdout survives native exec",must(p(repo,"show","HEAD","--","binary"))==b"\x00\xff\x80")
        equal(repo,"log exact Unicode-safe metadata","log");equal(repo,"show commit exact","show","HEAD");equal(repo,"status after commit","status")
        check("completed exact intent retry no duplicate",b"already-complete" in must(p(repo,"resume-commit",d1)) and must(p(repo,"history")).splitlines()==[first.encode()])
        check("existing external commit intent cannot overwrite",commit(repo,d1).returncode!=0)
        must(p(repo,"ref","heads/side","-",first));must(p(repo,"ref","tags/v1","-",first))
        check("read refs, HEAD, history, resolve",first.encode() in must(p(repo,"list-refs")) and first.encode() in must(p(repo,"head")) and must(p(repo,"resolve","v1")).strip()==first.encode() and must(p(repo,"verify-graph",first)).startswith(b"ok"))
        (repo/"sub/b").write_bytes(b"nested B\n");stage(repo,"stage2",["a","sub/b"]);(repo/"a").write_bytes(b"C\n");d2=intent("commit2")
        meta=META[:];meta[-1]="second";must(commit(repo,d2,meta=meta));second=must(p(repo,"resolve","HEAD")).strip().decode()
        check("second commit and exact parent history",second!=first and must(p(repo,"history")).splitlines()==[second.encode(),first.encode()] and must(g(repo,"show","HEAD","--","a"))==b"B\n")
        check("old intent cannot silently recommit after subsequent history",p(repo,"resume-commit",d1).returncode!=0)
        equal(repo,"revision pair diff","diff","HEAD~1","HEAD");equal(repo,"old parent log","log","HEAD~1")
        check("Go fsck native history",g(repo,"fsck").returncode==0)
        must(p(repo,"restore","HEAD~1","a"));check("root-leaf restore routed",(repo/"a").read_bytes()==b"A\n")
        must(p(repo,"restore","HEAD~1","sub/b"));check("anchored nested restore routed",(repo/"sub/b").read_bytes()==b"nested A\n")
        check("Go fsck after native restore",g(repo,"fsck").returncode==0)
        check("unsupported checkout explicit, no mutation",p(repo,"checkout","HEAD").returncode==2)
        bad=run(b,repo,"restore",repo,"HEAD");check("incomplete restore usage fails",bad.returncode!=0)
        spoof=t/"spoof";spoof.mkdir();(spoof/"pebble-inspect").write_text("#!/bin/sh\nexit 98\n");(spoof/"pebble-inspect").chmod(0o755)
        pathenv={**env,"PATH":str(spoof)}
        check("no PATH injection",run(b,repo,"status",repo,env=pathenv).returncode==0)
        missing=t/"missing";missing.mkdir();shutil.copy2(b,missing/b.name)
        check("missing matching helper fails explicitly",run(missing/b.name,repo,"status",repo).returncode==127)
        # Each fault case independently native init/add and resume saved intent.
        for i,flag in enumerate(("--fail=after-bundle","--fail=before-pack","--pack-fail=pack-visible","--fail=after-pack","--commit-fail=prepare-durable","--commit-fail=ref-visible","--commit-fail=cleanup-visible","--commit-fail=release")):
            r=fresh(f"fault{i}");(r/"a").write_bytes(b"staged");stage(r,f"faultstg{i}",["a"]);(r/"a").write_bytes(b"working")
            d=intent(f"faultintent{i}");rc=commit(r,d,flag);wire=(d/"commit-intent.bin").read_bytes()
            resumed=p(r,"resume-commit",d)
            check("exact retry "+flag,rc.returncode in (1,3) and resumed.returncode==0 and wire==(d/"commit-intent.bin").read_bytes() and must(g(r,"show","HEAD","--","a"))==b"staged" and (r/"a").read_bytes()==b"working" and g(r,"fsck").returncode==0,(rc.stderr,resumed.stderr))
        for i,point in enumerate(("after-bundle","after-pack")):
            r=fresh(f"kill{i}");(r/"a").write_bytes(b"staged");stage(r,f"killstg{i}",["a"]);d=intent(f"killintent{i}")
            child=subprocess.Popen([str(b),"commit",str(r),str(d),*META,"--pause="+point],cwd=r,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            try:
                import select
                deadline=time.monotonic()+15;found=False
                while time.monotonic()<deadline:
                    if select.select([child.stdout],[],[],.2)[0]:
                        line=child.stdout.readline()
                        if point.encode() in line:found=True;break
                    if child.poll() is not None:break
                assert found,(point,child.poll())
                child.kill();child.communicate(timeout=5)
            finally:
                if child.poll() is None:child.kill();child.communicate()
            check("SIGKILL exact resume "+point,p(r,"resume-commit",d).returncode==0 and g(r,"fsck").returncode==0)
        r=fresh("stale");(r/"a").write_bytes(b"old");stage(r,"stale1",["a"]);d=intent("stalecommit");rc=commit(r,d,"--fail=after-pack")
        (r/"a").write_bytes(b"new");stage(r,"stale2",["a"]);before=(r/".pebble/index").read_bytes()
        check("stale exact intent cannot commit changed stage",rc.returncode!=0 and p(r,"resume-commit",d).returncode!=0 and before==(r/".pebble/index").read_bytes() and p(r,"resolve","HEAD").returncode!=0)
        check("bound intent refuses another repository",p(repo,"resume-commit",d).returncode!=0)
        wire=(d/"commit-intent.bin").read_bytes();(d/"commit-intent.bin").write_bytes(wire[:-1]+bytes([wire[-1]^1]))
        check("tampered exact intent refused",p(r,"resume-commit",d).returncode!=0 and before==(r/".pebble/index").read_bytes())
        inner=r/"unsafe";inner.mkdir();check("intent inside worktree refused",commit(r,inner).returncode!=0 and not (inner/"commit-intent.bin").exists())
        sy=t/"symintent";sy.symlink_to(d,target_is_directory=True);check("symlink intent refused",p(r,"resume-commit",sy).returncode!=0)
        check("invalid fault flag before mutation",commit(r,intent("invalidflag"),"--fail=bogus").returncode!=0)
        check("stale fork retains valid Go store",g(r,"fsck").returncode==0)
        # Actually race a new stage while the old process has completed pack
        # append but has not acquired the commit writer guards.
        race=fresh("race");(race/"a").write_bytes(b"old");stage(race,"race-stage1",["a"]);d=intent("race-commit")
        child=subprocess.Popen([str(b),"commit",str(race),str(d),*META,"--pause=after-pack"],cwd=race,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            import select
            assert select.select([child.stdout],[],[],10)[0]
            assert b"PAUSED after-pack" in child.stdout.readline()
            (race/"a").write_bytes(b"new");stage(race,"race-stage2",["a"]);new_index=(race/".pebble/index").read_bytes()
            out,err=child.communicate(input=b"x",timeout=15)
            check("live competing stage after old pack refuses under guarded exact-plan CAS",child.returncode!=0 and p(race,"resume-commit",d).returncode!=0 and new_index==(race/".pebble/index").read_bytes() and g(race,"fsck").returncode==0,(out,err))
        finally:
            if child.poll() is None:child.kill();child.communicate()
        bad=run(b,repo,"status",os.fsdecode(b"bad-\xff"))
        check("non-UTF8 argument explicitly refused",bad.returncode==2)

    n=sum(x["pass"] for x in results)
    report={"passed":n,"total":len(results),"results":results}
    if opts.report:opts.report.write_text(json.dumps(report,indent=2)+"\n")
    print(f"{n}/{len(results)} native public CLI checks")
    for x in results:
        if not x["pass"]:print(x)
    assert n==len(results)
if __name__=="__main__":main()
