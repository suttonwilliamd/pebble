#!/usr/bin/env python3
"""Disposable loose ref writer, exact Go format and failure/race oracle."""
import argparse, pathlib, subprocess, tempfile, hashlib, struct, os, fcntl, sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent/"durability"))
from test_integration import synthetic_graph, envelope, id_of, link, leaf, identity, txt, FSSTFMT, run, await_paused

def ref_file(repo,name):
    return repo/".pebble"/"refs"/(hashlib.sha256(name.encode()).hexdigest()+".ref")
def ref_bytes(name,wire):
    return txt(name)+link(wire)
def check(rc,expected=0,desc=""):
    assert rc.returncode==expected,(desc,rc.returncode,rc.stdout,rc.stderr)
def commit(tree,parents,msg):
    # identity includes arbitrary fixed message; vary author-independent message
    base=txt("Synthetic Test")+txt("test@example.invalid")+struct.pack(">qI",0,0)+b"+0000"+txt(msg)
    return envelope(5,link(tree)+struct.pack(">I",len(parents))+b"".join(link(x) for x in parents)+base)
def idarg(wire):
    return "-" if wire is None else id_of(wire)
def main():
    a=argparse.ArgumentParser()
    for name in ("blood","go","reader"):a.add_argument("--"+name,type=pathlib.Path,required=True)
    a=a.parse_args()
    blood,go,reader=[getattr(a,n).resolve() for n in ("blood","go","reader")]
    count=0
    with tempfile.TemporaryDirectory(prefix="pebble-blood-refwriter-") as tmp:
        base=pathlib.Path(tmp);wires=synthetic_graph();A=wires[4]
        B=commit(wires[3],[A],"advance")
        C=commit(wires[3],[],"unrelated")
        D=commit(wires[3],[B,C],"merge")
        tag=wires[5];wires+= [B,C,D]
        def fresh(label,objects=True):
            nonlocal count
            count+=1;repo=base/f"{count:02d}-{label}";repo.mkdir()
            check(run(go,"init",cwd=repo))
            (repo/".pebble"/"format").write_bytes(FSSTFMT)
            (repo/".pebble"/"index").write_bytes(b"pebble-index 1\nempty\n")
            if objects:
                for w in wires:(repo/".pebble"/"objects"/leaf(w)).write_bytes(w)
            return repo
        def ref(repo,name,expect,target,*flags):
            return run(blood,"ref",repo,name,idarg(expect),idarg(target),*flags)
        def head(repo,expect,target,*pins):
            return run(blood,"head",repo,expect,target,*pins)
        def good(repo,name,wire):
            assert ref_file(repo,name).read_bytes()==ref_bytes(name,wire)
            rc=run(reader,"get-ref",repo,name);check(rc);assert rc.stdout.strip().decode()==id_of(wire),rc.stdout
            check(run(go,"fsck",cwd=repo))
        def put(repo,name,wire):check(ref(repo,name,None,wire));good(repo,name,wire)
        def current(repo,name):
            assert (repo/".pebble"/"HEAD").read_bytes()==f"ref: {name}\n".encode()
            check(run(reader,"head",repo))
        r=fresh("branch")
        put(r,"heads/main",A);current(r,"heads/main")
        rc=ref(r,"heads/main",A,B);check(rc);good(r,"heads/main",B)
        assert rc.stdout==b"OK file_syncs=7 directory_syncs=2\n",rc.stdout
        # identical retry accepts stale expected old and establishes barriers
        check(ref(r,"heads/main",A,B));good(r,"heads/main",B)
        check(ref(r,"heads/main",A,D),1);good(r,"heads/main",B)
        check(ref(r,"heads/main",B,C),1);good(r,"heads/main",B)
        check(ref(r,"heads/main",B,D));good(r,"heads/main",D)
        check(ref(r,"heads/main",D,B),1)
        check(ref(r,"heads/MAIN",None,A),1)
        check(ref(r,"heads/main/child",None,A),1)
        check(ref(r,"heads/not-yet",A,A),1)
        check(ref(r,"heads/bad",None,wires[0]),1)
        # tag name binding, create-only and identical retry
        put(r,"tags/portable-fixture",tag)
        check(ref(r,"tags/portable-fixture",None,tag));good(r,"tags/portable-fixture",tag)
        check(ref(r,"tags/portable-fixture",tag,tag),1)
        check(ref(r,"tags/portable-fixture",None,B),1)
        check(ref(r,"tags/wrong",None,tag),1)
        put(r,"tags/lightweight",wires[0])
        put(r,"heads/topic",C);check(head(r,"heads/main","heads/topic","heads/topic",idarg(C)));current(r,"heads/topic")
        check(head(r,"heads/main","heads/topic"),1)
        check(head(r,"heads/topic","heads/main","heads/main",idarg(B)),1)
        check(head(r,"heads/topic","heads/absent"),1)
        check(head(r,"heads/topic","tags/lightweight"),1)
        check(head(r,"heads/topic","heads/main","heads/new","-"));current(r,"heads/main")
        # Go-created branch read by Blood then update via Blood; symbolic HEAD
        # write is metadata only, not checkout or working-tree/index mutation.
        check(run(go,"branch","go-topic",cwd=r));good(r,"heads/go-topic",D)
        check(head(r,"heads/main","heads/go-topic"));current(r,"heads/go-topic")
        r=fresh("long-hashed-name")
        put(r,"heads/main",A)
        # 4096-byte portable ref name; filename remains 68 bytes.
        name="heads/"+"/".join(["a"*200]*20+["b"*70])
        assert len(name)==4096
        put(r,name,A);check(ref(r,name,A,B));good(r,name,B)
        r=fresh("unborn",False)
        check(head(r,"heads/main","heads/main","heads/main","-"));current(r,"heads/main")
        check(head(r,"heads/main","heads/foo"),1)
        (r/".pebble"/"HEAD").unlink()
        check(head(r,"-","heads/main"));current(r,"heads/main")
        # Incomplete/corrupt graph and physical pack unsupported.
        r=fresh("missing-object")
        (r/".pebble"/"objects"/leaf(wires[0])).unlink()
        check(ref(r,"heads/main",None,A),1);assert not ref_file(r,"heads/main").exists()
        r=fresh("corrupt-object")
        (r/".pebble"/"objects"/leaf(wires[0])).write_bytes(b"wrong")
        check(ref(r,"heads/main",None,A),1)
        r=fresh("pack-namespace")
        (r/".pebble"/"pack-catalog").write_bytes(b"invalid")
        check(ref(r,"heads/main",None,A),1)
        r=fresh("malformed-ref")
        ref_file(r,"heads/evil").write_bytes(b"bad")
        check(ref(r,"heads/main",None,A),1)
        r=fresh("symlink-ref")
        ref_file(r,"heads/main").symlink_to(base/"never")
        check(ref(r,"heads/main",None,A),1)
        r=fresh("symlink-head")
        (r/".pebble"/"HEAD").unlink();(r/".pebble"/"HEAD").symlink_to(base/"never")
        check(head(r,"-","heads/main"),1)
        # Faults before publication preserve exact previous bytes and clean stages.
        for stage in ["lock-acquired","object-sync","objects-barrier","metadata-write","metadata-sync","metadata-close","before-publish"]:
            r=fresh(stage);put(r,"heads/main",A)
            check(ref(r,"heads/main",A,B,f"--fail={stage}"),1,stage)
            good(r,"heads/main",A);assert not list((r/".pebble"/"refs").glob(".pebble-tmp-*"))
        for stage in ["visible","durable","release"]:
            r=fresh(stage);put(r,"heads/main",A)
            rc=ref(r,"heads/main",A,B,f"--fail={stage}");check(rc,3,stage)
            assert b"uncertain=true" in rc.stderr;good(r,"heads/main",B)
            check(ref(r,"heads/main",A,B));good(r,"heads/main",B)
        for stage in ["metadata-sync","before-publish","visible","durable"]:
            r=fresh("head-"+stage);put(r,"heads/main",A);put(r,"heads/topic",B)
            visible=stage in ("visible","durable")
            check(head(r,"heads/main","heads/topic",f"--fail={stage}"),3 if visible else 1)
            current(r,"heads/topic" if visible else "heads/main")
        r=fresh("competing");put(r,"heads/main",A)
        proc=subprocess.Popen([blood,"ref",r,"heads/main",idarg(A),idarg(B),"--pause=before-publish"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            await_paused(proc,"before-publish")
            check(ref(r,"heads/main",A,D),1)
            check(run(go,"branch","blocked",cwd=r),1)
            proc.communicate(b"x",timeout=5);assert proc.returncode==0
            good(r,"heads/main",B)
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
        for stage in ["before-publish","visible"]:
            r=fresh("kill-"+stage);put(r,"heads/main",A)
            proc=subprocess.Popen([blood,"ref",r,"heads/main",idarg(A),idarg(B),f"--pause={stage}"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            try:
                await_paused(proc,stage);proc.kill();proc.communicate(timeout=5)
                good(r,"heads/main", B if stage=="visible" else A)
                check(ref(r,"heads/main",A,B));good(r,"heads/main",B)
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
        # External noncooperating update at explicit seam fails closed instead
        # of overwriting changed catalog/current. Arbitrary post-check races
        # remain outside the cooperating lock contract.
        r=fresh("foreign-ref");put(r,"heads/main",A)
        proc=subprocess.Popen([blood,"ref",r,"heads/main",idarg(A),idarg(B),"--pause=before-publish"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            await_paused(proc,"before-publish");ref_file(r,"heads/main").write_bytes(ref_bytes("heads/main",C))
            proc.communicate(b"x",timeout=5);assert proc.returncode==1
            good(r,"heads/main",C)
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
        r=fresh("foreign-object");put(r,"heads/main",A)
        proc=subprocess.Popen([blood,"ref",r,"heads/main",idarg(A),idarg(B),"--pause=before-publish"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            await_paused(proc,"before-publish")
            # Target-only object (not reachable from old catalog) is changed
            # after its file and namespace barriers but before publication.
            (r/".pebble"/"objects"/leaf(B)).write_bytes(b"foreign")
            proc.communicate(b"x",timeout=5);assert proc.returncode==1
            assert ref_file(r,"heads/main").read_bytes()==ref_bytes("heads/main",A)
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
    print(f"PASS: {count} disposable repository scenarios; Go fsck, Blood reads, exact CAS and symbolic HEAD, fault/race seams")
if __name__=="__main__":main()
