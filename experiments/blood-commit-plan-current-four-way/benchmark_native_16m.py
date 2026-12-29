#!/usr/bin/env python3
"""End-to-end synthetic 16MiB native Blood public bundle vs five-patch Go and Git.

A failed/timed-out native mutation stops later native trials; completed
operation samples, censoring, exact immutable partial audit and controls
remain reportable. Independent complete raw fixture audit is not full fsck.
No legacy Go packed fsck/show repeated; optional separately qualified
packed Go reader bounded untimed verification can be enabled explicitly.
"""
from __future__ import annotations
import argparse, hashlib, json, os, pathlib, platform, random, re, shutil, statistics, struct, subprocess, time
import fixture
import verify_raw_history as audit
P=pathlib.Path
SOURCE="30f2aa63db7325beddc6409900eb9ebc9f5d82c8"
GO_BASE="b27e8fbd38d37e4f79c57dc45133321165f36f6e"
GO_OPT_SHA="f4c483ecb7754059e852c7c503d145697304e6dbd00369d1e9c0dc8c1f5b6d82"
TOOLS=("blood-default","blood-large","go","git")
SIZE=16<<20
REVS=4
ASSET="assets/scene.bin"
TRIALS=3
def require(ok,reason):audit.require(ok,reason)
def save(out,d):fixture.write_json(out/"report.json",d)
def bounded_run(argv,cwd,env,timeout,prepare=None):
    start=time.perf_counter_ns()
    if prepare:prepare()
    try:
        r=subprocess.run([str(v) for v in argv],cwd=cwd,env=env,capture_output=True,timeout=timeout)
        return {"ok":r.returncode==0,"elapsed_s":(time.perf_counter_ns()-start)/1e9,"returncode":r.returncode,
                "timed_out":False,"timeout_s":timeout,"stdout_tail":r.stdout.decode("utf-8","replace")[-800:],"stderr_tail":r.stderr.decode("utf-8","replace")[-800:]}
    except subprocess.TimeoutExpired as e:
        out=e.stdout or b"";err=e.stderr or b""
        return {"ok":False,"elapsed_s":(time.perf_counter_ns()-start)/1e9,"returncode":None,"timed_out":True,
                "timeout_s":timeout,"stdout_tail":out.decode("utf-8","replace")[-800:],"stderr_tail":err.decode("utf-8","replace")[-800:]}
def good_status(tool,phase,dirty):
    if not phase["ok"]:return False
    text=phase["stdout_tail"]
    if tool=="git":return (ASSET in text and "src/file000.py" in text) if dirty else not text.strip()
    return (ASSET in text and "src/file000.py" in text and "Working tree clean" not in text) if dirty else "Working tree clean" in text
def metadata(repo,root,kind):
    md=repo/(".git" if kind=="git" else ".pebble")
    ret={"repository":fixture.bytes_used(md),"external_intents":fixture.bytes_used(root/"external-intents")}
    archives=[fixture.bytes_used(p) for p in md.glob("worktree-completed-*") if p.is_dir()] if kind!="git" else []
    ret["retired_worktree_archives"]={k:sum(v[k] for v in archives) for k in ("apparent_bytes","allocated_bytes","files")}
    ret["repository_plus_external"]={k:ret["repository"][k]+ret["external_intents"][k] for k in ("apparent_bytes","allocated_bytes","files")}
    if kind!="git":
        packs=[p for p in md.glob("pack-*.pack") if p.is_file()];indexes=[p for p in md.glob("pack-*.idx") if p.is_file()]
        ret.update(raw_pack_data_bytes=sum(p.stat().st_size for p in packs),pack_count=len(packs),pack_index_bytes=sum(p.stat().st_size for p in indexes),retired_worktree_archive_bytes=ret["retired_worktree_archives"]["apparent_bytes"])
    return ret
