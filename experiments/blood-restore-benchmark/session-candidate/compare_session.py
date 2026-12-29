#!/usr/bin/env python3
"""Paired public native restore on identical independently copied histories."""
import argparse, hashlib, json, os, pathlib, random, shutil, subprocess, time, statistics, sys
P=pathlib.Path;HERE=P(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent));from benchmark_restore import meta_snapshot,dirty,run,common
def main():
    p=argparse.ArgumentParser();p.add_argument("--baseline",type=P,required=True);p.add_argument("--candidate-helper",type=P,required=True);p.add_argument("--out",type=P,required=True);p.add_argument("--approved-timing",action="store_true");p.add_argument("--go",type=P,required=True);p.add_argument("--verify-only",action="store_true");a=p.parse_args()
    out=a.out.resolve();base=a.baseline.resolve();go=a.go.resolve();prior=json.load(open(base/"report.json"));assert prior["verified"]
    if not a.verify_only:
        assert a.approved_timing;out.mkdir()
        env=common.environment(out/"home",out/"tmp")
        for variant in ("frozen","session"):
            b=out/variant/"bin";b.parent.mkdir();shutil.copytree(base/"native-bundle",b)
            if variant=="session":shutil.copy2(a.candidate_helper,b/"pebble-nestedrestore")
            for i in range(1,4):shutil.copytree(base/f"blood-{i}/repo",out/variant/f"repo-{i}")
        report={"verified":False,"timing_complete":False,"dataset":prior["dataset"],"conditions":{"baseline_source":prior["conditions"]["blood_source_commit"],"variant":"isolated materialization session only; all other helper binaries identical","order":"paired interleaved randomized with independent clone per variant/trial","original_bench_verified":True,"binary_sha256":{v:{x.name:common.digest(x) for x in sorted((out/v/"bin").iterdir())} for v in ("frozen","session")},"no_cache_flush":True,"timing_scope":"actual public CLI native exec + complete durable single nested leaf restore; input setup, dirty edit and verification outside timer"},"samples":[]}
        rng=random.Random(20261228)
        for i in range(1,4):
            order=["frozen","session"];rng.shuffle(order)
            for v in order:
                repo=out/v/f"repo-{i}";before=meta_snapshot(repo);asset=repo/"assets/scene.bin";digest=common.digest(asset)
                assert digest==prior["dataset"]["final_asset_sha256"]
                dirty(repo);assert common.digest(asset)!=digest
                start=time.perf_counter_ns()
                r=subprocess.run([out/v/"bin/pebble-blood","restore",repo,"HEAD","assets/scene.bin"],cwd=repo,env=env,capture_output=True,timeout=120)
                elapsed=(time.perf_counter_ns()-start)/1e9
                assert r.returncode==0,(r.returncode,r.stderr)
                assert common.digest(asset)==digest and before==meta_snapshot(repo) and not (repo/".pebble/worktree-journal").exists()
                report["samples"].append({"variant":v,"trial":i,"restore_s":elapsed,"restored_sha256":digest,"immutable_metadata_unchanged":True,"journal_absent":True})
                print(v,i,elapsed,flush=True)
        report["timing_complete"]=True
        report["summaries"]={v:common.stats([r["restore_s"] for r in report["samples"] if r["variant"]==v]) for v in ("frozen","session")}
        (out/"report.json").write_text(json.dumps(report,indent=2)+"\n");print("TIMING COMPLETE",flush=True);return
    report=json.load(open(out/"report.json"));assert report["timing_complete"];expected=prior["dataset"]["final_asset_sha256"]
    vals=[]
    for v in ("frozen","session"):
        for i in range(1,4):
            r=out/v/f"repo-{i}";original=base/f"blood-{i}/repo"
            assert meta_snapshot(r)==meta_snapshot(original) and common.digest(r/"assets/scene.bin")==expected
            assert {x.name:common.digest(x) for x in sorted((out/v/"bin").iterdir())}==report["conditions"]["binary_sha256"][v]
            if v=="session":
                # Actual old Go fsck on each timed candidate. Full historical
                # bytes were independently verified by unchanged Go in exact
                # byte-identical input histories, all stored data remains same.
                g=subprocess.run([go,"fsck"],cwd=r,capture_output=True,timeout=180)
                assert g.returncode==0,(g.returncode,g.stderr)
                vals.append({"variant":v,"trial":i,"go_fsck":g.stdout.decode().strip(),"immutable_history_identical_to_verified_baseline":True})
            else:vals.append({"variant":v,"trial":i,"immutable_history_identical_to_verified_baseline":True})
    report["verification"]=vals;report["verified"]=True;(out/"report.json").write_text(json.dumps(report,indent=2)+"\n");print(json.dumps(report["summaries"],indent=2))
if __name__=="__main__":main()
