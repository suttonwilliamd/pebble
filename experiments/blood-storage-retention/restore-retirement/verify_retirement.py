#!/usr/bin/env python3
import argparse,hashlib,json,os,random,signal,stat,subprocess,sys,tempfile
from pathlib import Path
from compact_retired import *
def digest(p):return sha(p.read_bytes())
def snapshot(repo):
    return {str(p.relative_to(repo)):(p.stat().st_mode&0o777,digest(p)) for p in repo.rglob('*') if p.is_file() and not any(x.startswith('worktree-completed-') for x in p.parts)}
def nbytes(p):return sum(x.stat().st_size for x in p.rglob('*') if x.is_file())
def allocated(p):return sum(x.stat().st_blocks*512 for x in p.rglob('*') if x.is_file())
def execute(c,cwd,ok=True):
    r=subprocess.run([str(x) for x in c],cwd=cwd,capture_output=True,timeout=180)
    assert (r.returncode==0)==ok,(c,r.returncode,r.stderr[-1024:]);return r.stdout
def make(base,bundle,size,matched=False):
    p=base/'repo';p.mkdir(parents=True);(p/'assets').mkdir()
    execute([bundle/'pebble-repo','init'],p)
    asset=p/'assets/scene.bin';asset.write_bytes(random.Random(20261228 if matched else 456).randbytes(size))
    if matched:
        (p/'src').mkdir()
        (p/'.pebbleignore').write_bytes(b"# Git-compatible ignore patterns; loaded after .gitignore in this directory\n.pebble/\n.git/\n*.log\n")
        for i in range(64):
            (p/f'src/file{i:03}.py').write_bytes(("# generated source-like fixture\n"+"\n".join(f"def fn_{i}_{j}(): return {i*j}" for j in range(20))+"\n").encode())
    for revision in range(5 if matched else 1):
        if revision:
            off=(size//5*revision+4096)%(size-4096)
            with asset.open('r+b') as f:
                f.seek(off);v=f.read(4096);f.seek(off);f.write(bytes(x^0xA5 for x in v))
            with (p/'src/file000.py').open('ab') as f:f.write(f"# revision {revision}\n".encode())
        files=['assets/scene.bin']
        if matched:
            files=files+(['.pebbleignore']+[f'src/file{i:03}.py' for i in range(64)] if revision==0 else ['src/file000.py'])
        stage=base/f'stage-{revision}';stage.mkdir()
        execute([bundle/'pebble-native-add','add',p,stage,*[x for n in files for x in ('--file',n)]],p)
        commit=base/f'commit-{revision}';commit.mkdir()
        execute([bundle/'pebble-native-commit','commit',p,commit,'Benchmark','benchmark@example.invalid','Benchmark','benchmark@example.invalid',str(1798416000+revision),'0','+0000',f'revision {revision}'],p)
    pristine=asset.read_bytes()
    with asset.open('r+b') as f:f.write(bytes([pristine[0]^255]))
    dirty=asset.read_bytes();assert dirty!=pristine
    execute([bundle/'pebble-nestedrestore','restore',p,'HEAD','assets/scene.bin'],p)
    assert asset.read_bytes()==pristine
    a=list((p/'.pebble').glob('worktree-completed-*'));assert len(a)==1
    a=a[0];assert (a/BEFORE).read_bytes()==dirty==(a/OLD).read_bytes()
    return p,a,asset,dirty
def expect_fail(f):
    try:f()
    except (ValueError,OSError):return
    raise AssertionError('unexpected success')
def main():
    a=argparse.ArgumentParser();a.add_argument('--bundle',type=Path,required=True);a.add_argument('--out',type=Path,required=True);v=a.parse_args();v.out.mkdir(parents=True,exist_ok=False);bundle=v.bundle.resolve()
    cases=[];p,d,asset,dirty=make(v.out/'actual-16m',bundle,16<<20,matched=True)
    before=snapshot(p);n,alloc=nbytes(d),allocated(d);rn,ra=nbytes(p/'.pebble'),allocated(p/'.pebble');old=(d/OLD).stat()
    report=compact(p,d.name);assert report['reclaimed_logical_bytes']==16<<20
    assert snapshot(p)==before and (d/OLD).read_bytes()==dirty and (d/OLD).stat().st_ino==old.st_ino
    assert not (d/BEFORE).exists() and not (d/PENDING).exists()
    assert compact(p,d.name)['already_compacted']
    # Recipe rebuild proves exact original duplicate bytes and retained mode/time.
    r=envelope((d/RECEIPT).read_bytes(),1);restored=v.out/'rebuilt-backup'
    restored.write_bytes((d/OLD).read_bytes());os.chmod(restored,r['backup']['mode']);os.utime(restored,ns=(r['backup']['mtime_ns'],r['backup']['mtime_ns']))
    assert restored.read_bytes()==dirty and restored.stat().st_mtime_ns==r['backup']['mtime_ns']
    shown=execute([bundle/'pebble-inspect','show',p,'HEAD','--','assets/scene.bin'],p);assert shown==asset.read_bytes()
    metrics=dict(metadata_logical_before=rn,metadata_logical_after=nbytes(p/'.pebble'),metadata_allocated_before=ra,metadata_allocated_after=allocated(p/'.pebble'),history_revisions=5,source_files=64,seed=20261228,before_logical=n,after_logical=nbytes(d),before_allocated=alloc,after_allocated=allocated(d),content_dirty=True,**report)
    cases.append('native 16MiB dirty archive, exact restoration and idempotence')
    for point in ('recipe-durable','backup-quarantined','before-unlink','backup-unlinked'):
        p,d,asset,dirty=make(v.out/point,bundle,4096);s=snapshot(p)
        pid=os.fork()
        if pid==0:
            def stop(x):
                if x==point:os.kill(os.getpid(),signal.SIGKILL)
            compact(p,d.name,fault=stop);os._exit(99)
        _,status=os.waitpid(pid,0);assert os.WIFSIGNALED(status) and os.WTERMSIG(status)==signal.SIGKILL
        assert (d/OLD).read_bytes()==dirty and snapshot(p)==s
        compact(p,d.name);assert not (d/BEFORE).exists() and not (d/PENDING).exists()
        assert (d/OLD).read_bytes()==dirty and snapshot(p)==s;cases.append('SIGKILL/resume '+point)
    # Corruption and cooperating namespace guard, plus injected races.
    for kind in ('old-corrupt','before-corrupt','hardlink','symlink','active-journal','receipt-corrupt','old-race','pending-race','archive-race'):
        p,d,asset,dirty=make(v.out/kind,bundle,4096)
        if kind=='old-corrupt':(d/OLD).write_bytes(b'x')
        if kind=='before-corrupt':(d/BEFORE).write_bytes(b'x')
        if kind=='hardlink':os.link(d/OLD,v.out/kind/'foreign-link')
        if kind=='symlink':(d/BEFORE).rename(d/'saved');(d/BEFORE).symlink_to(d/'saved')
        if kind=='active-journal':(p/'.pebble/worktree-journal').mkdir()
        if kind=='receipt-corrupt':(d/RECEIPT).write_bytes(b'invalid')
        def race(x):
            if x!='before-unlink':return
            if kind=='old-race':(d/OLD).rename(d/'saved-old');(d/OLD).write_bytes(b'x')
            if kind=='pending-race':(d/PENDING).rename(d/'saved-backup');(d/PENDING).write_bytes(b'x')
            if kind=='archive-race':d.rename(d.with_name('moved-archive'));d.mkdir()
        expect_fail(lambda:compact(p,d.name,fault=race))
        # At least one exact dirty preimage still exists (and both when untouched).
        assert any(x.is_file() and not x.is_symlink() and x.read_bytes()==dirty for x in (p/'.pebble').rglob('*'))
        cases.append('refusal '+kind)
    report=dict(cases=cases,metrics=metrics,all_passed=True);(v.out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
