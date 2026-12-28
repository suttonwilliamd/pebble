#!/usr/bin/env python3
"""Native-created history diff/log exact old Go bytes; disposable import merge."""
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
    p=argparse.ArgumentParser();p.add_argument("--go-pebble",required=True,type=pathlib.Path);p.add_argument("--binary",type=pathlib.Path,default=ROOT/"pebble-diff-log")
    for k,d in [("init","repo-foundation/pebble-repo"),("add","add-workflow/pebble-native-add"),("intent","commit-intent/pebble-commitintent"),("append","pack-append/pebble-packappend"),("commit","commit-writer/pebble-commitwriter"),("ref","packed-ref-writer/pebble-packedref")]:p.add_argument("--"+k,type=pathlib.Path,default=ROOT.parent/d)
    p.add_argument("--report",type=pathlib.Path);a=p.parse_args()
    go,b,init,add,intent,append,commit,ref=[getattr(a,k).resolve(strict=True) for k in ("go_pebble","binary","init","add","intent","append","commit","ref")]
    git=shutil.which("git");assert git
    results=[]
    with tempfile.TemporaryDirectory(prefix="pebble-difflog-") as tmp:
        t=pathlib.Path(tmp);home=t/"home";home.mkdir()
        env={**os.environ,"HOME":str(home),"XDG_CONFIG_HOME":str(home),"PEBBLE_AUTHOR":"Fixture","PEBBLE_EMAIL":"fixture@example.invalid","GIT_CONFIG_NOSYSTEM":"1","GIT_AUTHOR_NAME":"Git Author","GIT_AUTHOR_EMAIL":"git@example.invalid","GIT_COMMITTER_NAME":"Git Author","GIT_COMMITTER_EMAIL":"git@example.invalid"}
        def g(repo,*args):return run(go,repo,*args,env=env)
        def native(repo,*args):return run(b,repo,args[0],repo,*args[1:])
        def record(name,passed,detail=""):results.append({"name":name,"pass":bool(passed),"detail":str(detail)})
        def eq(repo,name,*args,success=True):
            before=snap(repo);native_run=native(repo,*args);after=snap(repo);go_run=g(repo,*args)
            ok=(native_run.returncode==go_run.returncode==0 and native_run.stdout==go_run.stdout and not native_run.stderr) if success else (native_run.returncode!=0 and go_run.returncode!=0 and not native_run.stdout)
            detail="" if ok else repr({"blood":(native_run.returncode,native_run.stdout[:1200],native_run.stderr[:200]),"go":(go_run.returncode,go_run.stdout[:1200],go_run.stderr[:200])})
            record(name,ok and before==after,detail)
        def stage_files(repo,label,files,deletes=()):
            d=t/("intent-"+label);d.mkdir();args=[]
            for f in files:args+=["--file",f]
            for f in deletes:args+=["--delete",f]
            must(run(add,repo,"add",repo,d,*args))
        def commit_explicit(repo,label,sec,nanos,offset,msg):
            ident=["Native Author","author@example.invalid","Native Committer","committer@example.invalid",str(sec),str(nanos),offset,msg]
            wire=must(run(intent,repo,"wire",repo,*ident));digest=hashlib.sha256(wire).digest()
            batch=t/(label+".batch");batch.write_bytes(b"PBBATCH\0"+(1).to_bytes(4,"big")+bytes([wire[4]])+digest+len(wire).to_bytes(8,"big")+wire)
            must(run(append,repo,"append",repo,batch));must(run(commit,repo,"commit",repo,*ident));return "pv2:commit:sha256:"+digest.hex()
        repo=t/"native";repo.mkdir();must(run(init,repo,"init"))
        eq(repo,"unborn default log","log")
        eq(repo,"explicit unborn HEAD log","log","HEAD",success=False)
        eq(repo,"unborn default diff","diff")
        eq(repo,"unborn staged diff","diff","--staged")
        eq(repo,"unborn explicit HEAD diff","diff","HEAD",success=False)
        (repo/".gitignore").write_text("*.ignore\n")
        (repo/"dir").mkdir();(repo/"dir/tracked").write_text("base tracked")
        (repo/"a.txt").write_bytes(b"line1\r\nno trailing newline")
        (repo/"bin").write_bytes(b"\x00\xff\x10\x20\x30")
        (repo/"run").write_bytes(b"#!/bin/sh\nexit 0\n");(repo/"run").chmod(0o751)
        (repo/"link").symlink_to("a.txt");(repo/"empty").write_bytes(b"");(repo/"gone").write_text("deleted later")
        (repo/"üñî.txt").write_text("unicode\n")
        files=[".gitignore",".pebbleignore","dir/tracked","a.txt","bin","run","link","empty","gone","üñî.txt"]
        stage_files(repo,"first",files)
        eq(repo,"initial index versus empty HEAD staged patch","diff","--staged")
        eq(repo,"initial staged literal selectors","diff","--staged","--","bin","empty","link")
        eq(repo,"initial default index/worktree diff clean","diff")
        first=commit_explicit(repo,"first",-1,123456789,"-0000","first\nmultiline")
        eq(repo,"first native log human metadata","log")
        eq(repo,"clean committed default diff","diff")
        eq(repo,"clean committed staged diff","diff","--staged")
        must(run(ref,repo,"ref",repo,"heads/side","-",first));must(run(ref,repo,"ref",repo,"tags/v1","-",first))
        (repo/"a.txt").write_bytes(b"new staged text\n");(repo/"bin").write_bytes(b"\x00\xff\x20\x20\x40\x99")
        (repo/"run").chmod(0o644);(repo/"link").unlink();(repo/"link").symlink_to("run")
        (repo/"gone").unlink();(repo/"new").write_text("staged new")
        stage_files(repo,"second",["a.txt","bin","run","link","new"],["gone"])
        (repo/"a.txt").write_bytes(b"working edit no newline")
        (repo/"bin").write_bytes(b"\x00\xff\xff\x20\x40\x99\x07\x00")
        (repo/"run").chmod(0o700);(repo/"link").unlink();(repo/"link").symlink_to("missing")
        (repo/"gone").write_text("recreated only working")
        (repo/"untracked").write_text("not in diff");(repo/"skip.ignore").write_text("ignored")
        (repo/".gitignore").write_text("*.ignore\ndir/\n");(repo/"dir/tracked").write_text("tracked now ignored")
        eq(repo,"default index vs working full text/binary/mode/link","diff")
        eq(repo,"staged HEAD vs index full text/binary/mode/link","diff","--staged")
        eq(repo,"one revision HEAD vs tracked working","diff","HEAD")
        eq(repo,"one revision explicit full ID vs tracked working","diff",first)
        eq(repo,"staged exact branch vs index","diff","--staged","heads/side")
        eq(repo,"default path selector directory","diff","--","dir")
        eq(repo,"default path selector binary and link","diff","--","bin","link")
        eq(repo,"staged root selector","diff","--staged","--",".")
        eq(repo,"recreated staged deletion excluded default","diff","--","gone",success=False)
        eq(repo,"recreated staged deletion included revision working","diff","HEAD","--","gone")
        eq(repo,"unrelated untracked excluded even explicit","diff","--","untracked",success=False)
        eq(repo,"ignored unrelated excluded even explicit","diff","--","skip.ignore",success=False)
        eq(repo,"reject more than allowed revisions","diff","HEAD","HEAD","HEAD",success=False)
        eq(repo,"reject two revisions with staged","diff","--staged","HEAD","HEAD",success=False)
        eq(repo,"reject missing path after delimiter","diff","--",success=False)
        eq(repo,"missing selected path","diff","--","no-such",success=False)
        eq(repo,"outside selected path refused","diff","--","../home",success=False)
        second=commit_explicit(repo,"second",1700000001,42,"+0530","second")
        for revision in [None,"HEAD","HEAD~1","HEAD^1","HEAD^0","HEAD~0",first,second,"side","heads/side","v1","tags/v1"]:
            eq(repo,"native ordered human log "+str(revision),"log",*([revision] if revision else []))
        eq(repo,"native immutable revision pair patch","diff","HEAD~1","HEAD")
        eq(repo,"native immutable pair reversed","diff","HEAD","HEAD~1")
        eq(repo,"explicit branch/tag pair patch","diff","v1","HEAD","--","bin","run","link","gone")
        eq(repo,"same immutable commits patch empty","diff",first,"side")
        eq(repo,"nonexistent parent rejected","log","HEAD^2",success=False)
        eq(repo,"unknown revision rejected","log","no-such",success=False)
        # Read-only diff ignores unrelated untracked special files.
        os.mkfifo(repo/"untracked_pipe");eq(repo,"untracked FIFO ignored by tracked-only diff","diff");(repo/"untracked_pipe").unlink()
        # File ancestor replacing tracked directory path.
        shutil.rmtree(repo/"dir");(repo/"dir").write_text("ancestor now file")
        eq(repo,"tracked directory transition appears deletion only","diff")
        eq(repo,"tracked directory selector blocked by leaf","diff","--","dir")
        # Explicit staged compare older commit vs current neutral index.
        eq(repo,"staged one historical revision vs neutral current","diff","--staged","side")
        # Go diff reads even when pending worktree journal; no guard creation.
        journal=repo/".pebble/worktree-journal";journal.mkdir()
        eq(repo,"pending recovery permits default tracked diff","diff")
        eq(repo,"pending recovery permits staged diff","diff","--staged")
        eq(repo,"pending recovery permits immutable diff","diff","HEAD~1","HEAD")
        eq(repo,"pending recovery permits log","log")
        journal.rmdir()
        with open(repo/".pebble/worktree.guard","a+b") as lk:
            fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB)
            eq(repo,"diff does not acquire existing live worktree guard","diff")
            eq(repo,"log does not acquire existing live worktree guard","log")
        def clone(label):r=t/label;shutil.copytree(repo,r,symlinks=True);return r
        r=clone("bad-index");(r/".pebble/index").write_bytes(b"corrupt")
        eq(r,"default diff rejects corrupt index","diff",success=False)
        eq(r,"staged diff rejects corrupt index","diff","--staged",success=False)
        eq(r,"explicit immutable diff ignores unrelated corrupt index","diff","HEAD~1","HEAD")
        eq(r,"log ignores unrelated corrupt index","log")
        r=clone("bad-pack");pack=next((r/".pebble").glob("pack-*.pack"));raw=pack.read_bytes();pack.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
        eq(r,"diff rejects corrupt pack","diff",success=False);eq(r,"log rejects corrupt pack","log",success=False)
        r=clone("tracked-fifo");(r/"a.txt").unlink();os.mkfifo(r/"a.txt");eq(r,"tracked FIFO refused","diff",success=False)
        r=clone("alias");(r/"A.TXT").write_text("alias");eq(r,"tracked alias collision refused","diff",success=False)
        # Actual Go loose history.
        loose=t/"loose";loose.mkdir();must(g(loose,"init"));(loose/"a").write_bytes(b"\x00\xff");(loose/"b").write_text("before")
        must(g(loose,"add","a","b",".pebbleignore"));must(g(loose,"commit","-m","loose fixture"));(loose/"b").write_text("after")
        eq(loose,"Go loose tracked working diff","diff");eq(loose,"Go loose human log","log")
        # Merge history: stock Git creates ordered parents; pinned Go importer
        # creates the disposable Pebble graph (not a native merge claim).
        source=t/"git-source";source.mkdir()
        def gitcmd(*args):return must(run(git,source,*args,env=env))
        def gitcommit(msg,n):
            env["GIT_AUTHOR_DATE"]=f"{1700000010+n} +0130";env["GIT_COMMITTER_DATE"]=env["GIT_AUTHOR_DATE"];gitcmd("add","-A");gitcmd("commit","-q","-m",msg)
        gitcmd("init","-q","-b","main");(source/"base").write_text("base");gitcommit("base",1)
        gitcmd("checkout","-q","-b","feature");(source/"feature").write_text("feature");gitcommit("feature",2);gitcmd("tag","feature")
        gitcmd("checkout","-q","main");(source/"main").write_text("main");gitcommit("main",3)
        env["GIT_AUTHOR_DATE"]="1700000014 +0130";env["GIT_COMMITTER_DATE"]=env["GIT_AUTHOR_DATE"];gitcmd("merge","-q","--no-ff","-m","merge feature","feature")
        imported=t/"imported";must(g(t,"git","import",source,imported));must(g(imported,"fsck"))
        for rev in [None,"HEAD","HEAD^1","HEAD^2","HEAD~1","HEAD~2","heads/feature","tags/feature"]:
            eq(imported,"merge ordered DFS log "+str(rev),"log",*([rev] if rev else []))
        eq(imported,"merge ambiguous short ref","log","feature",success=False)
        eq(imported,"merge invalid third parent","log","HEAD^3",success=False)
        eq(imported,"merge second parent revision pair patch","diff","HEAD^2","HEAD")
        eq(imported,"merge first parent vs second parent patch","diff","HEAD^1","HEAD^2")
    if a.report:a.report.write_text(json.dumps(results,indent=2)+"\n")
    for r in results:print("PASS" if r["pass"] else "FAIL",r["name"],r["detail"])
    print(f"{sum(r['pass'] for r in results)}/{len(results)} passed");return 0 if all(r["pass"] for r in results) else 1
if __name__=="__main__":raise SystemExit(main())
