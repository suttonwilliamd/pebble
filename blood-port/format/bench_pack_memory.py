#!/usr/bin/env python3
"""Physical scan memory smoke benchmark (not Go-vs-Blood performance claim)."""
import argparse, json, pathlib, random, statistics, subprocess, tempfile
from check_graphs import ROOT, init, put, address, invoke
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--binary",type=pathlib.Path,default=ROOT/"pv2-codec")
    p.add_argument("--packer",type=pathlib.Path,default=ROOT/"go-pack-fixture")
    p.add_argument("--out",type=pathlib.Path)
    a=p.parse_args();rows=[]
    with tempfile.TemporaryDirectory(prefix="pv2-pack-bench-") as t:
        t=pathlib.Path(t);measure=t/"measure"
        subprocess.run(["gcc","-O2",str(ROOT/"pack_measure.c"),"-o",str(measure)],check=True)
        for count in (4,32):
            r=t/f"pack-{count}";init(r);rng=random.Random(20304);rootid=None
            for _ in range(count):
                data=rng.randbytes(1<<20)
                wire=b"PB2\x00\x01"+len(data).to_bytes(8,"big")+data
                put(r,wire)
                if rootid is None:rootid=address(wire)
            name,*_=subprocess.check_output([str(a.packer.resolve()),str(r),"raw"],text=True).split()
            pack=r/".pebble"/f"pack-{name}.pack"
            for f in (r/".pebble"/"objects").glob("*.obj"):f.unlink()
            command=[str(a.binary.resolve()),"copy-object",str(r),rootid]
            subprocess.run([str(measure),*command],capture_output=True,check=True)  # warmup
            runs=[json.loads(subprocess.check_output([str(measure),*command],text=True)) for _ in range(5)]
            rows.append({"physical_pack_bytes":pack.stat().st_size,"requested_logical_bytes":(1<<20)+13,
                         "runs":runs,"median_wall_s":statistics.median(v["wall_s"] for v in runs),
                         "median_rss_kib":statistics.median(v["rss_kib"] for v in runs)})
    result={"method":"synthetic raw-only packs, warm filesystem cache, 5 native wait4 runs per size; same 1MiB requested object","rows":rows}
    print(json.dumps(result,indent=2))
    if a.out:a.out.write_text(json.dumps(result,indent=2)+"\n")
if __name__=="__main__":main()
