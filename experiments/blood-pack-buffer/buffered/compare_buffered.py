#!/usr/bin/env python3
"""Paired actual native before/after on identical bounded verified workload."""
import argparse,hashlib,json,random,runpy,statistics,time,os
from pathlib import Path
ROOT=Path(__file__).resolve().parent
P=ROOT.parent
NATIVE=Path(os.environ.get("PEBBLE_FIRST_BENCH",str(P.parent/"blood-native-first"))).resolve()
H=runpy.run_path(str(NATIVE/"benchmark_native.py"))
PROFILE=runpy.run_path(str(P/"profile_native.py"))
B=Path(os.environ["PEBBLE_BLOOD_PORT"]).resolve()
FROZEN=NATIVE/"runs/native-1m"
GO=Path(os.environ["PEBBLE_GO_BINARY"]).resolve()
def h(p):return H["digest"](p)
def bins(mode):
    v=ROOT/"bin"
    return {
      "blood_init":B/"repo-foundation/pebble-repo",
      "blood_add":B/"add-workflow/pebble-native-add" if mode=="original" else v/"pebble-native-add",
      "blood_intent":B/"commit-intent/pebble-commitintent" if mode=="original" else v/"pebble-commitintent",
      "blood_packappend":B/"pack-append/pebble-packappend" if mode=="original" else v/"pebble-packappend",
      "blood_commit":B/"commit-writer/pebble-commitwriter" if mode=="original" else v/"pebble-commitwriter",
      "blood_reader":B/"format/pv2-codec" if mode=="original" else v/"pv2-codec",
      "go":GO,
    }
def stats(vals):return {"samples_s":vals,"median_s":statistics.median(vals),"min_s":min(vals),"max_s":max(vals)}
def summarize(rows):
    s={}
    for mode in ("original","buffered"):
        ss=[x for x in rows if x["variant"]==mode]
        s[mode]={k:stats([r[k] for r in ss]) for k in H["PHASES"]}
        for k in ("add_s","commit_s","add_commit_s"):
            s[mode]["repeat_"+k]=stats([e[k] for r in ss for e in r["edits"]])
        for k in ("intent_cli_s","frame_and_write_s","pack_append_cli_s","commit_writer_cli_s"):
            s[mode]["initial_"+k]=stats([r["initial_commit_phases"][k] for r in ss])
            s[mode]["repeat_"+k]=stats([e["commit_phases"][k] for r in ss for e in r["edits"]])
    return s
def verify_pair(mode,trial,out,bmap,expected,env):
    r=out/f"{mode}-{trial}"
    repo=r/"repo"
    old=FROZEN/f"blood-{trial}"/"repo"
    # Both complete metadata pack records and physical bytes, HEAD/index/ref
    # bytes exactly match the earlier independent old-Go-qualified repo with
    # fixed identical content and commit timestamps.
    assert PROFILE["canonical"](repo)==PROFILE["canonical"](old)
    for path,want in expected[-1].items():assert h(repo/path)==want
    for j in range(1,64):assert (repo/f"src/file{j:03}.py").read_bytes()==H["source_bytes"](j)
    assert (repo/".pebbleignore").read_bytes()==H["IGNORE_BYTES"]
    for rev in range(len(expected)):
        current=H["inspect_bundle"](r/"external-intents"/f"add-{rev}"/"intent.bin")
        original=H["inspect_bundle"](FROZEN/f"blood-{trial}"/"external-intents"/f"add-{rev}"/"intent.bin")
        assert current["sha256"]==original["sha256"]
        current=H["inspect_batch"]((r/"external-intents"/f"commit-{rev}"/"commit.batch").read_bytes())
        original=H["inspect_batch"]((FROZEN/f"blood-{trial}"/"external-intents"/f"commit-{rev}"/"commit.batch").read_bytes())
        assert current["sha256"]==original["sha256"]
    _,ids,_=H["invoke"]([bmap["blood_reader"],"history",repo],repo,env,120,"native history")
    ids=ids.decode().splitlines()
    assert len(ids)==len(expected)
    H["invoke"]([bmap["blood_reader"],"verify-graph",repo,ids[0]],repo,env,120,"native verify graph")
    return {"variant":mode,"trial":trial,"exact_physical_and_canonical_metadata":True,"native_history_ids":ids,"native_graph_verified":True,"batch_identity_verified":True}
