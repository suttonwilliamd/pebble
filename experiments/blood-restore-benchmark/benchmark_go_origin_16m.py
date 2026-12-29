#!/usr/bin/env python3
"""16 MiB matched restore-only comparison, same Go-origin logical/physical store.

The two Blood variants restore compatible loose five-patch Go history,
NOT native Blood ingestion at this size. Timed command semantics exact.
"""
import argparse, json, pathlib, random, shutil, subprocess, time, platform
from benchmark_restore import common,run,save,dirty,setup,graph_ids,meta_snapshot,verify,ASSET,BLOOD_SHA,GO_SHA
P=pathlib.Path
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--out",type=P,required=True);p.add_argument("--baseline",type=P,required=True);p.add_argument("--origin",type=P,required=True);p.add_argument("--candidate-helper",type=P,required=True);p.add_argument("--go-original",type=P,required=True);p.add_argument("--go-optimized",type=P,required=True);p.add_argument("--prepare",action="store_true");p.add_argument("--approved-timing",action="store_true");p.add_argument("--verify-only",action="store_true");a=p.parse_args()
    out=a.out.resolve();origin=a.origin.resolve();base=a.baseline.resolve();seed=origin/"seed.bin"
    expect_report=json.load(open(origin/"report.json"));assert expect_report["dataset"]["binary_bytes"]==16<<20
    assert common.digest(seed)==expect_report["dataset"]["initial_asset_sha256"];expected=common.expected_history(seed,4)
    tools=("git","go_optimized","blood_frozen","blood_session")
    original=a.go_original.resolve();optimized=a.go_optimized.resolve();git=P(shutil.which("git")).resolve()
    if a.prepare:
        out.mkdir();env=common.environment(out/"home",out/"tmp")
        bundles={}
        for v in ("blood_frozen","blood_session"):
            b=out/(v+"-bin");shutil.copytree(base/"native-bundle",b)
            if v=="blood_session":shutil.copy2(a.candidate_helper,b/"pebble-nestedrestore")
            bundles[v]=b
        hashes={k:{f.name:common.digest(f) for f in sorted(v.iterdir())} for k,v in bundles.items()}
        report={"dataset":expect_report["dataset"],"conditions":{"blood_source_commit":BLOOD_SHA,"go_base":GO_SHA,"go_origin":"exact separate qualified five-patch Go fresh history, 3 independent previously generated synthetic repos; each tool gets independent immutable clone for corresponding trial; Git recreated loose stock from same seed and selected files","blood_scope":"restore-only on identical Go-origin loose histories; no claim of native 16MiB history ingestion, no raw-packed Blood comparison at 16MiB","session_candidate":"isolated guarded single materialization session, same public launcher; no other helper change","binary_sha256":{"git":common.digest(git),"go_original":common.digest(original),"go_optimized":common.digest(optimized),"bundles":hashes},"timing":"process startup+public native exec+full ordinary restore including durability barriers, one-byte dirty edit outside timer; serialized randomized n3 per tool, no cache eviction or CPU pinning","machine":platform.machine(),"kernel":platform.release()},"prepared":False,"timing_complete":False,"verified":False,"samples":[]}
        report["dataset"]["final_asset_sha256"]=expected[-1][ASSET];save(out/"report.json",report)
        for i in range(1,4):
            setup("git",out/f"git-{i}"/"repo",seed,env,{"git":git})
            source=origin/f"pebble-{i}"
            source_meta=meta_snapshot(source);assert common.digest(source/ASSET)==expected[-1][ASSET]
            for v in tools[1:]:
                root=out/f"{v}-{i}";root.mkdir();repo=root/"repo";shutil.copytree(source,repo)
                assert meta_snapshot(repo)==source_meta
            print("prepared",i,flush=True)
        report["prepared"]=True;save(out/"report.json",report);return
    report=json.load(open(out/"report.json"));assert report["prepared"]
    env={k:v for k,v in __import__('os').environ.items() if not k.startswith(("GIT_","PEBBLE_"))}
    env.update(HOME=str(out/"home"),TMPDIR=str(out/"tmp"),LANG="C",LC_ALL="C",TZ="UTC",GIT_CONFIG_NOSYSTEM="1",GIT_CONFIG_GLOBAL="/dev/null")
    for k in ("go_original","go_optimized","git"):assert report["conditions"]["binary_sha256"][k]==common.digest({"go_original":original,"go_optimized":optimized,"git":git}[k])
    for v in tools[2:]:assert {f.name:common.digest(f) for f in sorted((out/(v+"-bin")).iterdir())}==report["conditions"]["binary_sha256"]["bundles"][v]
    if not a.verify_only:
        assert a.approved_timing and not report["timing_complete"] and not report["samples"]
        rng=random.Random(20261228)
        for i in range(1,4):
            order=list(tools);rng.shuffle(order)
            for tool in order:
                repo=out/f"{tool}-{i}"/"repo"
                before=meta_snapshot(repo) if tool!="git" else None;asset=repo/ASSET;assert common.digest(asset)==expected[-1][ASSET]
                dirty(repo);assert common.digest(asset)!=expected[-1][ASSET]
                argv=[git,"restore","--",ASSET] if tool=="git" else [optimized,"restore",ASSET] if tool=="go_optimized" else [out/(tool+"-bin")/"pebble-blood","restore",repo,"HEAD",ASSET]
                elapsed,r=run(argv,repo,env,timeout=120)
                assert common.digest(asset)==expected[-1][ASSET]
                if before is not None:assert meta_snapshot(repo)==before and not (repo/".pebble/worktree-journal").exists()
                report["samples"].append({"tool":tool,"trial":i,"restore_s":elapsed,"restored_sha256":common.digest(asset),"logical_metadata_unchanged":before is not None})
                print(tool,i,elapsed,flush=True);save(out/"report.json",report)
        report["timing_complete"]=True;report["summaries"]={v:common.stats([r["restore_s"] for r in report["samples"] if r["tool"]==v]) for v in tools};save(out/"report.json",report);print("TIMING COMPLETE",flush=True);return
    assert report["timing_complete"]
    vs=[]
    for i in range(1,4):
        source=origin/f"pebble-{i}";refmeta=meta_snapshot(source)
        for tool in tools:
            repo=out/f"{tool}-{i}"/"repo"
            if tool=="git":
                bins={"git":git,"go_original":original};id=graph_ids("git",repo,bins,env)
                result=verify("git",repo,expected,bins,env,id,None)
            else:
                assert meta_snapshot(repo)==refmeta
                # Same exact independent old Go reader as prior qualified lane;
                # restore did not change a single immutable byte. Verify all
                # historical changed files again on every timed copy.
                bins={"go_original":original,"go_optimized":optimized}
                id=graph_ids("go_optimized",source,bins,env)
                result=verify("go_optimized",repo,expected,bins,env,id,refmeta)
            vs.append({"tool":tool,"trial":i,**result});report["verification"]=vs;save(out/"report.json",report);print("verified",tool,i,flush=True)
    report["verified"]=True;save(out/"report.json",report);print(json.dumps(report["summaries"],indent=2))
if __name__=="__main__":main()
