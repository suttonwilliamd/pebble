#!/usr/bin/env python3
"""Read-only loose graph checks, synthetic roots only. No real repo access."""
import argparse, hashlib, json, os, pathlib, shutil, stat, subprocess, tempfile
ROOT=pathlib.Path(__file__).resolve().parent
KINDS={1:"chunk",2:"manifest-page",3:"manifest",4:"tree",5:"commit",6:"tag"}
BOTH=b"pebble-format 2\nrequires filesystem-v1\nrequires staging-v1\n"
BARE=b"pebble-format 2\n"
GRAPH={"page-chunk-size-mismatch","manifest-wrong-page-length","manifest-wrong-checksum","manifest-partial-nonfinal","manifest-missing-page","commit-missing-parent","tree-link-empty-target","tree-link-nul-target"}

def address(wire):
    return f"pv2:{KINDS[wire[4]]}:sha256:{hashlib.sha256(wire).hexdigest()}"

def filename(wire): return f"{wire[4]:02x}-{hashlib.sha256(wire).hexdigest()}.obj"
def init(root,marker=BOTH):
    meta=root/".pebble";(meta/"objects").mkdir(parents=True);(meta/"refs").mkdir();(meta/"format").write_bytes(marker)
    return meta

def put(root,wire):
    p=root/".pebble"/"objects"/filename(wire);p.write_bytes(wire);return p

def snapshot(root):
    # File sizes and hashes; no symlink traversal and no atime comparisons.
    result={}
    for base,dirs,files in os.walk(root,followlinks=False):
        for n in dirs+files:
            p=pathlib.Path(base)/n;st=p.lstat()
            if stat.S_ISLNK(st.st_mode):value=("link",os.readlink(p))
            elif stat.S_ISREG(st.st_mode):value=("file",st.st_size,hashlib.sha256(p.read_bytes()).hexdigest())
            else:value=("other",stat.S_IFMT(st.st_mode))
            result[str(p.relative_to(root))]=value
    return result