def main():
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);p.add_argument("--approved-timing",action="store_true");p.add_argument("--runs",type=int,default=3);p.add_argument("--timing-only",action="store_true");p.add_argument("--verify-existing",action="store_true");a=p.parse_args()
    out=a.out.resolve()
    original_report=json.loads((FROZEN/"report.json").read_text());assert original_report["verified"] and original_report["dataset"]["binary_bytes"]==1<<20
    bmaps={mode:bins(mode) for mode in ("original","buffered")}
    hashes={mode:{k:h(v) for k,v in bmap.items()}for mode,bmap in bmaps.items()}
    assert all(hashes["original"][k]==original_report["conditions"]["binary_sha256"][k] for k in hashes["original"])
    seed=FROZEN/"seed.bin";expected=H["expected_history"](seed,4)
    if a.verify_existing:
        report=json.loads((out/"report.json").read_text());assert report["timing_complete"] and report["hashes"]==hashes
        import tempfile
        with tempfile.TemporaryDirectory(dir=out,prefix="verify-")as tmp:
            env=H["environment"](Path(tmp)/"home",Path(tmp)/"tmp")
            results=[]
            for trial in range(1,a.runs+1):
                for mode in bmaps:
                    print("verify",mode,trial,flush=True)
                    result=verify_pair(mode,trial,out,bmaps[mode],expected,env)
                    results.append(result);report["verification"]=results
                    (out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
            # Independently exercise original Go reader on candidate once
            # more, all metadata/pack bytes on six timed repos already
            # equal previous all-history-qualified native storage exactly.
            repo=out/"buffered-1"/"repo"
            for rev,vals in (("HEAD",expected[-1]),("HEAD~1",expected[-2])):
                for name,want in vals.items():
                    _,data,_=H["invoke"]([GO,"show",rev,"--",name],repo,env,600,"original Go interop")
                    assert H["sha"](data)==want
            H["invoke"]([GO,"fsck"],repo,env,600,"original Go fsck")
            report["additional_old_go_candidate_read_checks"]=4
        report["verified"]=True;report["summaries"]=summarize(report["samples"])
        (out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
        print(json.dumps(report["summaries"],indent=2))
        return
    assert a.approved_timing and a.runs==3
    out.mkdir(parents=True,exist_ok=False);env=H["environment"](out/"home",out/"tmp")
    # Candidate diagnostic of exact same extra edit on frozen source
    # as earlier actual profile (separate from uninstrumented timings).
    exes=PROFILE["complete"].__globals__["EXES"]
    exes.update({"add":bmaps["buffered"]["blood_add"],"intent":bmaps["buffered"]["blood_intent"],
                  "pack":bmaps["buffered"]["blood_packappend"],"commit":bmaps["buffered"]["blood_commit"],
                  "reader":bmaps["buffered"]["blood_reader"]})
    repo,diag=PROFILE["complete"](out/"diagnostic",env,True)
    assert PROFILE["canonical"](repo)==PROFILE["canonical"](P/"runs/frozen-1m-repeat/instrumented/repo")
    report={"hashes":hashes,"method":"same original first native 1MiB+64-source+config explicit leaves, 5 stages/commits. Three randomized fresh before/after pairs using exact all-required-phase native harness. Diagnostic extra edit separate and identical physical bytes/hash to earlier frozen actual profile. Uninstrumented release timing only for fresh pairs. All verification outside timers.",
            "diagnostic_same_extra_edit":diag,"timing_complete":False,"verified":False,"runs":a.runs,"samples":[]}
    rng=random.Random(20261228)
    for trial in range(1,a.runs+1):
        order=list(bmaps);rng.shuffle(order)
        for mode in order:
            print("start",mode,trial,flush=True)
            row=H["run_workflow"]("blood",out/f"{mode}-{trial}",seed,1<<20,4,env,bmaps[mode],600)
            row.update(variant=mode,trial=trial);report["samples"].append(row)
            (out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
            print(mode,trial,row["initial_add_commit_s"],flush=True)
    assert all(h(v)==hashes[mode][k] for mode,bmap in bmaps.items()for k,v in bmap.items())
    report["timing_complete"]=True
    (out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
    print("TIMING COMPLETE; use --verify-existing for untimed qualification",flush=True)
if __name__=="__main__":main()
