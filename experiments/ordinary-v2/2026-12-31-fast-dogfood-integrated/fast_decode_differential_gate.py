#!/usr/bin/env python3
"""Fresh versioned fast INIT->ADD->parentless COMMIT correctness/recovery.
Only new temporary repositories. No marker substitution for live operations.
A separate copy is normalized solely for external strict readers after completion.
"""
import argparse, hashlib, json, os, pathlib, shutil, signal, stat, subprocess, sys, tempfile, select, fcntl
P=pathlib.Path
root=P(__file__).resolve().parent;toolchain=root.parent/"pebble-toolchain-dec30"
sys.path.insert(0,str(toolchain/"add-audit"))
import fixture, verify_raw_history as audit
ap=argparse.ArgumentParser()
for name in ("fast-init","fast-add","fast-commit","fast-codec","strict","report","prior-add"):
    ap.add_argument("--"+name,type=P,required=True)
a=ap.parse_args()
for name in ("fast_init","fast_add","fast_commit","fast_codec","strict","report","prior_add"):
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
    rows.append(row);a.report.write_text(json.dumps({"rows":rows,"scope":"actual durable ADD decode differential; checksummed malformed wrappers and inner envelopes; no repository migration"},indent=2)+"\n");print(row,flush=True)

def frame_fields(raw):
    q=audit.Reader(raw[8:-32]);fields=[]
    for _ in range(5):fields.append(q.take(q.n64()))
    q.end();return fields
def enc_fields(fields,magic=b"PBIADD1\0"):
    body=magic+b"".join(len(v).to_bytes(8,"big")+v for v in fields)
    return body+hashlib.sha256(body).digest()
def fix(raw):return raw[:-32]+hashlib.sha256(raw[:-32]).digest()
def mutate(raw,case):
 f=frame_fields(raw)
 if case=="outer-checksum":return raw[:-1]+bytes([raw[-1]^1])
 if case=="outer-magic":return enc_fields(f,b"PBIADD2\0")
 if case=="outer-reserved":return enc_fields(f,b"PBIADD1\1")
 if case=="outer-extra":return fix(raw[:-32]+b"extra"+raw[-32:])
 if case=="outer-length":return fix(raw[:8]+(2**63).to_bytes(8,"big")+raw[16:])
 if case=="catalog-checksum":f[0]=f[0][:-1]+bytes([f[0][-1]^1])
 if case=="catalog-version":f[0]=fix(b"PBCATL\0\2"+f[0][8:])
 if case=="prior-empty":f[1]=b""
 if case=="name-nonhex":f[2]=b"z"*64
 if case=="name-uppercase":f[2]=b"A"*64
 if case=="name-length":f[2]=b"0"*63
 if case=="address-misaligned":f[3]+=b"x"
 if case=="inner-magic":f[4]=fix(b"PBABC\0\0\1"+f[4][8:])
 if case=="inner-reserved":f[4]=fix(f[4][:6]+b"\1"+f[4][7:])
 if case=="inner-checksum":f[4]=f[4][:-1]+bytes([f[4][-1]^1])
 if case=="inner-length":f[4]=fix(f[4][:40]+(2**63).to_bytes(8,"big")+f[4][48:])
 if case=="inner-trailing":f[4]=fix(f[4][:-32]+b"trailing"+f[4][-32:])
 if case=="inner-binding":f[4]=fix(f[4][:8]+bytes([f[4][8]^1])+f[4][9:])
 if case=="inner-batch":f[4]=fix(f[4][:-33]+bytes([f[4][-33]^1])+f[4][-32:])
 return enc_fields(f)
with tempfile.TemporaryDirectory(prefix="pebble-fast-decode-") as td:
 w=P(td);env=fixture.environment(w/"home",w/"tmp")
 cases=["valid","outer-checksum","outer-magic","outer-reserved","outer-extra","outer-length","catalog-checksum","catalog-version","prior-empty","name-nonhex","name-uppercase","name-length","address-misaligned","inner-magic","inner-reserved","inner-checksum","inner-length","inner-trailing","inner-binding","inner-batch"]
 for case in cases:
  for lane in ("prior","candidate"):
   nl=a.prior_add if lane=="prior" else a.fast_add
   where=w/(case+"-"+lane);repo=init(where,env);files=setup_files(repo);ad=intent(where,"add");wanted=capture(repo,files)
   q=pause([nl,"fast-add",repo,ad,*[v for f in files for v in ("--file",f)],"--pause=after-bundle"],repo,env,"after-bundle");kill(q);guard_free(repo)
   leaf=ad/"incremental-add-intent.bin";raw=leaf.read_bytes()
   prior=physical(repo);live=worktree(repo)
   if case!="valid":leaf.write_bytes(mutate(raw,case))
   rr=run([nl,"fast-add-resume",repo,ad],repo,env,ok=case=="valid")
   if case=="valid":verify(repo,wanted,True,env)
   else:assert physical(repo)==prior and worktree(repo)==live and b"OK " not in rr.stdout
   save({"case":case,"lane":lane,"accepted":case=="valid","no_mutation_on_refusal": True})
print("PASS",len(rows),"actual decoder differential gates")
