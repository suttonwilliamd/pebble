#!/usr/bin/env python3
"""Matched public Blood restore benchmark, disposable fixtures only."""
import argparse, hashlib, json, os, pathlib, random, shutil, statistics, subprocess, time, platform, sys
P=pathlib.Path
if not (P(__file__).resolve().parent/"benchmark_native.py").is_file():
    sys.path.insert(0,str(P(__file__).resolve().parent.parent/"blood-native-first-benchmark"))
import benchmark_native as common
TOOLS=("blood","go_original","go_optimized","git")
BLOOD_SHA="a77344fad3bc69a00ab3636d99464f8b1ee17bb4"
GO_SHA="b27e8fbd38d37e4f79c57dc45133321165f36f6e"
ASSET="assets/scene.bin"
ORIGINAL=common.ORIGINAL_COMMIT
def run(argv,cwd,env,timeout=180,success=True):
    start=time.perf_counter_ns()
    try:r=subprocess.run(list(map(str,argv)),cwd=cwd,env=env,capture_output=True,timeout=timeout)
    except subprocess.TimeoutExpired as e:raise RuntimeError(f"timeout {timeout}s: {argv[:3]}") from e
    elapsed=(time.perf_counter_ns()-start)/1e9
    if success and r.returncode:raise RuntimeError((argv[:4],r.returncode,r.stderr[-500:],r.stdout[-500:]))
    return elapsed,r
def save(path,d):path.write_text(json.dumps(d,indent=2)+"\n")
def setup(tool,repo,seed,env,bins,revs=4):
    root=repo.parent;root.mkdir();common.prepare_tree(repo,seed)
    b=bins[tool]
    def call(*argv):return run([b,*argv],repo,env)[1].stdout
    call("init",*(["--initial-branch=main"] if tool=="git" else []))
    for rev in range(revs+1):
        if rev:common.change(repo,rev,seed.stat().st_size)
        selection=common.select_initial() if not rev else [ASSET,"src/file000.py"]
        msg="initial" if not rev else f"edit {rev}"
        if tool=="blood":
            d=root/f"add-{rev}";d.mkdir();args=[x for path in selection for x in ("--file",path)]
            call("add",repo,d,*args)
            ci=root/f"commit-{rev}";ci.mkdir()
            call("commit",repo,ci,*common.identity(rev,msg))
        else:
            call("add","--",*selection);call("commit","-m",msg)
    return "fresh native public CLI history" if tool=="blood" else "fresh matching history"
def dirty(repo):
    p=repo/ASSET
    with p.open("r+b") as f:
        b=f.read(1);f.seek(0);f.write(bytes([b[0]^255]))
def graph_ids(tool,repo,bins,env):
    b=bins[tool]
    if tool=="blood":return run([b,"history",repo],repo,env)[1].stdout
    if tool=="git":return run([b,"rev-list","HEAD"],repo,env)[1].stdout
    return b"\n".join(x for x in run([b,"log"],repo,env)[1].stdout.splitlines() if x.startswith(b"commit "))
def restore_args(tool,repo,bins,extra=()):
    b=bins[tool]
    if tool=="blood":return [b,"restore",repo,"HEAD",ASSET,*extra]
    if tool=="git":return [b,"restore","--",ASSET]
    return [b,"restore",ASSET]
def meta_snapshot(repo):
    meta=repo/".pebble"
    result={}
    for p in meta.rglob("*"):
        if p.is_file() and (p.name in ("format","HEAD","index","pack-catalog") or p.parent.name in ("refs","objects") or p.name.startswith("pack-")):
            result[str(p.relative_to(meta))]=common.digest(p)
    return result
