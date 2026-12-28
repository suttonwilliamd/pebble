#!/usr/bin/env python3
"""Read-only pack parity, recovery, and corruption tests on disposable roots."""
import argparse, hashlib, json, os, pathlib, shutil, subprocess, tempfile, zlib
from check_graphs import ROOT, GRAPH, init, put, address, snapshot, invoke

MAGIC=b"PBPACK\x00\x01";INDEX=b"PBINDX\x00\x01";CAT=b"PBCATL\x00\x01"
U32=lambda n:n.to_bytes(4,"big")
U64=lambda n:n.to_bytes(8,"big")
sha=lambda b:hashlib.sha256(b).digest()
checked=lambda b:b+sha(b)

def write_record(wire,codec=0,stored=None,raw=None,link=None):
    if stored is None:stored=wire if codec==0 else zlib.compress(wire)
    return (link or bytes([wire[4]])+sha(wire))+bytes([codec])+U64(len(wire) if raw is None else raw)+U64(len(stored))+stored

def publish(root,body,records=None,catalog=True):
    meta=root/".pebble";digest=sha(body);name=digest.hex();p=meta/f"pack-{name}.pack"
    p.write_bytes(body+digest)
    if records is not None:
        idx=INDEX+U32(len(records))+digest;offset=12
        for rec in records:
            idx+=rec[:50]+U64(offset+50);offset+=len(rec)
        (meta/f"pack-{name}.idx").write_bytes(checked(idx))
    if catalog:
        names=sorted(x.name[5:69] for x in meta.glob("pack-*.pack"))
        (meta/"pack-catalog").write_bytes(checked(CAT+U32(len(names))+b"".join(bytes.fromhex(n) for n in names)))
    return p

