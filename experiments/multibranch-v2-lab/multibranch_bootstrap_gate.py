#!/usr/bin/env python3
"""Fresh versioned fast INIT->ADD->parentless COMMIT correctness/recovery.
Only new temporary repositories. No marker substitution for live operations.
A separate copy is normalized solely for external strict readers after completion.
"""
import argparse, hashlib, json, os, pathlib, shutil, signal, stat, subprocess, sys, tempfile, select, fcntl
P=pathlib.Path
root=P(__file__).resolve().parent;toolchain=root.parent/"pebble-toolchain-dec30"
sys.path.insert(0,str(toolchain/"add-audit"))
import fixture, verify_raw_history_bootstrap as audit
ap=argparse.ArgumentParser()
for name in ("fast-init","fast-add","fast-commit","fast-codec","strict","report"):
    ap.add_argument("--"+name,type=P,required=True)
a=ap.parse_args()
for name in ("fast_init","fast_add","fast_commit","fast_codec","strict","report"):
    setattr(a,name,getattr(a,name).resolve())
assert not a.report.exists()
marker=b"pebble-format 2\nrequires incremental-integrity-v2\nrequires staging-v1\n"
strict_marker=b"pebble-format 2\nrequires filesystem-v1\nrequires staging-v1\n"
neutral=b"pebble-index 1\nempty\n";zero=bytes(33);head=b"heads/main"
basecat=b"PBCATL\0\1"+bytes(4);empty_catalog=basecat+hashlib.sha256(basecat).digest()
def snapshot(path):
    d={}
    for x in path.rglob("*"):
        n=x.relative_to(path).as_posix();st=x.lstat()
        if stat.S_ISLNK(st.st_mode):d[n]=("link",os.readlink(x))
        elif stat.S_ISREG(st.st_mode):d[n]=("file",stat.S_IMODE(st.st_mode),hashlib.sha256(x.read_bytes()).hexdigest())
        elif stat.S_ISDIR(st.st_mode):d[n]=("dir",stat.S_IMODE(st.st_mode))
        else:raise AssertionError(n)
    return d
def physical(repo):return {n:v for n,v in snapshot(repo).items() if n.startswith(".pebble/") and n not in (".pebble/write.guard",".pebble/worktree.guard") and not any(p.startswith(".pebble-tmp-") for p in n.split("/"))}
def worktree(repo):return {n:v for n,v in snapshot(repo).items() if n!=".pebble" and not n.startswith(".pebble/")}
def run(argv,cwd,env,ok=True):
    p=subprocess.run(list(map(str,argv)),cwd=cwd,env=env,capture_output=True,timeout=180)
    assert (p.returncode==0)==ok,(argv[:5],p.returncode,p.stdout[-1000:],p.stderr[-1000:])
    return p
def guard_free(repo):
    for leaf in ("worktree.guard","write.guard"):
        with (repo/".pebble"/leaf).open("rb") as f:
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);fcntl.flock(f,fcntl.LOCK_UN)
def data(objects,manifest):
    r=audit.Reader(objects[manifest]);n=r.n64();digest=r.take(32);pages=r.n32();raw=bytearray()
    for _ in range(pages):
        page=r.link(2);length=r.n64();q=audit.Reader(objects[page]);at=len(raw)
        for _ in range(q.n32()):
            ch=q.link(1);size=q.n64();assert len(objects[ch])==size;raw.extend(objects[ch])
        q.end();assert len(raw)-at==length
    r.end();assert len(raw)==n and hashlib.sha256(raw).digest()==digest
    return bytes(raw)
