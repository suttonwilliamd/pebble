#!/usr/bin/env python3
"""Linux-only, disposable loose-object publication tests.

Use --init /path/to/pebble-repo or pinned Go CLI. Optional --go verifies
actual Go fsck/locking interoperability. No user checkout is accepted.
"""
from argparse import ArgumentParser
from pathlib import Path
import fcntl
import hashlib
import os
import selectors
import stat
import struct
import subprocess
import tempfile

FMT=b"pebble-format 2\n"
FSFMT=FMT+b"requires filesystem-v1\n"
STFMT=FMT+b"requires staging-v1\n"
FSSTFMT=FSFMT+b"requires staging-v1\n"
NAMES={1:"chunk",2:"manifest-page",3:"manifest",4:"tree",5:"commit",6:"tag"}


def envelope(kind,payload):
    return b"PB2\x00"+bytes([kind])+struct.pack(">Q",len(payload))+payload


def id_of(wire):
    return f"pv2:{NAMES[wire[4]]}:sha256:{hashlib.sha256(wire).hexdigest()}"


def link(wire):
    return bytes([wire[4]])+hashlib.sha256(wire).digest()


def leaf(wire):
    return f"{wire[4]:02x}-{hashlib.sha256(wire).hexdigest()}.obj"


def txt(s):
    b=s.encode()
    return struct.pack(">I",len(b))+b


def identity():
    return txt("Synthetic Test")+txt("test@example.invalid")+struct.pack(">qI",0,0)+b"+0000"+txt("fixture")


def synthetic_graph():
    a=b"\x00\xffseed\n"
    ca=envelope(1,a)
    page=envelope(2,struct.pack(">I",1)+link(ca)+struct.pack(">Q",len(a)))
    manifest=envelope(3,struct.pack(">Q",len(a))+hashlib.sha256(a).digest()+struct.pack(">I",1)+link(page)+struct.pack(">Q",len(a)))
    tree=envelope(4,struct.pack(">I",1)+txt("asset.bin")+b"\x00"+link(manifest))
    commit=envelope(5,link(tree)+struct.pack(">I",0)+identity()+b"\x01"+txt("Committer")+txt("commit@example.invalid"))
    tag=envelope(6,txt("portable-fixture")+link(commit)+identity())
    return [ca,page,manifest,tree,commit,tag]


def run(exe,*args,cwd=None,timeout=6):
    return subprocess.run([str(exe),*map(str,args)],cwd=cwd,capture_output=True,timeout=timeout)


def expect_ok(result,created=None):
    assert result.returncode==0,(result.returncode,result.stdout,result.stderr)
    if created is not None:
        assert result.stdout==f"OK created={str(created).lower()} file_syncs=1 directory_syncs=1\n".encode(),result.stdout


def expect_error(result,uncertain,stage=None,reason=None):
    assert result.returncode==(3 if uncertain else 1),(result.returncode,result.stdout,result.stderr)
    assert f"uncertain={str(uncertain).lower()}".encode() in result.stderr,result.stderr
    if stage is not None:
        assert f"stage={stage} ".encode() in result.stderr,result.stderr
    if reason is not None:
        assert f"reason={reason} ".encode() in result.stderr,result.stderr


def snapshot_objects(repo):
    out={}
    for p in (repo/".pebble"/"objects").iterdir():
        st=p.lstat()
        if stat.S_ISLNK(st.st_mode): val=os.readlink(p)
        elif stat.S_ISREG(st.st_mode): val=p.read_bytes()
        else: val=None
        out[p.name]=(st.st_mode,st.st_ino,val)
    return out


def await_paused(proc,stage):
    sel=selectors.DefaultSelector()
    sel.register(proc.stdout,selectors.EVENT_READ)
    try:
        assert sel.select(timeout=5),("pause timed out",stage)
        assert proc.stdout.readline()==f"PAUSED {stage}\n".encode(),("pause failed",stage,proc.poll())
    finally:
        sel.close()


