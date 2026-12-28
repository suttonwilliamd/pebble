#!/usr/bin/env python3
"""Actual native release binaries, synthetic completed five-history copies only.
LD_PRELOAD diagnostics preserve operations and count libc calls. Prefix trials
use existing injected-failure hooks, never user repositories or skipped checks.
"""
import argparse, hashlib, json, os, random, resource, runpy, shutil, statistics, subprocess, time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
BLOOD=Path(os.environ["PEBBLE_BLOOD_PORT"]).resolve()
BENCH=Path(os.environ.get("PEBBLE_FIRST_BENCH",str(ROOT.parent/"blood-native-first"))).resolve()
H=runpy.run_path(str(BENCH/"benchmark_native.py"))
SOURCE=BENCH/"runs/native-1m/blood-1/repo"
MEASURED=BENCH/"runs/native-1m/report.json"
EXES={
    "add":BLOOD/"add-workflow/pebble-native-add",
    "intent":BLOOD/"commit-intent/pebble-commitintent",
    "pack":BLOOD/"pack-append/pebble-packappend",
    "commit":BLOOD/"commit-writer/pebble-commitwriter",
    "reader":BLOOD/"format/pv2-codec",
}
KEYS={"add":"blood_add","intent":"blood_intent","pack":"blood_packappend","commit":"blood_commit","reader":"blood_reader"}
PIN=ROOT/"io_profile.so"
SELECT=["assets/scene.bin","src/file000.py"]
IDENTITY=H["identity"](5,"profile synthetic next edit")
ADD_PREFIXES=["after-enable","after-transport","after-bundle","before-pack","after-pack","before-stage","after-stage","complete"]
COMMIT_PREFIXES=["writer-locked","old-file-sync","packs-barrier","commit-publish","commit-prepared","commit-published","cleanup-durable","complete"]

def sha(p):return H["digest"](p)
def edit(repo):
    p=repo/"assets/scene.bin"
    with p.open("r+b") as f:
        f.seek(349525+4096);b=f.read(4096);f.seek(349525+4096);f.write(bytes(x^0xa5 for x in b))
    with (repo/"src/file000.py").open("ab") as f:f.write(b"# profile synthetic next edit\n")
def run(args,cwd,env,expect_fail=False,profile=None,stage=None):
    e=env.copy()
    if profile:
        e["LD_PRELOAD"]=str(PIN);e["PEBBLE_IO_PROFILE"]=str(profile)
    usage0=resource.getrusage(resource.RUSAGE_CHILDREN)
    start=time.perf_counter_ns()
    p=subprocess.run([str(x) for x in args],cwd=cwd,env=e,capture_output=True,timeout=120)
    wall=(time.perf_counter_ns()-start)/1e9
    usage1=resource.getrusage(resource.RUSAGE_CHILDREN)
    if expect_fail:
        if p.returncode not in (1,3) or b"injected-failure" not in p.stderr or (stage and stage.encode() not in p.stderr):
            raise RuntimeError(("unexpected failure seam",stage,p.returncode,p.stderr[-500:],p.stdout[-500:]))
    elif p.returncode:
        raise RuntimeError(("expected success",p.returncode,p.stderr[-500:],p.stdout[-500:]))
    metric={"wall_s":wall,"user_cpu_s":usage1.ru_utime-usage0.ru_utime,"system_cpu_s":usage1.ru_stime-usage0.ru_stime,"returncode":p.returncode}
    if profile:metric["libc"]=json.loads(profile.read_text())
    return metric,p.stdout,p.stderr

def copyrepo(dest,source=SOURCE,edited=False):
    dest.mkdir()
    repo=dest/"repo";shutil.copytree(source,repo)
    if edited:edit(repo)
    return repo

def add_args(repo,intent,*flags):
    intent.mkdir()
    return [EXES["add"],"add",repo,intent,"--file",SELECT[0],"--file",SELECT[1],*flags]

def stage_and_prep(dest,env,profile=False):
    repo=copyrepo(dest,edited=True); profiles={}
    def call(phase,argv):
        metric,out,err=run(argv,repo,env,profile=dest/f"{phase}.json" if profile else None)
        profiles[phase]=metric
        if phase in ("add","pack"):metric["ack"]=out.decode(errors="replace").strip();metric["diagnostics"]=err.decode(errors="replace").strip()
        return out
    call("add",add_args(repo,dest/"intent"))
    wire=call("intent",[EXES["intent"],"wire",repo,*IDENTITY])
    batch=H["batch_one"](wire)
    (dest/"commit.batch").write_bytes(batch)
    call("pack",[EXES["pack"],"append",repo,dest/"commit.batch"])
    return repo,profiles

