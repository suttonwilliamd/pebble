#!/usr/bin/env python3
"""Actual native explicit RR01B publication and crash/race differential."""
import argparse,hashlib,json,os,signal,stat,subprocess,sys
from pathlib import Path
from test_integration import snap

STAGE='duplicate-backup-recipe-stage-v1.json'
RECIPE='duplicate-backup-recipe-v1.json'
BEFORE='before-000000'; OLD='old-000000'
def main():
    p=argparse.ArgumentParser()
    for option in ('helper','old-helper','bundle','reference','out'):
        p.add_argument('--'+option,type=Path,required=True)
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
    sys.path.insert(0,str(a.reference.resolve()))
    from verify_retirement import make
    from compact_retired import compact,ser,sha,metadata
    helper=a.helper.resolve();oldhelper=a.old_helper.resolve();bundle=a.bundle.resolve()
    cases=[];evidence={}
    def fixture(name,size=4096):
        return make(a.out/name,bundle,size)
    def no_receipt_snapshot(r):
        return {k:v for k,v in snap(r).items() if not (k.endswith('/'+STAGE) or k.endswith('/'+RECIPE) or 'worktree-completed-' in k and v[-1] is None)}
    def inspect(r,d,exe=helper):
        c=subprocess.run([str(exe),'inspect',str(r),d.name],capture_output=True,timeout=60)
        assert c.returncode==0,(c.returncode,c.stderr);return c.stdout
    def recipe_bytes(d):
        o=(d/OLD).stat();b=(d/BEFORE).stat();content=(d/OLD).read_bytes()
        q=dict(archive=d.name,intent_sha256=sha((d/'intent.json').read_bytes()),retained=metadata(o),backup=metadata(b),content_sha256=sha(content),policy='retain-original-inode; backup-bytes-reconstructible-from-old; dirty-unique-content-not-deleted')
        return ser(dict(Version=1,Intent=q,SHA256=sha(ser(q))))
    def command(r,d,token,extra=()):
        return [str(helper),'publish-recipe',str(r),d.name,'--expect',token,*extra]
    def token(r,d):
        return json.loads(inspect(r,d))['expected_sha256']
    def call(r,d,t,extra=(),ok=True):
        before=no_receipt_snapshot(r)
        c=subprocess.run(command(r,d,t,extra),capture_output=True,timeout=120)
        assert (c.returncode==0)==ok,(c.returncode,c.stderr,c.stdout)
        if not ok:assert c.returncode==1 and not c.stdout,(c.returncode,c.stderr,c.stdout)
        assert no_receipt_snapshot(r)==before,'non-receipt mutation'
        return json.loads(c.stdout) if ok else c.stderr.decode().strip()
    def exact(r,d,dirty,want):
        assert (d/OLD).read_bytes()==dirty==(d/BEFORE).read_bytes()
        assert (d/RECIPE).read_bytes()==want and not (d/STAGE).exists()
        q=json.loads(inspect(r,d));assert q['state']=='recipe-published' and q['duplicate_logical_bytes']==len(dirty)
        return q
    r,d,asset,dirty=fixture('native-16m',16<<20)
    before=snap(r);initial=inspect(r,d);assert initial==inspect(r,d,oldhelper)
    t=json.loads(initial)['expected_sha256'];want=recipe_bytes(d)
    z=call(r,d,t)
    q=exact(r,d,dirty,want)
    assert z['expected_sha256']==q['expected_sha256'] and z['recipe_sha256']==sha(want)
    assert z['duplicate_retained'] and z['preimage_retained']
    stable=snap(r);assert call(r,d,t)==z and call(r,d,q['expected_sha256'])==z and snap(r)==stable
    assert inspect(r,d)==inspect(r,d,oldhelper)
    cases.extend(['16MiB-native-exact-reference-receipt','initial-and-current-token-idempotence','old-native-inspector-byte-identical-before-after'])
    evidence['16m']={'old_sha256':sha(dirty),'receipt_sha256':sha(want),'receipt_bytes':len(want),'duplicate_bytes_still_retained':len(dirty),'preimage_bytes_still_retained':len(dirty),'result':z}
    # Separately prove the Python prototype can consume the native receipt,
    # but only in this disposable test after publication assertions.
    old=(d/OLD).stat();compact(r,d.name)
    assert (d/OLD).stat().st_ino==old.st_ino and (d/OLD).read_bytes()==dirty and not (d/BEFORE).exists()
    cases.append('native-receipt-consumable-by-reference-compactor')
    points=['before-stage','stage-created','stage-written','stage-synced','before-rename','recipe-renamed','recipe-synced']
    for point in points:
        for how in ('kill','fault'):
            label=point+'-'+how;r,d,asset,dirty=fixture(label);t=token(r,d);want=recipe_bytes(d);before=no_receipt_snapshot(r)
            if how=='kill':
                c=subprocess.Popen(command(r,d,t,('--pause='+point,)),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
                assert c.stderr.readline()==('PAUSED '+point+'\n').encode(),(label,c.poll())
                c.kill();out,err=c.communicate(timeout=10);assert c.returncode==-signal.SIGKILL and not out
                assert no_receipt_snapshot(r)==before
            else:call(r,d,t,('--fail='+point,),False)
            assert (d/OLD).read_bytes()==dirty==(d/BEFORE).read_bytes()
            if point=='stage-created':
                # An empty/incomplete exclusive stage is never overwritten,
                # removed or guessed. The two durable images remain intact.
                assert (d/STAGE).read_bytes()==b'' and not (d/RECIPE).exists()
                s=snap(r);call(r,d,t,ok=False);assert snap(r)==s
            else:
                call(r,d,t);exact(r,d,dirty,want)
            cases.append(label)
    for kind in ('stale-token','bad-token','foreign-receipt','foreign-stage','duplicate-receipt-stage','active-journal','legacy-lock','old-corrupt','backup-corrupt','ticket-corrupt','intent-corrupt','compacted-refusal'):
        r,d,asset,dirty=fixture(kind);t=token(r,d)
        if kind=='stale-token':
            g=r/'.pebble/write.guard';g.rename(r/'old-guard');g.write_bytes(b'');g.chmod(0o600)
        if kind=='bad-token':t='0'*64
        if kind=='foreign-receipt':(d/RECIPE).write_bytes(b'foreign')
        if kind=='foreign-stage':(d/STAGE).write_bytes(b'foreign')
        if kind=='duplicate-receipt-stage':
            want=recipe_bytes(d);(d/RECIPE).write_bytes(want);(d/STAGE).write_bytes(want)
        if kind=='active-journal':(r/'.pebble/worktree-journal').mkdir()
        if kind=='legacy-lock':(r/'.pebble/write.lock').write_bytes(b'legacy')
        if kind=='old-corrupt':(d/OLD).write_bytes(b'foreign')
        if kind=='backup-corrupt':(d/BEFORE).write_bytes(b'foreign')
        if kind=='ticket-corrupt':(d/'move-install-000000.json').write_bytes(b'foreign')
        if kind=='intent-corrupt':(d/'intent.json').write_bytes(b'foreign')
        if kind=='compacted-refusal':compact(r,d.name)
        s=snap(r);call(r,d,t,ok=False);assert snap(r)==s
        cases.append(kind)
    # Actual process race: after proof, inject a foreign receipt/slot/namespace
    # before no-clobber or final completion. Test no overwrite/deletion.
    for kind,point in [('race-before-stage','before-stage'),('race-receipt-before-rename','before-rename'),('race-stage-before-rename','before-rename'),('race-old-before-rename','before-rename'),('race-archive-before-rename','before-rename'),('race-recipe-after-rename','recipe-renamed'),('race-guard-after-rename','recipe-renamed'),('race-root-after-sync','recipe-synced')]:
        r,d,asset,dirty=fixture(kind);t=token(r,d)
        c=subprocess.Popen(command(r,d,t,('--pause='+point,)),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        assert c.stderr.readline()==('PAUSED '+point+'\n').encode(),(kind,c.poll())
        if kind=='race-before-stage':(d/STAGE).write_bytes(b'foreign')
        if kind=='race-receipt-before-rename':(d/RECIPE).write_bytes(b'foreign')
        if kind=='race-stage-before-rename':(d/STAGE).rename(r/'saved-stage');(d/STAGE).write_bytes(b'foreign')
        if kind=='race-old-before-rename':(d/OLD).rename(r/'saved-old');(d/OLD).write_bytes(b'foreign')
        if kind=='race-archive-before-rename':d.rename(r/'saved-archive');d.mkdir()
        if kind=='race-recipe-after-rename':(d/RECIPE).rename(r/'saved-recipe');(d/RECIPE).write_bytes(b'foreign')
        if kind=='race-guard-after-rename':
            g=r/'.pebble/write.guard';g.rename(r/'saved-guard');g.write_bytes(b'foreign')
        if kind=='race-root-after-sync':r.rename(r.with_name('moved-repo'));r.mkdir()
        s=snap(r);out,err=c.communicate(b'1',timeout=120)
        assert c.returncode==1 and not out and snap(r)==s,(kind,c.returncode,out,err)
        cases.append(kind)
    report={'passed':len(cases),'cases':cases,'evidence':evidence}
    (a.out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'passed':len(cases),'cases':cases},indent=2))
if __name__=='__main__':main()
