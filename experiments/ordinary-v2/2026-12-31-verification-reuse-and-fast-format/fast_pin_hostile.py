#!/usr/bin/env python3
"""Disposable-only corruption contract matrix for experimental reader, not a writer.
Usage: python3 partial_corruption.py STAGED_FIXTURE PROBE_CODEC STRICT_CODEC AUDIT_DIR
STAGED_FIXTURE must already have a canonical staged index and intact raw packs.
Never edits STAGED_FIXTURE or a real repository; flips copied file data only.
PROBE_CODEC explicit isolated build containing experimental-commit-reader-probe.
STRICT_CODEC baseline native pv2-codec (unchanged strict fsck).
AUDIT_DIR locates audit.py from previous paired fixture harness; fixture module
must be on PYTHONPATH (pebble-toolchain-dec30/add-audit).
"""
from pathlib import Path
import hashlib, json, os, shutil, struct, subprocess, sys, tempfile

r=Path(__file__).resolve().parent
t=r.parent/'pebble-toolchain-dec30'
src=r/'probe-long1/staged'
probe=Path(sys.argv[1]).resolve()
strict=r/'fast-codec'
audit_dir=r.parent/'pebble-add-next-dec30'
report=Path(sys.argv[2]).resolve()
assert probe.is_file() and not report.exists()
sys.path.insert(0,str(t/'add-audit'))
import fixture,select,signal,fcntl
sys.path.insert(0,str(audit_dir))
import audit
R=audit.Reader
objs, _, _=audit.raw_objects(src)
meta=src/'.pebble'
index=(meta/'index').read_bytes()
magic=b'pebble-index 1\n'
assert index.startswith(magic) and hashlib.sha256(index[:-32]).digest()==index[-32:]
r=R(index[len(magic):-32]); head=r.take(r.n32()); base=r.link(5); stage=r.link(4); nxt=r.take(33); r.end()
assert nxt==bytes(33) and (meta/'HEAD').read_bytes()==b'ref: '+head+b'\n'

def commit(a):
    r=R(objs[a]); tree=r.link(4); parents=[r.link(5) for _ in range(r.n32())]
    return tree,parents

def leaves(t):
    r=R(objs[t]); out={}
    for _ in range(r.n32()):
        path=r.text(4096); mode=r.take(1)[0]; manifest=r.link(3)
        assert mode<2 and path not in out
        out[path]=(mode, manifest)
    r.end()
    return out

def chunks(manifest):
    r=R(objs[manifest]); r.n64();r.take(32); pages=[]
    for _ in range(r.n32()): pages.append(r.link(2));r.n64()
    r.end(); result=set()
    for page in pages:
        p=R(objs[page])
        for _ in range(p.n32()): result.add(p.link(1));p.n64()
        p.end()
    assert result <= objs.keys()
    return result

def all_chunks(entries):
    result=set()
    for _, manifest in entries.values(): result|=chunks(manifest)
    return result

base_tree, parents=commit(base)
old=leaves(base_tree);new=leaves(stage)
changed={k:v for k,v in new.items() if old.get(k)!=v}
assert changed
current=all_chunks(old)|all_chunks(new)
touched=all_chunks(changed)
historical=set();pending=parents.copy();seen={base}
while pending:
    q=pending.pop()
    if q in seen:continue
    seen.add(q);tree,nextp=commit(q);historical|=all_chunks(leaves(tree));pending.extend(nextp)
old_exclusive=historical-current
assert old_exclusive, "fixture must contain a chunk exclusively referenced by older commit ancestry"
assert touched,"fixture must stage nonempty changed data"
old_id=min(old_exclusive)
changed_id=min((touched-all_chunks(old)) or touched)
assert old_id not in current and changed_id in touched and old_id!=changed_id

def locators(a):
    result=[]
    for p in sorted(meta.glob('pack-*.pack')):
        with p.open('rb') as f:
            h=f.read(12); assert h[:8]==b'PBPACK\0\1'
            count=struct.unpack_from('>I',h,8)[0]
            for _ in range(count):
                rh=f.read(50); assert len(rh)==50
                length,stored=struct.unpack_from('>QQ',rh,34);off=f.tell()
                if rh[:33]==a:
                    assert rh[33]==0 and length==stored and length>13
                    result.append((p.name,off+13))
                f.seek(stored,os.SEEK_CUR)
    assert result
    return result

def snapshot(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob('*') if p.is_file() and not p.is_symlink()}

def flip(repo, address):
    name, pos=locators(address)[0]
    f=repo/'.pebble'/name
    st=f.stat()
    with f.open('r+b') as fd:
        fd.seek(pos);old=fd.read(1);assert len(old)==1
        fd.seek(pos);fd.write(bytes([old[0]^1]));fd.flush();os.fsync(fd.fileno())
    os.utime(f,ns=(st.st_atime_ns,st.st_mtime_ns))