def verify(tool,repo,expected,bins,env,before_ids,before_logical):
    curr=graph_ids(tool,repo,bins,env);assert curr==before_ids and len(curr.splitlines())==len(expected)
    reader=bins["git"] if tool=="git" else bins["go_original"]
    for i,wants in enumerate(expected):
        rev="HEAD" if i==len(expected)-1 else f"HEAD~{len(expected)-1-i}"
        for f,want in wants.items():
            argv=[reader,"show",f"{rev}:{f}"] if tool=="git" else [reader,"show",rev,"--",f]
            _,r=run(argv,repo,env);assert common.sha(r.stdout)==want,(tool,rev,f)
    for f,want in expected[-1].items():assert common.digest(repo/f)==want
    for i in range(1,common.SOURCE_COUNT):assert (repo/f"src/file{i:03}.py").read_bytes()==common.source_bytes(i)
    if tool=="git":
        _,r=run([reader,"status","--porcelain"],repo,env);assert not r.stdout
        _,r=run([reader,"fsck","--full"],repo,env)
    else:
        assert meta_snapshot(repo)==before_logical
        assert not (repo/".pebble/worktree-journal").exists()
        assert (repo/".pebble/index").read_bytes()==common.NEUTRAL_INDEX
        _,r=run([reader,"status"],repo,env);assert b"Working tree clean" in r.stdout,(tool,r.stdout)
        _,r=run([reader,"fsck"],repo,env)
    return {"history_byte_checks":len(expected)*2,"status_clean":True,"fsck_ok":True,"fsck_output":r.stdout.decode("utf-8","replace").strip()[:500],"logical_metadata_unchanged":tool!="git"}