def read_state(repo,staged):
    objects,_,_=audit.raw_objects(repo);assert len(objects)>4096,("record threshold",len(objects));m=repo/".pebble";ix=(m/"index").read_bytes();refs=sorted((m/"refs").glob("*.ref"))
    if staged:
        assert refs==[] and ix!=neutral and hashlib.sha256(ix[:-32]).digest()==ix[-32:]
        r=audit.Reader(ix[len(b"pebble-index 1\n"):-32]);assert r.take(r.n32())==head and r.take(33)==zero;tree=r.link(4);assert r.take(33)==zero;r.end();tip=zero
    else:
        assert len(refs)==1 and ix==neutral
        assert refs[0].name==hashlib.sha256(head).hexdigest()+".ref"
        r=audit.Reader(refs[0].read_bytes());assert r.take(r.n32())==head;tip=r.link(5);r.end()
        r=audit.Reader(objects[tip]);tree=r.link(4);assert r.n32()==0,"first commit not parentless"
    r=audit.Reader(objects[tree]);entries={}
    for _ in range(r.n32()):
        path=r.text(4096);mode=r.take(1)[0];manifest=r.link(3);assert path not in entries and mode<2
        entries[path]=(mode,data(objects,manifest))
    r.end()
    return tip,tree,entries,objects
def init(where,env,fast=True):
    where.mkdir();repo=where/"repo";repo.mkdir()
    run([a.fast_init if fast else a.strict,"fast-init-branches" if fast else "init"],repo,env)
    if fast:
        m=repo/".pebble";assert (m/"format").read_bytes()==marker and (m/"HEAD").read_bytes()==b"ref: heads/main\n" and (m/"index").read_bytes()==neutral and (m/"pack-catalog").read_bytes()==empty_catalog
        assert not list((m/"objects").iterdir()) and not list((m/"refs").iterdir()) and not list(m.glob("pack-*.pack"))
        guard_free(repo);run([a.fast_codec,"fsck",repo],repo,env);run([a.strict,"fsck",repo],repo,env,ok=False)
    return repo
def setup_files(repo):
    (repo/"src").mkdir();(repo/"assets").mkdir()
    (repo/"src/main.py").write_bytes(b"# first code\n")
    (repo/"src/empty").write_bytes(b"")
    shutil.copyfile(toolchain/"add-audit/result-dec30-qualified/seed.bin",repo/"assets/blob")
    (repo/"src/exec").write_bytes(b"#!/bin/sh\nexit 0\n");(repo/"src/exec").chmod(0o755)
    (repo/"assets/unselected").write_bytes(b"unselected")
    extras=[f"src/extra{i:03}.txt" for i in range(62)]
    for i,f in enumerate(extras):(repo/f).write_bytes(f"selected extra {i}\n".encode())
    return ["src/main.py","src/empty","assets/blob","src/exec"]+extras
def capture(repo,files):return {f:(int(bool((repo/f).stat().st_mode&0o111)),(repo/f).read_bytes()) for f in files}
def intent(where,name):d=where/name;d.mkdir(mode=0o700);return d
def add(repo,ad,files,fast=True,*flags):
    return [a.fast_add if fast else a.strict,"fast-add" if fast else "add",repo,ad,*[q for f in files for q in ("--file",f)],*flags]
def commit(repo,ci,fast=True,*flags):
    return [a.fast_commit if fast else a.strict,"fast-commit" if fast else "commit",repo,ci,*fixture.identity(0,"first real commit"),*flags]
def ra(repo,ad):return [a.fast_add,"fast-add-resume",repo,ad]
def rc(repo,ci):return [a.fast_commit,"fast-resume",repo,ci]
def verify(repo,wanted,staged,env):
    state=read_state(repo,staged);assert state[2]==wanted
    run([a.fast_codec,"fsck",repo],repo,env)
    guard_free(repo)
    return state
def retry(repo,ad,cmd,env):
    before=snapshot(repo);ib=snapshot(ad);run(cmd,repo,env);assert snapshot(repo)==before and snapshot(ad)==ib
