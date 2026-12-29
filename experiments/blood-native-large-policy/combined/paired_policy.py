#!/usr/bin/env python3
"""Matched 16MiB same-source strict native policy experiment.
Call original measured public workflow harness, preserve all required phases.
Verification outside timing. Optional fresh matched Git/Go controls.
"""
import argparse,hashlib,io,json,os,pathlib,platform,random,shutil,statistics,subprocess,sys,tarfile
P=pathlib.Path
def digest(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def stats(v):
    return {"n":len(v),"samples_s":v,"median_s":statistics.median(v),"min_s":min(v),"max_s":max(v)} if v else {"n":0}
def main():
    p=argparse.ArgumentParser();p.add_argument("--out",type=P,required=True);p.add_argument("--benchmark",type=P,required=True);p.add_argument("--known-run",type=P,required=True);p.add_argument("--go",type=P,required=True);p.add_argument("--git",type=P,required=True);p.add_argument("--controls",action="store_true");p.add_argument("--approved-timing",action="store_true");p.add_argument("--verify-existing",action="store_true");p.add_argument("--runs",type=int,default=3);a=p.parse_args()
    sys.path.insert(0,str(a.benchmark.resolve()));import benchmark_native_16m as bench,fixture,verify_raw_history as audit
    R=P(__file__).resolve().parent;out=a.out.resolve();assert a.runs==3
    src=json.loads((R/"source-hashes.json").read_text())
    assert src["commit"]=="5a1ecb5797f3b996aab6f6788a6b4bb9f5e7bb74"
    assert src["only_changed_sources"]==["ingest/main.blood","ingest/rock.blood","ingest/tests.blood","stage-transport/capture.blood"]
    for mode,key in (("old","baseline"),("new","candidate")):
        root=R/mode/"blood-port";assert all(digest(root/k)==v for k,v in src[key].items())
    variants=["old","new"]+(["go","git"] if a.controls else [])
    bins={v:R/v/"bundle/pebble-blood" if v in ("old","new") else getattr(a,v).resolve() for v in variants}
    hashes={v:({p.name:digest(p)for p in sorted((R/v/"bundle").iterdir()) if p.is_file()} if v in ("old","new") else {v:digest(bins[v])}) for v in variants}
    def save(d):fixture.write_json(out/"report.json",d)
    if a.verify_existing:
        d=json.loads((out/"report.json").read_text());assert d["timing_complete"] and d["binary_sha256"]==hashes
        try:
            # Independent actual old/new raw typed and all 330 historical
            # content hashes for each completed native repo. No timing here.
            verified=[]
            for trial in range(1,a.runs+1):
                for mode in ("old","new"):
                    row=next(r for r in d["trials"] if r["variant"]==mode and r["trial"]==trial)
                    repo=out/f"{mode}-{trial}/repo"
                    assert row["history_complete"] and row["restore_verified"]
                    result=audit.verify(repo,out/"seed.bin",4,ack_ids=row["native_commit_ids"])
                    assert result["typed_records"]==(4295 if mode=="old" else 437) and result["historical_file_hash_checks"]==330
                    row["independent_raw_history"]=result
                    verified.append({"variant":mode,"trial":trial,"typed_records":result["typed_records"],"historical_file_hash_checks":330,"raw_verified":True});save(d)
                    print("verified",mode,trial,result["typed_records"],flush=True)
            go_ref=(out/"go-1/repo") if a.controls else a.known_run.resolve()/"go-1/repo"
            goobjs={}
            for pth in (go_ref/".pebble/objects").glob("*.obj"):
                w=pth.read_bytes();k=w[4:5]+hashlib.sha256(w).digest();goobjs[k]=w[13:]
            for trial in range(1,a.runs+1):
                objs,_,_=audit.raw_objects(out/f"new-{trial}/repo")
                assert {k:v for k,v in objs.items()if k[0]!=5}=={k:v for k,v in goobjs.items()if k[0]!=5}
            d["candidate_go_noncommit_payload_identity_all_trials"]=432
            # Native raw oracle is independent, not stock Go full packed fsck.
            # Fresh controls, when requested, must have exact historical files
            # and restored expected bytes, not just CLI exit. Go loose and Git
            # use actual ordinary original comparison APIs outside timer.
            if a.controls:
                env=fixture.environment(out/"verify-home",out/"verify-tmp")
                exp=fixture.expected_history(out/"seed.bin",4)
                all_expected=audit.fixture_expected(out/"seed.bin",4)
                for v in ("go","git"):
                    for t in range(1,a.runs+1):
                        repo=out/f"{v}-{t}/repo"
                        row=next(r for r in d["trials"]if r["variant"]==v and r["trial"]==t)
                        assert row["history_complete"] and row["restore_verified"]
                        for rev,files in enumerate(exp):
                            spec="HEAD" if rev==4 else f"HEAD~{4-rev}"
                            for name,want in files.items():
                                cmd=[bins[v],"show",f"{spec}:{name}"] if v=="git" else [bins[v],"show",spec,"--",name]
                                _,raw,_=fixture.invoke(cmd,repo,env,180,"control history")
                                assert fixture.sha(raw)==want
                        for name,want in all_expected[-1].items():assert fixture.digest(repo/name)==want
                        extra={"final_worktree_file_checks":66}
                        if v=="go":
                            control={}
                            for pth in (repo/".pebble/objects").glob("*.obj"):
                                w=pth.read_bytes();control[w[4:5]+hashlib.sha256(w).digest()]=w[13:]
                            assert {k:y for k,y in control.items() if k[0]!=5}=={k:y for k,y in goobjs.items() if k[0]!=5}
                            extra["noncommit_exact_vs_native_candidate"]=432
                        else:
                            archive_checks=0
                            for rev,wants in enumerate(all_expected):
                                spec="HEAD" if rev==4 else f"HEAD~{4-rev}"
                                _,raw,_=fixture.invoke([bins[v],"archive",spec],repo,env,180,"Git full history archive")
                                with tarfile.open(fileobj=io.BytesIO(raw)) as arc:
                                    files={m.name:m for m in arc.getmembers() if m.isfile()}
                                    assert set(files)==set(wants)
                                    for name,want in wants.items():assert fixture.sha(arc.extractfile(files[name]).read())==want;archive_checks+=1
                            extra["full_archive_file_hash_checks"]=archive_checks
                        verified.append({"variant":v,"trial":t,"history_checks":10,"restore_verified":True,**extra})
            d["verified"]=True;d["verification"]=verified;save(d)
        except Exception as e:d["verify_error"]=str(e);save(d);raise
        print("all qualification passed")
        return
    assert a.approved_timing
    out.mkdir(parents=True,exist_ok=False);shutil.copyfile(a.known_run.resolve()/"seed.bin",out/"seed.bin")
    assert digest(out/"seed.bin")=="7308d10c21d77e99446deae2aec2b7a174b7bb38587916c0a94051a2b8c12993"
    env=fixture.environment(out/"home",out/"tmp")
    d={"dataset":{"binary_bytes":16<<20,"seed":20261228,"source_files":64,"selected_config_files":1,"revisions_after_initial":4,"localized_edit_bytes":4096,"initial_asset_sha256":digest(out/"seed.bin")},
       "method":"exact common source 5a1ecb; old vs opt-in new writer selection, identical staging-session source. All public CLI required phases, exact preexisting deterministic fixture, three fresh randomized interleaved trials, no async load or hidden preparation; timings uninstrumented. Fresh Git/Go controls if requested; verification untimed.",
       "source":src["commit"],"policy_patch_sha256":digest(R.parent/"large-policy.patch"),"binary_sha256":hashes,"variants":variants,"conditions":{"platform":platform.platform(),"machine":platform.machine(),"cpu_count":os.cpu_count(),"git_version":subprocess.check_output([bins["git"] if "git" in bins else a.git.resolve(),"--version"]).decode().strip(),"blood_toolchain":"0.0.26 native release with Clang19","go_control":"five-patch Go exact SHA recorded","operation_timeout_s":180,"trial_budget_s":600,"fixture_env":"same existing fixture.environment; isolated HOME/TMPDIR, locale C, global/system Git config disabled","cache":"fresh process each operation, warm filesystem, no forced cold cache; exclusive machine window"},"trials":[],"skipped":[],"timing_complete":False,"verified":False}
    rng=random.Random(20261228)
    for trial in range(1,a.runs+1):
        order=variants.copy();rng.shuffle(order)
        for v in order:
            tool="blood" if v in ("old","new") else v
            print("start",v,trial,flush=True)
            row=bench.timed_trial(tool,trial,out/f"{v}-{trial}",out/"seed.bin",env,{tool:bins[v]},out,d,180,600)
            row["variant"]=v;save(d)
            # Report failures visibly, do not drop or silently relabel samples.
            if not row["history_complete"] or not row["restore_verified"] or any(not q["ok"] or not q.get("semantic_ok",True) for q in row["phases"]):
                d["failure"]={"variant":v,"trial":trial,"mandatory_failure":row.get("mandatory_failure"),"restore_verified":row["restore_verified"],"failed_phases":[q for q in row["phases"] if not q["ok"] or not q.get("semantic_ok",True)]};save(d);raise RuntimeError("incomplete required history/restore/status/verification")
    summaries={}
    for v in variants:
        rs=[r for r in d["trials"]if r["variant"]==v];s={}
        for ph in ("init","add","commit","status_dirty","status_clean","restore","verify_head_graph","fsck"):
            vals=[q["elapsed_s"]for r in rs for q in r["phases"]if q["phase"]==ph and q["ok"]]
            s[ph]=stats(vals)
        for ph in ("add","commit"):
            for label,keep in (("initial",lambda j:j==0),("repeat",lambda j:j is not None and j>0)):
                s[label+"_"+ph]=stats([q["elapsed_s"]for r in rs for q in r["phases"]if q["phase"]==ph and q["ok"] and keep(q.get("revision"))])
        for label,keep in (("initial",lambda j:j==0),("repeat",lambda j:j is not None and j>0)):
            vals=[]
            for row in rs:
                for j in range(5):
                    if keep(j):
                        qs=[q for q in row["phases"]if q["phase"]in ("add","commit") and q.get("revision")==j and q["ok"]]
                        assert len(qs)==2;vals.append(sum(q["elapsed_s"]for q in qs))
            s[label+"_add_commit"]=stats(vals)
        s["metadata_before_restore"]=[r["metadata_before_restore"]for r in rs]
        summaries[v]=s
    d["summaries"]=summaries;d["timing_complete"]=True;save(d)
    print("TIMING COMPLETE; verify-existing outside timed window",flush=True)
if __name__=="__main__":main()
