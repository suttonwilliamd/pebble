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
probe=Path(sys.argv[1]).resolve()/'pebble-blood'
strict=r/'fast-audit-codec'
audit_dir=r.parent/'pebble-add-next-dec30'
report=Path(sys.argv[2]).resolve()
assert probe.is_file() and strict.is_file() and not report.exists()
sys.path.insert(0,str(t/'add-audit'))
import fixture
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
manifest_id=min(x[1] for x in changed.values())
rows=[];before=snapshot(src)
def alter(repo,case):
    m=repo/".pebble"
    if case=="old-historical-only":flip(repo,old_id)
    elif case=="changed-staged-chunk":flip(repo,changed_id)
    elif case=="changed-staged-manifest":flip(repo,manifest_id)
    elif case=="pending-journal":(m/"worktree-journal").mkdir()
    elif case=="index-checksum":
        p=m/"index";x=bytearray(p.read_bytes());x[-1]^=1;p.write_bytes(x)
    elif case=="missing-derived-index":next(m.glob("pack-*.idx")).unlink()
    elif case=="foreign-ref":(m/"refs"/("0"*64+".ref")).write_bytes(b"foreign")
    elif case=="pack-header":
        p=next(m.glob("pack-*.pack"));x=bytearray(p.read_bytes());x[0]^=1;p.write_bytes(x)
    elif case=="unknown-marker":(m/"format").write_bytes(marker.replace(b"incremental-integrity-v1",b"incremental-integrity-v9"))
with tempfile.TemporaryDirectory(prefix="pebble-fast-status-hostile-") as td:
    w=Path(td)
    for case in ("pristine","old-historical-only","changed-staged-chunk","changed-staged-manifest","pending-journal","index-checksum","missing-derived-index","foreign-ref","pack-header","unknown-marker"):
        repo=w/case;shutil.copytree(src,repo);(repo/".pebble/format").write_bytes(marker);alter(repo,case);frozen=snapshot(repo)
        q=subprocess.run([probe,"status",repo],capture_output=True,timeout=120)
        assert (q.returncode==0)==(case in ("pristine","old-historical-only")),(case,q.returncode,q.stdout,q.stderr)
        sr=subprocess.run([strict,"fsck",repo],capture_output=True,timeout=120)
        assert (sr.returncode==0)==(case=="pristine"),(case,sr.returncode,sr.stdout,sr.stderr)
        assert snapshot(repo)==frozen
        rows.append({"case":case,"status_rc":q.returncode,"strict_audit_rc":sr.returncode,"read_only":True});print(rows[-1],flush=True);shutil.rmtree(repo)
assert snapshot(src)==before
report.write_text(json.dumps({"rows":rows,"source_unchanged":True},indent=2)+"\n");print("PASS",len(rows),"status hostile/refusal checks")
