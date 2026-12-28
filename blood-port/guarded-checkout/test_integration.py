#!/usr/bin/env python3
"""Synthetic actual guarded checkout, exact Go v5 journals and reverse retry."""
import argparse,pathlib,subprocess,tempfile,hashlib,os,stat,sys,shutil,json,fcntl,struct
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent/"durability"))
from test_integration import run,await_paused,txt,id_of,link,leaf
OLD=b"old tracked\0\xff\n";NEW=b"new committed\0";DIRTY=b"dirty working unchanged path";UNTRACKED=b"untracked"
NEUTRAL=b"pebble-index 1\nempty\n"
def check(rc,code=0,desc=""):
    assert rc.returncode==code,(desc,rc.returncode,rc.stdout,rc.stderr)
def main():
    p=argparse.ArgumentParser()
    for k in ("blood","go","helper","oracle","pack"):p.add_argument("--"+k,type=pathlib.Path,required=True)
    a=p.parse_args();blood,go,helper,oracle,pack=[getattr(a,k).resolve() for k in ("blood","go","helper","oracle","pack")]
    env={**os.environ,"PEBBLE_AUTHOR":"Synthetic","PEBBLE_EMAIL":"fixture@example.invalid"}
    count=0
    with tempfile.TemporaryDirectory(prefix="pebble-guardedcheckout-") as t:
        base=pathlib.Path(t);r0=base/"template";r0.mkdir()
        check(run(go,"init",cwd=r0));check(run(go,"enable-filesystem",cwd=r0))
        (r0/"file").write_bytes(OLD);(r0/"file").chmod(0o755);(r0/"keep").write_bytes(b"keep")
        check(run(go,"add",".",cwd=r0));check(subprocess.run([go,"commit","-m","old"],cwd=r0,env=env,capture_output=True))
        check(run(go,"branch","old",cwd=r0))
        (r0/"file").write_bytes(NEW);(r0/"file").chmod(0o644)
        check(run(go,"add","file",cwd=r0));check(subprocess.run([go,"commit","-m","new"],cwd=r0,env=env,capture_output=True))
        check(run(go,"branch","same",cwd=r0))
        def meta(r):return r/".pebble"
        def journal(r):return meta(r)/"worktree-journal"
        def ref_file(r,name):return meta(r)/"refs"/(hashlib.sha256(name.encode()).hexdigest()+".ref")
        def raw_id(r,name):return ref_file(r,name).read_bytes()[-33:]
        def typed(raw):return f"pv2:{['','chunk','manifest-page','manifest','tree','commit','tag'][raw[0]]}:sha256:{raw[1:].hex()}"
        def obj(r,raw):return (meta(r)/"objects"/f"{raw[0]:02x}-{raw[1:].hex()}.obj").read_bytes()
        current=raw_id(r0,"heads/main");old=raw_id(r0,"heads/old")
        tree=obj(r0,current)[13:46]
        # Different immutable commit, same canonical tree, created by real Go.
        fixed=["A","a@example.invalid","C","c@example.invalid","1","2","+0000","same tree distinct commit"]
        rc=run(oracle,r0,typed(tree),typed(current),*fixed);check(rc);same_wire=rc.stdout
        ref_file(r0,"heads/same-other").write_bytes(txt("heads/same-other")+link(same_wire))
        (r0/"keep").write_bytes(DIRTY);(r0/"untracked").write_bytes(UNTRACKED)
        def fresh(label):
            nonlocal count
            count+=1;r=base/f"{count:02d}-{label}";shutil.copytree(r0,r,symlinks=True);return r
        def snapshot(r):
            return {p.relative_to(meta(r)).as_posix():p.read_bytes() for p in meta(r).rglob("*") if p.is_file() and not p.is_symlink() and not p.relative_to(meta(r)).as_posix().startswith("worktree-") and not p.name.endswith(".guard") and p.name not in ("HEAD","index")}
        def switch(r,branch,*flags):return run(blood,"checkout",r,branch,*flags)
        def recover(r,*flags):return run(blood,"recover",r,*flags)
        def good(r,before,branch="old",expected=OLD,mode=True):
            assert (r/"file").read_bytes()==expected and bool((r/"file").stat().st_mode&0o111)==mode
            assert (r/"keep").read_bytes()==DIRTY and (r/"untracked").read_bytes()==UNTRACKED
            assert (meta(r)/"HEAD").read_bytes()==f"ref: heads/{branch}\n".encode()
            assert (meta(r)/"index").read_bytes()==NEUTRAL and not journal(r).exists()
            assert snapshot(r)==before
            check(run(go,"fsck",cwd=r));rc=run(go,"status",cwd=r);check(rc)
            assert b" M keep" in rc.stdout and b"?? untracked" in rc.stdout,rc.stdout
        # Same-tree switching retains even a dirty file which would have been
        # overwritten in a changed-tree checkout, including missing leaves.
        for branch in ["same","same-other"]:
            r=fresh("same-tree-"+branch);(r/"file").write_bytes(b"dirty selected");before=snapshot(r)
            inode=(r/"file").stat().st_ino;check(switch(r,branch));good(r,before,branch,b"dirty selected",False)
            assert (r/"file").stat().st_ino==inode
        r=fresh("same-tree-missing");(r/"file").unlink();check(switch(r,"same"));assert not (r/"file").exists()
        r=fresh("same-tree-equal-stage")
        check(run(go,"add","file",cwd=r))
        assert (meta(r)/"index").read_bytes()!=NEUTRAL
        (r/"file").write_bytes(b"after-stage-dirty")
        before=snapshot(r);check(switch(r,"same"));good(r,before,"same",b"after-stage-dirty",False)
        r=fresh("same-tree-consumed-stage")
        raw=b"pebble-index 1\n"+txt("heads/main")+old+tree+current
        (meta(r)/"index").write_bytes(raw+hashlib.sha256(raw).digest())
        check(run(go,"status",cwd=r));before=snapshot(r)
        check(switch(r,"same"));good(r,before,"same",NEW,False)
        r=fresh("same-tree-staged-difference");(r/"file").write_bytes(b"staged different");check(run(go,"add","file",cwd=r))
        idx=(meta(r)/"index").read_bytes();check(switch(r,"same"),1);assert (meta(r)/"index").read_bytes()==idx and not journal(r).exists()
        # Clean-index durable CAS seams: already equal staged tree may be
        # consumed as neutral, but no HEAD/worktree change before journal.
        for stage,visible in [("index-before",False),("index-visible",True)]:
            r=fresh("index-fault-"+stage);check(run(go,"add","file",cwd=r))
            before_index=(meta(r)/"index").read_bytes();assert before_index!=NEUTRAL
            check(switch(r,"same",f"--fail={stage}"),3 if visible else 1)
            assert (meta(r)/"HEAD").read_bytes()==b"ref: heads/main\n" and not journal(r).exists()
            assert (meta(r)/"index").read_bytes()==(NEUTRAL if visible else before_index)
            assert (r/"file").read_bytes()==NEW
            before=snapshot(r);check(switch(r,"same"));good(r,before,"same",NEW,False)
        # One clean tracked regular replacement, unrelated edits untouched.
        r=fresh("replacement");before=snapshot(r);check(switch(r,"old"));good(r,before)
        r=fresh("tracked-dirty");(r/"file").write_bytes(b"dirty");check(switch(r,"old"),1);assert (r/"file").read_bytes()==b"dirty" and not journal(r).exists()
        r=fresh("tracked-deleted");(r/"file").unlink();check(switch(r,"old"),1);assert not (r/"file").exists()
        r=fresh("changed-symlink");(r/"file").unlink();(r/"file").symlink_to("untracked");check(switch(r,"old"),1)
        r=fresh("changed-directory");(r/"file").unlink();(r/"file").mkdir();check(switch(r,"old"),1)
        r=fresh("alias");(r/"file").rename(r/"File");check(switch(r,"old"),1)
        r=fresh("missing-branch");check(switch(r,"not-existing"),1)
        # Empty v5 journal recovery both directions, same-tree dirty inode
        # unchanged, no file slots or move tickets.
        for branch in ["same","same-other"]:
            for stage in ["journal-published","head-visible","head-published","complete"]:
                r=fresh(f"same-fail-{branch}-{stage}");(r/"file").write_bytes(b"dirty");ino=(r/"file").stat().st_ino;before=snapshot(r)
                check(switch(r,branch,f"--fail={stage}"),3)
                j=json.loads((journal(r)/"intent.json").read_bytes());assert j["Version"]==5 and j["Intent"]["Files"] is None and j["Intent"]["Directories"] is None
                check(recover(r));good(r,before,branch,b"dirty",False);assert (r/"file").stat().st_ino==ino
            r=fresh("go-recover-empty");before=snapshot(r);check(switch(r,branch,"--fail=journal-published"),3)
            check(run(go,"recover",cwd=r));good(r,before,branch,NEW,False)
            r=fresh("go-produced-empty");before=snapshot(r)
            e={**os.environ,"PEBBLE_TEST_WORKTREE_ROOT":str(r),"PEBBLE_TEST_WORKTREE_BRANCH":branch,"PEBBLE_TEST_WORKTREE_STAGE":"journal-published"}
            rc=subprocess.run([helper,"-test.run=^TestWorktreeProcessHelper$","-test.v"],env=e,capture_output=True);check(rc,73)
            check(recover(r));good(r,before,branch,NEW,False)
        # Regular replacement journal and native coherent retry.
        for stage in ["prepare-file","stage-sync","journal-publish"]:
            r=fresh(stage);before=snapshot(r);check(switch(r,"old",f"--fail={stage}"),1)
            assert (r/"file").read_bytes()==NEW and not journal(r).exists() and snapshot(r)==before
        for stage in ["journal-published","retain","retain-renamed","retain-published","install","ticket-write","ticket-sync","ticket-close","install-ticket","install-renamed","install-published","namespace-sync","head","head-write","head-sync","head-close","head-before","head-visible","head-published","complete"]:
            r=fresh(stage);before=snapshot(r)
            check(switch(r,"old",f"--fail={stage}"),3,stage)
            j=json.loads((journal(r)/"intent.json").read_bytes());assert j["Version"]==5 and j["Intent"]["Files"][0]["Path"]=="file"
            assert (journal(r)/"before-000000").read_bytes()==NEW
            check(recover(r));good(r,before)
        # Native→actual Go and actual Go→native journal/recovery.
        for stage in ["journal-published","retain-published","install-published","head-published"]:
            r=fresh("go-recover-"+stage);before=snapshot(r);check(switch(r,"old",f"--fail={stage}"),3)
            check(run(go,"recover",cwd=r));good(r,before)
            r=fresh("go-produced-"+stage);before=snapshot(r)
            e={**os.environ,"PEBBLE_TEST_WORKTREE_ROOT":str(r),"PEBBLE_TEST_WORKTREE_BRANCH":"old","PEBBLE_TEST_WORKTREE_STAGE":stage}
            rc=subprocess.run([helper,"-test.run=^TestWorktreeProcessHelper$","-test.v"],env=e,capture_output=True);check(rc,73)
            check(recover(r));good(r,before)
        for stage in ["journal-published","retain-renamed","install-renamed","head-visible"]:
            r=fresh("kill-"+stage);before=snapshot(r)
            proc=subprocess.Popen([blood,"checkout",r,"old",f"--pause={stage}"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            try:
                await_paused(proc,stage);proc.kill();proc.communicate(timeout=5)
                check(recover(r));good(r,before)
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
        # Both guards, competing Go command, external branch/ref and live edit.
        for name in ("worktree.guard","write.guard"):
            r=fresh("locked-"+name)
            with open(meta(r)/name,"ab+") as fd:
                fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);check(switch(r,"old"),1)
        r=fresh("competition")
        proc=subprocess.Popen([blood,"checkout",r,"old","--pause=journal-published"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            await_paused(proc,"journal-published");check(switch(r,"same"),1);check(run(go,"checkout","same",cwd=r),1)
            proc.communicate(b"x",timeout=5);assert proc.returncode==0
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
        for stage in ("retain","head-before","complete"):
            r=fresh("external-"+stage)
            proc=subprocess.Popen([blood,"checkout",r,"old",f"--pause={stage}"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            try:
                await_paused(proc,stage);(r/"file").write_bytes(b"later foreign edit")
                proc.communicate(b"x",timeout=5);assert proc.returncode==3
                assert journal(r).exists() and (r/"file").read_bytes()==b"later foreign edit"
                assert (journal(r)/"before-000000").read_bytes()==NEW
                check(recover(r),3)
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
        r=fresh("changed-branch")
        proc=subprocess.Popen([blood,"checkout",r,"old","--pause=head-before"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            await_paused(proc,"head-before")
            ref_file(r,"heads/old").write_bytes(txt("heads/old")+current)
            proc.communicate(b"x",timeout=5);assert proc.returncode==3
            assert journal(r).exists() and (meta(r)/"HEAD").read_bytes()==b"ref: heads/main\n"
            check(recover(r),3)
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
        # Same actual Go fixture repacked in disposable copy. Native checkout
        # changes only working leaf, index/HEAD, journal; physical pack inodes
        # and bytes retained.
        r=fresh("raw-packed");objects=meta(r)/"objects"
        entries=sorted((link(p.read_bytes()),p.read_bytes()) for p in objects.iterdir())
        batch=base/"raw-batch"
        batch.write_bytes(b"PBBATCH\0"+struct.pack(">I",len(entries))+b"".join(k+struct.pack(">Q",len(w))+w for k,w in entries))
        for p in objects.iterdir():p.unlink()
        check(run(pack,"pack",r,batch));check(run(go,"fsck",cwd=r))
        before=snapshot(r);stamps={p.name:p.stat().st_ino for p in meta(r).glob("pack-*")}
        check(switch(r,"old"));good(r,before)
        assert stamps=={p.name:p.stat().st_ino for p in meta(r).glob("pack-*")}
        r=fresh("addition-unsupported")
        (r/"extra").write_bytes(b"extra");check(run(go,"add","extra",cwd=r));check(subprocess.run([go,"commit","-m","addition"],cwd=r,env=env,capture_output=True))
        before=snapshot(r);check(switch(r,"old"),1);assert snapshot(r)==before and (r/"extra").read_bytes()==b"extra"
    print(f"PASS: {count} disposable guarded v5 checkout transactions; same-tree and one regular replacement, bilateral Go recovery")
if __name__=="__main__":main()
