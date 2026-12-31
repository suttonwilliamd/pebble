#!/usr/bin/env python3
"""Synthetic fast-init publication/recovery/strict-audit qualification.
Usage: python3 qualify_fast_init.py /absolute/native-bundle/pebble
Never acts on an existing user's repo; each scenario owns a fresh temp root.
"""
import hashlib,json,os,pathlib,selectors,subprocess,sys,tempfile,time
from pathlib import Path
BIN=Path(sys.argv[1]).resolve(strict=True)
if not BIN.is_file(): raise SystemExit("native bundle executable required")
MARKER=b"pebble-format 2\nrequires incremental-integrity-v1\nrequires staging-v1\n"
INDEX=b"pebble-index 1\nempty\n"
HEAD=b"ref: heads/main\n"
C=b"PBCATL\x00\x01"+(0).to_bytes(4,"big")
CAT=C+hashlib.sha256(C).digest()
FILES={"format":MARKER,"HEAD":HEAD,"index":INDEX,"pack-catalog":CAT,"write.guard":b"","worktree.guard":b""}
results=[]
def run(repo,*args,ok=True):
    p=subprocess.run([str(BIN),*map(str,args)],cwd=repo,capture_output=True,timeout=30)
    assert (p.returncode==0)==ok, (repo,args,p.returncode,p.stdout,p.stderr)
    return p
def fresh(base,name):
    d=base/name; d.mkdir(); return d
def audit(r):
    p=run(r,"fsck-inventory",r)
    facts=dict(line.split("\t",1) for line in p.stdout.decode().splitlines())
    for k in ["objects","loose-copies","packed-copies","duplicate-copies","reachable","unreachable","refs","packs","missing-derived-indexes","invalid-derived-indexes"]:
        assert facts[k]=="0",(k,facts)
    assert facts["catalog"]=="complete" and facts["index-state"]=="neutral",facts
def exact(r,lock=False):
    m=r/".pebble"
    assert set(x.name for x in m.iterdir())==set(FILES)|{"objects","refs"}
    for key,value in FILES.items():
        p=m/key
        assert p.is_file() and not p.is_symlink() and p.read_bytes()==value,(key,p)
    for key in ["objects","refs"]: assert not list((m/key).iterdir())
    assert not (r/".pebble-init-stage").exists()
    assert (r/".pebble-init.lock").exists()==lock
    audit(r)
def pause(r,gate):
    p=subprocess.Popen([str(BIN),"fast-init","--pause="+gate],cwd=r,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        sel=selectors.DefaultSelector();sel.register(p.stdout,selectors.EVENT_READ)
        assert sel.select(20),"pause timed out"
        assert p.stdout.readline()==f"PAUSED {gate}\n".encode(),gate
        return p
    except BaseException:
        p.kill();p.communicate(timeout=10);raise
def kill(p):
    p.kill();p.communicate(timeout=10);assert p.returncode<0
def report(name): results.append(name)
with tempfile.TemporaryDirectory(prefix="pebble-fast-init-qualify-") as td:
    d=Path(td).resolve()
    r=fresh(d,"normal");(r/".pebbleignore").write_bytes(b"keep me\n")
    run(r,"fast-init");exact(r)
    assert (r/".pebbleignore").read_bytes()==b"keep me\n"
    before=(r/".pebble").stat().st_ino
    run(r,"fast-init",ok=False);assert (r/".pebble").stat().st_ino==before;exact(r)
    run(r,"recover-fast-init",ok=False);exact(r);report("canonical fresh init, repeat refusal, ignore preserved")
    r=fresh(d,"legacy");run(r,"init")
    assert (r/".pebble"/"format").read_bytes()==b"pebble-format 2\nrequires filesystem-v1\n"
    run(r,"fsck",r);run(r,"fast-init",ok=False);report("legacy init and audit unchanged")
    for key in [".pebble",".PEBBLE",".pebble-init-stage",".pebble-init.lock"]:
        r=fresh(d,"collision-"+str(len(results))); (r/key).mkdir()
        st=(r/key).stat();run(r,"fast-init",ok=False);assert (r/key).stat().st_ino==st.st_ino;report("collision "+key)
    r=fresh(d,"symlink");(r/".pebble").symlink_to(r/"missing")
    run(r,"fast-init",ok=False);assert (r/".pebble").is_symlink();report("dangling metadata collision")
    for gate in ["stage-created","before-publish","published","before-unlock"]:
        r=fresh(d,"kill-"+gate);p=pause(r,gate)
        # A still-held lock cannot be assumed stale.
        run(r,"recover-fast-init",ok=False)
        kill(p)
        if gate=="stage-created":
            assert not (r/".pebble").exists()
            run(r,"fast-init",ok=False);run(r,"recover-fast-init",ok=False)
            assert (r/".pebble-init-stage").is_dir()
        else:
            if gate=="before-publish": assert not (r/".pebble").exists()
            else: exact(r,lock=True)
            run(r,"fast-init",ok=False);run(r,"recover-fast-init");exact(r)
        report("kill/recovery "+gate)
    r=fresh(d,"recovery-stage-replaced");p=pause(r,"before-publish");kill(p)
    old=r/".pebble-init-stage";old.rename(r/"saved")
    old.mkdir()
    run(r,"recover-fast-init",ok=False);assert not (r/".pebble").exists();report("foreign stage inode refusal")
    r=fresh(d,"publish-race");p=pause(r,"before-publish")
    (r/".pebble").mkdir();inode=(r/".pebble").stat().st_ino
    p.communicate(input=b"x",timeout=10);assert p.returncode!=0
    assert (r/".pebble").stat().st_ino==inode and not list((r/".pebble").iterdir())
    report("concurrent target no-clobber")
    for key in ["index","pack-catalog","write.guard","worktree.guard"]:
        r=fresh(d,"missing-"+key);run(r,"fast-init");(r/".pebble"/key).unlink()
        run(r,"fsck",r,ok=False);report("strict missing "+key)
    for key in ["index","pack-catalog"]:
        r=fresh(d,"bad-"+key);run(r,"fast-init");f=r/".pebble"/key;raw=bytearray(f.read_bytes());raw[-1]^=1;f.write_bytes(raw)
        run(r,"fsck",r,ok=False);report("strict malformed "+key)
    r=fresh(d,"loose");run(r,"fast-init");(r/".pebble"/"objects"/".pebble-tmp-foreign").write_bytes(b"untrusted")
    run(r,"fsck",r,ok=False);report("strict pack-only audit")
print(json.dumps({"tests":len(results),"passed":results},indent=2))
