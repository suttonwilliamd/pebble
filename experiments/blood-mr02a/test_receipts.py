#!/usr/bin/env python3
"""Native MR02a immutable plan receipt qualification, disposable fixture copies."""
import argparse,hashlib,json,os,pathlib,select,shutil,stat,struct,subprocess,tempfile
P=pathlib.Path
p=argparse.ArgumentParser()
p.add_argument('--native',type=P,required=True);p.add_argument('--go',type=P,required=True)
p.add_argument('--fixture',type=P,required=True,help='Qualified MR01 generated Pebble repository; copied, never changed')
p.add_argument('--report',type=P,required=True)
a=p.parse_args();native=a.native.resolve();go=a.go.resolve();fixture=a.fixture.resolve()
results=[]
def check(name,predicate,detail=''):
    assert predicate,(name,detail)
    results.append({'name':name,'pass':True,'detail':str(detail)})
    print('PASS',name,flush=True)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def snapshot(root):
    out={}
    for f in sorted(root.rglob('*')):
        st=f.lstat();mode=st.st_mode
        val=sha(f.read_bytes()) if stat.S_ISREG(mode) else os.readlink(f) if stat.S_ISLNK(mode) else None
        out[str(f.relative_to(root))]=(st.st_ino,mode,st.st_size,st.st_mtime_ns,st.st_ctime_ns,val)
    return out
def parse_stdout(raw):
    lines=raw.splitlines(keepends=True);assert len(lines)>5
    header=dict(x.rstrip(b'\n').split(b'\t',1) for x in lines[:5])
    return {k.decode():v.decode() for k,v in header.items()},b''.join(lines[5:])
def ident_from(out):return parse_stdout(out)[0]['plan-id']
def name_for(ident):assert ident.startswith('mrplan:sha256:') and len(ident)==78;return 'plan-'+ident[14:]+'.mrplan'
def decode_wire(raw):
    assert raw[:8]==b'PBMRPLAN' and int.from_bytes(raw[8:12],'big')==1 and hashlib.sha256(raw[:-32]).digest()==raw[-32:]
    pos=12;selectors=[]
    for j in range(2):
        mode=raw[pos];n=int.from_bytes(raw[pos+1:pos+5],'big');pos+=5
        name=raw[pos:pos+n].decode();pos+=n;ident=raw[pos:pos+33];pos+=33
        assert ident[0]==5 and mode<=2
        selectors.append((mode,name,'pv2:commit:sha256:'+ident[1:].hex()))
    n=int.from_bytes(raw[pos:pos+8],'big');pos+=8;assert pos+n+32==len(raw)
    return selectors,raw[pos:pos+n]
def refleaf(repo,name):return repo/'.pebble/refs'/(sha(name.encode())+'.ref')
def getref(repo,name):return refleaf(repo,name).read_bytes()[-33:]
def putref(repo,name,id):
    f=refleaf(repo,name);key=name.encode();f.write_bytes(struct.pack('>I',len(key))+key+id)
