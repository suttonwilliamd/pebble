#!/usr/bin/env python3
"""Fresh disposable Linux pack publication oracle, never user repositories."""
import argparse, pathlib, subprocess, tempfile, hashlib, struct, os, fcntl, selectors, sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent/"durability"))
from test_integration import synthetic_graph, envelope, id_of, link, FSSTFMT, run, await_paused

def batch(wires, ordered=True):
    records = [(link(w),w) for w in wires]
    if ordered: records.sort()
    return b"PBBATCH\0"+struct.pack(">I",len(records))+b"".join(a+struct.pack(">Q",len(w))+w for a,w in records)

def expected(wires):
    records=sorted((link(w),w) for w in wires)
    p=b"PBPACK\0\1"+struct.pack(">I",len(records))
    entries=[]
    for addr,w in records:
        h=addr+b"\0"+struct.pack(">QQ",len(w),len(w))
        entries.append(h+struct.pack(">Q",len(p)+50))
        p+=h+w
    digest=hashlib.sha256(p).digest()
    p+=digest
    i=b"PBINDX\0\1"+struct.pack(">I",len(records))+digest+b"".join(entries)
    i+=hashlib.sha256(i).digest()
    c=b"PBCATL\0\1"+struct.pack(">I",1)+digest
    c+=hashlib.sha256(c).digest()
    return digest.hex(),p,i,c

def check(rc, expected, desc=""):
    assert rc.returncode==expected,(desc,rc.returncode,rc.stdout,rc.stderr)

