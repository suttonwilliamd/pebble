#!/usr/bin/env python3
"""Actual native fixture + reference sidecar differential qualification."""
import argparse, fcntl, hashlib, json, os, signal, stat, subprocess, sys
from pathlib import Path

def sha(b): return hashlib.sha256(b).hexdigest()
def snap(repo):
    result={}
    for p in repo.rglob('*'):
        s=p.lstat();key=str(p.relative_to(repo))
        payload=os.readlink(p) if stat.S_ISLNK(s.st_mode) else sha(p.read_bytes()) if stat.S_ISREG(s.st_mode) else None
        result[key]=(s.st_ino,s.st_mode,s.st_nlink,s.st_uid,s.st_gid,s.st_size,s.st_mtime_ns,payload)
    return result
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--helper',type=Path,required=True)
    p.add_argument('--bundle',type=Path,required=True)
    p.add_argument('--reference',type=Path,required=True,help='approved disposable Python sidecar experiment directory')
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
    sys.path.insert(0,str(a.reference.resolve()))
    from verify_retirement import make
    from compact_retired import compact,BEFORE,OLD,PENDING,RECEIPT
    helper=a.helper.resolve();bundle=a.bundle.resolve()
    cases=[];outputs={}
    def fixture(name,size=4096):
        return make(a.out/name,bundle,size)
    def cmd(r,d,extra=()):
        return [str(helper),'inspect',str(r.resolve()),d.name,*extra]
    def run(r,d,name,ok=True):
        before=snap(r)
        c=subprocess.run(cmd(r,d),capture_output=True,timeout=60)
        assert snap(r)==before,(name,'mutation')
        assert (c.returncode==0)==ok,(name,c.returncode,c.stderr,c.stdout)
        if ok:
            v=json.loads(c.stdout);assert v['preimage_retained'] and not v['history_equivalence_established'] and len(v['expected_sha256'])==64
            outputs[name]=v
        else: assert not c.stdout and c.returncode==1,(name,c.returncode,c.stderr);outputs[name]=c.stderr.decode().strip()
        cases.append(name)
        return outputs[name]
    r,d,asset,dirty=fixture('normal',16<<20)
    v=run(r,d,'normal-16MiB')
    assert v['state']=='duplicate-present' and v['preimage_differs_from_restore_target'] and v['preimage_sha256']==sha(dirty) and v['duplicate_logical_bytes']==16<<20
    assert run(r,d,'normal-repeated')==v
    compact(r,d.name)
    w=run(r,d,'compacted-reference')
    assert w['state']=='compacted' and w['preimage_sha256']==v['preimage_sha256'] and w['preimage_identity']==v['preimage_identity'] and w['duplicate_logical_bytes']==0 and w['expected_sha256']!=v['expected_sha256']
    for point,state in [('recipe-durable','recipe-published'),('backup-quarantined','quarantined')]:
        r,d,asset,dirty=fixture(point)
        pid=os.fork()
        if pid==0:
            def kill(x):
                if x==point:os.kill(os.getpid(),signal.SIGKILL)
            compact(r,d.name,fault=kill);os._exit(99)
        _,status=os.waitpid(pid,0);assert os.WIFSIGNALED(status) and os.WTERMSIG(status)==signal.SIGKILL
        q=run(r,d,state);assert q['state']==state and q['duplicate_logical_bytes']==len(dirty)
        compact(r,d.name)
        q=run(r,d,state+'-resumed');assert q['state']=='compacted' and q['preimage_sha256']==sha(dirty)
    for kind in ('old-corrupt','before-corrupt','hardlink','symlink','active-journal','legacy-lock','receipt-corrupt','receipt-binding','ticket-corrupt','intent-duplicate','unknown-slot','xattr','archive-permission','mode-change','missing-guard','missing-backup','invalid-utf8-entry'):
        r,d,asset,dirty=fixture(kind)
        if kind=='old-corrupt':(d/OLD).write_bytes(b'foreign')
        if kind=='before-corrupt':(d/BEFORE).write_bytes(b'foreign')
        if kind=='hardlink':os.link(d/OLD,r/'foreign-link')
        if kind=='symlink':(d/BEFORE).rename(r/'saved');(d/BEFORE).symlink_to(r/'saved')
        if kind=='active-journal':(r/'.pebble/worktree-journal').mkdir()
        if kind=='legacy-lock':(r/'.pebble/write.lock').write_bytes(b'')
        if kind=='receipt-corrupt':(d/RECEIPT).write_bytes(b'incomplete')
        if kind=='receipt-binding':
            compact(r,d.name);(d/RECEIPT).write_bytes((d/RECEIPT).read_bytes().replace(b'retain-original-inode',b'retain-FOREIGN-inode'))
        if kind=='ticket-corrupt':(d/'move-install-000000.json').write_bytes(b'not ticket')
        if kind=='intent-duplicate':
            x=d/'intent.json';x.write_bytes(x.read_bytes().replace(b'"Version":4',b'"Version":4,"Version":4'))
        if kind=='unknown-slot':(d/'foreign').write_bytes(b'foreign')
        if kind=='xattr':os.setxattr(d/BEFORE,b'user.fixture',b'x')
        if kind=='archive-permission':d.chmod(0o755)
        if kind=='mode-change':
            # An executable mismatch is always reproducible without root privileges.
            (d/BEFORE).chmod(0o755)
        if kind=='missing-guard':(r/'.pebble/write.guard').unlink()
        if kind=='missing-backup':(d/BEFORE).unlink()
        if kind=='invalid-utf8-entry':os.close(os.open(os.fsencode(d)+b'/\xff',os.O_WRONLY|os.O_CREAT,0o600))
        run(r,d,kind,False)
    r,d,asset,dirty=fixture('held-guard')
    with (r/'.pebble/write.guard').open('rb') as locked:
        fcntl.flock(locked,fcntl.LOCK_EX|fcntl.LOCK_NB)
        run(r,d,'held-guard',False)
    # Explicit root/ID grammar; no alias traversal.
    before=snap(r)
    alias=a.out/'alias-root';alias.symlink_to(r)
    for label,root,name in [('symlink-root',alias,d.name),('dot-root',str(r)+'/..',d.name),('invalid-archive',r,'worktree-journal')]:
        c=subprocess.run([str(helper),'inspect',str(root),name],capture_output=True,timeout=30)
        assert c.returncode==1 and not c.stdout and snap(r)==before,(label,c.returncode,c.stdout,c.stderr)
        cases.append(label)
    # Exact read-only mutation injections after initial proof and before final pins.
    for kind in ('race-old','race-archive','race-guard','race-root','race-new-entry','kill-inspect'):
        r,d,asset,dirty=fixture(kind)
        c=subprocess.Popen(cmd(r,d,('--pause-before-final-pin',)),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        # The helper emits the seam on stderr, never success stdout until final validation.
        assert c.stderr.readline()==b'PAUSED before-final-pin\n',(kind,c.poll())
        if kind=='kill-inspect':
            before=snap(r);c.kill();out,err=c.communicate(timeout=10);assert not out and c.returncode==-signal.SIGKILL and snap(r)==before
        else:
            if kind=='race-old':(d/OLD).rename(r/'old-saved');(d/OLD).write_bytes(b'foreign')
            if kind=='race-archive':d.rename(r/'archive-saved');d.mkdir()
            if kind=='race-guard':g=r/'.pebble/write.guard';g.rename(r/'guard-saved');g.write_bytes(b'')
            if kind=='race-root':
                moved=r.with_name('repo-moved');r.rename(moved);r.mkdir()
            if kind=='race-new-entry':(d/'foreign').write_bytes(b'foreign')
            before=snap(r);out,err=c.communicate(b'1',timeout=10);assert not out and c.returncode==1 and snap(r)==before,(kind,c.returncode,out,err)
        cases.append(kind)
    report={'passed':len(cases),'cases':cases,'results':outputs}
    (a.out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'passed':len(cases),'cases':cases},indent=2))
if __name__=='__main__':main()
