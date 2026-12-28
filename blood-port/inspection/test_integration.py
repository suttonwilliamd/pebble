#!/usr/bin/env python3
"""Read-only Go parity against actual native-created packed histories and loose Go fixtures."""
import argparse,fcntl,hashlib,json,os,pathlib,shutil,subprocess,tempfile
ROOT=pathlib.Path(__file__).resolve().parent
def run(bin,repo,*args,env=None):return subprocess.run([str(bin),*map(str,args)],cwd=repo,env=env,capture_output=True,timeout=90)
def must(r):
    if r.returncode:raise AssertionError((r.args,r.returncode,r.stdout,r.stderr))
    return r.stdout
def snap(repo):
    out={}
    for p in repo.rglob("*"):
        key=str(p.relative_to(repo))
        if p.is_symlink():out[key]=("link",os.readlink(p))
        elif p.is_file():out[key]=(p.stat().st_mode,p.stat().st_ino,hashlib.sha256(p.read_bytes()).hexdigest())
        elif p.is_dir():out[key]=("dir",p.stat().st_mode)
        else:out[key]=("special",p.lstat().st_mode)
    return out
def main():
    p=argparse.ArgumentParser();p.add_argument("--go-pebble",required=True,type=pathlib.Path);p.add_argument("--binary",type=pathlib.Path,default=ROOT/"pebble-inspect")
    for k,d in [("init","repo-foundation/pebble-repo"),("add","add-workflow/pebble-native-add"),("intent","commit-intent/pebble-commitintent"),("append","pack-append/pebble-packappend"),("commit","commit-writer/pebble-commitwriter"),("ref","packed-ref-writer/pebble-packedref")]:p.add_argument("--"+k,type=pathlib.Path,default=ROOT.parent/d)
    p.add_argument("--report",type=pathlib.Path);a=p.parse_args();go,b,init,add,intent,append,commit,ref=[getattr(a,k).resolve(strict=True) for k in ("go_pebble","binary","init","add","intent","append","commit","ref")];results=[]
    with tempfile.TemporaryDirectory(prefix="pebble-inspection-") as tmp:
        t=pathlib.Path(tmp);home=t/"home";home.mkdir();env={**os.environ,"HOME":str(home),"XDG_CONFIG_HOME":str(home),"PEBBLE_AUTHOR":"Fixture","PEBBLE_EMAIL":"fixture@example.invalid"}
        def g(repo,*args):return run(go,repo,*args,env=env)
        def native(repo,*args):return run(b,repo,args[0],repo,*args[1:])
        def record(name,passed,detail=""):results.append({"name":name,"pass":bool(passed),"detail":str(detail)})
        def eq(repo,name,*args,expect_success=True):
            before=snap(repo);rc=native(repo,*args);after=snap(repo);old=g(repo,*args)
            ok=(rc.returncode==old.returncode==0 and rc.stdout==old.stdout and not rc.stderr) if expect_success else (rc.returncode!=0 and old.returncode!=0 and not rc.stdout)
            detail="" if ok else repr({"native":(rc.returncode,rc.stdout[:1000],rc.stderr[:150]),"go":(old.returncode,old.stdout[:1000],old.stderr[:150])})
            record(name,ok and before==after,detail)
        def all_status(repo,name):
            for flag in ("","--staged","--unstaged"):eq(repo,name+" "+(flag or "all"),"status",*([flag] if flag else []))
        def stage_files(repo,label,files,deletes=()):
            d=t/("intent-"+label);d.mkdir();args=[]
            for f in files:args+=["--file",f]
            for f in deletes:args+=["--delete",f]
            must(run(add,repo,"add",repo,d,*args))
        def commit_explicit(repo,label,sec,nanos,offset,msg):
            ident=["A. Author","a@example.invalid","C. Committer","c@example.invalid",str(sec),str(nanos),offset,msg]
            wire=must(run(intent,repo,"wire",repo,*ident));digest=hashlib.sha256(wire).digest()
            batch=t/(label+".batch");batch.write_bytes(b"PBBATCH\0"+(1).to_bytes(4,"big")+bytes([wire[4]])+digest+len(wire).to_bytes(8,"big")+wire)
            must(run(append,repo,"append",repo,batch));must(run(commit,repo,"commit",repo,*ident));return "pv2:commit:sha256:"+digest.hex()
        repo=t/"native";repo.mkdir();must(run(init,repo,"init"))
        before=snap(repo);r=native(repo,"status");record("unborn native status creates no worktree guard",r.returncode==0 and before==snap(repo))
        eq(repo,"unborn show file failure","show","HEAD","--","x",expect_success=False)
        (repo/".gitignore").write_bytes(b"\xef\xbb\xbf*.tmp\r\n!keep.tmp\r\nblocked/\n!blocked/keep\n/anchored\nlogs/**\npattern[0-9].x\nclass[[:digit:]].dat\nescaped\\ space\ntrail\\ \n")
        (repo/".pebbleignore").write_text(".pebble/\n.git/\n*.log\n!keep.log\n")
        (repo/"dir").mkdir();(repo/"dir/.gitignore").write_text("*.local\n!keep.local\n/only-here\n**/ignoreme\n")
        (repo/"dir/tracked").write_text("tracked before ignore")
        (repo/"a.txt").write_bytes(b"line1\r\nlast line")
        (repo/"bin.dat").write_bytes(b"\xff\0\x01\x02\x00\x05")
        (repo/"run").write_bytes(b"#!/bin/sh\ntrue\n");(repo/"run").chmod(0o755)
        (repo/"link").symlink_to("a.txt");(repo/"dangling").symlink_to("missing")
        (repo/"üñî.txt").write_text("unicode\n");(repo/"empty").write_bytes(b"");(repo/"gone").write_text("later gone")
        first_files=[".gitignore",".pebbleignore","dir/.gitignore","dir/tracked","a.txt","bin.dat","run","link","dangling","üñî.txt","empty","gone"]
        stage_files(repo,"first",first_files);all_status(repo,"native staged initial")
        first=commit_explicit(repo,"first",1700000000,123400000,"+0530","initial\nmultiline")
        all_status(repo,"native clean first commit")
        for path in ["a.txt","bin.dat","run","link","dangling","üñî.txt","empty"]:eq(repo,"literal native HEAD "+path,"show","--",path)
        eq(repo,"native first commit header and full patch","show")
        # Ordinary native refs created without Go mutation.
        must(run(ref,repo,"ref",repo,"heads/side","-",first));must(run(ref,repo,"ref",repo,"tags/v1","-",first))
        (repo/"a.txt").write_bytes(b"line1\nnew last\n");(repo/"bin.dat").write_bytes(b"\xff\0\x09\x02\x08\x05\xff")
        (repo/"run").chmod(0o644);(repo/"link").unlink();(repo/"link").symlink_to("run")
        (repo/"gone").unlink();(repo/"new.txt").write_text("new\n")
        stage_files(repo,"second",["a.txt","bin.dat","run","link","new.txt"],["gone"])
        # Recreate a staged deletion, modify a staged change, untracked paths.
        (repo/"gone").write_text("untracked recreation");(repo/"a.txt").write_bytes(b"unstaged after stage")
        (repo/"ignored.tmp").write_text("ignored");(repo/"keep.tmp").write_text("untracked")
        (repo/"blocked").mkdir();(repo/"blocked/keep").write_text("excluded ancestor")
        (repo/"logs").mkdir();(repo/"logs/a").write_text("ignored globstar")
        (repo/"anchored").write_text("ignored");(repo/"dir/anchored").write_text("untracked")
        (repo/"dir/ignore.local").write_text("ignored");(repo/"dir/keep.local").write_text("negated untracked")
        (repo/"dir/only-here").write_text("ignored");(repo/"dir/deep").mkdir();(repo/"dir/deep/ignoreme").write_text("globstar ignored");(repo/"dir/deep/only-here").write_text("untracked")
        (repo/"pattern7.x").write_text("ignored");(repo/"class9.dat").write_text("ignored")
        (repo/"escaped space").write_text("ignored");(repo/"trail ").write_text("ignored nonportable leaf")
        (repo/"skip.log").write_text("ignored");(repo/"keep.log").write_text("untracked")
        (repo/"dir/.gitignore").write_text("*.local\n!keep.local\n/only-here\n**/ignoreme\ntracked\n")
        (repo/"dir/tracked").write_text("tracked now ignored but modified")
        all_status(repo,"complex XY/ignore status")
        second=commit_explicit(repo,"second",1700000001,42,"-0700","second")
        for revision in ["HEAD","HEAD~1","HEAD^1",first,second,"side","heads/side","v1","tags/v1"]:
            eq(repo,"revision binary "+revision,"show",revision,"--","bin.dat")
        eq(repo,"native second commit exact full patch","show","HEAD")
        eq(repo,"native historical first patch","show","side")
        eq(repo,"absent path rejection","show","HEAD","--","gone",expect_success=False)
        eq(repo,"invalid revision rejection","show","not-a-ref","--","a.txt",expect_success=False)
        # The initial tracked dir leaf becomes blocked by a file ancestor.
        shutil.rmtree(repo/"dir");(repo/"dir").write_text("directory replaced")
        all_status(repo,"file/directory transition")
        # No follow of untrusted link target: status reports link path only.
        (repo/"outside").symlink_to("/etc/passwd");all_status(repo,"literal untracked external link")
        # Negative cases on isolated copies.
        def clone(label):r=t/label;shutil.copytree(repo,r,symlinks=True);return r
        for label,mutate in [
            ("case-alias",lambda r:(r/"A.TXT").write_text("alias")),
            ("fifo",lambda r:os.mkfifo(r/"pipe")),
            ("ignore-symlink",lambda r:((r/".gitignore").unlink(),(r/".gitignore").symlink_to("a.txt"))),
            ("recovery",lambda r:(r/".pebble/worktree-journal").mkdir()),
        ]:
            r=clone(label);mutate(r);eq(r,"status rejects "+label,"status",expect_success=False)
            if label=="recovery":eq(r,"literal show remains read-only during pending recovery","show","HEAD","--","bin.dat")
        r=clone("corrupt-pack");path=next((r/".pebble").glob("pack-*.pack"));raw=path.read_bytes();path.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
        eq(r,"show rejects corrupt packed data","show","HEAD","--","bin.dat",expect_success=False)
        eq(r,"status rejects corrupt packed data","status",expect_success=False)
        r=clone("locked")
        with open(r/".pebble/worktree.guard","a+b") as guard:
            fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB);eq(r,"status honors existing worktree guard without mutation","status",expect_success=False)
        r=t/"loose";r.mkdir();must(g(r,"init"));(r/"a").write_bytes(b"\x00\xff");(r/"b").write_text("text")
        must(g(r,"add","a","b",".pebbleignore"));must(g(r,"commit","-m","loose oracle"));all_status(r,"actual Go loose repository clean");eq(r,"actual Go loose binary","show","--","a");eq(r,"actual Go loose commit patch","show")
        must(g(repo,"fsck"))
    if a.report:a.report.write_text(json.dumps(results,indent=2)+"\n")
    for r in results:print("PASS" if r["pass"] else "FAIL",r["name"],r["detail"])
    print(f"{sum(r['pass'] for r in results)}/{len(results)} passed");return 0 if all(r["pass"] for r in results) else 1
if __name__=="__main__":raise SystemExit(main())