def main():
    a=argparse.ArgumentParser()
    for name in ("blood","go","reader"):a.add_argument("--"+name,type=pathlib.Path,required=True)
    a=a.parse_args()
    blood,go,reader=[getattr(a,n).resolve() for n in ("blood","go","reader")]
    count=0
    with tempfile.TemporaryDirectory(prefix="pebble-blood-packwriter-") as tmp:
        base=pathlib.Path(tmp)
        wires=synthetic_graph()
        source=base/"batch";source.write_bytes(batch(wires))
        name,p,i,c=expected(wires)
        def fresh(label,cap=True):
            nonlocal count
            count+=1
            repo=base/f"{count:02d}-{label}";repo.mkdir()
            check(run(go,"init",cwd=repo),0)
            if cap:
                (repo/".pebble"/"format").write_bytes(FSSTFMT)
                (repo/".pebble"/"index").write_bytes(b"pebble-index 1\nempty\n")
            return repo
        def write(repo,*flags,src=source):
            return run(blood,"pack",repo,src,*flags)
        def visible(repo):
            return {q.name:q.read_bytes() for q in (repo/".pebble").glob("pack-*")}
        def good(repo,have_index=True,have_cat=True):
            expect={f"pack-{name}.pack":p}
            if have_index:expect[f"pack-{name}.idx"]=i
            if have_cat:expect["pack-catalog"]=c
            assert visible(repo)==expect
            assert list((repo/".pebble"/"objects").iterdir())==[]
            for w in wires:
                rc=run(reader,"copy-object",repo,id_of(w))
                check(rc,0);assert rc.stdout==w
            check(run(reader,"verify-graph",repo,id_of(wires[-1])),0)
            check(run(go,"fsck",cwd=repo),0)
        r=fresh("complete")
        rc=write(r);check(rc,0);assert rc.stdout==f"OK name={name} count=6 file_syncs=3 directory_syncs=2\n".encode(),rc
        good(r)
        assert not list((r/".pebble").glob(".pebble-tmp-*"))
        check(write(r),1);good(r)
        # Every previsible failure leaves no derived names, no loose objects.
        for stage in ["lock-acquired","pack-write","pack-sync","pack-close","index-write","index-sync","index-close","catalog-write","catalog-sync","catalog-close","before-publish"]:
            r=fresh(stage)
            check(write(r,f"--fail={stage}"),1,stage)
            assert visible(r)=={}
            assert not list((r/".pebble").glob(".pebble-tmp-*"))
        for stage,ix,cat in [("pack-visible",False,False),("pack-durable",False,False),("index-visible",True,False),("catalog-visible",True,True),("metadata-durable",True,True),("release",True,True)]:
            r=fresh(stage)
            rc=write(r,f"--fail={stage}");check(rc,3,stage);assert b"uncertain=true" in rc.stderr
            good(r,ix,cat)
            assert not list((r/".pebble").glob(".pebble-tmp-*"))
        # Reject wrong IDs, order, duplicate, trailing, truncated, bad magic,
        # zero count, oversized count, noncanonical envelope before mutating.
        good_batch=batch(wires)
        wrong=bytearray(good_batch);wrong[13]^=1
        for label,raw in [
            ("address",bytes(wrong)),("unsorted",batch(list(reversed(wires)),False)),
            ("duplicate",batch([wires[0],wires[0]])),("trail",good_batch+b"x"),
            ("short",good_batch[:-1]),("magic",b"X"+good_batch[1:]),
            ("empty",batch([])),("count",good_batch[:8]+struct.pack(">I",4097)+good_batch[12:]),
            ("noncanonical",batch([envelope(5,b"invalid")]))]:
            r=fresh(label);bad=base/"bad";bad.write_bytes(raw)
            check(write(r,src=bad),1,label);assert visible(r)=={}
        r=fresh("caps",False)
        check(write(r),1);assert visible(r)=={}
        r=fresh("nonempty");(r/".pebble"/"objects"/"unknown").write_bytes(b"preserve")
        check(write(r),1);assert (r/".pebble"/"objects"/"unknown").read_bytes()==b"preserve"
        r=fresh("malformed-namespace");os.close(os.open(os.fsencode(r/".pebble")+b"/pack-\xff",os.O_CREAT|os.O_WRONLY,0o600))
        check(write(r),1)
        r=fresh("foreign-lock")
        with open(r/".pebble"/"write.guard","rb+") as fd:
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            check(write(r),1)
        r=fresh("competing")
        proc=subprocess.Popen([blood,"pack",r,source,"--pause=before-publish"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            await_paused(proc,"before-publish")
            check(write(r),1)
            # Go shares persistent writer guard (add command needs working file).
            (r/"new").write_bytes(b"synthetic")
            check(run(go,"add","new",cwd=r),1)
            proc.communicate(b"x",timeout=5)
            assert proc.returncode==0
            good(r)
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
        for stage,ix,cat in [("before-publish",False,False),("pack-visible",False,False),("pack-durable",False,False),("index-visible",True,False),("catalog-visible",True,True)]:
            r=fresh("kill-"+stage)
            proc=subprocess.Popen([blood,"pack",r,source,f"--pause={stage}"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            try:
                await_paused(proc,stage);proc.kill();proc.communicate(timeout=5)
                if stage=="before-publish":
                    assert not visible(r)
                    check(write(r),0);good(r)
                else:
                    good(r,ix,cat)
                    check(write(r),1)
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
        # Noncooperating collision introduced before publication. Never clobber.
        r=fresh("collision")
        proc=subprocess.Popen([blood,"pack",r,source,"--pause=before-publish"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            await_paused(proc,"before-publish")
            target=r/".pebble"/f"pack-{name}.pack";target.write_bytes(b"foreign")
            proc.communicate(b"x",timeout=5)
            assert proc.returncode==1 and target.read_bytes()==b"foreign"
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
        # Collision after durable pack: preserve foreign index, return uncertain.
        r=fresh("late-index-collision")
        proc=subprocess.Popen([blood,"pack",r,source,"--pause=pack-durable"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            await_paused(proc,"pack-durable")
            target=r/".pebble"/f"pack-{name}.idx";target.write_bytes(b"foreign")
            proc.communicate(b"x",timeout=5)
            assert proc.returncode==3 and target.read_bytes()==b"foreign"
            assert (r/".pebble"/f"pack-{name}.pack").read_bytes()==p
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
    print(f"PASS: {count} disposable pack writer scenarios; exact independent bytes, Go fsck and Blood object/graph readers")
if __name__=="__main__":main()
