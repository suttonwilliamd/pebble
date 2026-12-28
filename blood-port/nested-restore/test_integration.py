#!/usr/bin/env python3
"""Disposable nested existing-parent regular real restore and pinned Go v4 journal recovery."""
import argparse, pathlib, subprocess, tempfile, hashlib, os, stat, sys, shutil, json, fcntl
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent/"durability"))
from test_integration import run,await_paused
OLD=b"old selected\0\xff\n";NEW=b"new committed\0";STAGED=b"staged A";DIRTY=b"dirty B\xff\n";OTHER=b"untracked C";LEAF="outer/inner/file"
def check(rc,code=0,where=""):
    assert rc.returncode==code,(where,rc.returncode,rc.stdout,rc.stderr)
def main():
    p=argparse.ArgumentParser();p.add_argument("--blood",type=pathlib.Path,required=True);p.add_argument("--go",type=pathlib.Path,required=True);p.add_argument("--helper",type=pathlib.Path)
    a=p.parse_args();blood=a.blood.resolve();go=a.go.resolve();helper=a.helper.resolve() if a.helper else None
    count=0
    env={**os.environ,"PEBBLE_AUTHOR":"Synthetic","PEBBLE_EMAIL":"fixture@example.invalid"}
    with tempfile.TemporaryDirectory(prefix="pebble-nested-restore-") as t:
        base=pathlib.Path(t);r0=base/"template";r0.mkdir()
        check(run(go,"init",cwd=r0));check(run(go,"enable-filesystem",cwd=r0));(r0/"outer"/"inner").mkdir(parents=True)
        (r0/LEAF).write_bytes(OLD);(r0/LEAF).chmod(0o755)
        check(run(go,"add",LEAF,cwd=r0));check(subprocess.run([go,"commit","-m","old"],cwd=r0,env=env,capture_output=True))
        check(run(go,"branch","old",cwd=r0))
        (r0/LEAF).write_bytes(NEW);(r0/LEAF).chmod(0o644)
        check(run(go,"add",LEAF,cwd=r0));check(subprocess.run([go,"commit","-m","new"],cwd=r0,env=env,capture_output=True))
        (r0/LEAF).write_bytes(STAGED);check(run(go,"add",LEAF,cwd=r0))
        (r0/LEAF).write_bytes(DIRTY);(r0/"untracked").write_bytes(OTHER)
        def fresh(label,template=r0):
            nonlocal count
            count+=1;r=base/f"{count:02d}-{label}";shutil.copytree(template,r,symlinks=True);return r
        def meta(r):return r/".pebble"
        def journal(r):return meta(r)/"worktree-journal"
        def snapshot(r):return {p.relative_to(meta(r)).as_posix():p.read_bytes() for p in meta(r).rglob("*") if p.is_file() and not p.is_symlink() and not p.relative_to(meta(r)).as_posix().startswith("worktree-") and not p.name.endswith(".guard")}
        def restore(r,*flags):return run(blood,"restore",r,"old",LEAF,*flags)
        def recover(r,*flags):return run(blood,"recover",r,*flags)
        def good(r,before,target=OLD,executable=True):
            assert (r/LEAF).read_bytes()==target and bool((r/LEAF).stat().st_mode&0o111)==executable
            assert (r/"untracked").read_bytes()==OTHER
            assert not journal(r).exists()
            assert snapshot(r)==before,("history/index/store changed",snapshot(r),before)
            check(run(go,"fsck",cwd=r));check(run(go,"status",cwd=r))
        r=fresh("complete");before=snapshot(r);check(restore(r));good(r,before)
        # Before durable journal publish, live original remains untouched.
        for stage in ["prepare-file","stage-sync","journal-publish"]:
            r=fresh(stage);before=snapshot(r);check(restore(r,f"--fail={stage}"),1)
            assert (r/LEAF).read_bytes()==DIRTY and not journal(r).exists() and snapshot(r)==before
        # Exact Go journal persisted; native retry from initial, retained or
        # installed states. No recursive cleanup of completed private archive.
        for stage in ["journal-published","retain","retain-renamed","retain-published","install","ticket-write","ticket-sync","ticket-close","install-ticket","install-renamed","install-published","namespace-sync","head","head-published","complete"]:
            r=fresh(stage);before=snapshot(r)
            check(restore(r,f"--fail={stage}"),3,stage);assert journal(r).exists()
            j=json.loads((journal(r)/"intent.json").read_bytes())
            assert j["Version"]==4 and j["Intent"]["RestorePath"]==LEAF and j["Intent"]["Files"][0]["Original"]["Size"]==len(DIRTY)
            assert (journal(r)/"before-000000").read_bytes()==DIRTY
            assert [d["Path"] for d in j["Intent"]["Directories"]]==["outer","outer/inner"]
            for d in j["Intent"]["Directories"]:
                st=(r/d["Path"]).stat()
                assert d=={"Path":d["Path"],"Identity":f"{st.st_dev:x}:{st.st_ino:x}","Staged":False,"Remove":False}
            check(recover(r),0,stage);good(r,before)
        # Pinned actual Go Recover on Blood-authored v4 journal and move ticket.
        for stage in ["journal-published","retain-published","install-published","head-published"]:
            r=fresh("go-recover-"+stage);before=snapshot(r)
            check(restore(r,f"--fail={stage}"),3)
            check(run(go,"recover",cwd=r),0,stage);good(r,before)
        # Actual Go process-interruption fixture, native coherent recovery.
        if helper:
            for stage in ["journal-published","retain-published","install-published","head-published"]:
                r=fresh("go-produced-"+stage);before=snapshot(r)
                e={**os.environ,"PEBBLE_TEST_NESTED_ROOT":str(r),"PEBBLE_TEST_NESTED_SOURCE":"old","PEBBLE_TEST_NESTED_STAGE":stage,"PEBBLE_TEST_NESTED_LEAF":LEAF}
                rc=subprocess.run([helper,"-test.run=^TestBloodNestedRestoreProcessHelper$","-test.v"],env=e,capture_output=True)
                check(rc,73,stage);assert journal(r).exists()
                check(recover(r));good(r,before)
        # Process SIGKILL at native named seams.
        for stage in ["journal-published","retain-renamed","install-renamed"]:
            r=fresh("kill-"+stage);before=snapshot(r)
            proc=subprocess.Popen([blood,"restore",r,"old",LEAF,f"--pause={stage}"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            try:
                await_paused(proc,stage);proc.kill();proc.communicate(timeout=5)
                check(recover(r));good(r,before)
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
        # Missing tracked leaf safely installed. Foreign untracked/directory
        # never overwritten; unsupported non-root path blocked.
        r=fresh("missing");(r/LEAF).unlink();before=snapshot(r);check(restore(r));good(r,before)
        r=fresh("directory");(r/LEAF).unlink();(r/LEAF).mkdir()
        check(restore(r),1);assert (r/LEAF).is_dir()
        r=fresh("alias");(r/LEAF).rename(r/"outer"/"inner"/"File");check(restore(r),1)
        r=fresh("unsafe");check(run(blood,"restore",r,"old","../file"),1)
        # Symlink ancestor/leaf and missing parent are deliberately refused,
        # even if the Go full transaction could support some transitions.
        r=fresh("symlink-parent");sentinel=base/"sentinel";sentinel.mkdir();(sentinel/"file").write_bytes(b"outside")
        shutil.rmtree(r/"outer"/"inner");(r/"outer"/"inner").symlink_to(sentinel)
        check(restore(r),1);assert (sentinel/"file").read_bytes()==b"outside"
        r=fresh("missing-parent");shutil.rmtree(r/"outer"/"inner");check(restore(r),1);assert not (r/"outer"/"inner").exists()
        r=fresh("symlink-leaf");(r/LEAF).unlink();(r/LEAF).symlink_to(sentinel/"file");check(restore(r),1)
        r=fresh("parent-case-alias");(r/"outer"/"inner").rename(r/"outer"/"Inner");check(restore(r),1)
        # Non-cooperating parent replacement at retain/install publication
        # seams is detected before any move against the replacement directory.
        for seam in ("retain","install","complete"):
            r=fresh("parent-replace-"+seam)
            proc=subprocess.Popen([blood,"restore",r,"old",LEAF,f"--pause={seam}"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            try:
                await_paused(proc,seam)
                old=r/"outer"/"inner";saved=r/"outer"/"saved-original"
                old.rename(saved);old.mkdir();(old/"file").write_bytes(b"foreign")
                proc.communicate(b"x",timeout=5);assert proc.returncode==3,(proc.returncode,proc.stderr.read() if proc.stderr else None)
                assert journal(r).exists() and (old/"file").read_bytes()==b"foreign"
                assert (journal(r)/"before-000000").read_bytes()==DIRTY
                check(recover(r),3)
                assert (old/"file").read_bytes()==b"foreign"
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
        # Foreign edit after journal preparation: native retry refuses,
        # preserving dirty later version and independent original backup;
        # pinned Go reconciliation can safely abort/expose both versions.
        r=fresh("external-change");check(restore(r,"--fail=journal-published"),3)
        (r/LEAF).write_bytes(b"later edit");check(recover(r),3)
        assert (r/LEAF).read_bytes()==b"later edit" and (journal(r)/"before-000000").read_bytes()==DIRTY
        # No later edit can be erased or silently retire the active journal
        # at the final publication seam.
        r=fresh("edit-at-complete")
        proc=subprocess.Popen([blood,"restore",r,"old",LEAF,"--pause=complete"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            await_paused(proc,"complete");(r/LEAF).write_bytes(b"later version")
            proc.communicate(b"x",timeout=5);assert proc.returncode==3
            assert journal(r).exists() and (r/LEAF).read_bytes()==b"later version" and (journal(r)/"before-000000").read_bytes()==DIRTY
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
        # Both persistent guards exclude independent native writers.
        for guard in ("worktree.guard","write.guard"):
            r=fresh("locked-"+guard)
            with open(meta(r)/guard,"ab+") as fd:
                fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
                check(restore(r),1)
                assert (r/LEAF).read_bytes()==DIRTY and not journal(r).exists()
        r=fresh("competition")
        proc=subprocess.Popen([blood,"restore",r,"old",LEAF,"--pause=journal-published"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            await_paused(proc,"journal-published")
            check(run(go,"add",LEAF,cwd=r),1)
            check(recover(r),1)
            proc.communicate(b"x",timeout=5);assert proc.returncode==0
            assert (r/LEAF).read_bytes()==OLD
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
        # Historical source missing selected tracked file -> explicit delete
        # preserving original in private retired journal, no directory moves.
        empty=base/"delete-template";empty.mkdir();check(run(go,"init",cwd=empty))
        (empty/"outer"/"inner").mkdir(parents=True);(empty/"outer"/"inner"/"other").write_bytes(b"other")
        check(run(go,"add","outer/inner/other",cwd=empty));check(subprocess.run([go,"commit","-m","before file"],cwd=empty,env=env,capture_output=True));check(run(go,"branch","old",cwd=empty))
        (empty/LEAF).write_bytes(NEW);check(run(go,"add",LEAF,cwd=empty));check(subprocess.run([go,"commit","-m","with file"],cwd=empty,env=env,capture_output=True))
        (empty/LEAF).write_bytes(DIRTY)
        r=fresh("delete-target",empty);before=snapshot(r)
        check(restore(r,"--fail=retain-published"),3);assert not (r/LEAF).exists()
        check(recover(r));assert not (r/LEAF).exists() and snapshot(r)==before
        check(run(go,"fsck",cwd=r))
        # Guard against tampered journal/preimage.
        r=fresh("bad-intent");check(restore(r,"--fail=journal-published"),3);(journal(r)/"intent.json").write_bytes(b"invalid")
        check(recover(r),3);assert (r/LEAF).read_bytes()==DIRTY
        r=fresh("bad-backup");check(restore(r,"--fail=journal-published"),3);(journal(r)/"before-000000").write_bytes(b"foreign")
        check(recover(r),3);assert (r/LEAF).read_bytes()==DIRTY
    print(f"PASS: {count} disposable nested existing-parent regular restore transactions, native retry and Go v4 recovery")
if __name__=="__main__":main()