def main():
    p=argparse.ArgumentParser()
    p.add_argument("binary",nargs="?",type=pathlib.Path,default=ROOT/"pv2-codec")
    p.add_argument("--go-fixture",type=pathlib.Path,default=ROOT/"go-fixture")
    p.add_argument("--go-pack-fixture",type=pathlib.Path,default=ROOT/"go-pack-fixture")
    p.add_argument("--report",type=pathlib.Path)
    args=p.parse_args();binary=args.binary.resolve(strict=True);go=args.go_fixture.resolve(strict=True);packer=args.go_pack_fixture.resolve(strict=True)
    by_name={v["name"]:v for v in json.loads((ROOT/"testdata/v2.json").read_bytes())["vectors"]}
    wire=bytes.fromhex(by_name["chunk-a"]["wire_hex"]);id=address(wire)
    cases=[]
    with tempfile.TemporaryDirectory(prefix="pv2-packs-") as t:
        temp=pathlib.Path(t)
        def root(label):
            x=temp/label;init(x);return x
        def test(label,r,id,expected="ok",command="verify-graph",want=None,stable=True):
            before=snapshot(r) if stable else None
            run=invoke(binary,command,r,id)
            if expected=="ok":
                good=run.returncode==0 and not run.stderr and (run.stdout==want if want is not None else run.stdout.startswith(b"ok\t"))
            elif expected=="reject":
                good=run.returncode!=0 and not run.stdout
            else:
                good=run.returncode==1 and not run.stdout and run.stderr.strip()==expected.encode()
            if stable:good=good and snapshot(r)==before
            cases.append({"name":label,"pass":bool(good),"stderr":run.stderr.decode(errors="replace")[:160],"returncode":run.returncode})
        def pack(r,mode="auto"):
            o=subprocess.check_output([str(packer),str(r),mode],text=True).split()
            return o[0],int(o[1]),int(o[2])
        def drop(r):
            for f in (r/".pebble"/"objects").glob("*.obj"):f.unlink()
        def fixture(label,loose=False):
            r=temp/label;r.mkdir()
            tip=subprocess.check_output([str(go),str(r)],text=True).strip()
            wires={address(f.read_bytes()):f.read_bytes() for f in (r/".pebble"/"objects").glob("*.obj")}
            name,nraw,nzlib=pack(r);assert nraw>0 and nzlib>0
            if not loose:drop(r)
            return r,tip,name,wires
        r,tip,name,wires=fixture("go-mixed-packed")
        test("Go raw/zlib packed-only graph",r,tip)
        for i,(oid,w) in enumerate(wires.items()):test(f"Go packed-only copy {i}",r,oid,command="copy-object",want=w)
        r,tip,name,wires=fixture("go-mixed-plus-loose",True)
        test("matching loose+pack",r,tip)
        # Multiple physical copies of every object. Reader must verify both.
        second,*_=pack(r,"raw");assert name!=second
        test("matching loose+two packs",r,tip)
        drop(r);test("matching two packed copies",r,tip)
        for mode in ("absent","checksum","offset","oversize"):
            r,tip,name,_=fixture("index-"+mode);idx=r/".pebble"/f"pack-{name}.idx"
            if mode=="absent":idx.unlink()
            elif mode=="checksum":
                b=bytearray(idx.read_bytes());b[-1]^=1;idx.write_bytes(b)
            elif mode=="offset":
                b=bytearray(idx.read_bytes()[:-32]);b[94:102]=U64(1);idx.write_bytes(checked(b))
            else:
                with idx.open("wb") as f:f.truncate(44+58*100000+33)
            test("read-only index recovery "+mode,r,tip)
        for mode in ("absent","lagging","checksum","oversize","unknown","duplicate","order"):
            r,tip,name,_=fixture("catalog-"+mode);cat=r/".pebble"/"pack-catalog"
            if mode=="absent":cat.unlink()
            elif mode=="lagging":cat.write_bytes(checked(CAT+U32(0)))
            elif mode=="checksum":
                b=bytearray(cat.read_bytes());b[-1]^=1;cat.write_bytes(b)
            elif mode=="oversize":cat.write_bytes(bytes(12+32*1024+33))
            elif mode=="unknown":cat.write_bytes(checked(CAT+U32(1)+bytes(32)))
            elif mode=="duplicate":cat.write_bytes(checked(CAT+U32(2)+bytes.fromhex(name)*2))
            else:cat.write_bytes(checked(CAT+U32(2)+bytes.fromhex(name)+bytes(32)))
            test("catalog "+mode,r,tip,"ok" if mode in ("absent","lagging") else "reject")
        # Pinned Go corpus, all eight graph-only failures + a shared-page
        # and ordered-merge case, packed with independent Go zlib framing.
        for label in sorted(GRAPH|{"manifest-repeated-page","commit-merge","tag-nested","tree-symlink","manifest-empty"}):
            r=root("golden-"+label);seen=set()
            def add(n):
                if n in seen:return
                seen.add(n);v=by_name[n];put(r,bytes.fromhex(v["wire_hex"]))
                for dep in v.get("dependencies",[]):add(dep)
            add(label);v=by_name[label];pack(r,"zlib");drop(r)
            test("packed golden "+label,r,v["id"],v["error"] or "ok")
        r,tip,name,_=fixture("corrupt-physical",True)
        path=r/".pebble"/f"pack-{name}.pack";bad=bytearray(path.read_bytes());bad[-33]^=1;path.write_bytes(bad)
        test("corrupt pack cannot be masked by loose",r,tip,"pack-checksum")
        for mode in ("pack","idx","catalog"):
            r,tip,name,_=fixture("symlink-"+mode)
            path=(r/".pebble"/"pack-catalog") if mode=="catalog" else (r/".pebble"/f"pack-{name}.{mode}")
            external=temp/f"outside-{mode}";path.rename(external);path.symlink_to(external)
            test("symlink physical "+mode,r,tip,"reject")
        r,tip,name,_=fixture("orphan-idx");(r/".pebble"/f"pack-{name}.pack").unlink();test("orphan index",r,tip,"pack-orphan-index")
        r=root("invalid-filename");(r/".pebble"/"pack-NOTHEX.pack").write_bytes(b"not-pack");test("invalid pack filename",r,id,"pack-filename")
        r=root("nonutf8-pack-filename");put(r,wire)
        fd=os.open(os.fsencode(r/".pebble")+b"/pack-\xff",os.O_CREAT|os.O_WRONLY,0o600);os.close(fd)
        test("malformed UTF8 pack namespace cannot hide behind loose",r,id,"pack-filename")
        r=root("nonutf8-unrelated");put(r,wire)
        fd=os.open(os.fsencode(r/".pebble")+b"/unrelated-\xff",os.O_CREAT|os.O_WRONLY,0o600);os.close(fd)
        test("non-pack nonUTF8 unrelated name ignored",r,id)
        r=root("wrong-name");rec=write_record(wire)
        path=publish(r,MAGIC+U32(1)+rec,catalog=False);path.rename(r/".pebble"/("pack-"+"0"*64+".pack"))
        test("physical digest name mismatch",r,id,"pack-checksum")
        good=write_record(wire);wrong=bytes([wire[4]])+bytes([sha(wire)[0]^1])+sha(wire)[1:]
        typed=wire[:4]+b"\x04"+wire[5:]
        malformed={
          "truncated":MAGIC+U32(1)+good[:-1],
          "trailing":MAGIC+U32(1)+good+b"\x00",
          "misaddressed":MAGIC+U32(1)+write_record(wire,link=wrong),
          "typed-kind":MAGIC+U32(1)+write_record(wire,stored=typed),
          "oversize-raw":MAGIC+U32(1)+write_record(wire,raw=(8<<20)+14),
          "unknown-codec":MAGIC+U32(1)+write_record(wire,codec=2,stored=wire),
          "compressed-bomb":MAGIC+U32(1)+write_record(wire,codec=1,stored=zlib.compress(b"a"*(1<<20))),
          "compressed-trailing":MAGIC+U32(1)+write_record(wire,codec=1,stored=zlib.compress(wire)+b"\0"),
          "compressed-concatenated":MAGIC+U32(1)+write_record(wire,codec=1,stored=zlib.compress(wire)+zlib.compress(b"extra")),
          "compressed-bad-adler":MAGIC+U32(1)+write_record(wire,codec=1,stored=zlib.compress(wire)[:-1]+bytes([zlib.compress(wire)[-1]^1])),
          "compressed-short-raw":MAGIC+U32(1)+write_record(wire,codec=1,raw=len(wire)+1),
          "duplicate":MAGIC+U32(2)+good+good,
          "zero-count":MAGIC+U32(0),
          "zero-stored":MAGIC+U32(1)+write_record(wire,codec=1,stored=b""),
          "oversize-count":MAGIC+U32(100001)+good,
        }
        for label,body in malformed.items():
            r=root("malformed-"+label);publish(r,body,catalog=False)
            test("malformed "+label,r,id,"reject",command="copy-object")
        r=root("logical-corrupt-with-valid-index-and-loose");put(r,wire)
        corrupt=write_record(wire,stored=wire[:-1]+b"B");publish(r,MAGIC+U32(1)+corrupt,records=[corrupt])
        test("logical corrupt pack with valid index masked by loose is refused",r,id,"address")
        r=root("logical-corrupt-duplicate");publish(r,MAGIC+U32(1)+good,records=[good]);publish(r,MAGIC+U32(1)+corrupt,records=[corrupt])
        test("corrupt duplicate packed copy with correct physical checksum",r,id,"address")
        r=root("logical-corrupt-loose");publish(r,MAGIC+U32(1)+good,records=[good]);path=put(r,wire);path.write_bytes(wire[:-1]+b"B")
        test("good pack cannot mask corrupt loose",r,id,"address")
        # Physical lengths rejected before allocation, including a sparse 1GiB file.
        for size in (0,43,(1<<30)+1):
            r=root("physical-size-"+str(size));path=r/".pebble"/("pack-"+"0"*64+".pack")
            with path.open("wb") as f:f.truncate(size)
            test(f"physical pack size {size}",r,id,"pack-size",stable=False)
            assert path.stat().st_size==size
    result={"pass":sum(v["pass"] for v in cases),"tested":len(cases),"cases":cases}
    print(json.dumps({k:v for k,v in result.items() if k!="cases"},indent=2))
    for v in cases:
        if not v["pass"]:print("FAILED",v)
    if args.report:args.report.write_text(json.dumps(result,indent=2)+"\n")
    return int(result["pass"]!=result["tested"])
if __name__=="__main__":raise SystemExit(main())