def run(bin_,cmd,repo):
    p=subprocess.run([str(bin_),cmd,str(repo)],capture_output=True,timeout=120)
    return dict(rc=p.returncode,stdout=p.stdout.decode('utf-8','replace'),stderr=p.stderr.decode('utf-8','replace'))


marker=b"pebble-format 2\nrequires incremental-integrity-v1\nrequires staging-v1\n"
rev=20
rows=[];before=snapshot(src)
def published(repo):
    return {k:v for k,v in snapshot(repo).items() if k.startswith(".pebble/") and (k.startswith(".pebble/pack-") or k.startswith(".pebble/refs/") or k in (".pebble/index",".pebble/format",".pebble/HEAD"))}
def alter(repo,kind):
    if kind in ("changed","old"):
        flip(repo,changed_id if kind=="changed" else old_id)
        return
    m=repo/".pebble"
    if kind=="catalog-inode":f=m/"pack-catalog"
    elif kind=="index-inode":f=m/"index"
    elif kind=="writer-guard":f=m/"write.guard"
    elif kind=="intent":raise ValueError(kind)
    else:raise ValueError(kind)
    # Replace inode with identical bytes, preserving write permissions. No source edits.
    temp=f.with_name(f.name+".test-rebind")
    shutil.copy2(f,temp);os.replace(temp,f)
def save(row):
    rows.append(row);print(row,flush=True);assert snapshot(src)==before
    report.write_text(json.dumps({"rows":rows,"source_unchanged":True,"scope":"actual versioned commit, controlled disposable mutations only"},indent=2)+"\n")
with tempfile.TemporaryDirectory(prefix="pebble-fast-pin-hostile-") as td:
    w=Path(td);env=fixture.environment(w/"home",w/"tmp")
    cases=[(None,"changed"),(None,"old")]
    cases += [(seam,kind) for seam in ("after-bundle","before-pack","prepare-before","ref-before","cleanup-before","cleanup-durable") for kind in ("changed","catalog-inode","index-inode","writer-guard")]
    for n,(seam,kind) in enumerate(cases):
        where=w/str(n);where.mkdir();repo=where/"repo";shutil.copytree(src,repo)
        (repo/".pebble/format").write_bytes(marker)
        intent=where/"intent";intent.mkdir(mode=0o700)
        cmd=[probe,"fast-commit",repo,intent,*fixture.identity(rev,f"edit {rev}")]
        ref_before={k:v for k,v in published(repo).items() if k.startswith(".pebble/refs/")}
        if seam is None:
            alter(repo,kind);frozen=published(repo)
            q=subprocess.run(list(map(str,cmd)),cwd=repo,env=env,capture_output=True,timeout=120)
            assert (q.returncode==0)==(kind=="old"),(seam,kind,q.returncode,q.stdout,q.stderr)
            if kind=="changed":assert published(repo)==frozen and not list(intent.iterdir())
            assert subprocess.run([strict,"fsck",repo],cwd=repo,env=env,capture_output=True,timeout=120).returncode!=0
        else:
            flag="--commit-pause=" if seam.startswith(("prepare-","ref-","cleanup-")) else "--pause="
            q=subprocess.Popen(list(map(str,cmd+[flag+seam])),cwd=repo,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
            try:
                ready,_,_=select.select([q.stdout],[],[],60);assert ready,(seam,q.poll())
                line=q.stdout.readline();assert line==f"PAUSED {seam}\n".encode(),(seam,line,q.poll())
                alter(repo,kind);frozen=published(repo)
                out,err=q.communicate(b"x",timeout=120)
                assert q.returncode!=0 and b"OK " not in out,(seam,kind,q.returncode,out,err)
                # No ref publication where mutation preceded the CAS. Later seam may
                # already have published durable ref; failure must still withhold ACK.
                if seam in ("after-bundle","before-pack","prepare-before","ref-before"):
                    assert {k:v for k,v in published(repo).items() if k.startswith(".pebble/refs/")}==ref_before,(seam,kind,"ref advanced")
                assert (intent/"incremental-commit-intent.bin").is_file()
                if kind=="changed":
                    rr=subprocess.run([probe,"fast-resume",repo,intent],cwd=repo,env=env,capture_output=True,timeout=120)
                    assert rr.returncode!=0 and b"OK " not in rr.stdout,(seam,rr.stdout,rr.stderr)
            finally:
                if q.poll() is None:os.killpg(q.pid,signal.SIGKILL);q.communicate()
        save({"seam":seam,"mutation":kind,"passed":True,"expected_old_corruption_deferred":seam is None and kind=="old"})
        shutil.rmtree(where)
print("PASS",len(rows),"actual hostile commit cases")