def main():
    p=ArgumentParser()
    p.add_argument("--blood",type=Path,default=Path("./pebble-durability"))
    p.add_argument("--init",type=Path,required=True)
    p.add_argument("--go",type=Path)
    a=p.parse_args();blood=a.blood.resolve();init=a.init.resolve();go=a.go.resolve() if a.go else None
    count=0
    with tempfile.TemporaryDirectory(prefix="pebble-blood-durability-test-") as t:
        base=Path(t)
        source=base/"object-wire"
        wire=envelope(1,b"hello\x00world\xff")
        source.write_bytes(wire)
        typed=id_of(wire)
        obj_name=leaf(wire)

        def case(name):
            nonlocal count
            count+=1
            repo=base/f"{count:02d}-{name}"
            repo.mkdir()
            expect_ok(run(init,"init",cwd=repo))
            return repo

        def put(repo,*flags,expected=typed,input=source):
            return run(blood,"put",repo,expected,input,*flags)

        def pause(repo,stage,expected=typed,input=source):
            proc=subprocess.Popen([blood,"put",repo,expected,input,f"--pause={stage}"],
                                  stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            await_paused(proc,stage)
            return proc

        # Fresh publish, repeat same content with new durability barriers but unchanged inode.
        repo=case("fresh-duplicate")
        target=repo/".pebble"/"objects"/obj_name
        guard=repo/".pebble"/"write.guard"
        gino=guard.stat().st_ino
        expect_ok(put(repo),True)
        assert target.read_bytes()==wire and stat.S_IMODE(target.stat().st_mode)==0o600
        original=target.stat().st_ino
        expect_ok(put(repo),False)
        assert target.stat().st_ino==original and guard.stat().st_ino==gino
        assert len(snapshot_objects(repo))==1
        if go: expect_ok(run(go,"fsck",cwd=repo))

        # Input checksum/schema errors never reach the object namespace or guard.
        for label,bad,expected in (
            ("wrong-address",wire,id_of(envelope(1,b"different"))),
            ("wrong-kind",wire,"pv2:tree:sha256:"+hashlib.sha256(wire).hexdigest()),
            ("bad-magic",b"WRONG",typed),
            ("truncated",wire[:-1],typed),
            ("trailing",wire+b"x",typed),
            ("invalid-tree",envelope(4,b"\x00\x00\x00\x01"),None),
        ):
            repo=case(label); path=base/(label+".wire");path.write_bytes(bad)
            expect_error(put(repo,expected=expected or id_of(bad),input=path),False,"validate")
            assert snapshot_objects(repo)=={}

        # Existing invalid object leaves bytes, inode, and symlink/dir/FIFO untouched.
        for kind in ("wrong-bytes","directory","fifo","symlink","dangling"):
            repo=case("existing-"+kind); target=repo/".pebble"/"objects"/obj_name
            if kind=="wrong-bytes": target.write_bytes(b"corrupt")
            elif kind=="directory": target.mkdir()
            elif kind=="fifo": os.mkfifo(target)
            elif kind=="symlink": target.symlink_to(source)
            else: target.symlink_to(base/"missing")
            before=snapshot_objects(repo)
            expect_error(put(repo),False,"existing")
            assert snapshot_objects(repo)==before

        # The Go writer refuses a legacy write.lock, and the persistent native
        # guard is checked without following links or blocking on special files.
        for kind in ("write.lock","guard-symlink","guard-fifo","guard-dir"):
            repo=case(kind);meta=repo/".pebble";guard=meta/"write.guard"
            if kind=="write.lock": (meta/"write.lock").write_bytes(b"legacy")
            else:
                guard.unlink()
                if kind=="guard-symlink":guard.symlink_to(source)
                elif kind=="guard-fifo":os.mkfifo(guard)
                else:guard.mkdir()
            expect_error(put(repo),False)
            assert snapshot_objects(repo)=={}

        # Reject packed or ambiguous stores; pack namespace is synthetic only.
        for name in ("pack-catalog","pack-bad.pack","pack-invalid-utf8"):
            repo=case("pack-namespace")
            meta=repo/".pebble"
            if name.endswith("utf8"):
                fd=os.open(os.fsencode(meta)+b"/pack-\xff",os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
                os.close(fd)
            else:(meta/name).write_bytes(b"synthetic")
            expect_error(put(repo),False)
            assert snapshot_objects(repo)=={}

        # Fail closed on symlinks in repository path or metadata components.
        repo=case("linked-root")
        linked=base/"linked";linked.symlink_to(repo)
        expect_error(put(linked),False)
        ancestor=base/"ancestor";ancestor.symlink_to(base)
        expect_error(put(ancestor/repo.name),False)
        assert snapshot_objects(repo)=={}
        for leafname in (".pebble","objects","refs","format"):
            repo=case("linked-"+leafname)
            old=repo/".pebble" if leafname==".pebble" else repo/".pebble"/leafname
            moved=base/f"moved-{count}";old.rename(moved);old.symlink_to(moved)
            expect_error(put(repo),False)
            actual=(moved/"objects" if leafname==".pebble" else moved if leafname=="objects" else repo/".pebble"/"objects")
            assert not list(actual.iterdir())

        # Prepublication fault injection; partial write is removed, no address published.
        for stage in ("lock-acquired","write","file-sync","close","before-publish"):
            repo=case("pre-"+stage)
            gino=(repo/".pebble"/"write.guard").stat().st_ino
            expect_error(put(repo,"--fail="+stage),False,stage)
            assert snapshot_objects(repo)=={}
            assert (repo/".pebble"/"write.guard").stat().st_ino==gino
            expect_ok(put(repo),True)

        # Postpublication failures are typed uncertain; immutable valid bytes survive.
        for stage in ("namespace-sync","after-publish","release"):
            repo=case("post-"+stage)
            expect_error(put(repo,"--fail="+stage),True,stage)
            target=repo/".pebble"/"objects"/obj_name
            assert target.read_bytes()==wire
            ino=target.stat().st_ino
            expect_ok(put(repo),False)
            assert target.stat().st_ino==ino
            assert len(snapshot_objects(repo))==1
            if go: expect_ok(run(go,"fsck",cwd=repo))

        # Cross-process flock compatibility. A separate Linux/Python writer
        # uses exactly the same LOCK_EX|LOCK_NB convention as Go processlock.
        repo=case("foreign-lock")
        guard=repo/".pebble"/"write.guard"
        with guard.open("r+b") as held:
            fcntl.flock(held,fcntl.LOCK_EX|fcntl.LOCK_NB)
            expect_error(put(repo),False,"lock","writer-locked")
            assert snapshot_objects(repo)=={}
        expect_ok(put(repo),True)

        repo=case("competing-writers")
        proc=pause(repo,"lock-acquired")
        try:
            expect_error(put(repo),False,"lock","writer-locked")
            assert snapshot_objects(repo)=={}
            if go:
                (repo/"asset.bin").write_bytes(b"content")
                busy=run(go,"add","asset.bin",cwd=repo)
                assert busy.returncode!=0,(busy.stdout,busy.stderr)
            proc.stdin.write(b"\n");proc.stdin.flush()
            out,err=proc.communicate(timeout=5)
            assert proc.returncode==0,(out,err)
            expect_ok(put(repo),False)
        finally:
            if proc.poll() is None:proc.kill();proc.wait(timeout=5)

        # Noncooperating address creation at the publication seam can't be overwritten.
        repo=case("concurrent-target")
        proc=pause(repo,"before-publish")
        try:
            target=repo/".pebble"/"objects"/obj_name
            target.write_bytes(b"foreign conflict")
            ino=target.stat().st_ino
            proc.stdin.write(b"\n");proc.stdin.flush()
            out,err=proc.communicate(timeout=5)
            assert proc.returncode==1 and b"reason=atomic-no-replace" in err,(out,err)
            assert target.read_bytes()==b"foreign conflict" and target.stat().st_ino==ino
            assert len(snapshot_objects(repo))==1
        finally:
            if proc.poll() is None:proc.kill();proc.wait(timeout=5)

        # Detect same-inode stage modification around the fsync/close seam.
        repo=case("changed-stage")
        proc=pause(repo,"before-publish")
        try:
            staged=list((repo/".pebble"/"objects").glob(".pebble-tmp-*"))
            assert len(staged)==1
            staged[0].write_bytes(b"!"*len(wire))
            proc.stdin.write(b"\n");proc.stdin.flush()
            out,err=proc.communicate(timeout=5)
            assert proc.returncode==1 and b"stage-replaced-or-changed" in err,(out,err)
            assert snapshot_objects(repo)=={}
        finally:
            if proc.poll() is None:proc.kill();proc.wait(timeout=5)

        # Noncooperating root namespace changes are detected at the seam;
        # the held descriptor must not redirect writes into the replacement.
        repo=case("metadata-replaced")
        proc=pause(repo,"before-publish")
        try:
            moved=base/"old-meta"
            (repo/".pebble").rename(moved)
            (repo/".pebble").mkdir()
            (repo/".pebble"/"sentinel").write_bytes(b"replacement")
            proc.stdin.write(b"\n");proc.stdin.flush()
            out,err=proc.communicate(timeout=5)
            assert proc.returncode==1 and b"metadata-replaced" in err,(out,err)
            assert not list((moved/"objects").iterdir())
            assert sorted(x.name for x in (repo/".pebble").iterdir())==["sentinel"]
        finally:
            if proc.poll() is None:proc.kill();proc.wait(timeout=5)

        # Once visible, a hostile same-inode mutation produces an uncertain
        # acknowledgment, not a successful write or destructive repair.
        repo=case("published-changed")
        proc=pause(repo,"namespace-sync")
        try:
            target=repo/".pebble"/"objects"/obj_name
            bad=b"!"*len(wire)
            target.write_bytes(bad)
            proc.stdin.write(b"\n");proc.stdin.flush()
            out,err=proc.communicate(timeout=5)
            assert proc.returncode==3 and b"published-object-changed" in err,(out,err)
            assert target.read_bytes()==bad
            expect_error(put(repo),False,"existing")
            assert target.read_bytes()==bad
        finally:
            if proc.poll() is None:proc.kill();proc.wait(timeout=5)

        # Kill before rename: unpublished, regular temp remains ignored; OS lock
        # dies with process. Own retry never removes orphaned temp.
        repo=case("interrupt-before")
        proc=pause(repo,"before-publish")
        proc.kill();proc.communicate(timeout=5)
        before=snapshot_objects(repo)
        assert len(before)==1 and all(k.startswith(".pebble-tmp-") for k in before)
        assert obj_name not in before
        expect_ok(put(repo),True)
        after=snapshot_objects(repo)
        assert all(after[k]==v for k,v in before.items())
        assert after[obj_name][2]==wire
        if go: expect_ok(run(go,"fsck",cwd=repo))

        # Kill immediately after rename but before directory barrier. A retry
        # verifies the still-visible complete value and reaffirms durability.
        repo=case("interrupt-after")
        proc=pause(repo,"namespace-sync")
        target=repo/".pebble"/"objects"/obj_name
        assert target.read_bytes()==wire
        ino=target.stat().st_ino
        proc.kill();proc.communicate(timeout=5)
        expect_ok(put(repo),False)
        assert target.stat().st_ino==ino and len(snapshot_objects(repo))==1
        if go: expect_ok(run(go,"fsck",cwd=repo))

        # Real schema/feature checks. Dependencies can be absent when staging
        # immutable objects, but complete graphs must pass Go fsck later.
        graph=synthetic_graph()
        commit=graph[4]
        repo=case("feature-gates")
        path=base/"commit";path.write_bytes(commit)
        expect_error(put(repo,expected=id_of(commit),input=path),False,"guard","staging-capability")
        link_tree=envelope(4,struct.pack(">I",1)+txt("link")+b"\x02"+link(graph[2]))
        path=base/"link-tree";path.write_bytes(link_tree)
        (repo/".pebble"/"format").write_bytes(FMT)
        expect_error(put(repo,expected=id_of(link_tree),input=path),False,"guard","filesystem-capability")
        assert snapshot_objects(repo)=={}

        repo=case("all-native-kinds")
        # The pinned Go staging-v1 contract requires a neutral index. This
        # fixture writes the exact marker and neutral index, not an implementation
        # of capability enablement.
        (repo/".pebble"/"format").write_bytes(FSSTFMT)
        (repo/".pebble"/"index").write_bytes(b"pebble-index 1\nempty\n")
        for i,record in enumerate(reversed(graph)): # publish before dependency exists
            path=base/f"native-kind-{i}";path.write_bytes(record)
            expect_ok(put(repo,expected=id_of(record),input=path),True)
        assert len(snapshot_objects(repo))==6
        for record in graph:
            assert (repo/".pebble"/"objects"/leaf(record)).read_bytes()==record
        if go:
            ok=run(go,"fsck",cwd=repo)
            expect_ok(ok)
            assert b"Verified 6 stored objects" in ok.stdout,ok.stdout

    print(f"PASS: {count} disposable scenarios, typed failures, no-clobber and process locks; "+("pinned Go interoperability enabled" if go else "Go tests skipped"))


if __name__=="__main__":
    main()
