#!/usr/bin/env python3
"""Disposable single-root-leaf real restore and pinned Go v4 journal recovery."""
import argparse, pathlib, subprocess, tempfile, hashlib, os, stat, sys, shutil, json, fcntl
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent/"durability"))
from test_integration import run,await_paused
OLD=b"old selected\0\xff\n";NEW=b"new committed\0";STAGED=b"staged A";DIRTY=b"dirty B\xff\n";OTHER=b"untracked C"
def check(rc,code=0,where=""):
    assert rc.returncode==code,(where,rc.returncode,rc.stdout,rc.stderr)
def main():
    p=argparse.ArgumentParser();p.add_argument("--blood",type=pathlib.Path,required=True);p.add_argument("--go",type=pathlib.Path,required=True);p.add_argument("--helper",type=pathlib.Path)
    a=p.parse_args();blood=a.blood.resolve();go=a.go.resolve();helper=a.helper.resolve() if a.helper else None
    count=0
    env={**os.environ,"PEBBLE_AUTHOR":"Synthetic","PEBBLE_EMAIL":"fixture@example.invalid"}
    with tempfile.TemporaryDirectory(prefix="pebble-single-restore-") as t:
        base=pathlib.Path(t);r0=base/"template";r0.mkdir()
        check(run(go,"init",cwd=r0));check(run(go,"enable-filesystem",cwd=r0))
        (r0/"file").write_bytes(OLD);(r0/"file").chmod(0o755)
        check(run(go,"add","file",cwd=r0));check(subprocess.run([go,"commit","-m","old"],cwd=r0,env=env,capture_output=True))
        check(run(go,"branch","old",cwd=r0))
        (r0/"file").write_bytes(NEW);(r0/"file").chmod(0o644)
        check(run(go,"add","file",cwd=r0));check(subprocess.run([go,"commit","-m","new"],cwd=r0,env=env,capture_output=True))
        (r0/"file").write_bytes(STAGED);check(run(go,"add","file",cwd=r0))
        (r0/"file").write_bytes(DIRTY);(r0/"untracked").write_bytes(OTHER)
        def fresh(label,template=r0):
            nonlocal count
            count+=1;r=base/f"{count:02d}-{label}";shutil.copytree(template,r,symlinks=True);return r
        def meta(r):return r/".pebble"
        def journal(r):return meta(r)/"worktree-journal"
        def snapshot(r):return {p.relative_to(meta(r)).as_posix():p.read_bytes() for p in meta(r).rglob("*") if p.is_file() and not p.is_symlink() and not p.relative_to(meta(r)).as_posix().startswith("worktree-") and not p.name.endswith(".guard")}
        def restore(r,*flags):return run(blood,"restore",r,"old","file",*flags)
        def recover(r,*flags):return run(blood,"recover",r,*flags)
        def good(r,before,target=OLD,executable=True):
            assert (r/"file").read_bytes()==target and bool((r/"file").stat().st_mode&0o111)==executable
            assert (r/"untracked").read_bytes()==OTHER
            assert not journal(r).exists()
            assert snapshot(r)==before,("history/index/store changed",snapshot(r),before)
            check(run(go,"fsck",cwd=r));check(run(go,"status",cwd=r))
        r=fresh("complete");before=snapshot(r);check(restore(r));good(r,before)
        # Before durable journal publish, live original remains untouched.
        for stage in ["prepare-file","stage-sync","journal-publish"]:
            r=fresh(stage);before=snapshot(r);check(restore(r,f"--fail={stage}"),1)
            assert (r/"file").read_bytes()==DIRTY and not journal(r).exists() and snapshot(r)==before
        # Exact Go journal persisted; native retry from initial, retained or
        # installed states. No recursive cleanup of completed private archive.
        for stage in ["journal-published","retain","retain-renamed","retain-published","install","ticket-write","ticket-sync","ticket-close","install-ticket","install-renamed","install-published","namespace-sync","head","head-published","complete"]:
            r=fresh(stage);before=snapshot(r)
            check(restore(r,f"--fail={stage}"),3,stage);assert journal(r).exists()
            j=json.loads((journal(r)/"intent.json").read_bytes())
            assert j["Version"]==4 and j["Intent"]["RestorePath"]=="file" and j["Intent"]["Files"][0]["Original"]["Size"]==len(DIRTY)
            assert (journal(r)/"before-000000").read_bytes()==DIRTY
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
                e={**os.environ,"PEBBLE_TEST_REVISION_ROOT":str(r),"PEBBLE_TEST_REVISION_SOURCE":"old","PEBBLE_TEST_REVISION_STAGE":stage}
                rc=subprocess.run([helper,"-test.run=^TestRevisionRestoreProcessHelper$","-test.v"],env=e,capture_output=True)
                check(rc,73,stage);assert journal(r).exists()
                check(recover(r));good(r,before)
        # Process SIGKILL at native named seams.
        for stage in ["journal-published","retain-renamed","install-renamed"]:
            r=fresh("kill-"+stage);before=snapshot(r)
            proc=subprocess.Popen([blood,"restore",r,"old","file",f"--pause={stage}"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            try:
                await_paused(proc,stage);proc.kill();proc.communicate(timeout=5)
                check(recover(r));good(r,before)
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
        # Missing tracked leaf safely installed. Foreign untracked/directory
        # never overwritten; unsupported non-root path blocked.
        r=fresh("missing");(r/"file").unlink();before=snapshot(r);check(restore(r));good(r,before)
        r=fresh("directory");(r/"file").unlink();(r/"file").mkdir()
        check(restore(r),1);assert (r/"file").is_dir()
        r=fresh("alias");(r/"file").rename(r/"File");check(restore(r),1)
        r=fresh("unsafe");check(run(blood,"restore",r,"old","../file"),1)
        # Actual native symlink target and dirty symlink original, no dereference.
        src=base/"symlink-template";src.mkdir();check(run(go,"init",cwd=src));check(run(go,"enable-filesystem",cwd=src))
        sentinel=base/"sentinel";sentinel.write_bytes(b"outside")
        os.symlink(b"../\xff-source",os.fsencode(src/"file"))
        check(run(go,"add","file",cwd=src));check(subprocess.run([go,"commit","-m","link"],cwd=src,env=env,capture_output=True));check(run(go,"branch","old",cwd=src))
        (src/"file").unlink();(src/"file").write_bytes(NEW)
        check(run(go,"add","file",cwd=src));check(subprocess.run([go,"commit","-m","regular"],cwd=src,env=env,capture_output=True))
        (src/"file").unlink();os.symlink(os.fsencode(sentinel),os.fsencode(src/"file"))
        (src/"untracked").write_bytes(OTHER)
        r=fresh("link",src);before=snapshot(r)
        check(restore(r,"--fail=journal-published"),3)
        assert os.readlink(os.fsencode(journal(r)/"before-000000"))==os.fsencode(sentinel)
        check(recover(r));assert os.readlink(os.fsencode(r/"file"))==b"../\xff-source" and sentinel.read_bytes()==b"outside" and snapshot(r)==before
        check(run(go,"fsck",cwd=r))
        # Foreign edit after journal preparation: native retry refuses,
        # preserving dirty later version and independent original backup;
        # pinned Go reconciliation can safely abort/expose both versions.
        r=fresh("external-change");check(restore(r,"--fail=journal-published"),3)
        (r/"file").write_bytes(b"later edit");check(recover(r),3)
        assert (r/"file").read_bytes()==b"later edit" and (journal(r)/"before-000000").read_bytes()==DIRTY
        # No later edit can be erased or silently retire the active journal
        # at the final publication seam.
        r=fresh("edit-at-complete")
        proc=subprocess.Popen([blood,"restore",r,"old","file","--pause=complete"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            await_paused(proc,"complete");(r/"file").write_bytes(b"later version")
            proc.communicate(b"x",timeout=5);assert proc.returncode==3
            assert journal(r).exists() and (r/"file").read_bytes()==b"later version" and (journal(r)/"before-000000").read_bytes()==DIRTY
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
        # Both persistent guards exclude independent native writers.
        for guard in ("worktree.guard","write.guard"):
            r=fresh("locked-"+guard)
            with open(meta(r)/guard,"ab+") as fd:
                fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
                check(restore(r),1)
                assert (r/"file").read_bytes()==DIRTY and not journal(r).exists()
        r=fresh("competition")
        proc=subprocess.Popen([blood,"restore",r,"old","file","--pause=journal-published"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            await_paused(proc,"journal-published")
            check(run(go,"add","file",cwd=r),1)
            check(recover(r),1)
            proc.communicate(b"x",timeout=5);assert proc.returncode==0
            assert (r/"file").read_bytes()==OLD
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
        # Historical source missing selected tracked file -> explicit delete
        # preserving original in private retired journal, no directory moves.
        empty=base/"delete-template";empty.mkdir();check(run(go,"init",cwd=empty))
        (empty/"other").write_bytes(b"other")
        check(run(go,"add","other",cwd=empty));check(subprocess.run([go,"commit","-m","before file"],cwd=empty,env=env,capture_output=True));check(run(go,"branch","old",cwd=empty))
        (empty/"file").write_bytes(NEW);check(run(go,"add","file",cwd=empty));check(subprocess.run([go,"commit","-m","with file"],cwd=empty,env=env,capture_output=True))
        (empty/"file").write_bytes(DIRTY)
        r=fresh("delete-target",empty);before=snapshot(r)
        check(restore(r,"--fail=retain-published"),3);assert not (r/"file").exists()
        check(recover(r));assert not (r/"file").exists() and snapshot(r)==before
        check(run(go,"fsck",cwd=r))
        # Guard against tampered journal/preimage.
        r=fresh("bad-intent");check(restore(r,"--fail=journal-published"),3);(journal(r)/"intent.json").write_bytes(b"invalid")
        check(recover(r),3);assert (r/"file").read_bytes()==DIRTY
        r=fresh("bad-backup");check(restore(r,"--fail=journal-published"),3);(journal(r)/"before-000000").write_bytes(b"foreign")
        check(recover(r),3);assert (r/"file").read_bytes()==DIRTY
    print(f"PASS: {count} disposable narrow single-leaf restore transactions, native retry and Go v4 recovery")
if __name__=="__main__":main()
