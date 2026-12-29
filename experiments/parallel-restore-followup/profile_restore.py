#!/usr/bin/env python3
import argparse, hashlib, json, os, pathlib, shutil, subprocess, time
from compare_graph import metadata
p=argparse.ArgumentParser();p.add_argument("--source",required=True,type=pathlib.Path);p.add_argument("--binary",required=True,type=pathlib.Path);p.add_argument("--out",required=True,type=pathlib.Path);a=p.parse_args()
source=a.source.resolve(); assert source.parent.name in ("run-16m","fresh-end-to-end") and source.name.startswith("pebble-")
out=a.out.resolve();out.mkdir(exist_ok=False,parents=True);repo=out/"repo";shutil.copytree(source,repo,symlinks=True)
asset=repo/"assets/scene.bin"
def digest(p):
 with p.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
wanted=digest(source/"assets/scene.bin");before=metadata(source)
assert digest(asset)==wanted and metadata(repo)==before
with asset.open("r+b") as f:
 b=f.read(1);f.seek(0);f.write(bytes([b[0]^255]))
env={k:v for k,v in os.environ.items() if not k.startswith(("GIT_","PEBBLE_"))}
for d in ("tmp","home"): (out/d).mkdir()
env.update(HOME=str(out/"home"),TMPDIR=str(out/"tmp"),LANG="C",LC_ALL="C",TZ="UTC",PEBBLE_AUTHOR="Benchmark",PEBBLE_EMAIL="benchmark@example.invalid",PEBBLE_CPU_PROFILE=str(out/"cpu.pprof"))
start=time.perf_counter_ns()
r=subprocess.run([str(a.binary.resolve()),"restore","assets/scene.bin"],cwd=repo,env=env,capture_output=True)
elapsed=(time.perf_counter_ns()-start)/1e9
assert r.returncode==0 and not r.stderr,(r.returncode,r.stderr)
assert digest(asset)==wanted and metadata(repo)==before and not (repo/".pebble/worktree-journal").exists()
(out/"profile-result.json").write_text(json.dumps({"wall_s_instrumented":elapsed,"restore_verified":True,"metadata_verified":True,"source":"current five-patch completed synthetic 16MiB+64 source files, five revisions; one dirty byte flipped; startup included; CPU profiler overhead separate"},indent=2)+"\n")
print("instrumented restore seconds",elapsed)