def pause(argv,repo,env,seam):
    q=subprocess.Popen(list(map(str,argv)),cwd=repo,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
    try:
        ready,_,_=select.select([q.stdout],[],[],60);assert ready,(seam,q.poll())
        line=q.stdout.readline();assert line==f"PAUSED {seam}\n".encode(),(seam,line,q.poll());return q
    except BaseException:
        if q.poll() is None:os.killpg(q.pid,signal.SIGKILL);q.communicate()
        raise
def kill(q):
    os.killpg(q.pid,signal.SIGKILL);q.communicate(timeout=20)
rows=[]
def save(row):
    rows.append(row);a.report.write_text(json.dumps({"rows":rows,"scope":"true fresh fast-format repositories, parentless commit, process interruption only; never migrated"},indent=2)+"\n");print(row,flush=True)
with tempfile.TemporaryDirectory(prefix="pebble-fast-bootstrap-gate-") as tmp:
    w=P(tmp);env=fixture.environment(w/"home",w/"temp");env.pop("LD_PRELOAD",None)
    # Native strict/fast first ADD and first COMMIT exact typed-object parity,
    # including a second ADD while branch is still unborn and dirty prior.
    reference=None
    for fast in (False,True):
        where=w/f"pair-{fast}";repo=init(where,env,fast);files=setup_files(repo)
        wanted=capture(repo,files);ad=intent(where,"first-add");ad2=intent(where,"second-add");ci=intent(where,"commit")
        if fast:
            empty_before=physical(repo);out=run(commit(repo,ci),repo,env,ok=False);assert not list(ci.iterdir()) and physical(repo)==empty_before and b"OK " not in out.stdout
        run(add(repo,ad,files,fast),repo,env);staged=read_state(repo,True);assert staged[2]==wanted
        if fast:verify(repo,wanted,True,env);retry(repo,ad,ra(repo,ad),env)
        (repo/"src/main.py").write_bytes(b"dirty later first selected\n")
        (repo/"src/second.py").write_bytes(b"second staged file\n");wanted.update(capture(repo,["src/second.py"]))
        live=worktree(repo);run(add(repo,ad2,["src/second.py"],fast),repo,env)
        assert worktree(repo)==live;second=read_state(repo,True);assert second[2]==wanted
        if fast:verify(repo,wanted,True,env);retry(repo,ad2,ra(repo,ad2),env)
        run(commit(repo,ci,fast),repo,env);final=read_state(repo,False);assert final[2]==wanted and worktree(repo)==live
        if not fast:reference=(staged,second,final)
        else:
            assert (staged,second,final)==reference
            verify(repo,wanted,False,env);retry(repo,ci,rc(repo,ci),env)
            normalized=where/"strict-audit-copy";shutil.copytree(repo,normalized);(normalized/".pebble/format").write_bytes(strict_marker)
            run([a.strict,"fsck",normalized],normalized,env);run([toolchain/"go-verified-reader","fsck"],normalized,env)
            save({"positive":"fresh-init-add-add-parentless-commit","exact_strict_typed_parity":True,"new_marker":True,"unselected_worktree_preserved":True,"strict_go_audit":True})
    # Initial ADD interruption with no preexisting pack: critical distinction
    # partial first pack vs complete catalog but still neutral unborn index.
    reference_add=None
    for seam,flag in ((None,None),("after-bundle","--pause="),("pack-visible","--pack-pause="),("indexes-visible","--pack-pause="),("catalog-visible","--pack-pause="),("before-stage","--pause="),("visible","--stage-pause=")):
        where=w/f"first-add-{seam}";repo=init(where,env);files=setup_files(repo);wanted=capture(repo,files);ad=intent(where,"add");live=worktree(repo)
        if seam is None:run(add(repo,ad,files),repo,env)
        else:
            q=pause(add(repo,ad,files,True,flag+seam),repo,env,seam);assert (ad/"incremental-add-intent.bin").is_file();kill(q);guard_free(repo);run(ra(repo,ad),repo,env)
        state=verify(repo,wanted,True,env);assert worktree(repo)==live;retry(repo,ad,ra(repo,ad),env)
        if reference_add is None:reference_add=state
        else:assert state==reference_add
        save({"first_add_kill":seam,"exact_final":True,"unborn_refs_absent":True,"idempotent":True})
    # Initial COMMIT branch absent: prepared, consumed, neutral retry,
    # including actual first ref no-replacement publication.
    reference_commit=None
    for seam,flag in ((None,None),("after-bundle","--pause="),("pack-visible","--pack-pause="),("catalog-visible","--pack-pause="),("prepare-visible","--commit-pause="),("ref-visible","--commit-pause="),("ref-durable","--commit-pause="),("cleanup-visible","--commit-pause=")):
        where=w/f"first-commit-{seam}";repo=init(where,env);files=setup_files(repo);wanted=capture(repo,files);ad=intent(where,"add");ci=intent(where,"commit")
        run(add(repo,ad,files),repo,env);live=worktree(repo)
        if seam is None:run(commit(repo,ci),repo,env)
        else:
            q=pause(commit(repo,ci,True,flag+seam),repo,env,seam);assert (ci/"incremental-commit-intent.bin").is_file();kill(q);guard_free(repo);run(rc(repo,ci),repo,env)
        state=verify(repo,wanted,False,env);assert worktree(repo)==live;retry(repo,ci,rc(repo,ci),env)
        if reference_commit is None:reference_commit=state
        else:assert state==reference_commit
        save({"first_commit_kill":seam,"parentless":True,"exact_final":True,"idempotent":True})
    # Missing branch was a bound preimage, not permission to overwrite any
    # newly appeared reference. Insert even exact candidate ref while paused.
    where=w/"foreign-first-ref";repo=init(where,env);files=setup_files(repo);ad=intent(where,"add");ci=intent(where,"commit")
    run(add(repo,ad,files),repo,env)
    q=pause(commit(repo,ci,True,"--commit-pause=ref-before"),repo,env,"ref-before")
    try:
        ix=(repo/".pebble/index").read_bytes();r=audit.Reader(ix[len(b"pebble-index 1\n"):-32]);assert r.take(r.n32())==head and r.take(33)==zero;r.link(4);candidate=r.link(5);r.end()
        leaf=repo/".pebble/refs"/(hashlib.sha256(head).hexdigest()+".ref")
        leaf.write_bytes(len(head).to_bytes(4,"big")+head+candidate);foreign=leaf.read_bytes()
        out,err=q.communicate(b"x",timeout=120);assert q.returncode!=0 and b"OK " not in out and leaf.read_bytes()==foreign and (repo/".pebble/index").read_bytes()==ix
        save({"negative":"appeared-first-ref","no_overwrite_or_cleanup":True})
    finally:
        if q.poll() is None:kill(q)
    # Unborn neutral repository with a fully catalogued orphan pack may only
    # be recovered by its exact retained prior intent, never a new ADD.
    where=w/"orphan-before-new-add";repo=init(where,env);files=setup_files(repo);ad=intent(where,"original-add")
    q=pause(add(repo,ad,files,True,"--pause=before-stage"),repo,env,"before-stage");kill(q)
    foreign=intent(where,"new-intent");before=physical(repo)
    out=run(add(repo,foreign,files),repo,env,ok=False);assert not list(foreign.iterdir()) and physical(repo)==before and b"OK " not in out.stdout
    run(ra(repo,ad),repo,env);verify(repo,capture(repo,files),True,env)
    save({"negative":"orphan-pack-without-matching-intent","fresh_refused_exact_resume_succeeded":True})
    where=w/"over-selection-limit";repo=init(where,env);ad=intent(where,"too-many");before=physical(repo)
    files=[f"src/{i:05}.txt" for i in range(10001)]
    out=run(add(repo,ad,files),repo,env,ok=False);assert not list(ad.iterdir()) and physical(repo)==before and b"incremental-selection-count" in out.stderr
    save({"negative":"over-10000-selection-limit","no_live_mutation":True})
print("PASS",len(rows),"16 MiB 66 selected file bootstrap workflow gates")
