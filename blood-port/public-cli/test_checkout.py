#!/usr/bin/env python3
"""Actual public native checkout/recover routing and old-Go v5 interoperation."""
import argparse, hashlib, json, os, pathlib, select, shutil, subprocess, tempfile
from test_integration import run,must,META,snap
ROOT=pathlib.Path(__file__).resolve().parent
P=pathlib.Path
OLD=b"old tracked\x00\xff\n";NEW=b"new committed\x00";DIRTY=b"dirty unrelated track";FOREIGN=b"foreign later edit";UNTRACKED=b"untracked keep"
NEUTRAL=b"pebble-index 1\nempty\n"
HELPERS=("public-cli/pebble-blood","repo-foundation/pebble-repo","add-workflow/pebble-native-add","commit-workflow/pebble-native-commit",
         "inspection/pebble-inspect","diff-log/pebble-diff-log","format/pv2-codec","packed-ref-writer/pebble-packedref",
         "single-restore/pebble-singlerestore","nested-restore/pebble-nestedrestore","guarded-checkout/pebble-guardedcheckout")
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--go",type=P,required=True);ap.add_argument("--go-helper",type=P,required=True)
    ap.add_argument("--report",type=P);a=ap.parse_args();go=a.go.resolve(strict=True);helper=a.go_helper.resolve(strict=True)
    results=[]
    with tempfile.TemporaryDirectory(prefix="pebble-public-checkout-") as td:
        t=P(td);bundle=t/"bundle";must(run("/bin/sh",t,ROOT/"install-bundle.sh",bundle));b=bundle/"pebble-blood"
        home=t/"home";home.mkdir();env={**os.environ,"HOME":str(home),"XDG_CONFIG_HOME":str(home),"PEBBLE_AUTHOR":"Old Go","PEBBLE_EMAIL":"go@example.invalid"}
        def p(repo,cmd,*args,env_override=None):return run(b,repo,cmd,*([] if cmd in ("init","--help") else [repo]),*args,env=env_override or env)
        def g(repo,*args):return run(go,repo,*args,env=env)
        def record(name,ok,detail=""):results.append({"name":name,"pass":bool(ok),"detail":str(detail)})
        def require(name,ok,detail=""):
            record(name,ok,detail)
            if not ok:raise AssertionError((name,detail))
        def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
        def meta(repo):return repo/".pebble"
        def journal(repo):return meta(repo)/"worktree-journal"
        def head(repo):return (meta(repo)/"HEAD").read_bytes()
        def index(repo):return (meta(repo)/"index").read_bytes()
        def immutable(repo):
            # Object/ref/catalog bytes AND inodes unchanged by checkout.
            return {str(f.relative_to(meta(repo))):(f.stat().st_ino,digest(f)) for f in meta(repo).rglob("*")
                    if f.is_file() and (f.parent.name in ("objects","refs") or f.name.startswith("pack-") or f.name=="format")}
        def work(repo):
            return {str(f.relative_to(repo)):(f.lstat().st_ino,f.lstat().st_mode,os.readlink(f) if f.is_symlink() else f.read_bytes())
                    for f in repo.rglob("*") if ".pebble" not in f.relative_to(repo).parts and (f.is_file() or f.is_symlink())}
        def preserved(repo,before,selected=None):
            after=work(repo)
            if selected is not None:
                before={k:v for k,v in before.items() if k!=selected};after={k:v for k,v in after.items() if k!=selected}
            return before==after
        def stage(repo,label,paths):
            d=t/("add-"+label);d.mkdir();must(p(repo,"add",d,*[x for f in paths for x in ("--file",f)]))
        def commit(repo,label):
            d=t/("commit-"+label);d.mkdir();m=META[:];m[-1]=label;must(p(repo,"commit",d,*m))
            return must(p(repo,"resolve","HEAD")).strip().decode()
        def fresh(label):
            dst=t/label;shutil.copytree(template,dst,symlinks=True);return dst
        def good(repo,objects,before,branch="old",contents=OLD,execmode=True,changed=True):
            rd=repo/"file";return (rd.read_bytes()==contents and bool(rd.stat().st_mode&0o111)==execmode
                and head(repo)==f"ref: heads/{branch}\n".encode() and index(repo)==NEUTRAL and not journal(repo).exists()
                and immutable(repo)==objects and preserved(repo,before,"file" if changed else None)
                and g(repo,"fsck").returncode==0 and b" M keep" in must(g(repo,"status")) and b"?? untracked" in must(g(repo,"status")))
        names={P(x).name for x in HELPERS}
        require("installer exact eleven matching native executables",len(names)==11 and {f.name for f in bundle.iterdir()}==names and all(digest(bundle/P(x).name)==digest(ROOT.parent/x) for x in HELPERS))
        hashes={f.name:digest(f) for f in bundle.iterdir()}
        require("installer refuses existing destination",run("/bin/sh",t,ROOT/"install-bundle.sh",bundle).returncode!=0 and hashes=={f.name:digest(f) for f in bundle.iterdir()})
        # Missing checkout helper fails installation before destination exists.
        incomplete=t/"incomplete";(incomplete/"public-cli").mkdir(parents=True)
        shutil.copy2(ROOT/"install-bundle.sh",incomplete/"public-cli/install-bundle.sh")
        for path in HELPERS[:-1]:
            dst=incomplete/path;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT.parent/path,dst)
        missingdest=t/"missingdest";badinstall=run("/bin/sh",t,incomplete/"public-cli/install-bundle.sh",missingdest)
        require("installer preflights checkout helper before mkdir",badinstall.returncode!=0 and b"guarded-checkout/pebble-guardedcheckout" in badinstall.stderr and not missingdest.exists(),badinstall.stderr)
        template=t/"template";template.mkdir();must(p(template,"init"))
        (template/"file").write_bytes(OLD);(template/"file").chmod(0o755);(template/"keep").write_bytes(b"clean tracked")
        (template/"sub").mkdir();(template/"sub/leaf").write_bytes(b"nested old")
        stage(template,"base",["file","keep","sub/leaf"]);old=commit(template,"old")
        must(p(template,"ref","heads/old","-",old))
        (template/"file").write_bytes(NEW);(template/"file").chmod(0o644);stage(template,"second",["file"]);current=commit(template,"new")
        must(p(template,"ref","heads/same","-",current));must(p(template,"ref","tags/only-tag","-",current))
        (template/"keep").write_bytes(DIRTY);(template/"untracked").write_bytes(UNTRACKED)
        require("native raw packed history preflight",not list((meta(template)/"objects").iterdir()) and head(template)==b"ref: heads/main\n" and index(template)==NEUTRAL and g(template,"fsck").returncode==0)
        r=fresh("same-tree");(r/"file").write_bytes(b"dirty selected");before=work(r);objects=immutable(r)
        rc=p(r,"checkout","same");require("same-tree checkout preserves dirty selected and unrelated/untracked inodes",rc.returncode==0 and good(r,objects,before,"same",b"dirty selected",False,False),rc.stderr)
        r=fresh("same-missing");(r/"file").unlink();before=work(r);objects=immutable(r);rc=p(r,"checkout","same")
        require("same-tree checkout preserves missing tracked leaf",rc.returncode==0 and preserved(r,before) and immutable(r)==objects and head(r)==b"ref: heads/same\n" and not (r/"file").exists(),rc.stderr)
        r=fresh("clean-replacement");before=work(r);objects=immutable(r);rc=p(r,"checkout","old")
        require("single clean regular replacement, mode, branch and dirty unrelated preserved",rc.returncode==0 and good(r,objects,before),rc.stderr)
        # Refuse a changed original varying by content/absence/type; no
        # worktree or journal mutation, committed objects/refs remain exact.
        for label,change in [
            ("dirty",lambda q:q.write_bytes(b"dirty selected")),
            ("deleted",lambda q:q.unlink()),
            ("symlink",lambda q:(q.unlink(),q.symlink_to("untracked"))),
            ("directory",lambda q:(q.unlink(),q.mkdir())),
            ("case-alias",lambda q:q.rename(q.with_name("File"))),
        ]:
            r=fresh(label);change(r/"file");before=work(r);objects=immutable(r);h=head(r);idx=index(r)
            rc=p(r,"checkout","old");require("unsafe changed leaf refused "+label,rc.returncode==1 and preserved(r,before) and immutable(r)==objects and head(r)==h and index(r)==idx and not journal(r).exists(),rc.stderr)
            if label=="directory":require("foreign directory untouched",(r/"file").is_dir())
        r=fresh("stage-different");stage(r,"staged-difference",["keep"]);before=work(r);objects=immutable(r);idx=index(r)
        rc=p(r,"checkout","same");require("substantive staged change refused even same tree",rc.returncode==1 and index(r)==idx and preserved(r,before) and immutable(r)==objects and head(r)==b"ref: heads/main\n" and not journal(r).exists(),rc.stderr)
        for branch in ("no-such","only-tag","HEAD","heads/old"):
            r=fresh("bad-branch-"+branch.replace("/","-"));before=work(r);objects=immutable(r);rc=p(r,"checkout",branch)
            require("unsupported branch selector "+branch,rc.returncode!=0 and preserved(r,before) and immutable(r)==objects and head(r)==b"ref: heads/main\n" and not journal(r).exists(),rc.stderr)
        r=fresh("extra-transition");(r/"extra").write_bytes(b"new addition");stage(r,"extra",["extra"]);commit(r,"extra")
        before=work(r);objects=immutable(r);h=head(r);rc=p(r,"checkout","same")
        require("single path deletion transition refused",rc.returncode==1 and preserved(r,before) and immutable(r)==objects and head(r)==h and not journal(r).exists(),rc.stderr)
        r=fresh("nested-transition");(r/"sub/leaf").write_bytes(b"new nested");stage(r,"nested",["sub/leaf"]);commit(r,"nested")
        before=work(r);objects=immutable(r);h=head(r);rc=p(r,"checkout","same")
        require("single changed nested leaf refused",rc.returncode==1 and preserved(r,before) and immutable(r)==objects and head(r)==h and not journal(r).exists(),rc.stderr)
        r=fresh("multi-transition");(r/"file").write_bytes(b"newer file");(r/"keep").write_bytes(b"newer keep");stage(r,"multi",["file","keep"]);commit(r,"multi")
        before=work(r);objects=immutable(r);h=head(r);rc=p(r,"checkout","same")
        after=work(r)
        require("multiple clean changed root files replaced, unrelated files untouched",rc.returncode==0 and (r/"file").read_bytes()==NEW and (r/"keep").read_bytes()==b"clean tracked" and
                {k:v for k,v in before.items() if k not in ("file","keep")}=={k:v for k,v in after.items() if k not in ("file","keep")} and
                immutable(r)==objects and head(r)==b"ref: heads/same\n" and not journal(r).exists() and g(r,"fsck").returncode==0,rc.stderr)
        # Native -> native exact recovery. Incorrect v4 routes must not
        # consume or modify the checkout journal (even in matching context).
        r=fresh("native-recovery");before=work(r);objects=immutable(r);rc=p(r,"checkout","old","--fail=journal-published")
        require("public uncertainty propagated",rc.returncode==3 and journal(r).exists(),rc.stderr)
        intent=(journal(r)/"intent.json").read_bytes();j=json.loads(intent)
        require("exact v5 checkout journal",j["Version"]==5 and j["Intent"]["Kind"]=="checkout" and (journal(r)/"before-000000").read_bytes()==NEW)
        for wrong in ("recover-root","recover-nested","recover"):
            rc=p(r,wrong)
            require("wrong public recovery refuses v5 "+wrong,rc.returncode!=0 and (journal(r)/"intent.json").read_bytes()==intent and preserved(r,before) and immutable(r)==objects,rc.stderr)
        rc=p(r,"recover-checkout");require("public recover-checkout exact result",rc.returncode==0 and good(r,objects,before),rc.stderr)
        # Existing v4 root restore path still routes correctly after the
        # checkout addition; explicit checkout recovery refuses that journal.
        r=fresh("restore-v4");before=work(r);objects=immutable(r);rc=p(r,"restore","HEAD~1","file","--fail=journal-published")
        require("old root v4 journal still published",rc.returncode==3 and journal(r).exists(),rc.stderr)
        intent=(journal(r)/"intent.json").read_bytes();require("root restore exact v4",json.loads(intent)["Version"]==4)
        rc=p(r,"recover-checkout");require("checkout recovery refuses v4",rc.returncode!=0 and (journal(r)/"intent.json").read_bytes()==intent and preserved(r,before) and immutable(r)==objects,rc.stderr)
        rc=p(r,"recover-root");require("old root recovery still succeeds",rc.returncode==0 and head(r)==b"ref: heads/main\n" and (r/"file").read_bytes()==OLD and preserved(r,before,"file") and immutable(r)==objects and not journal(r).exists(),rc.stderr)
        for seam in ("journal-published","install-published"):
            r=fresh("old-go-recover-"+seam);before=work(r);objects=immutable(r);rc=p(r,"checkout","old","--fail="+seam)
            require("native journal for old Go "+seam,rc.returncode==3 and journal(r).exists(),rc.stderr)
            rc=g(r,"recover");require("original Go recovers native public v5 "+seam,rc.returncode==0 and good(r,objects,before),rc.stderr)
            r=fresh("go-journal-"+seam);before=work(r);objects=immutable(r)
            helperenv={**env,"PEBBLE_TEST_WORKTREE_ROOT":str(r),"PEBBLE_TEST_WORKTREE_BRANCH":"old","PEBBLE_TEST_WORKTREE_STAGE":seam}
            rc=run(helper,r,"-test.run=^TestWorktreeProcessHelper$","-test.v",env=helperenv)
            require("actual original Go creates v5 "+seam,rc.returncode==73 and journal(r).exists(),(rc.stdout,rc.stderr))
            rc=p(r,"recover-checkout");require("public native recovers old Go v5 "+seam,rc.returncode==0 and good(r,objects,before),rc.stderr)
        r=fresh("foreign-edit");before=work(r);objects=immutable(r);rc=p(r,"checkout","old","--fail=journal-published")
        require("foreign-edit recovery fixture journal durable",rc.returncode==3 and journal(r).exists(),rc.stderr)
        (r/"file").write_bytes(FOREIGN);intent=(journal(r)/"intent.json").read_bytes();backup=(journal(r)/"before-000000").read_bytes()
        rc=p(r,"recover-checkout")
        require("foreign later file preserved, original preimage and journal retained",rc.returncode==3 and (r/"file").read_bytes()==FOREIGN and intent==(journal(r)/"intent.json").read_bytes() and backup==NEW and backup==(journal(r)/"before-000000").read_bytes() and preserved(r,before,"file") and immutable(r)==objects,rc.stderr)
        r=fresh("killed");before=work(r);objects=immutable(r)
        child=subprocess.Popen([b,"checkout",r,"old","--pause=journal-published"],cwd=r,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            assert select.select([child.stdout],[],[],20)[0];assert b"PAUSED journal-published" in child.stdout.readline()
            child.kill();child.communicate(timeout=5)
            require("exec-routed SIGKILL preserves durable checkout journal",child.returncode==-9 and journal(r).exists())
            rc=p(r,"recover-checkout");require("public recovery after checkout SIGKILL",rc.returncode==0 and good(r,objects,before),rc.stderr)
        finally:
            if child.poll() is None:child.kill();child.communicate()
        # Checkout must never look up a helper on PATH or fall back to Go.
        fakes=t/"fake-path";fakes.mkdir();marker=t/"used-fallback"
        fake=fakes/"pebble-guardedcheckout";fake.write_text("#!/bin/sh\ntouch '"+str(marker)+"'\nexit 99\n");fake.chmod(0o755)
        fake_go=fakes/"pebble";shutil.copy2(fake,fake_go)
        env2={**env,"PATH":str(fakes)}
        r=fresh("path-injection");before=work(r);objects=immutable(r);rc=p(r,"checkout","same",env_override=env2)
        require("checkout uses matching native installed helper, not PATH",rc.returncode==0 and good(r,objects,before,"same",NEW,False,False) and not marker.exists(),rc.stderr)
        missing=t/"missing-checkout-bundle";missing.mkdir();shutil.copy2(b,missing/b.name);r=fresh("missing-helper");before=work(r);objects=immutable(r)
        rc=run(missing/b.name,r,"checkout",r,"old",env=env2)
        require("missing checkout helper exit127 without any fallback",rc.returncode==127 and preserved(r,before) and immutable(r)==objects and head(r)==b"ref: heads/main\n" and not marker.exists(),rc.stderr)
        rc=p(r,"--help");require("help advertises exact guarded checkout and recovery",rc.returncode==0 and b"recover-checkout" in rc.stderr and b"up to 32 clean root regular replacements" in rc.stderr)
    n=sum(x["pass"] for x in results);report={"passed":n,"total":len(results),"results":results}
    if a.report:a.report.write_text(json.dumps(report,indent=2)+"\n")
    print(f"{n}/{len(results)} public native checkout checks");assert n==len(results)
if __name__=="__main__":main()