def native_recovery(repo,bins,env,expected):
    before=meta_snapshot(repo);dirty(repo)
    _,r=run(restore_args("blood",repo,bins,("--fail=journal-published",)),repo,env,success=False)
    assert r.returncode in (1,3),r
    assert (repo/".pebble/worktree-journal").exists()
    _,r=run([bins["blood"],"recover-nested",repo],repo,env)
    assert common.digest(repo/ASSET)==expected[-1][ASSET]
    assert not (repo/".pebble/worktree-journal").exists() and before==meta_snapshot(repo)
    _,r=run([bins["go_original"],"fsck"],repo,env)
    return {"injected_failure":"journal-published","native_recover_nested":True,"restored_sha256":common.digest(repo/ASSET),"original_go_fsck":r.stdout.decode("utf-8","replace").strip()}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--out",type=P,required=True);p.add_argument("--size-mib",type=int,choices=[1,16],default=1)
    p.add_argument("--approved-timing",action="store_true");p.add_argument("--go-original",type=P,required=True);p.add_argument("--go-optimized",type=P,required=True)
    p.add_argument("--source",type=P,required=True,help="Blood native checkout a77344f")
    p.add_argument("--go-origin-blood",action="store_true",help="16 MiB Blood restore only, copy optimized Go-produced store; not native ingestion")
    p.add_argument("--historical-source",type=P,help="exact synthetic optimized Go 16MiB fresh benchmark repos; used only to copy matching Go-origin history for Blood")
    p.add_argument("--timeout",type=int,default=180);a=p.parse_args()
    assert a.approved_timing and (not a.go_origin_blood or a.size_mib==16)
    out=a.out.resolve();out.mkdir();env=common.environment(out/"home",out/"tmp")
    bundle=out/"native-bundle";run(["sh",a.source/"public-cli/install-bundle.sh",bundle],out,env)
    bins={"blood":bundle/"pebble-blood","go_original":a.go_original.resolve(),"go_optimized":a.go_optimized.resolve(),"git":P(shutil.which("git")).resolve()}
    seed=out/"seed.bin";seed.write_bytes(random.Random(common.SEED).randbytes(a.size_mib<<20));expected=common.expected_history(seed,4)
    code_hashes={str(x.name):common.digest(x) for x in sorted(bundle.iterdir())}
    report={"dataset":common.describe(a.size_mib,4),"conditions":{"blood_source_commit":BLOOD_SHA,"original_go_source_commit":GO_SHA,"optimized_go":"same five-patch candidate6 binary as fresh 16MiB Git/Go report, graph-stream-followup","git":subprocess.check_output([str(bins["git"]),"--version"],text=True).strip(),"platform":platform.machine(),"kernel":platform.release(),"binary_sha256":{k:common.digest(v) for k,v in bins.items()},"bundle_sha256":code_hashes,"trial_count":3,"timing":"wall clock process startup, native public CLI exec, all restore recovery barriers, stdout/stderr capture; no setup or verification; no cache flush, CPU pinning; serialized interleaved order; one-byte dirty edit","history":"5 commits, same exact selected files, stock Git loose/normal compression, original Go stock ROCK, optimized Go large-file ROCK, Blood raw native old ROCK or explicitly Go-origin loose fixture"},"samples":[],"verification":[],"verified":False,"timing_complete":False}
    report["dataset"].update(initial_asset_sha256=common.digest(seed),final_asset_sha256=expected[-1][ASSET],restore_path=ASSET,dirty_edit_bytes=1)
    save(out/"report.json",report)
    rng=random.Random(20261228)
    repos={};pins={}
    try:
        # Generate all histories before timed restores.
        for i in range(1,4):
            for tool in TOOLS:
                root=out/f"{tool}-{i}";repo=root/"repo"
                print("setup",tool,i,flush=True)
                if tool=="blood" and a.go_origin_blood:
                    root.mkdir()
                    # Exact Go-produced checkout, staged (neutral), with no
                    # real user data. Contents validated independently below.
                    shutil.copytree(a.historical_source/f"pebble-{i}",repo,symlinks=True)
                    origin="Go candidate6 precreated 16MiB loose history, copied to fresh synthetic root; native restore only"
                elif a.size_mib==16 and tool=="go_optimized" and a.historical_source:
                    root.mkdir();shutil.copytree(a.historical_source/f"pebble-{i}",repo,symlinks=True)
                    origin="same candidate6 synthetic source as Blood"
                else:origin=setup(tool,repo,seed,env,bins)
                assert common.digest(repo/ASSET)==expected[-1][ASSET]
                repos[tool,i]=(repo,origin)
                pins[tool,i]=(graph_ids(tool,repo,bins,env),meta_snapshot(repo) if tool!="git" else None)
        for i in range(1,4):
            order=list(TOOLS);rng.shuffle(order)
            for tool in order:
                repo,origin=repos[tool,i]
                dirty(repo);assert common.digest(repo/ASSET)!=expected[-1][ASSET]
                print("timing",tool,i,flush=True)
                elapsed,r=run(restore_args(tool,repo,bins),repo,env,timeout=a.timeout)
                assert common.digest(repo/ASSET)==expected[-1][ASSET]
                report["samples"].append({"tool":tool,"trial":i,"restore_s":elapsed,"origin":origin,"restored_bytes_verified":True,"stdout":r.stdout.decode("utf-8","replace")[:200]})
                save(out/"report.json",report);print("restored",tool,i,elapsed,flush=True)
        report["timing_complete"]=True;save(out/"report.json",report);print("TIMING COMPLETE",flush=True)
        for (tool,i),(repo,origin) in repos.items():
            print("verify",tool,i,flush=True)
            report["verification"].append({"tool":tool,"trial":i,**verify(tool,repo,expected,bins,env,*pins[tool,i])});save(out/"report.json",report)
        report["native_recovery"]=native_recovery(repos["blood",1][0],bins,env,expected)
        assert {k:common.digest(v) for k,v in bins.items()}==report["conditions"]["binary_sha256"]
        assert {str(x.name):common.digest(x) for x in sorted(bundle.iterdir())}==code_hashes
        report["summaries"]={k:common.stats([v["restore_s"] for v in report["samples"] if v["tool"]==k]) for k in TOOLS}
        report["verified"]=True;save(out/"report.json",report);print(json.dumps(report["summaries"],indent=2),flush=True)
    except BaseException as e:
        report["error"]=repr(e);save(out/"report.json",report);raise
if __name__=="__main__":main()
