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
marker=b"pebble-format 2\nrequires incremental-integrity-v1\nrequires staging-v1\n"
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
    objects,_,_=audit.raw_objects(repo);m=repo/".pebble";ix=(m/"index").read_bytes();refs=sorted((m/"refs").glob("*.ref"))
    tip=zero
    if refs:
        assert len(refs)==1 and refs[0].name==hashlib.sha256(head).hexdigest()+".ref"
        r=audit.Reader(refs[0].read_bytes());assert r.take(r.n32())==head;tip=r.link(5);r.end()
    if staged:
        assert ix!=neutral and hashlib.sha256(ix[:-32]).digest()==ix[-32:]
        r=audit.Reader(ix[len(b"pebble-index 1\n"):-32]);assert r.take(r.n32())==head and r.take(33)==tip;tree=r.link(4);assert r.take(33)==zero;r.end()
    else:
        assert tip!=zero and ix==neutral
        r=audit.Reader(objects[tip]);tree=r.link(4)
    r=audit.Reader(objects[tree]);entries={}
    for _ in range(r.n32()):
        path=r.text(4096);mode=r.take(1)[0];manifest=r.link(3);assert path not in entries and mode<2
        entries[path]=(mode,data(objects,manifest))
    r.end()
    return tip,tree,entries,objects
def init(where,env,fast=True):
    where.mkdir();repo=where/"repo";repo.mkdir()
    run([a.fast_init if fast else a.strict,"fast-init" if fast else "init"],repo,env)
    if fast:
        m=repo/".pebble";assert (m/"format").read_bytes()==marker and (m/"HEAD").read_bytes()==b"ref: heads/main\n" and (m/"index").read_bytes()==neutral and (m/"pack-catalog").read_bytes()==empty_catalog
        assert not list((m/"objects").iterdir()) and not list((m/"refs").iterdir()) and not list(m.glob("pack-*.pack"))
        guard_free(repo);run([a.fast_codec,"fsck",repo],repo,env);run([a.strict,"fsck",repo],repo,env,ok=False)
    return repo
def setup_files(repo):
    (repo/"src").mkdir();(repo/"assets").mkdir()
    (repo/"src/main.py").write_bytes(b"# first code\n")
    (repo/"src/empty").write_bytes(b"")
    (repo/"assets/blob").write_bytes(b"asset\x00data\n"*500)
    (repo/"src/exec").write_bytes(b"#!/bin/sh\nexit 0\n");(repo/"src/exec").chmod(0o755)
    (repo/"assets/unselected").write_bytes(b"unselected")
    return ["src/main.py","src/empty","assets/blob","src/exec"]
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
    rows.append(row);a.report.write_text(json.dumps({"rows":rows,"scope":"explicit selected regular-leaf deletion, actual process interruption, no migration"},indent=2)+"\n");print(row,flush=True)
def c2(repo,ci,fast=True):
    return [a.fast_commit if fast else a.strict,"fast-commit" if fast else "commit",repo,ci,*fixture.identity(1,"delete selected")]
def deladd(repo,ad,files,deletes,fast=True,*flags):
    return add(repo,ad,files,fast,*[q for f in deletes for q in ("--delete",f)],*flags)
def base(where,env,fast=True):
    repo=init(where,env,fast);files=setup_files(repo);wanted=capture(repo,files)
    run(add(repo,intent(where,"base-add"),files,fast),repo,env);run(commit(repo,intent(where,"base-commit"),fast),repo,env)
    assert read_state(repo,False)[2]==wanted
    return repo,files,wanted
def compare_state(repo,staged,wanted,env,fast=True):
    state=read_state(repo,staged);assert state[2]==wanted,(state[2].keys(),wanted.keys());run([a.fast_codec if fast else a.strict,"fsck",repo],repo,env);guard_free(repo);return state
def external_audit(repo,where,env):
    normalized=where/"audit";shutil.copytree(repo,normalized);(normalized/".pebble/format").write_bytes(strict_marker)
    run([a.strict,"fsck",normalized],normalized,env);run([toolchain/"go-verified-reader","fsck"],normalized,env)