def timed_trial(variant,trial,root,seed,env,bins,out,report,timeout,trial_budget):
    kind="blood" if variant.startswith("blood-") else variant
    root.mkdir();repo=root/"repo";fixture.prepare_tree(repo,seed);intents=root/"external-intents"
    row={"tool":variant,"trial":trial,"phases":[],"native_commit_ids":[],"committed_revisions":0,"history_complete":False,"restore_verified":False}
    report["trials"].append(row);save(out,report)
    exe=bins[variant];start_trial=time.monotonic()
    def phase(name,args,revision=None,prepare=None,mandatory=True):
        left=trial_budget-(time.monotonic()-start_trial)
        if left<=0:
            result={"ok":False,"not_started":True,"reason":"trial budget exhausted","operation_timeout_s":timeout}
        else:
            limit=min(timeout,left)
            result=bounded_run([exe,*args],repo,env,limit,prepare)
        result.update(phase=name,revision=revision,mandatory=mandatory)
        row["phases"].append(result);save(out,report)
        print(f"{variant} trial={trial} {name} rev={revision} ok={result['ok']} sec={result.get('elapsed_s')}",flush=True)
        if mandatory and not result["ok"]:
            row["mandatory_failure"]={"phase":name,"revision":revision,"timed_out":result.get("timed_out",False),"not_started":result.get("not_started",False),"returncode":result.get("returncode"),"reason":result.get("reason"),"stderr_tail":result.get("stderr_tail","")}
            save(out,report)
        return result
    if kind=="git":args=["init","--initial-branch=main"]
    else:args=["init"]
    if not phase("init",args)["ok"]:return row
    for revision in range(REVS+1):
        if revision:
            fixture.change(repo,revision,SIZE)
            args=["status",repo] if kind=="blood" else ["status","--porcelain"] if kind=="git" else ["status"]
            st=phase("status_dirty",args,revision);st["semantic_ok"]=good_status(kind,st,True)
            save(out,report)
        selection=fixture.select_initial() if revision==0 else [ASSET,"src/file000.py"]
        msg="initial" if not revision else f"edit {revision}"
        if kind=="blood":
            d=intents/f"add-{revision}"
            argv=["add",repo,d,*[a for f in selection for a in ("--file",f)]]
            a=phase("add",argv,revision,prepare=lambda:d.mkdir(parents=True))
        else:a=phase("add",["add","--",*selection],revision)
        if not a["ok"]:return row
        if kind=="blood":
            require(a["stdout_tail"].startswith("OK staged "),"native missing stage acknowledgement")
            d=intents/f"commit-{revision}"
            c=phase("commit",["commit",repo,d,*fixture.identity(revision,msg)],revision,prepare=lambda:d.mkdir())
            if c["ok"]:
                m=re.search(r"\bcommit=(pv2:commit:sha256:[0-9a-f]{64})\b",c["stdout_tail"])
                require(m is not None,"native commit acknowledgement missing")
                row["native_commit_ids"].append(m.group(1))
        else:c=phase("commit",["commit","-m",msg],revision)
        if not c["ok"]:return row
        row["committed_revisions"]+=1;save(out,report)
    row["history_complete"]=True
    args=["status",repo] if kind=="blood" else ["status","--porcelain"] if kind=="git" else ["status"]
    st=phase("status_clean",args);st["semantic_ok"]=good_status(kind,st,False)
    row["metadata_before_restore"]=metadata(repo,root,kind);save(out,report)
    asset=repo/ASSET;expected=fixture.expected_history(seed,REVS)[-1][ASSET]
    require(fixture.digest(asset)==expected,"pre-restore working bytes mismatch")
    with asset.open("r+b") as f:b=f.read(1);f.seek(0);f.write(bytes([b[0]^255]))
    require(fixture.digest(asset)!=expected,"failed dirty edit")
    if kind=="blood":argv=["restore",repo,"HEAD",ASSET]
    elif kind=="git":argv=["restore","--",ASSET]
    else:argv=["restore",ASSET]
    restored=phase("restore",argv)
    row["restore_verified"]=restored["ok"] and fixture.digest(asset)==expected
    restored["semantic_ok"]=row["restore_verified"]
    row["metadata_after_restore"]=metadata(repo,root,kind);save(out,report)
    if kind=="blood":
        row["native_fsck_supported"]=True
        phase("fsck",["fsck",repo])
    elif kind=="git":phase("fsck",["fsck","--full"])
    else:phase("fsck",["fsck"])
    return row
