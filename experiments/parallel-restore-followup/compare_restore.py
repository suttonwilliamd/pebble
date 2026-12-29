#!/usr/bin/env python3
"""Three-way actual CLI restore, with disposable, identical five-revision fixtures."""
import argparse, hashlib, json, os, random, shutil, statistics, subprocess, time
from pathlib import Path
from compare_graph import digest, metadata

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--baseline",type=Path,required=True)
    p.add_argument("--candidate",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--runs",type=int,default=3)
    a=p.parse_args()
    source=a.source.resolve()
    assert source.parent.name=="fresh-end-to-end" and source.name=="pebble-1"
    git_source=source.with_name("git-1")
    out=a.out.resolve();out.mkdir(exist_ok=False,parents=True)
    dirs={"current_five_patch":source,"restore_candidate":source,"git":git_source}
    bins={"current_five_patch":a.baseline.resolve(),"restore_candidate":a.candidate.resolve(),"git":Path(shutil.which("git"))}
    repos={name:out/name for name in bins}
    env={k:v for k,v in os.environ.items() if not k.startswith(("GIT_","PEBBLE_"))}
    for d in ("tmp","home"): (out/d).mkdir()
    env.update(HOME=str(out/"home"),TMPDIR=str(out/"tmp"),LANG="C",LC_ALL="C",TZ="UTC",GIT_CONFIG_NOSYSTEM="1",PEBBLE_AUTHOR="Benchmark",PEBBLE_EMAIL="benchmark@example.invalid")
    asset=source/"assets/scene.bin";wanted=digest(asset);original_metadata=metadata(source)
    assert digest(git_source/"assets/scene.bin")==wanted
    for name,repo in repos.items():
        shutil.copytree(dirs[name],repo,symlinks=True)
        if name!="git": assert metadata(repo)==original_metadata
    def gitcmd(*args):
        return subprocess.check_output([str(bins["git"]),*args],cwd=repos["git"],env=env)
    git_before=gitcmd("rev-list","--all")
    assert len(git_before.splitlines())==5 and not gitcmd("status","--porcelain")
    rng=random.Random(20261228)
    stdout=None
    def run(name):
        nonlocal stdout
        repo=repos[name];p=repo/"assets/scene.bin"
        assert digest(p)==wanted
        with p.open("r+b") as f:
            b=f.read(1);f.seek(0);f.write(bytes([b[0]^255]))
        start=time.perf_counter_ns()
        r=subprocess.run([str(bins[name]),"restore","assets/scene.bin"],cwd=repo,env=env,capture_output=True)
        elapsed=(time.perf_counter_ns()-start)/1e9
        assert r.returncode==0 and not r.stderr,(name,r.stderr)
        assert digest(p)==wanted
        if name=="git": assert gitcmd("rev-list","--all")==git_before and not gitcmd("status","--porcelain")
        else:
            assert metadata(repo)==original_metadata and not (repo/".pebble/worktree-journal").exists()
            if stdout is None:stdout=r.stdout
            else:assert stdout==r.stdout
        return elapsed
    for name in bins:run(name)
    raw={name:[] for name in bins}
    for i in range(a.runs):
        order=list(bins);rng.shuffle(order)
        for name in order:
            sec=run(name);raw[name].append(sec);print(name,i+1,round(sec,6),flush=True)
    results={name:{"samples_s":vals,"median_s":statistics.median(vals),"min_s":min(vals),"max_s":max(vals)} for name,vals in raw.items()}
    (out/"report.json").write_text(json.dumps({"method":"Initial 16MiB asset and 64 source-like files plus four sparse edit commits. Existing disposable completed fixture copies, one warmup per implementation, randomized interleaved order, CLI startup included. Every restore flips a byte and restores exact SHA256. Go compares canonical metadata and stdout; Git verifies all-history commit IDs and clean status. Only CLI elapsed interval included. No evicted cache, Git defaults.","runs":a.runs,"results":results,"asset_sha256":wanted,"metadata_verified":True,"restored_bytes_equal":True},indent=2)+"\n")
if __name__=="__main__":main()
