#!/usr/bin/env python3
"""Interleaved identical five-history copies; repeated add + commit only."""
import argparse,hashlib,json,os,random,shutil,statistics,subprocess,time
from pathlib import Path
from benchmark import digest
ROOT=Path(__file__).resolve().parent

def environment(d):
    e={k:v for k,v in os.environ.items() if not k.startswith(("GIT_","PEBBLE_"))}
    for p in ("home","tmp"):(d/p).mkdir(exist_ok=True)
    e.update(HOME=str(d/"home"),TMPDIR=str(d/"tmp"),PEBBLE_AUTHOR="Benchmark",PEBBLE_EMAIL="benchmark@example.invalid",LANG="C",LC_ALL="C",TZ="UTC")
    return e

def edit(repo):
    asset=repo/"assets/scene.bin";src=repo/"src/file000.py"
    with asset.open("r+b") as f:
        f.seek(5242880);b=f.read(4096);f.seek(5242880);f.write(bytes(x^0x5A for x in b))
    with src.open("a") as f:f.write("# synthetic next revision\n")
    return digest(asset),digest(src)

def metadata(repo):
    base=repo/".pebble"
    return {p.name:digest(p) for p in (base/"objects").glob("*.obj") if p.name[:2] in ("01","02","03","04")}|{name:digest(base/name) for name in ("HEAD","index","format")}

def one(bin,repo,env,profile=None):
    old=(digest(repo/"assets/scene.bin"),digest(repo/"src/file000.py"))
    new=edit(repo)
    def run(*args,phase=None):
        e=env.copy()
        if phase and profile:
            e.update(PEBBLE_COUNTER_PROFILE=str(profile/(phase+".json")),PEBBLE_CPU_PROFILE=str(profile/(phase+".pprof")))
        start=time.perf_counter_ns()
        p=subprocess.run([str(bin),*args],cwd=repo,env=e,capture_output=True)
        elapsed=(time.perf_counter_ns()-start)/1e9
        if p.returncode:raise RuntimeError((args,p.stderr.decode(errors="replace")))
        return elapsed,p.stdout
    run("status")
    add,output=run("add","assets/scene.bin","src/file000.py",phase="add")
    commit,_=run("commit","-m","synthetic next revision",phase="commit")
    for spec,wants in [("HEAD",new),("HEAD~1",old)]:
        for path,want in zip(("assets/scene.bin","src/file000.py"),wants):
            _,got=run("show",spec,"--",path)
            assert hashlib.sha256(got).hexdigest()==want
    _,out=run("status");assert b"Working tree clean" in out
    run("fsck")
    return {"add_s":add,"commit_s":commit,"combined_s":add+commit},metadata(repo),output

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--baseline",type=Path,required=True)
    p.add_argument("--candidate",type=Path,required=True)
    p.add_argument("--profile-bin",type=Path)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--runs",type=int,default=5)
    a=p.parse_args()
    source=a.source.resolve()
    if source.parent.name!="fresh-end-to-end" or not source.name.startswith("pebble-"):raise ValueError("require freshly generated disposable benchmark")
    out=a.out.resolve();out.mkdir(exist_ok=False,parents=True)
    bins={"five-patch":a.baseline.resolve(),"pin":a.candidate.resolve()}
    env=environment(out)
    if a.profile_bin:
        repo=out/"profile";shutil.copytree(source,repo)
        profile=out/"profiles";profile.mkdir()
        one(a.profile_bin.resolve(),repo,env,profile)
    rng=random.Random(20261228);raw={name:[] for name in bins}
    for i in range(-1,a.runs):
        names=list(bins);rng.shuffle(names)
        canonical={};outputs={}
        for name in names:
            repo=out/f"{name}-{i+1}";shutil.copytree(source,repo)
            result,canonical[name],outputs[name]=one(bins[name],repo,env)
            if i>=0:raw[name].append(result)
            print(name,"warmup" if i<0 else i+1,result,flush=True)
        assert canonical["five-patch"]==canonical["pin"],"noncommit canonical objects or neutral HEAD/index/format mismatch"
        assert outputs["five-patch"]==outputs["pin"],"add stdout mismatch"
    summary={}
    for name,rows in raw.items():
        summary[name]={}
        for key in ("add_s","commit_s","combined_s"):
            vals=[r[key] for r in rows]
            summary[name][key]={"samples_s":vals,"median_s":statistics.median(vals),"min_s":min(vals),"max_s":max(vals)}
    report={"method":"Fresh copies of same completed five-history 16MiB synthetic repository; identical deterministic extra 4KiB asset edit and one line append; warmup each then randomized interleaved n copies. Status before add; timings only actual add/commit CLI startup and execution. After commit both new and prior revision asset/source hashes, status and fsck checked; all noncommit canonical IDs and records plus neutral HEAD/index/format match across each pair.","runs":a.runs,"all_history_hashes_exact":True,"all_noncommit_objects_equal":True,"all_clean_status_fsck":True,"summaries":summary}
    (out/"report.json").write_text(json.dumps(report,indent=2)+"\n");print(json.dumps(report,indent=2))
if __name__=="__main__":main()
