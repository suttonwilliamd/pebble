#!/usr/bin/env python3
"""Native RR01C actual duplicate-only compaction and recovery qualification."""
import argparse,fcntl,hashlib,json,os,random,signal,stat,subprocess,sys
from pathlib import Path
from test_integration import snap

STAGE='duplicate-backup-recipe-stage-v1.json'
RECIPE='duplicate-backup-recipe-v1.json'
BEFORE='before-000000'; OLD='old-000000'; PENDING='duplicate-backup-pending-v1'
def main():
    p=argparse.ArgumentParser()
    for option in ('helper','old-helper','bundle','reference','raw-audit','out'):
        p.add_argument('--'+option,type=Path,required=True)
    p.add_argument('--full-only',action='store_true');a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
    sys.path.insert(0,str(a.reference.resolve()))
    sys.path.insert(0,str(a.raw_audit.resolve()))
    from verify_retirement import make,execute
    from compact_retired import compact,ser,sha,metadata,envelope
    import fixture as matched,verify_raw_history as audit
    helper=a.helper.resolve();oldhelper=a.old_helper.resolve();bundle=a.bundle.resolve()
    cases=[];evidence={}
    def fixture(name,size=4096):
        return make(a.out/name,bundle,size)
    def full_fixture():
        base=a.out/'full-16m';base.mkdir()
        seed=base/'seed.bin';seed.write_bytes(random.Random(matched.SEED).randbytes(16<<20))
        r=base/'repo';matched.prepare_tree(r,seed)
        execute([bundle/'pebble-repo','init'],r)
        for rev in range(5):
            if rev:matched.change(r,rev,16<<20)
            paths=matched.select_initial() if rev==0 else ['assets/scene.bin','src/file000.py']
            st=base/f'stage-{rev}';st.mkdir();execute([bundle/'pebble-native-add','add',r,st,*[x for n in paths for x in ('--file',n)]],r)
            co=base/f'commit-{rev}';co.mkdir();execute([bundle/'pebble-native-commit','commit',r,co,*matched.identity(rev,'initial' if rev==0 else f'edit {rev}')],r)
        asset=r/'assets/scene.bin';want=asset.read_bytes()
        with asset.open('r+b') as f:f.write(bytes([want[0]^255]))
        dirty=asset.read_bytes();assert dirty!=want
        execute([bundle/'pebble-nestedrestore','restore',r,'HEAD','assets/scene.bin'],r)
        assert asset.read_bytes()==want
        dirs=list((r/'.pebble').glob('worktree-completed-*'));assert len(dirs)==1
        return r,dirs[0],asset,dirty,seed
    def invariant(r):
        return {k:v for k,v in snap(r).items() if not (k.endswith('/'+BEFORE) or k.endswith('/'+PENDING) or 'worktree-completed-' in k and v[-1] is None)}
    def usage(r):
        files=[x for x in r.rglob('*') if x.is_file() and not x.is_symlink()]
        return {'logical':sum(x.stat().st_size for x in files),'allocated':sum(x.stat().st_blocks*512 for x in files)}
    def inspect(r,d,exe=helper):
        c=subprocess.run([str(exe),'inspect',str(r),d.name],capture_output=True,timeout=90)
        assert c.returncode==0,(c.returncode,c.stderr);return c.stdout
    def token(r,d):return json.loads(inspect(r,d))['expected_sha256']
    def publish(r,d):
        t=token(r,d);c=subprocess.run([str(helper),'publish-recipe',str(r),d.name,'--expect',t],capture_output=True,timeout=120)
        assert c.returncode==0,(c.returncode,c.stderr);return json.loads(c.stdout)['expected_sha256']
    def command(r,d,t,extra=()):
        return [str(helper),'compact-duplicate',str(r),d.name,'--expect',t,*extra]
    def call(r,d,t,extra=(),ok=True):
        before=invariant(r)
        c=subprocess.run(command(r,d,t,extra),capture_output=True,timeout=120)
        assert (c.returncode==0)==ok,(c.returncode,c.stderr,c.stdout)
        if not ok:assert c.returncode==1 and not c.stdout,(c.returncode,c.stderr,c.stdout)
        assert invariant(r)==before,'non-duplicate mutation'
        return json.loads(c.stdout) if ok else c.stderr.decode().strip()
    def exact(r,d,dirty,want):
        assert (d/OLD).read_bytes()==dirty
        assert (d/RECIPE).read_bytes()==want and not (d/BEFORE).exists() and not (d/PENDING).exists()
        q=json.loads(inspect(r,d));assert q['state']=='compacted' and q['duplicate_logical_bytes']==0
        return q
    r,d,asset,dirty,seed=full_fixture()
    pre=audit.verify(r,seed,4);tip=execute([bundle/'pv2-codec','resolve',r,'HEAD'],r).decode().strip();native_pre=execute([bundle/'pv2-codec','verify-graph',r,tip],r).decode().strip();assert native_pre.startswith('ok\t');assert pre['historical_file_hash_checks']==330 and pre['typed_records']==437
    t=publish(r,d);want=(d/RECIPE).read_bytes();old=(d/OLD).stat();before_a=usage(d);before_m=usage(r/'.pebble')
    before=invariant(r);assert inspect(r,d)==inspect(r,d,oldhelper)
    z=call(r,d,t);q=exact(r,d,dirty,want)
    assert z['expected_sha256']==q['expected_sha256'] and z['reclaimed_duplicate_logical_bytes']==len(dirty) and z['reclaimed_duplicate_allocated_bytes']==16<<20
    assert z['preimage_retained'] and not z['history_equivalence_established']
    assert (d/OLD).stat().st_ino==old.st_ino and invariant(r)==before
    after_a=usage(d);after_m=usage(r/'.pebble')
    assert before_a['logical']-after_a['logical']==len(dirty)==before_m['logical']-after_m['logical']
    assert before_a['allocated']-after_a['allocated']==16<<20
    post=audit.verify(r,seed,4);assert post==pre
    tip_after=execute([bundle/'pv2-codec','resolve',r,'HEAD'],r).decode().strip();native_post=execute([bundle/'pv2-codec','verify-graph',r,tip_after],r).decode().strip();assert tip_after==tip and native_post==native_pre
    assert execute([bundle/'pebble-inspect','show',r,'HEAD','--','assets/scene.bin'],r)==asset.read_bytes()
    assert inspect(r,d)==inspect(r,d,oldhelper)
    stable=snap(r)
    for expected in (t,q['expected_sha256']):
        retry=call(r,d,expected);assert retry['reclaimed_duplicate_logical_bytes']==0 and snap(r)==stable
    # The Python reference recognizes native compaction; reconstruct the exact
    # former duplicate bytes + supported recorded metadata from retained OLD.
    assert compact(r,d.name)['already_compacted']
    receipt=envelope(want,1);rebuilt=a.out/'reconstructed-before';rebuilt.write_bytes((d/OLD).read_bytes())
    os.chmod(rebuilt,receipt['backup']['mode']);os.utime(rebuilt,ns=(receipt['backup']['mtime_ns'],receipt['backup']['mtime_ns']))
    assert rebuilt.read_bytes()==dirty and rebuilt.stat().st_mtime_ns==receipt['backup']['mtime_ns']
    cases.extend(['matched-16MiB-437-objects-330-history','original-inode-and-dirty-bytes-retained','native-reference-reader-and-recipe-reconstruction','initial-and-current-token-idempotence'])
    evidence['matched_16m']={'archive_before':before_a,'archive_after':after_a,'metadata_before':before_m,'metadata_after':after_m,'unique_preimage_bytes':len(dirty),'dirty_sha256':sha(dirty),'history_before_and_after':pre,'native_graph_before_and_after':native_pre,'verified_typed_tip':tip,'result':z}
    if a.full_only:
        (a.out/'report.json').write_text(json.dumps({'passed':len(cases),'cases':cases,'evidence':evidence},indent=2)+'\n');print(json.dumps({'passed':len(cases),'cases':cases},indent=2));return
    # Reverse interoperability: Python receipt-published / quarantined state
    # after actual process death is accepted by explicit native compaction.
    for point in ('recipe-durable','backup-quarantined'):
        r,d,asset,dirty=fixture('python-'+point)
        pid=os.fork()
        if pid==0:
            def kill(x):
                if x==point:os.kill(os.getpid(),signal.SIGKILL)
            compact(r,d.name,fault=kill);os._exit(99)
        _,status=os.waitpid(pid,0);assert os.WIFSIGNALED(status)
        t=token(r,d);want=(d/RECIPE).read_bytes();call(r,d,t);exact(r,d,dirty,want);cases.append('reference-'+point+'-native-resume')
    points=['before-quarantine','duplicate-renamed','quarantine-synced','before-unlink','duplicate-unlinked','compaction-synced']
    for point in points:
        for how in ('kill','fault'):
            label=point+'-'+how;r,d,asset,dirty=fixture(label);t=publish(r,d);want=(d/RECIPE).read_bytes();before=invariant(r)
            if how=='kill':
                c=subprocess.Popen(command(r,d,t,('--pause='+point,)),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
                assert c.stderr.readline()==('PAUSED '+point+'\n').encode(),(label,c.poll())
                c.kill();out,err=c.communicate(timeout=10);assert c.returncode==-signal.SIGKILL and not out
                assert invariant(r)==before
            else:call(r,d,t,('--fail='+point,),False)
            assert (d/OLD).read_bytes()==dirty
            call(r,d,t);exact(r,d,dirty,want);cases.append(label)
    for kind in ('no-recipe','stale-token','bad-token','foreign-receipt','foreign-pending','duplicate-slots','active-journal','legacy-lock','old-corrupt','backup-corrupt','ticket-corrupt','intent-corrupt','hardlink','symlink','xattr','unknown-slot','held-guard'):
        r,d,asset,dirty=fixture(kind);t=token(r,d) if kind=='no-recipe' else publish(r,d)
        if kind=='stale-token':
            g=r/'.pebble/write.guard';g.rename(r/'old-guard');g.write_bytes(b'');g.chmod(0o600)
        if kind=='bad-token':t='0'*64
        if kind=='foreign-receipt':(d/RECIPE).write_bytes(b'foreign')
        if kind=='foreign-pending':(d/BEFORE).rename(r/'saved-backup');(d/PENDING).write_bytes(b'foreign')
        if kind=='duplicate-slots':(d/PENDING).write_bytes(b'foreign')
        if kind=='active-journal':(r/'.pebble/worktree-journal').mkdir()
        if kind=='legacy-lock':(r/'.pebble/write.lock').write_bytes(b'legacy')
        if kind=='old-corrupt':(d/OLD).write_bytes(b'foreign')
        if kind=='backup-corrupt':(d/BEFORE).write_bytes(b'foreign')
        if kind=='ticket-corrupt':(d/'move-install-000000.json').write_bytes(b'foreign')
        if kind=='intent-corrupt':(d/'intent.json').write_bytes(b'foreign')
        if kind=='hardlink':os.link(d/BEFORE,r/'foreign-hardlink')
        if kind=='symlink':(d/BEFORE).rename(r/'saved-backup');(d/BEFORE).symlink_to(r/'saved-backup')
        if kind=='xattr':os.setxattr(d/BEFORE,b'user.test',b'foreign')
        if kind=='unknown-slot':(d/'foreign').write_bytes(b'foreign')
        s=snap(r)
        if kind=='held-guard':
            with (r/'.pebble/write.guard').open('rb') as f:
                fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);call(r,d,t,ok=False)
        else:call(r,d,t,ok=False)
        assert snap(r)==s;cases.append(kind)
    for kind,point in [('race-pending-before-quarantine','before-quarantine'),('race-recipe-before-unlink','before-unlink'),('race-old-before-unlink','before-unlink'),('race-pending-before-unlink','before-unlink'),('race-archive-before-unlink','before-unlink'),('race-guard-before-unlink','before-unlink'),('race-namespace-before-unlink','before-unlink'),('race-root-after-unlink','duplicate-unlinked')]:
        r,d,asset,dirty=fixture(kind);t=publish(r,d)
        c=subprocess.Popen(command(r,d,t,('--pause='+point,)),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        assert c.stderr.readline()==('PAUSED '+point+'\n').encode(),(kind,c.poll())
        if kind=='race-pending-before-quarantine':(d/PENDING).write_bytes(b'foreign')
        if kind=='race-recipe-before-unlink':(d/RECIPE).rename(r/'saved-recipe');(d/RECIPE).write_bytes(b'foreign')
        if kind=='race-old-before-unlink':(d/OLD).rename(r/'saved-old');(d/OLD).write_bytes(b'foreign')
        if kind=='race-pending-before-unlink':(d/PENDING).rename(r/'saved-backup');(d/PENDING).write_bytes(b'foreign')
        if kind=='race-archive-before-unlink':d.rename(r/'saved-archive');d.mkdir()
        if kind=='race-guard-before-unlink':
            g=r/'.pebble/write.guard';g.rename(r/'saved-guard');g.write_bytes(b'foreign')
        if kind=='race-namespace-before-unlink':(d/'foreign').write_bytes(b'foreign')
        if kind=='race-root-after-unlink':r.rename(r.with_name('moved-repo'));r.mkdir()
        s=snap(r);out,err=c.communicate(b'1',timeout=120)
        assert c.returncode==1 and not out and snap(r)==s,(kind,c.returncode,out,err)
        cases.append(kind)
    report={'passed':len(cases),'cases':cases,'evidence':evidence}
    (a.out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'passed':len(cases),'cases':cases},indent=2))
if __name__=='__main__':main()