def invoke(binary,*args):
    return subprocess.run([str(binary),*map(str,args)],capture_output=True,timeout=15)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("binary",nargs="?",type=pathlib.Path,default=ROOT/"pv2-codec")
    parser.add_argument("--report",type=pathlib.Path)
    parser.add_argument("--go-fixture",type=pathlib.Path,help="Optional compiled Go fixture generator")
    args=parser.parse_args();binary=args.binary.resolve(strict=True)
    corpus=json.loads((ROOT/"testdata/v2.json").read_bytes())["vectors"]
    by_name={v["name"]:v for v in corpus}
    checked=[]
    with tempfile.TemporaryDirectory(prefix="pv2-graphs-") as temp:
        temp=pathlib.Path(temp)
        root=temp/"fixture"
        def record(name,passed,run=None):
            checked.append({"name":name,"pass":bool(passed),"returncode":None if run is None else run.returncode,
                            "stderr":"" if run is None else run.stderr.decode(errors="replace")[:160]})
        def make(name,marker=BOTH):
            if root.exists():shutil.rmtree(root)
            init(root,marker)
            seen=set()
            def add(n):
                if n in seen:return
                seen.add(n)
                v=by_name[n]
                put(root,bytes.fromhex(v["wire_hex"]))
                for child in v.get("dependencies",[]):add(child)
            add(name)
            wire=bytes.fromhex(by_name[name]["wire_hex"])
            return wire,address(wire)
        for v in corpus:
            n=v["name"];w=bytes.fromhex(v["wire_hex"])
            if v.get("family") or len(w)<5 or w[4] not in KINDS or (v["error"] and n not in GRAPH):continue
            wire,id=make(n);before=snapshot(root)
            run=invoke(binary,"verify-graph",root,id)
            if n in GRAPH:
                passed=run.returncode==1 and run.stderr.strip()==v["error"].encode() and not run.stdout
            else:
                passed=run.returncode==0 and run.stdout.startswith(b"ok\t") and not run.stderr
            copy=invoke(binary,"copy-loose",root,id)
            passed=passed and copy.returncode==0 and copy.stdout==wire and not copy.stderr and snapshot(root)==before
            record(n,passed,run)
        wire,id=make("tree-symlink",BARE);run=invoke(binary,"verify-graph",root,id)
        record("filesystem-capability",run.returncode==1 and run.stderr.strip()==b"filesystem-capability",run)
        # Corrupt root, missing dependency, corrupt linked chunk.
        wire,id=make("commit-root")
        path=root/".pebble"/"objects"/filename(wire);path.write_bytes(wire[:-1]+bytes([wire[-1]^1]))
        run=invoke(binary,"verify-graph",root,id);record("corrupt-root",run.returncode!=0 and not run.stdout,run)
        wire,id=make("manifest-old")
        chunk=bytes.fromhex(by_name["chunk-a"]["wire_hex"])
        path=root/".pebble"/"objects"/filename(chunk);path.write_bytes(chunk[:-1]+b"B")
        run=invoke(binary,"verify-graph",root,id);record("corrupt-child",run.returncode==1 and run.stderr.strip()==b"address",run)
        path.unlink();run=invoke(binary,"verify-graph",root,id);record("missing-child",run.returncode==1 and run.stderr.strip()==b"missing",run)
        # Symlinks, FIFOs, metadata pack state, malformed marker. Never use
        # actual external files: sentinel contains only synthetic input.
        wire,id=make("chunk-a");path=root/".pebble"/"objects"/filename(wire);outside=temp/"outside.obj";outside.write_bytes(wire)
        path.unlink();path.symlink_to(outside);run=invoke(binary,"verify-graph",root,id)
        record("symlink-object",run.returncode!=0 and not run.stdout,run)
        path.unlink();os.mkfifo(path);run=invoke(binary,"verify-graph",root,id)
        record("fifo-object",run.returncode!=0 and not run.stdout,run);path.unlink()
        wire,id=make("chunk-a");meta=root/".pebble";(meta/"pack-catalog").write_bytes(b"bad")
        run=invoke(binary,"verify-graph",root,id)
        record("packed-repo-fail-closed",run.returncode==1 and run.stderr.strip()==b"pack-catalog-checksum-version",run)
        wire,id=make("chunk-a",b"pebble-format 1\n");run=invoke(binary,"verify-graph",root,id)
        record("legacy-marker-refused",run.returncode==1 and run.stderr.strip()==b"version",run)
        wire,id=make("chunk-a");meta=root/".pebble";(meta/"objects").rename(temp/"outside-objects");(meta/"objects").symlink_to(temp/"outside-objects",target_is_directory=True)
        run=invoke(binary,"verify-graph",root,id);record("symlink-objects-directory",run.returncode!=0 and not run.stdout,run)
        wire,id=make("chunk-a");meta=root/".pebble";meta.rename(temp/"outside-meta");meta.symlink_to(temp/"outside-meta",target_is_directory=True)
        run=invoke(binary,"verify-graph",root,id);record("symlink-meta-directory",run.returncode!=0 and not run.stdout,run)
        # Size is checked before allocating a sparse file.
        wire,id=make("chunk-a");path=root/".pebble"/"objects"/filename(wire)
        with path.open("wb") as stream:stream.truncate(9<<20)
        run=invoke(binary,"verify-graph",root,id);record("oversize-physical",run.returncode==1 and run.stderr.strip()==b"physical-length",run)
        # A 4097-edge native tag chain enforces the explicit depth bound even
        # though every individual canonical address is valid and acyclic.
        depth_root=temp/"deep";init(depth_root)
        current=b"PB2\x00\x01"+(0).to_bytes(8,"big");put(depth_root,current)
        text=lambda b:len(b).to_bytes(4,"big")+b
        identity=text(b"a")+text(b"a@example")+(0).to_bytes(8,"big")+(0).to_bytes(4,"big")+b"+0000"+text(b"")
        for i in range(4097):
            payload=text(b"deep")+bytes([current[4]])+hashlib.sha256(current).digest()+identity
            current=b"PB2\x00\x06"+len(payload).to_bytes(8,"big")+payload
            put(depth_root,current)
        run=invoke(binary,"verify-graph",depth_root,address(current))
        record("depth-bound",run.returncode==1 and run.stderr.strip()==b"graph-limit",run)
        # Parent symlinks are not a way to indirect the explicit repository path.
        ordinary=temp/"ordinary-parent";ordinary.mkdir();desc=ordinary/"repo";init(desc);put(desc,bytes.fromhex(by_name["chunk-a"]["wire_hex"]))
        alias=temp/"parent-alias";alias.symlink_to(ordinary,target_is_directory=True)
        run=invoke(binary,"verify-graph",alias/"repo",address(bytes.fromhex(by_name["chunk-a"]["wire_hex"])))
        record("symlink-root-ancestor",run.returncode==1 and run.stderr.strip()==b"unsafe-repository-path",run)
        if args.go_fixture:
            go_root=temp/"go-generated";go_root.mkdir()
            go=subprocess.run([str(args.go_fixture.resolve(strict=True)),str(go_root)],text=True,capture_output=True,check=True)
            go_id=go.stdout.strip();before=snapshot(go_root)
            run=invoke(binary,"verify-graph",go_root,go_id)
            record("independent-go-generated-graph",run.returncode==0 and run.stdout.startswith(b"ok\t7\t") and snapshot(go_root)==before,run)
            # PB12 graph accepted only with explicit staging.
            (go_root/".pebble"/"format").write_bytes(BARE)
            run=invoke(binary,"verify-graph",go_root,go_id)
            record("staging-capability",run.returncode==1 and run.stderr.strip()==b"staging-capability",run)
    result={"pass":sum(v["pass"] for v in checked),"tested":len(checked),"cases":checked}
    print(json.dumps({k:v for k,v in result.items() if k!="cases"},indent=2))
    for v in checked:
        if not v["pass"]:print("FAILED",v)
    if args.report:args.report.write_text(json.dumps(result,indent=2)+"\n")
    return int(result["pass"]!=result["tested"])
if __name__=="__main__":raise SystemExit(main())
