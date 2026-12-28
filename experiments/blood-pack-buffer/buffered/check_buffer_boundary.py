#!/usr/bin/env python3
"""Independent physical raw/zlib framing at 32KiB scan boundaries."""
import hashlib,json,random,struct,subprocess,tempfile,zlib
from pathlib import Path
import argparse
B=32768
H=50
def sha(data):return hashlib.sha256(data).digest()
def u32(n):return struct.pack(">I",n)
def u64(n):return struct.pack(">Q",n)
def wire(kind,payload):return b"PB2\0"+bytes([kind])+u64(len(payload))+payload
def link(w):return bytes([w[4]])+sha(w)
def id_of(w):return "pv2:"+{1:"chunk",2:"manifest-page",3:"manifest"}[w[4]]+":sha256:"+sha(w).hex()
def record(w,codec=0):
    stored=w if codec==0 else zlib.compress(w)
    return link(w)+bytes([codec])+u64(len(w))+u64(len(stored))+stored
def init(root):
    m=root/".pebble";(m/"objects").mkdir(parents=True);(m/"refs").mkdir()
    (m/"format").write_bytes(b"pebble-format 2\nrequires filesystem-v1\nrequires staging-v1\n")
    return m
def publish(meta,body,records=None):
    digest=sha(body);name=digest.hex()
    p=meta/f"pack-{name}.pack";p.write_bytes(body+digest)
    if records is not None:
        idx=b"PBINDX\0\1"+u32(len(records))+digest;off=12
        for r in records:idx+=r[:50]+u64(off+50);off+=len(r)
        (meta/f"pack-{name}.idx").write_bytes(idx+sha(idx))
    names=sorted(x.name[5:69] for x in meta.glob("pack-*.pack"))
    cat=b"PBCATL\0\1"+u32(len(names))+b"".join(bytes.fromhex(x)for x in names)
    (meta/"pack-catalog").write_bytes(cat+sha(cat))
    return p
def body(records):return b"PBPACK\0\1"+u32(len(records))+b"".join(records)
def snapshot(root):
    return {str(p.relative_to(root)):(p.stat().st_mode,sha(p.read_bytes()).hex()) for p in root.rglob("*") if p.is_file()}
def main():
    p=argparse.ArgumentParser();p.add_argument("--old",type=Path,required=True);p.add_argument("--candidate",type=Path,required=True);p.add_argument("--report",type=Path,required=True);a=p.parse_args()
    bins=(a.old.resolve(),a.candidate.resolve());cases=[]
    with tempfile.TemporaryDirectory(prefix="blood-buffer-boundary-") as t:
        tmp=Path(t)
        def test(label,root,cmd,w,good):
            before=snapshot(root)
            rr=[subprocess.run([str(exe),cmd,str(root),id_of(w)],capture_output=True,timeout=30) for exe in bins]
            if good:
                assert all(r.returncode==0 and not r.stderr for r in rr),label
                assert rr[0].stdout==rr[1].stdout,label
                if cmd=="copy-object":assert rr[0].stdout==w
            else:assert all(r.returncode!=0 and not r.stdout for r in rr),label
            assert before==snapshot(root),label
            cases.append({"case":label,"passed":True,"returncodes":[r.returncode for r in rr]})
        rng=random.Random(20261228)
        # Choose two ordered typed chunk IDs. The second starts with a 50-byte
        # record header exactly 25 bytes before a 32KiB physical boundary.
        first=wire(1,rng.randbytes(B-25-12-H-13))
        while True:
            second=wire(1,rng.randbytes(B*3+57))
            if link(first)<link(second):break
        assert 12+len(record(first))==B-25
        r1,r2=record(first),record(second,1)
        payloads=first[13:]+second[13:]
        page=wire(2,u32(2)+link(first)+u64(len(first)-13)+link(second)+u64(len(second)-13))
        manifest=wire(3,u64(len(payloads))+sha(payloads)+u32(1)+link(page)+u64(len(payloads)))
        records=[r1,r2,record(page),record(manifest)]
        r=tmp/"split";m=init(r);p0=publish(m,body(records),records)
        test("cross-window header/raw first chunk",r,"copy-object",first,True)
        test("cross-window header/zlib multi-window chunk",r,"copy-object",second,True)
        test("cross-window full raw manifest verification",r,"verify-graph",manifest,True)
        # Missing derived index triggers full bounded in-memory logical verify.
        (m/(p0.name[:-5]+".idx")).unlink()
        test("cross-window missing index fallback",r,"verify-graph",manifest,True)
        # Validate another matching physical duplicate, then corrupt only it.
        duplicate=[record(first),record(second),record(page),record(manifest)]
        p1=publish(m,body(duplicate),duplicate)
        test("matching mixed/raw physical copies",r,"verify-graph",manifest,True)
        b=bytearray(p1.read_bytes());b[-33]^=3;p1.write_bytes(b)
        test("corrupt duplicate cannot be masked",r,"copy-object",first,False)
        # Structurally corrupt split header with valid pack-level checksum.
        r=tmp/"bad-length";m=init(r)
        bad=bytearray(body(records));offset=12+len(r1)
        bad[offset+42:offset+50]=u64(1<<40)
        publish(m,bytes(bad))
        test("cross-window declared stored-size overflow",r,"copy-object",first,False)
        # Exact body boundary: final cursor reaches end without extra read.
        exact=wire(1,rng.randbytes(B-12-H-13)); rec=record(exact)
        assert len(body([rec]))==B
        r=tmp/"exact";m=init(r);publish(m,body([rec]),[rec])
        test("exact 32KiB body boundary",r,"copy-object",exact,True)
        r=tmp/"trailing";m=init(r);publish(m,body([rec])+b"\x00")
        test("one trailing byte beyond exact boundary",r,"copy-object",exact,False)
        # Footer truncation (cannot be consumed as body content).
        r=tmp/"truncated";m=init(r);p2=publish(m,body([rec]),[rec])
        p2.write_bytes(p2.read_bytes()[:-1])
        test("truncated pack footer",r,"copy-object",exact,False)
    a.report.write_text(json.dumps({"passed":len(cases),"tested":len(cases),"cases":cases},indent=2)+"\n")
    print(len(cases),"cross-window cases passed for both")
if __name__=="__main__":main()