def intent_records(path,root_objects,expected_tree):
    raw=audit.exact_file(path,64*(1<<20)+4194304+128)
    require(len(raw)>=88 and raw[:8]==b"PBADD\0\0\1" and audit.sha(raw[:-32])==raw[-32:],"add intent frame/checksum")
    side_n,batch_n=struct.unpack_from(">QQ",raw,40)
    require(56+side_n+batch_n+32==len(raw) and batch_n<=64*(1<<20),"bundle length")
    side=raw[56:56+side_n];batch=raw[56+side_n:-32]
    require(batch[:8]==b"PBBATCH\0","batch magic");count=struct.unpack_from(">I",batch,8)[0]
    require(0<count<=8192,"total multi-batch record bound")
    r=audit.Reader(batch[12:]);prev=b"";counts={}
    for _ in range(count):
        address=r.take(33);size=r.n64();wire=r.take(size)
        require(address>prev and address[0] in (1,2,3,4) and address in root_objects and wire[4:5]+audit.sha(wire)==address and root_objects[address]==wire[13:],"intent record/store mismatch")
        prev=address;counts[str(address[0])]=counts.get(str(address[0]),0)+1
    r.end()
    require(audit.sha(batch).hex().encode() in side and expected_tree.encode() in side,"intent sidecar bindings")
    return {"records":count,"physical_frame_parts":(count+4095)//4096,"bundle_bytes":len(raw),"batch_sha256":audit.sha(batch).hex(),"records_by_kind":counts}
def audit_intents(root,verification):
    objects,_,_=audit.raw_objects(root/"repo")
    checks=[]
    for h in verification["history_oldest_first"]:
        i=h["revision"];cid=bytes([5])+bytes.fromhex(h["commit"].rsplit(":",1)[1]);c=objects[cid];tree=audit.typed(c[:33])
        item=intent_records(root/"external-intents"/f"add-{i}"/"intent.bin",objects,tree)
        raw=audit.exact_file(root/"external-intents"/f"commit-{i}"/"commit-intent.bin",1060864)
        require(raw[:8]==b"PBCOMMIT" and audit.sha(raw[:-32])==raw[-32:],"commit bundle checksum")
        r=audit.Reader(raw[40:-32]);head=r.take(r.n64());fp=r.take(64);wire=r.take(r.n64());r.end()
        require(head==b"heads/main" and re.fullmatch(rb"[0-9a-f]{64}",fp) and wire[:4]==b"PB2\0" and wire[4:5]+audit.sha(wire)==cid and wire[13:]==c,"exact commit bundle wire/id")
        item.update(revision=i,commit_bytes=len(raw),commit_id=h["commit"])
        checks.append(item)
    return checks
def verify_control(kind,repo,seed,env,bins,timeout,restore_ok):
    expected=fixture.expected_history(seed,REVS);exe=bins[kind]
    for i,wants in enumerate(expected):
        rev="HEAD" if i==REVS else f"HEAD~{REVS-i}"
        for name,want in wants.items():
            argv=[exe,"show",f"{rev}:{name}"] if kind=="git" else [exe,"show",rev,"--",name]
            r=subprocess.run(list(map(str,argv)),cwd=repo,env=env,capture_output=True,timeout=timeout)
            require(r.returncode==0 and fixture.sha(r.stdout)==want,"control historical asset/source mismatch")
    if restore_ok:
        for path,want in expected[-1].items():require(fixture.digest(repo/path)==want,"control final file mismatch")
    for i in range(1,fixture.SOURCE_COUNT):require((repo/f"src/file{i:03}.py").read_bytes()==fixture.source_bytes(i),"unchanged source mismatch")
    require((repo/".pebbleignore").read_bytes()==fixture.IGNORE_BYTES,"ignore bytes")
    argv=[exe,"rev-list","HEAD"] if kind=="git" else [exe,"log"]
    r=subprocess.run(list(map(str,argv)),cwd=repo,env=env,capture_output=True,timeout=timeout)
    require(r.returncode==0,"control log")
    lines=r.stdout.splitlines();count=len(lines) if kind=="git" else len([x for x in lines if x.startswith(b"commit ")])
    require(count==REVS+1,"control revision count")
    return {"verified":True,"historical_changed_file_hash_checks":(REVS+1)*2,"unchanged_source_file_checks":fixture.SOURCE_COUNT-1,"final_restored_bytes_verified":restore_ok}
def stats(rows):
    sums={}
    for kind in TOOLS:
        selected=[r for r in rows if r["tool"]==kind]
        phases={}
        for opname,revision_filter,key in [
            ("init",lambda p:True,"init_s"),("add",lambda p:p["revision"]==0,"initial_add_s"),
            ("commit",lambda p:p["revision"]==0,"initial_commit_s"),("add",lambda p:p["revision"]>0,"repeat_add_s"),
            ("commit",lambda p:p["revision"]>0,"repeat_commit_s"),("status_dirty",lambda p:True,"status_dirty_s"),
            ("status_clean",lambda p:True,"status_clean_s"),("restore",lambda p:True,"restore_s"),
            ("fsck",lambda p:True,"fsck_s"),("verify_head_graph",lambda p:True,"verify_head_graph_s")]:
            allp=[x for r in selected for x in r["phases"] if x["phase"]==opname and revision_filter(x)]
            if not allp:continue
            success=[x["elapsed_s"] for x in allp if x["ok"] and x.get("semantic_ok",True)]
            phases[key]={"successful_samples":len(success),"attempted":len(allp),"censored_or_failed":len(allp)-len(success)}
            if success:phases[key].update(fixture.stats(success))
        for first,key in [(True,"initial_add_commit_s"),(False,"repeat_add_commit_s")]:
            paired=[]
            for row in selected:
                revs=[0] if first else list(range(1,REVS+1))
                for rev in revs:
                    a=[x for x in row["phases"] if x["phase"]=="add" and x["revision"]==rev and x["ok"]]
                    c=[x for x in row["phases"] if x["phase"]=="commit" and x["revision"]==rev and x["ok"]]
                    if a and c:paired.append(a[0]["elapsed_s"]+c[0]["elapsed_s"])
            phases[key]={"successful_pairs":len(paired)}
            if paired:phases[key].update(fixture.stats(paired))
        completed=[r for r in selected if r["history_complete"]]
        for field in ("metadata_before_restore","metadata_after_restore"):
            vals=[r[field] for r in completed if field in r]
            if vals:
                phases[field+"_repository_medians"]={k:statistics.median(v["repository"][k] for v in vals) for k in ("apparent_bytes","allocated_bytes","files")}
                phases[field+"_external_intent_medians"]={k:statistics.median(v["external_intents"][k] for v in vals) for k in ("apparent_bytes","allocated_bytes","files")}
        sums[kind]={"trial_count":len(selected),"complete_history_trials":len(completed),"fully_restored_trials":sum(r["restore_verified"] for r in selected),"metrics":phases}
    return sums
def setup_env(out):return fixture.environment(out/"home",out/"tmp")
def clone_env(out):
    e={k:v for k,v in os.environ.items() if not k.startswith(("GIT_","PEBBLE_"))}
    e.update(HOME=str(out/"home"),TMPDIR=str(out/"tmp"),LANG="C",LC_ALL="C",TZ="UTC",GIT_CONFIG_NOSYSTEM="1",GIT_CONFIG_GLOBAL="/dev/null")
    return e