def mutate_ref(repo):putref(repo,'heads/main',getref(repo,'heads/base'))
def plan_files(d):return sorted(d.glob('plan-*.mrplan'))
def start(*args,repo):
    return subprocess.Popen([str(native),*map(str,args)],cwd=repo,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
def pause(proc,stage):
    ready=select.select([proc.stdout],[],[],20)[0]
    assert ready,(stage,proc.poll())
    line=proc.stdout.readline();assert line==f'PAUSED {stage}\n'.encode(),(stage,line,proc.poll())
def resume(proc):
    out,err=proc.communicate(b'x',timeout=30);return proc.returncode,out,err
def killed(proc):proc.kill();proc.communicate(timeout=10)
with tempfile.TemporaryDirectory(prefix='pbmrplan-') as tmp:
    root=P(tmp);repo=root/'repo';shutil.copytree(fixture,repo,symlinks=True)
    home=root/'home';home.mkdir()
    env={**os.environ,'HOME':str(home),'XDG_CONFIG_HOME':str(home),'PEBBLE_AUTHOR':'Plan','PEBBLE_EMAIL':'fixture@example.invalid'}
    def run(*args,where=repo,allowed=(0,)):
        r=subprocess.run([str(native),*map(str,args)],cwd=where,env=env,capture_output=True,timeout=60)
        assert r.returncode in allowed,(args[0],r.returncode,r.stdout[:200],r.stderr[-500:])
        return r
    def g(where,*args,allowed=(0,)):
        r=subprocess.run([str(go),*map(str,args)],cwd=where,env=env,capture_output=True,timeout=60)
        assert r.returncode in allowed,(args[0],r.returncode,r.stderr[-300:])
        return r.stdout
    def newdir(name):d=root/name;d.mkdir();return d
    def create(d,t='main',s='conflict-topic',*flags,where=repo,allowed=(0,)):
        return run('create-plan',where,t,s,d,*flags,where=where,allowed=allowed)
    def inspect(d,id,where=repo,allowed=(0,)):
        return run('inspect-plan',where,d,id,where=where,allowed=allowed)
    def reaffirm(d,id,*flags,where=repo,allowed=(0,)):
        return run('reaffirm-plan',where,d,id,*flags,where=where,allowed=allowed)
    def isolated(name):q=root/name;shutil.copytree(repo,q,symlinks=True);return q
    before=snapshot(repo)
    d=newdir('receipts')
    seen={}
    for target,topic in [('main','clean-topic'),('main','conflict-topic'),('base','main'),('main','base'),('main','main'),('collision-left','collision-right')]:
        old=run('preview',repo,target,topic).stdout
        out=create(d,target,topic).stdout;head,evidence=parse_stdout(out);ident=head['plan-id'];f=d/name_for(ident);wire=f.read_bytes()
        selectors,payload=decode_wire(wire)
        check('canonical receipt '+target+' '+topic,head['plan-state']=='current' and head['plan-operation']=='created' and evidence==payload==old and ident=='mrplan:sha256:'+wire[-32:].hex() and snapshot(repo)==before)
        again=inspect(d,ident);h,e=parse_stdout(again.stdout)
        check('read-only exact inspect '+target+' '+topic,h['plan-state']=='current' and h['plan-operation']=='inspected' and e==old and snapshot(repo)==before)
        check('explicit pinned MR01 evidence '+target+' '+topic,run('preview',repo,selectors[0][2],selectors[1][2]).stdout==payload)
        seen[target,topic]=(ident,wire,selectors,payload)
    ident,wire,selectors,evidence=seen['main','conflict-topic'];file=d/name_for(ident);ino=file.stat().st_ino
    again=create(d,'heads/main','heads/conflict-topic')
    check('normalized selector alias exact durable retry',ident_from(again.stdout)==ident and parse_stdout(again.stdout)[0]['plan-operation']=='reaffirmed' and file.stat().st_ino==ino and file.read_bytes()==wire)
    h=create(d,'HEAD','conflict-topic');head_id=ident_from(h.stdout)
    check('HEAD symbolic selector separately bound',head_id!=ident and parse_stdout(h.stdout)[0]['target-selector']=='HEAD:heads/main')
    typed=create(d,selectors[0][2],selectors[1][2]);typed_id=ident_from(typed.stdout)
    check('explicit immutable selectors distinct receipt',typed_id!=ident and parse_stdout(typed.stdout)[1]==evidence)
    other=isolated('same-history');otherdir=newdir('same-plan-dir')
    same=create(otherdir,where=other)
    check('same graph and selectors across copy same deterministic plan',ident_from(same.stdout)==ident and (otherdir/name_for(ident)).read_bytes()==wire)
    # Move selector in disposable copy only. Historical evidence is retained.
    mutate_ref(other);stale=inspect(d,ident,where=other,allowed=(4,))
    check('advanced target named plan stale but fully historical',parse_stdout(stale.stdout)[0]['plan-state']=='stale' and parse_stdout(stale.stdout)[1]==evidence)
    check('explicit ID receipt still current without branch authority',parse_stdout(inspect(d,typed_id,where=other).stdout)[0]['plan-state']=='current')
    new=create(otherdir,where=other)
    check('advanced target creates distinct new immutable receipt',ident_from(new.stdout)!=ident and (otherdir/name_for(ident)).read_bytes()==wire and len(plan_files(otherdir))==2)
    stale_ack=reaffirm(d,ident,where=other,allowed=(4,))
    check('stale exact receipt can re-affirm without mutation',parse_stdout(stale_ack.stdout)[0]['plan-state']=='stale' and file.read_bytes()==wire)
    other=isolated('head-alias')
    putref(other,'heads/main-alias',getref(other,'heads/main'));(other/'.pebble/HEAD').write_bytes(b'ref: heads/main-alias\n')
    check('HEAD symbolic name movement stale even at same commit',parse_stdout(inspect(d,head_id,where=other,allowed=(4,)).stdout)[0]['plan-state']=='stale')
    other=isolated('missing-selector');refleaf(other,'heads/conflict-topic').unlink()
    check('missing selector historical receipt unavailable',parse_stdout(inspect(d,ident,where=other,allowed=(4,)).stdout)[0]['plan-state']=='unavailable')
    for label,t,s in [('no common base','main','unrelated'),('multiple bases','cross-x','cross-y'),('nonportable','main','unicode'),('bad revision','HEAD~1','main'),('missing branch','main','missing')]:
        q=newdir('unsupported-'+str(len(results)));r=create(q,t,s,allowed=(1,))
        check(label+' refuses durable receipt',not r.stdout and not list(q.iterdir()) and snapshot(repo)==before,r.stderr.decode().strip())
    # Byte tampering, self-checksummed forged evidence and exact ID checks.
    q=newdir('invalid-receipts')
    badwire=wire[:-1]+bytes([wire[-1]^1]);(q/name_for(ident)).write_bytes(badwire)
    r=inspect(q,ident,allowed=(1,));check('checksum tamper rejected',not r.stdout)
    def forged(body):
        digest=hashlib.sha256(body).digest();i='mrplan:sha256:'+digest.hex();(q/name_for(i)).write_bytes(body+digest);return i
    bad_evidence=wire[:-32].replace(b'outcome\tconflicts\n',b'outcome\tconfl1cts\n')
    assert bad_evidence!=wire[:-32]
    forged_id=forged(bad_evidence);r=inspect(q,forged_id,allowed=(1,))
    check('rehash forged conflict evidence rejected by canonical rerender',not r.stdout and b'plan-evidence-mismatch' in r.stderr)
    forged_id=forged(wire[:8]+struct.pack('>I',2)+wire[12:-32]);check('unknown receipt version rejected',not inspect(q,forged_id,allowed=(1,)).stdout)
    forged_id=forged(wire[:12]+b'\xff'+wire[13:-32]);check('invalid selector type rejected',not inspect(q,forged_id,allowed=(1,)).stdout)
    forged_id=forged(wire[:-32]+b'x');check('trailing bytes with valid digest rejected',not inspect(q,forged_id,allowed=(1,)).stdout)
    check('wrong plan id refused',not inspect(q,'mrplan:sha256:'+'0'*64,allowed=(1,)).stdout)
    check('unsafe receipt id refused',not inspect(q,'../receipt',allowed=(1,)).stdout)
    q=newdir('foreign-symlink');(q/name_for(ident)).symlink_to(file)
    check('receipt symlink cannot be followed',not inspect(q,ident,allowed=(1,)).stdout)
    check('creator cannot overwrite receipt symlink',not create(q,allowed=(1,)).stdout and (q/name_for(ident)).is_symlink())
    q=newdir('foreign-fifo');os.mkfifo(q/name_for(ident))
    check('receipt fifo refused without blocking',not inspect(q,ident,allowed=(1,)).stdout)
    q=newdir('foreign-oversize');(q/name_for(ident)).write_bytes(b'\0');os.truncate(q/name_for(ident),20<<20)
    check('oversized receipt refused',not inspect(q,ident,allowed=(1,)).stdout)
    q=newdir('foreign-exact-name');(q/name_for(ident)).write_bytes(b'foreign')
    check('foreign existing receipt refused and preserved',not create(q,allowed=(1,)).stdout and (q/name_for(ident)).read_bytes()==b'foreign')
    inner=repo/'plan-inner';inner.mkdir();innerbefore=snapshot(repo)
    check('plan directory inside source worktree refused',not create(inner,allowed=(1,)).stdout and snapshot(repo)==innerbefore)
    check('plan directory is source metadata refused',not create(repo/'.pebble',allowed=(1,)).stdout and snapshot(repo)==innerbefore)
    inner.rmdir();before=snapshot(repo)
    link=root/'alias-dir';link.symlink_to(d,target_is_directory=True)
    check('plan dir symlink refused',not create(link,allowed=(1,)).stdout and not inspect(link,ident,allowed=(1,)).stdout)
    other=isolated('bad-pinned-commit');commit_id=selectors[0][2].rsplit(':',1)[1]
    obj=other/'.pebble/objects'/f'05-{commit_id}.obj';raw=obj.read_bytes();obj.write_bytes(raw[:-1]+bytes([raw[-1]^1]));bad=snapshot(other)
    check('pinned history object corruption invalidates inspection',not inspect(d,ident,where=other,allowed=(1,)).stdout and snapshot(other)==bad)
    # Atomic exclusive publication and retry.
    q=newdir('same-plan-concurrent')
    proc=start('create-plan',repo,'main','conflict-topic',q,'--pause=before-publish',repo=repo)
    try:
        pause(proc,'before-publish');winner=create(q);rc,out,err=resume(proc)
        check('simultaneous identical creation exclusive winner and exact retry',rc==0 and ident_from(winner.stdout)==ident_from(out)==ident and parse_stdout(out)[0]['plan-operation']=='reaffirmed' and len(plan_files(q))==1 and not list(q.glob('.pebble-plan-tmp-*')))
    finally:
        if proc.poll() is None:killed(proc)
    q=newdir('different-plans-concurrent')
    proc=start('create-plan',repo,'main','clean-topic',q,'--pause=before-publish',repo=repo)
    try:
        pause(proc,'before-publish');winner=create(q);rc,out,err=resume(proc)
        check('concurrent distinct immutable receipts both preserved',rc==0 and ident_from(winner.stdout)!=ident_from(out) and len(plan_files(q))==2)
    finally:
        if proc.poll() is None:killed(proc)
    for point in ('write','file-sync','close','before-publish'):
        q=newdir('fault-'+point);r=create(q,'main','conflict-topic','--fail='+point,allowed=(1,))
        check('failure before publication '+point,not r.stdout and not list(q.iterdir()) and b'injected-failure' in r.stderr)
        check('fresh retry after '+point,ident_from(create(q).stdout)==ident and len(plan_files(q))==1)
    for point in ('visible','directory-sync','durable'):
        q=newdir('fault-'+point);r=create(q,'main','conflict-topic','--fail='+point,allowed=(3,))
        f=q/name_for(ident);own=f.stat().st_ino
        check('failure after publication '+point,not r.stdout and ('recoverable-plan-id '+ident).encode() in r.stderr and f.read_bytes()==wire)
        check('explicit crash-visible receipt reaffirm '+point,ident_from(reaffirm(q,ident).stdout)==ident and f.stat().st_ino==own and f.read_bytes()==wire)
    for point in ('write','file-sync','before-publish','visible','durable'):
        q=newdir('kill-'+point);proc=start('create-plan',repo,'main','conflict-topic',q,'--pause='+point,repo=repo)
        try:
            pause(proc,point);killed(proc)
            if point in ('visible','durable'):
                check('SIGKILL complete visible receipt '+point,(q/name_for(ident)).read_bytes()==wire and ident_from(reaffirm(q,ident).stdout)==ident)
            else:
                check('SIGKILL prepublication orphan ignored '+point,not plan_files(q) and ident_from(create(q).stdout)==ident and len(plan_files(q))==1)
        finally:
            if proc.poll() is None:killed(proc)
    q=newdir('reaffirm-fault');create(q);f=q/name_for(ident);own=f.stat().st_ino
    for point in ('reaffirm-sync','reaffirm-close'):
        r=reaffirm(q,ident,'--fail='+point,allowed=(3,))
        check('reaffirm existing receipt failure '+point,not r.stdout and b'injected-failure' in r.stderr and f.stat().st_ino==own and f.read_bytes()==wire)
        check('reaffirm exact retry '+point,ident_from(reaffirm(q,ident).stdout)==ident and f.stat().st_ino==own)
    q=newdir('race-source-before');other=isolated('race-ref-before')
    proc=start('create-plan',other,'main','conflict-topic',q,'--pause=before-publish',repo=other)
    try:
        pause(proc,'before-publish');mutate_ref(other);changed=snapshot(other);rc,out,err=resume(proc)
        check('branch movement before publication refuses stale plan',rc==1 and not out and not plan_files(q) and changed==snapshot(other),err.decode().strip())
    finally:
        if proc.poll() is None:killed(proc)
    q=newdir('race-source-visible');other=isolated('race-ref-visible')
    proc=start('create-plan',other,'main','conflict-topic',q,'--pause=visible',repo=other)
    try:
        pause(proc,'visible');mutate_ref(other);changed=snapshot(other);rc,out,err=resume(proc)
        check('branch movement after visibility preserves historical stale receipt',rc==4 and parse_stdout(out)[0]['plan-state']=='stale' and (q/name_for(ident)).read_bytes()==wire and changed==snapshot(other))
    finally:
        if proc.poll() is None:killed(proc)
    q=newdir('race-dir');proc=start('create-plan',repo,'main','conflict-topic',q,'--pause=before-publish',repo=repo)
    try:
        pause(proc,'before-publish');old=q.with_name('moved-plan-dir');q.rename(old);q.mkdir();rc,out,err=resume(proc)
        check('external plan directory rebound refuses publication',rc==1 and not out and not plan_files(q) and not plan_files(old))
    finally:
        if proc.poll() is None:killed(proc)
    q=newdir('race-foreign-name');proc=start('create-plan',repo,'main','conflict-topic',q,'--pause=before-publish',repo=repo)
    try:
        pause(proc,'before-publish');(q/name_for(ident)).write_bytes(b'foreign');rc,out,err=resume(proc)
        check('foreign concurrent destination never overwritten',rc==1 and not out and (q/name_for(ident)).read_bytes()==b'foreign')
    finally:
        if proc.poll() is None:killed(proc)
    q=newdir('race-temp');proc=start('create-plan',repo,'main','conflict-topic',q,'--pause=before-publish',repo=repo)
    try:
        pause(proc,'before-publish');temp=next(q.glob('.pebble-plan-tmp-*'));raw=temp.read_bytes();temp.write_bytes(raw[:-1]+bytes([raw[-1]^1]));rc,out,err=resume(proc)
        check('modified staged bytes refuse publication',rc==1 and not out and not plan_files(q))
    finally:
        if proc.poll() is None:killed(proc)
    q=newdir('race-source-binding');other=isolated('race-source-meta')
    proc=start('create-plan',other,'main','conflict-topic',q,'--pause=before-publish',repo=other)
    try:
        pause(proc,'before-publish');meta=other/'.pebble';old=other/'old-meta';meta.rename(old);shutil.copytree(old,meta);changed=snapshot(other);rc,out,err=resume(proc)
        check('source metadata directory replacement refuses publication',rc==1 and not out and not plan_files(q) and snapshot(other)==changed)
    finally:
        if proc.poll() is None:killed(proc)
    q=newdir('race-reaffirm');create(q);f=q/name_for(ident)
    proc=start('reaffirm-plan',repo,q,ident,'--pause=reaffirm-sync',repo=repo)
    try:
        pause(proc,'reaffirm-sync');replacement=q/'same-bytes';replacement.write_bytes(wire);os.replace(replacement,f);rc,out,err=resume(proc)
        check('receipt same-byte inode replacement during reaffirm refused',rc==3 and not out and f.read_bytes()==wire)
    finally:
        if proc.poll() is None:killed(proc)
    check('source repository unchanged across all external operations',snapshot(repo)==before)
    g(repo,'fsck')
    check('old Go full fsck still passes original fixture',snapshot(repo)==before)
a.report.write_text(json.dumps({'passed':len(results),'cases':results,'source_fixture_unchanged':True,'durable_receipt_scope_only':True},indent=2)+'\n')
print(len(results),'MR02a receipts cases passed')
