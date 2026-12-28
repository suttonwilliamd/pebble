#!/usr/bin/env python3
"""Synthetic raw pack append and retry interoperability. No user repo paths."""
import argparse,pathlib,subprocess,tempfile,hashlib,struct,sys,os,fcntl,zlib
# Load first pack oracle helpers and durability fixtures under distinct module name.
import importlib.util
parent=pathlib.Path(__file__).resolve().parent.parent
spec=importlib.util.spec_from_file_location("first_pack_test",parent/"pack-writer"/"test_integration.py")
helpers=importlib.util.module_from_spec(spec);spec.loader.exec_module(helpers)
from test_integration import synthetic_graph,envelope,id_of,link,FSSTFMT,run,await_paused
batch=helpers.batch;expected=helpers.expected
def check(rc,code=0,desc=""):
    assert rc.returncode==code,(desc,rc.returncode,rc.stdout,rc.stderr)
def catalog(names):
    b=b"PBCATL\0\1"+struct.pack(">I",len(names))+b"".join(bytes.fromhex(n) for n in sorted(names))
    return b+hashlib.sha256(b).digest()
def main():
    p=argparse.ArgumentParser()
    for k in ("blood","go","reader","first"):p.add_argument("--"+k,type=pathlib.Path,required=True)
    a=p.parse_args();blood,go,reader,first=[getattr(a,k).resolve() for k in ("blood","go","reader","first")]
    count=0
    with tempfile.TemporaryDirectory(prefix="pebble-append-test-") as t:
        base=pathlib.Path(t);wires=synthetic_graph()
        extra=envelope(1,b"new-asset\0\xff")
        second=envelope(1,b"other-asset")
        src1=base/"one";src1.write_bytes(batch(wires))
        src2=base/"two";src2.write_bytes(batch([wires[0],extra,second]))
        n1,p1,i1,c1=expected(wires)
        n2,p2,i2,c2=expected([extra,second])
        def fresh(label):
            nonlocal count
            count+=1;r=base/f"{count:02d}-{label}";r.mkdir()
            check(run(go,"init",cwd=r))
            (r/".pebble"/"format").write_bytes(FSSTFMT)
            (r/".pebble"/"index").write_bytes(b"pebble-index 1\nempty\n")
            check(run(first,"pack",r,src1))
            return r
        def meta(r):return r/".pebble"
        def snap(r):return {p.name:(p.stat().st_ino,p.read_bytes()) for p in meta(r).glob("pack-*")}
        def append(r,*flags,src=src2):return run(blood,"append",r,src,*flags)
        def good(r,cat=True,idx=True):
            m=meta(r)
            assert (m/f"pack-{n1}.pack").read_bytes()==p1
            assert (m/f"pack-{n1}.idx").read_bytes()==i1
            assert (m/f"pack-{n2}.pack").read_bytes()==p2
            if idx:assert (m/f"pack-{n2}.idx").read_bytes()==i2
            else:assert not (m/f"pack-{n2}.idx").exists()
            assert (m/"pack-catalog").read_bytes()==(catalog([n1,n2]) if cat else c1)
            for w in wires+[extra,second]:
                rc=run(reader,"copy-object",r,id_of(w));check(rc);assert rc.stdout==w
            check(run(reader,"verify-graph",r,id_of(wires[-1])))
            check(run(go,"fsck",cwd=r))
            assert not list((m/"objects").iterdir())
        r=fresh("append");before=snap(r);rc=append(r);check(rc)
        assert rc.stdout==f"OK name={n2} count=2 reused=1 file_syncs=5 directory_syncs=2\n".encode(),rc.stdout
        good(r);after=snap(r)
        for k in before:
            if k!="pack-catalog":assert before[k]==after[k]
        # Exact retry reaffirms existing pack/index inodes, catalog replacement only.
        rc=append(r);check(rc)
        assert rc.stdout==b"OK name= count=0 reused=3 file_syncs=5 directory_syncs=2\n",rc.stdout
        good(r)
        for k,v in after.items():
            if k!="pack-catalog":assert snap(r)[k]==v
        for stage in ["old-file-sync","pack-write","pack-sync","pack-close","index-write","index-sync","index-close","catalog-write","catalog-sync","catalog-close","before-publish"]:
            r=fresh(stage);before=snap(r)
            check(append(r,f"--fail={stage}"),1,stage);assert snap(r)==before
            assert not list(meta(r).glob(".pebble-tmp-*"))
        for stage,idx,cat in [("pack-visible",False,False),("pack-durable",False,False),("indexes-visible",True,False),("catalog-visible",True,True),("metadata-durable",True,True),("release",True,True)]:
            r=fresh(stage);rc=append(r,f"--fail={stage}")
            check(rc,3,stage);assert b"uncertain=true" in rc.stderr
            good(r,cat,idx)
            check(append(r));good(r)
        # Recovery complete old raw pack with absent index/catalog.
        r=fresh("missing-derived")
        (meta(r)/f"pack-{n1}.idx").unlink();(meta(r)/"pack-catalog").unlink()
        check(append(r));good(r)
        r=fresh("lag-old-catalog")
        (meta(r)/"pack-catalog").write_bytes(catalog([]))
        check(append(r));good(r)
        # Existing invalid pack/index/catalog or orphan rejected without change.
        r=fresh("bad-index");(meta(r)/f"pack-{n1}.idx").write_bytes(b"bad")
        before=snap(r);check(append(r),1);assert snap(r)==before
        r=fresh("bad-catalog");(meta(r)/"pack-catalog").write_bytes(b"bad")
        before=snap(r);check(append(r),1);assert snap(r)==before
        r=fresh("catalog-missing-member")
        (meta(r)/"pack-catalog").write_bytes(catalog(["0"*64]))
        before=snap(r);check(append(r),1);assert snap(r)==before
        r=fresh("orphan")
        (meta(r)/("pack-"+"0"*64+".idx")).write_bytes(b"bad")
        before=snap(r);check(append(r),1);assert snap(r)==before
        r=fresh("bad-pack");(meta(r)/f"pack-{n1}.pack").write_bytes(p1[:-1]+bytes([p1[-1]^1]))
        before=snap(r);check(append(r),1);assert snap(r)==before
        # Valid physical hash but wrong canonical typed id/body, and compressed
        # physical pack are deliberately rejected by the raw-only append scope.
        for label,codec in [("wrong-inner-address",0),("compressed",1)]:
            r=fresh(label);w=envelope(1,b"wrong body")
            body=zlib.compress(w) if codec else w
            rh=link(extra)+bytes([codec])+struct.pack(">QQ",len(w),len(body))
            p=b"PBPACK\0\1"+struct.pack(">I",1)+rh+body
            digest=hashlib.sha256(p).digest();n=digest.hex()
            (meta(r)/f"pack-{n}.pack").write_bytes(p+digest)
            before=snap(r);check(append(r),1);assert snap(r)==before
        r=fresh("foreign-lock")
        with open(meta(r)/"write.guard","rb+") as fd:
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);check(append(r),1)
        r=fresh("competition")
        proc=subprocess.Popen([blood,"append",r,src2,"--pause=before-publish"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            await_paused(proc,"before-publish")
            check(append(r),1);proc.communicate(b"x",timeout=5);assert proc.returncode==0;good(r)
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
        for stage,idx,cat in [("before-publish",False,False),("pack-visible",False,False),("indexes-visible",True,False),("catalog-visible",True,True)]:
            r=fresh("kill-"+stage)
            proc=subprocess.Popen([blood,"append",r,src2,f"--pause={stage}"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            try:
                await_paused(proc,stage);proc.kill();proc.communicate(timeout=5)
                if stage!="before-publish":good(r,cat,idx)
                else:assert not (meta(r)/f"pack-{n2}.pack").exists()
                check(append(r));good(r)
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
        r=fresh("catalog-cas")
        proc=subprocess.Popen([blood,"append",r,src2,"--pause=indexes-visible"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            await_paused(proc,"indexes-visible")
            foreign=catalog([]);(meta(r)/"pack-catalog").write_bytes(foreign)
            proc.communicate(b"x",timeout=5)
            assert proc.returncode==3 and (meta(r)/"pack-catalog").read_bytes()==foreign
            check(append(r));good(r)
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
        # Two complete old physical packs with exact duplicated logical bytes.
        r=fresh("duplicate-old")
        n,p,i,_=expected([wires[0],extra]);(meta(r)/f"pack-{n}.pack").write_bytes(p);(meta(r)/f"pack-{n}.idx").write_bytes(i)
        before=snap(r);rc=append(r);check(rc)
        n3,p3,i3,_=expected([second])
        assert rc.stdout.startswith(f"OK name={n3} count=1 reused=2 ".encode()),rc.stdout
        for k,v in before.items():
            if k!="pack-catalog":assert snap(r)[k]==v
        check(run(go,"fsck",cwd=r))
        for w in wires+[extra,second]:check(run(reader,"copy-object",r,id_of(w)))
    print(f"PASS: {count} disposable raw pack append scenarios, exact Go wire, dedup, retry/recovery, faults and contention")
if __name__=="__main__":main()