def complete(dest,env,profile=False):
    repo,metrics=stage_and_prep(dest,env,profile)
    m,out,err=run([EXES["commit"],"commit",repo,*IDENTITY],repo,env,profile=dest/"commit.json" if profile else None)
    m["ack"]=out.decode(errors="replace").strip();metrics["commit"]=m
    return repo,metrics

def canonical(repo):
    objs=H["packed_objects"](repo)
    base=repo/".pebble"
    metadata={p.name:sha(p) for p in base.glob("pack-*") if p.is_file()}
    metadata|={str(p.relative_to(base)):sha(p) for p in (base/"refs").iterdir() if p.is_file()}
    metadata|={name:sha(base/name) for name in ("HEAD","index","format")}
    return objs,metadata

def main():
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True)
    p.add_argument("--approved-timing",action="store_true");p.add_argument("--runs",type=int,default=3)
    a=p.parse_args()
    assert a.approved_timing and 1<=a.runs<=5
    original=json.loads(MEASURED.read_text())
    assert original["verified"] and original["conditions"]["blood_source_commit"]=="ec469aac7afb30e5cdcfb4355dc68153bb586d44"
    exe_hashes={k:sha(v) for k,v in EXES.items()}
    assert all(exe_hashes[k]==original["conditions"]["binary_sha256"][KEYS[k]] for k in EXES)
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    env=H["environment"](out/"home",out/"tmp")
    env.pop("LD_PRELOAD",None);env.pop("PEBBLE_IO_PROFILE",None)
    rng=random.Random(20261228)
    report={"source":"completed verified native 1MiB five-revision synthetic repo, add one extra 4KiB deterministic edit and source line (sixth revision); no user data",
            "native_binary_sha256":exe_hashes,"profile_method":"original exact release binaries with LD_PRELOAD libc-call counters; real call/return preserved; direct/hidden syscall paths not counted. Time inside libc wrappers inclusive, not pure syscall kernel time; instrumented wall excluded from release comparison. Uninstrumented fault-prefix trials independent repo copies, cumulative elapsed estimates include process startup, failure handling, and noise.",
            "profile":{},"prefix":{"add":{},"commit":{}},"verified":False}
    def save(): (out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
    # Matched uninstrumented control and instrumented full workflow.
    control,cm=complete(out/"control",env)
    traced,tm=complete(out/"instrumented",env,True)
    report["profile"]={"control":cm,"instrumented":tm}
    # Complete exact independent canonical equality (includes same frozen commit ID).
    assert canonical(control)==canonical(traced)
    for path in SELECT:assert sha(control/path)==sha(traced/path)
    report["instrumentation_canonical_equal"]=True
    print("full profile",[(k,round(cm[k]["wall_s"],4),round(tm[k]["wall_s"],4)) for k in cm],flush=True);save()
    # Commit prefix source contains exact prepublished immutable commit object
    # and still staged index; no branch publication.
    prep,_=stage_and_prep(out/"prepared-source",env)
    for phase,labels,source in (("add",ADD_PREFIXES,SOURCE),("commit",COMMIT_PREFIXES,prep)):
        raw={name:[] for name in labels}
        for i in range(a.runs):
            order=list(labels);rng.shuffle(order)
            for stage in order:
                dest=out/f"{phase}-{i+1}-{stage}"
                repo=copyrepo(dest,source,edited=phase=="add")
                fault=stage!="complete"
                flags=[f"--fail={stage}"] if fault else []
                if phase=="add":argv=add_args(repo,dest/"intent",*flags)
                else:argv=[EXES["commit"],"commit",repo,*IDENTITY,*flags]
                metric,_,_=run(argv,repo,env,expect_fail=fault,stage=stage)
                raw[stage].append(metric)
                print("prefix",phase,i+1,stage,round(metric["wall_s"],4),flush=True)
        report["prefix"][phase]={label:{"samples":vals,"median_s":statistics.median(x["wall_s"] for x in vals),
                                       "min_s":min(x["wall_s"] for x in vals),"max_s":max(x["wall_s"] for x in vals)}
                                 for label,vals in raw.items()}
        save()
    # No historical speed measurement. Actual native reader proves both
    # diagnostic and control commits/graphs; profile cannot alter output.
    for name,repo in (("control",control),("instrumented",traced)):
        _,history,_=run([EXES["reader"],"history",repo],repo,env)
        ids=history.decode().splitlines();assert len(ids)==6
        run([EXES["reader"],"verify-graph",repo,ids[0]],repo,env)
        report[name+"_history"]=ids
    assert report["control_history"]==report["instrumented_history"]
    assert all(sha(EXES[k])==exe_hashes[k] for k in EXES)
    report["verified"]=True;save()
    print("profile complete and matched control verified",flush=True)
if __name__=="__main__":main()
