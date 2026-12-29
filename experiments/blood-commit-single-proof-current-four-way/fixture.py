#!/usr/bin/env python3
"""Bounded first native Blood staging/commit benchmark (synthetic fixtures only).

Do not run timed trials before the native components are integrated and the
shared machine is explicitly reserved for timing. --approved-timing is mandatory
for --run; --describe only computes fixture bounds without filesystem changes.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import re
import shutil
import statistics
import struct
import subprocess
import time

SEED = 20261228
SOURCE_COUNT = 64
EDIT_BYTES = 4096
MAX_BATCH_RECORDS = 4096
MAX_BATCH_BYTES = 64 * (1 << 20)
ROCK_MIN = 512
MANIFEST_PAGE_ENTRIES = 1024
ORIGINAL_COMMIT = "b27e8fbd38d37e4f79c57dc45133321165f36f6e"
AUTHOR = "Benchmark"
EMAIL = "benchmark@example.invalid"
BLOOD_EPOCH = 1798416000  # fixed explicit UTC seconds; identity stable across Blood trials
NEUTRAL_INDEX = b"pebble-index 1\nempty\n"
IGNORE_BYTES = b"# Git-compatible ignore patterns; loaded after .gitignore in this directory\n.pebble/\n.git/\n*.log\n"
TOOLS = ("blood", "go", "git")
PHASES = ("init_s", "initial_add_s", "initial_commit_s", "initial_add_commit_s")

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def digest(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def source_bytes(i: int) -> bytes:
    return ("# generated source-like fixture\n" +
            "\n".join(f"def fn_{i}_{j}(): return {i*j}" for j in range(20)) + "\n").encode()

def select_initial() -> list[str]:
    return [".pebbleignore","assets/scene.bin"] + [f"src/file{i:03}.py" for i in range(SOURCE_COUNT)]

def describe(size_mib: int, revisions: int) -> dict:
    size = size_mib << 20
    lens = [len(IGNORE_BYTES),size] + [len(source_bytes(i)) for i in range(SOURCE_COUNT)]
    # For stock ROCK, all chunks except possible final tail have >= 512 bytes.
    # Distinct records cannot exceed occurrences; dedup only lowers this bound.
    counts = [(n + ROCK_MIN - 1) // ROCK_MIN for n in lens]
    pages = [(c + MANIFEST_PAGE_ENTRIES - 1) // MANIFEST_PAGE_ENTRIES for c in counts]
    upper = sum(counts) + sum(pages) + len(lens) + 1  # chunks+pages+manifests+tree
    return {
        "binary_random_seed": SEED, "binary_bytes": size, "asset_count": 1,
        "source_files": SOURCE_COUNT, "additional_identical_selected_config_files": 1, "revisions_after_initial": revisions,
        "localized_edit_bytes": EDIT_BYTES, "source_changes": "one appended line per revision",
        "initial_selection": select_initial(),
        "old_rock_policy": {"min": 512, "max": 8192, "window": 48},
        "transport_limits": {"records": MAX_BATCH_RECORDS, "bytes": MAX_BATCH_BYTES},
        "conservative_initial_record_bound_no_dedup": upper,
        "initial_bound_guaranteed_below_cap": upper <= MAX_BATCH_RECORDS,
        "scope": "Explicit selected regular files only; no recursive add, delete, symlink, restore, or native status timing.",
    }

def require(ok: bool, reason: str):
    if not ok:
        raise ValueError(reason)

def invoke(argv, cwd: Path, env: dict, timeout: int, label: str):
    start = time.perf_counter_ns()
    p = subprocess.run([str(x) for x in argv], cwd=cwd, env=env, capture_output=True, timeout=timeout)
    elapsed = (time.perf_counter_ns() - start) / 1e9
    if p.returncode:
        raise RuntimeError(f"{label} returned {p.returncode}; stdout={p.stdout[-400:]!r}, stderr={p.stderr[-800:]!r}")
    return elapsed, p.stdout, p.stderr

def environment(home: Path, temp: Path) -> dict:
    home.mkdir(); temp.mkdir()
    e = {k:v for k,v in os.environ.items() if not k.startswith(("GIT_", "PEBBLE_"))}
    e.update(HOME=str(home), TMPDIR=str(temp), LANG="C", LC_ALL="C", TZ="UTC",
             GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null", GIT_AUTHOR_NAME=AUTHOR,
             GIT_AUTHOR_EMAIL=EMAIL, GIT_COMMITTER_NAME=AUTHOR, GIT_COMMITTER_EMAIL=EMAIL,
             GIT_TERMINAL_PROMPT="0", PEBBLE_AUTHOR=AUTHOR, PEBBLE_EMAIL=EMAIL,
             PEBBLE_COMMITTER=AUTHOR, PEBBLE_COMMITTER_EMAIL=EMAIL)
    return e

def prepare_tree(repo: Path, seed: Path):
    repo.mkdir(); (repo/"assets").mkdir(); (repo/"src").mkdir()
    shutil.copyfile(seed, repo/"assets/scene.bin")
    (repo/".pebbleignore").write_bytes(IGNORE_BYTES)
    for i in range(SOURCE_COUNT):
        (repo/f"src/file{i:03}.py").write_bytes(source_bytes(i))

def change(repo: Path, revision: int, size: int):
    off = (size // 5 * revision + 4096) % (size - 4096)
    p = repo/"assets/scene.bin"
    with p.open("r+b") as f:
        f.seek(off); b = f.read(EDIT_BYTES)
        require(len(b) == EDIT_BYTES, "unexpected edit length")
        f.seek(off); f.write(bytes(x ^ 0xA5 for x in b))
    with (repo/"src/file000.py").open("ab") as f:
        f.write(f"# revision {revision}\n".encode())

def expected_history(seed: Path, revisions: int) -> list[dict]:
    data = bytearray(seed.read_bytes()); src = source_bytes(0)
    out = [{"assets/scene.bin": sha(data), "src/file000.py": sha(src)}]
    for i in range(1, revisions+1):
        off = (len(data)//5*i +4096) % (len(data)-4096)
        data[off:off+EDIT_BYTES] = bytes(x ^ 0xA5 for x in data[off:off+EDIT_BYTES])
        src += f"# revision {i}\n".encode()
        out.append({"assets/scene.bin": sha(data), "src/file000.py": sha(src)})
    return out

def envelope_id(wire: bytes) -> bytes:
    require(len(wire)>=13 and wire[:4]==b"PB2\0" and 1<=wire[4]<=6, "bad PB2 envelope")
    require(int.from_bytes(wire[5:13],"big")==len(wire)-13, "bad envelope length")
    return bytes([wire[4]]) + hashlib.sha256(wire).digest()

def typed_id(a: bytes) -> str:
    kinds={1:"chunk",2:"manifest-page",3:"manifest",4:"tree",5:"commit",6:"tag"}
    return f"pv2:{kinds[a[0]]}:sha256:{a[1:].hex()}"

def batch_one(wire: bytes) -> bytes:
    a=envelope_id(wire)
    require(a[0]==5,"intent producer did not emit a commit")
    return b"PBBATCH\0"+struct.pack(">I",1)+a+struct.pack(">Q",len(wire))+wire

def inspect_batch(raw: bytes) -> dict:
    require(len(raw)>=12 and raw[:8]==b"PBBATCH\0" and len(raw)<=MAX_BATCH_BYTES,"bad transport frame/size")
    count=struct.unpack_from(">I",raw,8)[0]
    require(1<=count<=MAX_BATCH_RECORDS,"transport record limit")
    pos=12; prior=b""; kinds={}
    for _ in range(count):
        require(pos+41<=len(raw),"truncated frame")
        a=raw[pos:pos+33]; n=struct.unpack_from(">Q",raw,pos+33)[0]; pos+=41
        require(pos+n<=len(raw) and a>prior,"batch range/order")
        w=raw[pos:pos+n]; pos+=n
        require(envelope_id(w)==a,"batch address mismatch")
        kinds[f"{a[0]:02x}"]=kinds.get(f"{a[0]:02x}",0)+1
        prior=a
    require(pos==len(raw),"trailing batch bytes")
    return {"records":count,"batch_bytes":len(raw),"records_by_kind":kinds,"sha256":sha(raw)}

def inspect_bundle(path: Path) -> dict:
    b=path.read_bytes()
    require(len(b)>=88 and b[:8]==b"PBADD\0\0\1" and hashlib.sha256(b[:-32]).digest()==b[-32:],
            "invalid native add intent bundle")
    sidecar_len,batch_len=struct.unpack_from(">QQ",b,40)
    require(56+sidecar_len+batch_len+32==len(b),"bundle length mismatch")
    sidecar=b[56:56+sidecar_len]
    batch=b[56+sidecar_len:-32]
    info=inspect_batch(batch)
    require(len(batch)==batch_len,"bundle batch length")
    require(info["sha256"].encode() in sidecar,"bundle sidecar missing batch binding")
    return {**info,"bundle_bytes":len(b)}

def bytes_used(directory: Path) -> dict:
    apparent=allocated=files=0
    if not directory.exists():
        return {"apparent_bytes":0,"allocated_bytes":0,"files":0}
    for root, dirs, names in os.walk(directory, followlinks=False):
        allocated+=Path(root).lstat().st_blocks*512
        for name in names:
            st=(Path(root)/name).lstat()
            apparent+=st.st_size; allocated+=st.st_blocks*512; files+=1
    return {"apparent_bytes":apparent,"allocated_bytes":allocated,"files":files}

def identity(revision: int, message: str) -> list[str]:
    # Same complete intent used for producing wire and publishing the commit.
    return [AUTHOR,EMAIL,AUTHOR,EMAIL,str(BLOOD_EPOCH+revision),"0","+0000",message]

def run_workflow(kind: str, root: Path, seed: Path, size: int, revisions: int, env: dict, bins: dict, timeout: int):
    repo=root/"repo"; root.mkdir(); prepare_tree(repo,seed)
    intents=root/"external-intents"  # outside the repo, never staged; counted separately
    row={"tool":kind,"edits":[],"native_commit_ids":[],"native_add_acks":[],"native_pack_acks":[]}
    def call(argv, label):
        return invoke(argv,repo,env,timeout,label)
    if kind=="blood":
        t,_,_=call([bins["blood_init"],"init"],"blood init")
    elif kind=="go":
        t,_,_=call([bins["go"],"init"],"go init")
    else:
        t,_,_=call([bins["git"],"init","--initial-branch=main"],"git init")
    row["init_s"]=t
    for revision in range(revisions+1):
        if revision:
            change(repo,revision,size)
        selection=select_initial() if revision==0 else ["assets/scene.bin","src/file000.py"]
        message="initial" if not revision else f"edit {revision}"
        add_phases={}; commit_phases={}
        if kind=="blood":
            # Include creation of the REQUIRED external directory in measured
            # add total. Actual CLI enables staging, captures, saves durable
            # bundle, appends pack and publishes index. No external enable
            # call or preparatory publication on timed repository.
            start=time.perf_counter_ns()
            idir=intents/f"add-{revision}";idir.mkdir(parents=True)
            argv=[bins["blood_add"],"add",repo,idir]
            for f in selection:argv += ["--file",f]
            cli,stdout,stderr=call(argv,"blood native add")
            add=(time.perf_counter_ns()-start)/1e9
            require(stdout.startswith(b"OK staged "),"missing native staged acknowledgement")
            add_phases["native_add_cli_s"]=cli
            row["native_add_acks"].append(stdout.decode("utf-8","replace").strip())
            row["native_pack_acks"].append(stderr.decode("utf-8","replace").strip())
            # This is the current native logical commit, including ALL
            # prerequisites. Intent wire generation, one-record batch framing
            # + file write, native durable pack append, and prepared-index/ref
            # CAS/neutral-cleanup native writer are inside this one total.
            start=time.perf_counter_ns()
            args=identity(revision,message)
            idir=intents/f"commit-{revision}";idir.mkdir()
            plan,wire,_=call([bins["blood_intent"],"wire",repo,*args],"blood commit intent")
            commit_phases["intent_cli_s"]=plan
            frame_start=time.perf_counter_ns()
            batch=batch_one(wire); target=idir/"commit.batch"
            with target.open("xb") as f:
                f.write(batch)
            # Batch is a synchronous input to native pack append, not a
            # publication or acknowledged durability boundary. The native
            # appender handles real object/namespace durability barriers.
            commit_phases["frame_and_write_s"]=(time.perf_counter_ns()-frame_start)/1e9
            pack,pack_out,_=call([bins["blood_packappend"],"append",repo,target],"blood commit pack append")
            commit_phases["pack_append_cli_s"]=pack
            require(pack_out.startswith(b"OK "), "missing pack append acknowledgement")
            writer,stdout,_=call([bins["blood_commit"],"commit",repo,*args],"blood guarded commit")
            commit=(time.perf_counter_ns()-start)/1e9
            commit_phases["commit_writer_cli_s"]=writer
            m=re.search(rb"\bcommit=(pv2:commit:sha256:[0-9a-f]{64})\b",stdout)
            require(m is not None and m.group(1).decode()==typed_id(envelope_id(wire)),"commit acknowledgement/type mismatch")
            row["native_commit_ids"].append(m.group(1).decode())
        else:
            binary=bins[kind]
            add,_,_=call([binary,"add","--",*selection],f"{kind} add")
            commit,_,_=call([binary,"commit","-m",message],f"{kind} commit")
        result={"add_s":add,"commit_s":commit,"add_commit_s":add+commit,
                "add_phases":add_phases,"commit_phases":commit_phases}
        if revision==0:
            row.update(initial_add_s=add,initial_commit_s=commit,initial_add_commit_s=add+commit,
                       initial_add_phases=add_phases,initial_commit_phases=commit_phases)
        else:row["edits"].append(result)
    # Metadata storage capture after all timed operations and prior to any oracle.
    row["metadata_final"]=bytes_used(repo/(".git" if kind=="git" else ".pebble"))
    row["external_intent_artifacts"]=bytes_used(intents)
    return row

def preflight(root: Path, seed: Path, env: dict, bins: dict, timeout: int):
    root.mkdir(); repo=root/"repo"; prepare_tree(repo,seed)
    start=time.perf_counter_ns()
    invoke([bins["blood_init"],"init"],repo,env,timeout,"preflight init")
    invoke([bins["blood_add"],"enable",repo],repo,env,timeout,"preflight staging enable")
    argv=[bins["blood_transport"],repo]
    for path in select_initial():argv += ["--file",path]
    _,batch,sidecar=invoke(argv,repo,env,timeout,"preflight read-only transport")
    info=inspect_batch(batch)
    require(info["sha256"].encode() in sidecar,"preflight batch binding")
    return {**info,"separate_disposable_repo":True,"excluded_wall_s":(time.perf_counter_ns()-start)/1e9}

def loose_objects(repo: Path)->dict:
    out={}
    for p in sorted((repo/".pebble/objects").iterdir()):
        require(re.fullmatch(r"[0-9a-f]{2}-[0-9a-f]{64}\.obj",p.name) is not None,"unexpected loose object name")
        w=p.read_bytes(); a=envelope_id(w)
        require(p.name==f"{a[0]:02x}-{a[1:].hex()}.obj","loose object name/address mismatch")
        out[a]=sha(w)
    return out

def packed_objects(repo: Path)->dict:
    out={}
    base=repo/".pebble"
    require(not list((base/"objects").iterdir()),"Blood storage is not packed-only")
    for p in sorted(base.glob("pack-*.pack")):
        b=p.read_bytes()
        require(len(b)>=44 and b[:8]==b"PBPACK\0\1","bad raw pack")
        d=hashlib.sha256(b[:-32]).digest()
        require(b[-32:]==d and p.name==f"pack-{d.hex()}.pack","pack name/footer mismatch")
        count=struct.unpack_from(">I",b,8)[0];pos=12;prior=b""
        for _ in range(count):
            require(pos+50<=len(b)-32,"pack frame truncated")
            a=b[pos:pos+33]; codec=b[pos+33]
            raw,stored=struct.unpack_from(">QQ",b,pos+34);pos+=50
            require(codec==0 and raw==stored and pos+stored<=len(b)-32 and a>prior,"not canonical raw pack")
            w=b[pos:pos+stored];pos+=stored
            require(envelope_id(w)==a,"typed pack address mismatch")
            h=sha(w)
            require(a not in out or out[a]==h,"conflicting physical duplicate")
            out[a]=h;prior=a
        require(pos==len(b)-32,"trailing pack data")
    require(bool(out),"missing raw packs")
    return out

def verify_root(row: dict, root: Path, expected: list[dict], env: dict, bins: dict, timeout: int):
    repo=root/"repo"; kind=row["tool"]; revisions=len(expected)-1
    result={"tool":kind,"history_hash_checks":0}
    # Old Go CLI is an independent reader for both native Blood and Go
    # repositories. All oracle IO happens AFTER the entire timed experiment.
    for i,wants in enumerate(expected):
        rev="HEAD" if i==revisions else f"HEAD~{revisions-i}"
        for pathname,want in wants.items():
            argv=([bins["git"],"show",f"{rev}:{pathname}"] if kind=="git"
                  else [bins["go"],"show",rev,"--",pathname])
            _,output,_=invoke(argv,repo,env,timeout,f"{kind} historical {rev} {pathname}")
            require(sha(output)==want,f"{kind} history bytes mismatch")
            result["history_hash_checks"]+=1
    # Check unchanged source selections and exact final worktree. No native
    # status/restore timing: old Go status/fsck is interop verification only.
    for pathname,want in expected[-1].items():require(digest(repo/pathname)==want,"final worktree mismatch")
    for i in range(1,SOURCE_COUNT):
        require((repo/f"src/file{i:03}.py").read_bytes()==source_bytes(i),"unchanged source mismatch")
    require((repo/".pebbleignore").read_bytes()==IGNORE_BYTES,"identical selected config mismatch")
    if kind=="git":
        _,status,_=invoke([bins["git"],"status","--porcelain"],repo,env,timeout,"Git status oracle")
        require(not status,"Git working tree dirty")
        invoke([bins["git"],"fsck","--full"],repo,env,timeout,"Git fsck oracle")
        _,history,_=invoke([bins["git"],"rev-list","HEAD"],repo,env,timeout,"Git history oracle")
        require(len(history.splitlines())==len(expected),"Git revision count mismatch")
        result["git_clean_status_fsck"]=True
        return result
    require((repo/".pebble/index").read_bytes()==NEUTRAL_INDEX,"index not neutral after commit")
    _,status,_=invoke([bins["go"],"status"],repo,env,timeout,f"{kind} Go status oracle")
    require(b"Working tree clean" in status,f"{kind} Go reader reports dirty worktree")
    _,fsck,_=invoke([bins["go"],"fsck"],repo,env,timeout,f"{kind} Go fsck oracle")
    result.update(go_reader_clean_status_fsck=True,go_fsck_output=fsck.decode("utf-8","replace").strip()[:300])
    if kind=="blood":
        _,history,_=invoke([bins["blood_reader"],"history",repo],repo,env,timeout,"Blood history oracle")
        ids=history.decode().splitlines()
        require(ids==list(reversed(row["native_commit_ids"])),"native history/commit acknowledgements mismatch")
        invoke([bins["blood_reader"],"verify-graph",repo,ids[0]],repo,env,timeout,"Blood graph oracle")
        result.update(native_history_verified=True)
        result["stage_batches"]=[inspect_bundle(root/"external-intents"/f"add-{i}"/"intent.bin") for i in range(len(expected))]
        result["commit_batches"]=[inspect_batch((root/"external-intents"/f"commit-{i}"/"commit.batch").read_bytes()) for i in range(len(expected))]
        require(all(b["records"]==1 for b in result["commit_batches"]),"commit batch not single record")
        objects=packed_objects(repo)
    else:
        _,history,_=invoke([bins["go"],"log"],repo,env,timeout,"Go history oracle")
        require(len([x for x in history.splitlines() if x.startswith(b"commit ")])==len(expected),"Go revision count mismatch")
        objects=loose_objects(repo)
    # Canonical object IDs + independently verified record content; commits
    # deliberately excluded because native creation timestamps differ.
    canon={a.hex():h for a,h in objects.items() if a[0] in (1,2,3,4)}
    result["noncommit_objects"]=len(canon)
    result["_canonical"]=canon
    return result

def stats(vals):
    return {"samples_s":vals,"median_s":statistics.median(vals),"min_s":min(vals),"max_s":max(vals)}

def summaries(rows):
    out={}
    for kind in TOOLS:
        samples=[r for r in rows if r["tool"]==kind]
        out[kind]={k:stats([r[k] for r in samples]) for k in PHASES}
        for key in ("add_s","commit_s","add_commit_s"):
            out[kind][f"repeat_{key}"]=stats([e[key] for r in samples for e in r["edits"]])
        for field in ("metadata_final","external_intent_artifacts"):
            out[kind][field+"_median"]={k:statistics.median(r[field][k] for r in samples)
                                             for k in ("apparent_bytes","allocated_bytes","files")}
        if kind=="blood":
            keys=("intent_cli_s","frame_and_write_s","pack_append_cli_s","commit_writer_cli_s")
            out[kind]["initial_commit_phase_medians_s"]={k:statistics.median(r["initial_commit_phases"][k] for r in samples) for k in keys}
            out[kind]["repeat_commit_phase_medians_s"]={k:statistics.median(e["commit_phases"][k] for r in samples for e in r["edits"]) for k in keys}
    return out

def write_json(path: Path, data):
    path.write_text(json.dumps(data,indent=2)+"\n")

def verify_run(out,report,expected,env,bins,timeout):
    require(report["timing_complete"],"timed experiment incomplete")
    require({k:digest(v) for k,v in bins.items()}==report["conditions"]["binary_sha256"],"binary hashes differ from timed run")
    verified=[]; canonical={}
    report["verified"]=False
    report.pop("error",None);report.pop("summaries",None)
    verification_start=time.perf_counter_ns()
    for i in range(1,report["conditions"]["trials_per_tool"]+1):
        for kind in TOOLS:
            row=next(r for r in report["samples"] if r["trial"]==i and r["tool"]==kind)
            print("verify",kind,i,flush=True)
            result=verify_root(row,out/f"{kind}-{i}",expected,env,bins,timeout)
            if "_canonical" in result:canonical[kind,i]=result.pop("_canonical")
            result["trial"]=i;verified.append(result)
            report["verification"]=verified
            write_json(out/"report.json",report)
        require(canonical["go",i]==canonical["blood",i],f"noncommit canonical typed record parity failed in trial {i}")
    report["verification_wall_s"]=(time.perf_counter_ns()-verification_start)/1e9
    report["noncommit_canonical_record_parity_all_trials"]=True
    report["verified"]=True
    report["summaries"]=summaries(report["samples"])
    write_json(out/"report.json",report)
    print(json.dumps(report["summaries"],indent=2),flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--describe",action="store_true",help="no commands or writes; fixture bound only")
    mode.add_argument("--run",action="store_true")
    mode.add_argument("--verify-existing",action="store_true",help="untimed correctness checks for completed --timing-only report")
    p.add_argument("--timing-only",action="store_true",help="save raw timed run, defer all interoperability verification")
    p.add_argument("--approved-timing",action="store_true",help="set only after root integration and explicit exclusive timing approval")
    p.add_argument("--size-mib",type=int,choices=[1,2],default=1)
    p.add_argument("--revisions",type=int,choices=[1,2,3,4],default=4)
    p.add_argument("--trials",type=int,default=3)
    p.add_argument("--timeout",type=int,default=600,help="per command timeout in seconds, including old packed Go reader")
    p.add_argument("--out",type=Path)
    p.add_argument("--blood-source-commit",help="exact integrated source Git SHA-1, required for approved timed run")
    for key in ("go","git","blood-init","blood-add","blood-transport","blood-intent","blood-packappend","blood-commit","blood-reader"):
        p.add_argument("--"+key,type=Path)
    a=p.parse_args()
    dataset=describe(a.size_mib,a.revisions)
    if a.describe:
        print(json.dumps(dataset,indent=2));return
    if a.run:
        require(a.approved_timing,"Do not run timing until root explicitly approves exclusive window")
        require(isinstance(a.blood_source_commit,str) and re.fullmatch(r"[0-9a-f]{40}",a.blood_source_commit) is not None,"require exact integrated --blood-source-commit SHA-1")
    require(a.out is not None and a.trials==3,"require --out and exactly three paired trials for this experiment")
    names=("go","git","blood_init","blood_add","blood_transport","blood_intent","blood_packappend","blood_commit","blood_reader")
    bins={}
    for n in names:
        v=getattr(a,n);require(v is not None,f"missing --{n.replace('_','-')}")
        v=v.resolve();require(v.is_file() and os.access(v,os.X_OK),f"not executable: {n}")
        bins[n]=v
    out=a.out.resolve()
    if a.verify_existing:
        report=json.loads((out/"report.json").read_text())
        require(report["conditions"]["pinned_go_source"]==ORIGINAL_COMMIT,"unexpected Go source")
        if a.blood_source_commit: require(report["conditions"]["blood_source_commit"]==a.blood_source_commit,"Blood source commit mismatch")
        require(digest(out/"seed.bin")==report["dataset"]["initial_asset_sha256"],"seed changed")
        expected=expected_history(out/"seed.bin",report["dataset"]["revisions_after_initial"])
        # Separate fresh HOME/TMPDIR for oracle verification, not timed work.
        import tempfile
        with tempfile.TemporaryDirectory(dir=out,prefix="verify-") as tmp:
            env=environment(Path(tmp)/"home",Path(tmp)/"tmp")
            try:
                verify_run(out,report,expected,env,bins,a.timeout)
            except Exception as e:
                report["verified"]=False
                report["error"]=f"{type(e).__name__}: {str(e)[:1200]}"
                write_json(out/"report.json",report)
                raise
        return
    out.mkdir(parents=True,exist_ok=False)
    env=environment(out/"home",out/"tmp")
    seed=out/"seed.bin";seed.write_bytes(random.Random(SEED).randbytes(dataset["binary_bytes"]))
    dataset["initial_asset_sha256"]=digest(seed)
    expected=expected_history(seed,a.revisions)
    report={"dataset":dataset,"conditions":{
        "trials_per_tool":a.trials,"order":"fixed-seed randomized tool permutation in each fresh paired trial; all timing before compatibility verification",
        "pinned_go_source":ORIGINAL_COMMIT,"blood_source_commit":a.blood_source_commit,"blood_toolchain":"integrated Blood 0.0.26 / Clang 19 (root-qualified)","git_version":subprocess.check_output([str(bins["git"]),"--version"],text=True).strip(),
        "platform":platform.machine(),"kernel":platform.release(),
        "binary_sha256":{k:digest(v) for k,v in bins.items()},
        "go_and_git":"original pinned Go stock policy; stock Git config/global/system excluded, normal compression, explicit leaf selection",
        "blood":"native Linux experimental raw-packed-only init/add; stock ROCK chunk policy; native deterministic commit intent+framing+packappend+guarded commit; same identity/message, explicit frozen timestamps unlike Go/Git wall-clock",
        "time":"wall clock includes process startup, all required native add and commit phases incl external intent create; setup input generation/edit, preflight, metadata accounting, compatibility reads excluded; no cache eviction or CPU pinning",
        "storage":"repository metadata and external recovery/transport artifacts reported separately, both logical and allocated; no GC or packing benchmark",
        "scope":"first bounded regular-file staged-only slice, not full Git/Go equivalence, no native restore/status timing or remote/merge/ignore/deletion claims. Identical preexisting .pebbleignore is selected by all three tools so native-generated config is not an unstaged extra."},
        "preflight":None,"timing_complete":False,"verified":False,"samples":[]}
    write_json(out/"report.json",report)
    try:
        report["preflight"]=preflight(out/"preflight",seed,env,bins,a.timeout)
        write_json(out/"report.json",report)
        print("preflight",json.dumps(report["preflight"]),flush=True)
        rng=random.Random(SEED)
        for i in range(1,a.trials+1):
            order=list(TOOLS);rng.shuffle(order)
            print("trial",i,"order",order,flush=True)
            for kind in order:
                print("start",kind,i,flush=True)
                row=run_workflow(kind,out/f"{kind}-{i}",seed,dataset["binary_bytes"],a.revisions,env,bins,a.timeout)
                row["trial"]=i;report["samples"].append(row)
                write_json(out/"report.json",report)
                print(kind,i,{k:round(row[k],4) for k in PHASES},flush=True)
        report["timing_complete"]=True
        # Timing ends here; no oracle or summary in a timing-only run.
        require({k:digest(v) for k,v in bins.items()}==report["conditions"]["binary_sha256"],"binary changed during timing")
        write_json(out/"report.json",report)
        print("TIMING COMPLETE; raw samples saved, not yet qualified",flush=True)
        if a.timing_only:return
        verify_run(out,report,expected,env,bins,a.timeout)
    except Exception as e:
        report["verified"]=False
        report["error"]=f"{type(e).__name__}: {str(e)[:1200]}"
        write_json(out/"report.json",report)
        raise
if __name__=="__main__":
    main()
