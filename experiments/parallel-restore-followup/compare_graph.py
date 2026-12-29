#!/usr/bin/env python3
"""Same-files, interleaved graph/read comparison for the combined candidate."""
import argparse, hashlib, json, os, random, shutil, statistics, subprocess, time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def digest(p):
    with p.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def metadata(repo):
    base=repo/".pebble"
    paths=[base/x for x in ("HEAD","index","format")]+list((base/"objects").glob("*.obj"))+list((base/"refs").glob("*.ref"))
    h=hashlib.sha256()
    for p in sorted(paths):
        h.update(str(p.relative_to(base)).encode()+b"\0")
        h.update(bytes.fromhex(digest(p)))
    return h.hexdigest()
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--source",type=Path, required=True,help="Completed synthetic five-history fixture")
    p.add_argument("--baseline",type=Path,required=True)
    p.add_argument("--candidate",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--runs",type=int,default=3)
    a=p.parse_args()
    source=a.source.resolve()
    if source.parent.name not in ("run-16m","fresh-end-to-end") or not source.name.startswith("pebble-"): raise ValueError("source must be a disposable benchmark fixture")
    out=a.out.resolve();out.mkdir(exist_ok=False,parents=True)
    bins={"current_five_patch":a.baseline.resolve(),"restore_candidate":a.candidate.resolve()}
    repos={name:out/name for name in bins}
    env={k:v for k,v in os.environ.items() if not k.startswith(("GIT_","PEBBLE_"))}
    for d in ("tmp","home"): (out/d).mkdir()
    env.update(HOME=str(out/"home"),TMPDIR=str(out/"tmp"),LANG="C",LC_ALL="C",TZ="UTC",PEBBLE_AUTHOR="Benchmark",PEBBLE_EMAIL="benchmark@example.invalid")
    asset=source/"assets/scene.bin";wanted=digest(asset);original_metadata=metadata(source)
    for name,repo in repos.items():
        shutil.copytree(source,repo,symlinks=True)
        assert metadata(repo)==original_metadata
    results={name:{} for name in bins};stdout={};rng=random.Random(20261228)
    def run(name,kind):
        repo=repos[name]; p=repo/"assets/scene.bin"
        assert digest(p)==wanted
        if kind=="restore":
            with p.open("r+b") as f:
                b=f.read(1);f.seek(0);f.write(bytes([b[0]^255]))
        args=["restore","assets/scene.bin"] if kind=="restore" else [kind]
        start=time.perf_counter_ns()
        r=subprocess.run([str(bins[name]),*args],cwd=repo,env=env,capture_output=True)
        elapsed=(time.perf_counter_ns()-start)/1e9
        assert r.returncode==0 and not r.stderr,(name,kind,r.stderr)
        assert digest(p)==wanted and metadata(repo)==original_metadata
        assert not (repo/".pebble/worktree-journal").exists()
        if kind not in stdout:stdout[kind]=r.stdout
        else:assert stdout[kind]==r.stdout
        return elapsed
    for kind in ("restore","status","fsck"):
        for name in bins:run(name,kind)
        raw={name:[] for name in bins}
        for i in range(a.runs):
            order=list(bins);rng.shuffle(order)
            for name in order:
                sec=run(name,kind);raw[name].append(sec);print(kind,name,i+1,round(sec,4),flush=True)
        for name,vals in raw.items():
            results[name][kind]={"samples_s":vals,"median_s":statistics.median(vals),"min_s":min(vals),"max_s":max(vals)}
        (out/"report.json").write_text(json.dumps({"method":"Five-history 16MiB binary + 64 source-like files. Identical completed repo copies, one warmup per implementation per operation, randomized interleaved order, CLI startup included. Every restore flips a byte and restores exact SHA256. All operations check asset SHA256, canonical metadata digest, and same stdout. Timed interval only CLI.","runs":a.runs,"results":results,"metadata_verified":True,"all_stdout_equal":True,"restored_bytes_equal":True},indent=2)+"\n")
if __name__=="__main__": main()