with tempfile.TemporaryDirectory(prefix="pebble-fast-delete-") as tmp:
    w=P(tmp);env=fixture.environment(w/"home",w/"temp");env.pop("LD_PRELOAD",None)
    for kind in ("mixed","delete-all","nested-absent-parent","staged-prior"):
        match=None
        for fast in (False,True):
            where=w/f"{kind}-{fast}";repo,files,wanted=base(where,env,fast)
            if kind=="mixed":
                deleted=["assets/blob"];selected=["src/main.py"];(repo/selected[0]).write_bytes(b"new contents")
                (repo/deleted[0]).unlink();(repo/"src/empty").write_bytes(b"unselected dirty")
                wanted.update(capture(repo,selected))
            elif kind=="delete-all":
                deleted=files;selected=[]
                for x in deleted:(repo/x).unlink()
            elif kind=="nested-absent-parent":
                deleted=["src/main.py","src/empty","src/exec"];selected=[]
                shutil.rmtree(repo/"src")
            else:
                selected=[];deleted=["src/main.py"]
                (repo/"src/new").write_bytes(b"already staged");run(add(repo,intent(where,"staged"),["src/new"],fast),repo,env)
                wanted.update(capture(repo,["src/new"]));(repo/deleted[0]).unlink()
            for x in deleted:del wanted[x]
            live=worktree(repo);ad=intent(where,"delete");run(deladd(repo,ad,selected,deleted,fast),repo,env)
            stage=compare_state(repo,True,wanted,env,fast);assert worktree(repo)==live
            if fast:retry(repo,ad,ra(repo,ad),env)
            run(c2(repo,intent(where,"commit-delete"),fast),repo,env);final=compare_state(repo,False,wanted,env,fast);assert worktree(repo)==live
            if not fast:match=(stage,final)
            else:assert (stage,final)==match;external_audit(repo,where,env);save({"positive":kind,"typed_parity":True,"worktree_preserved":True,"external_audit":True})
    for case in ("present","untracked","duplicate","capture-delete-overlap","leaf-directory","leaf-symlink","parent-symlink","case-alias","parent-file"):
        where=w/case;repo,files,wanted=base(where,env)
        target=repo/"src/main.py";delete=["src/main.py"];capture_files=[]
        if case=="untracked":delete=["src/unknown"]
        elif case=="duplicate":delete*=2
        elif case=="capture-delete-overlap":capture_files=delete
        elif case=="leaf-directory":target.unlink();target.mkdir()
        elif case=="leaf-symlink":target.unlink();target.symlink_to(repo/"assets/blob")
        elif case=="parent-symlink":shutil.rmtree(repo/"src");(repo/"src").symlink_to(repo/"assets",target_is_directory=True)
        elif case=="parent-file":shutil.rmtree(repo/"src");(repo/"src").write_bytes(b"file")
        elif case=="case-alias":target.rename(repo/"src/MAIN.py")
        ad=intent(where,"delete");before=physical(repo);live=worktree(repo)
        run(deladd(repo,ad,capture_files,delete),repo,env,ok=False);assert physical(repo)==before and worktree(repo)==live and not list(ad.iterdir());save({"negative":case,"before_intent":True})
    for seam,flag in ((None,None),("after-bundle","--pause="),("pack-visible","--pack-pause="),("indexes-visible","--pack-pause="),("catalog-visible","--pack-pause="),("before-stage","--pause="),("before-publish","--stage-pause="),("visible","--stage-pause="),("durable","--stage-pause=")):
        where=w/f"kill-{seam}";repo,files,wanted=base(where,env);deleted=["src/main.py"];(repo/deleted[0]).unlink();del wanted[deleted[0]]
        ad=intent(where,"delete");live=worktree(repo)
        if seam is None:run(deladd(repo,ad,[],deleted),repo,env)
        else:q=pause(deladd(repo,ad,[],deleted,True,flag+seam),repo,env,seam);kill(q);guard_free(repo);run(ra(repo,ad),repo,env)
        compare_state(repo,True,wanted,env);assert worktree(repo)==live
        (repo/deleted[0]).write_bytes(b"recreated after success")
        retry(repo,ad,ra(repo,ad),env);compare_state(repo,True,wanted,env);save({"kill":seam,"recovery":True,"recreated_file_preserved":True})
    for seam,flag in (("after-transport","--pause="),("after-bundle","--pause="),("before-stage","--pause="),("before-publish","--stage-pause=")):
        where=w/f"reappear-{seam}";repo,files,wanted=base(where,env);deleted=["src/main.py"];target=repo/deleted[0];target.unlink();ad=intent(where,"delete");prior=(repo/".pebble/index").read_bytes()
        q=pause(deladd(repo,ad,[],deleted,True,flag+seam),repo,env,seam)
        try:
            target.write_bytes(b"new user data")
            out,err=q.communicate(b"x",timeout=60);assert q.returncode!=0 and b"OK " not in out and target.read_bytes()==b"new user data" and (repo/".pebble/index").read_bytes()==prior
            if (ad/"incremental-add-intent.bin").exists():run(ra(repo,ad),repo,env,ok=False)
            assert (repo/".pebble/index").read_bytes()==prior
        finally:
            if q.poll() is None:kill(q)
        save({"negative":"reappeared-"+seam,"index_preserved":True,"new_data_preserved":True})
print("PASS",len(rows),"explicit deletion gates")
