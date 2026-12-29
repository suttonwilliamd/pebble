#!/usr/bin/env python3
"""Independent exact snapshot parity and mid-checkpoint mutation gates.
All repositories generated in a temporary directory; no actual data.
"""
import argparse,hashlib,json,os,pathlib,select,shutil,struct,subprocess,tempfile
P=pathlib.Path
p=argparse.ArgumentParser()
p.add_argument('--candidate',type=P,required=True);p.add_argument('--strict',type=P,required=True)
p.add_argument('--bundle',type=P,required=True);p.add_argument('--pause-so',type=P,required=True);p.add_argument('--report',type=P,required=True)
a=p.parse_args()
cand=a.candidate.resolve();strict=a.strict.resolve();exe=a.bundle.resolve()/'pebble-blood';shim=a.pause_so.resolve()
results=[]
def record(name,ok,detail=''):
    results.append({'name':name,'pass':bool(ok),'detail':detail})
    print(name,ok,detail,flush=True)
def call(binary,repo,*args,env=None):
    return subprocess.run([str(binary),*map(str,args)],cwd=repo,env=env,capture_output=True,timeout=60)
def must(r):
    assert r.returncode==0,(r.returncode,r.stdout,r.stderr)
    return r.stdout
def head_ref(repo):return repo/'.pebble/refs'/(hashlib.sha256(b'heads/main').hexdigest()+'.ref')
def snap(repo):return {str(p.relative_to(repo)):hashlib.sha256(p.read_bytes()).hexdigest() for p in repo.rglob('*') if p.is_file()}
def inspect(binary,repo):return call(binary,repo,'inspect',repo)
def payload(path):
    x=path.read_bytes()
    pos=len(b'pebble-index 1\n');n=int.from_bytes(x[pos:pos+4],'big');pos+=4+n
    return x[:-32],pos,x[pos:pos+33],x[pos+33:pos+66]
def canonical_install_index(path,old,offset,nextid):
    body=old[:offset+66]+nextid
    path.write_bytes(body+hashlib.sha256(body).digest())
with tempfile.TemporaryDirectory(prefix='stage-session-') as temp:
    t=P(temp);repo=t/'source';repo.mkdir()
    def native(*args):
        return call(exe,repo,*args)
    def parity(name,r=repo):
        s=snap(r);old=inspect(strict,r);new=inspect(cand,r)
        record(name,old.returncode==new.returncode==0 and old.stdout==new.stdout and s==snap(r))
    def reject(name,r):
        s=snap(r);new=inspect(cand,r)
        record(name,new.returncode!=0 and not new.stdout and s==snap(r),new.stderr.decode().strip())
    def mutate_pack(r):
        pack=max((r/'.pebble').glob('pack-*.pack'),key=lambda p:p.stat().st_size)
        with pack.open('r+b') as f:
            f.seek(65);b=f.read(1);f.seek(65);f.write(bytes([b[0]^128]))
    must(native('init'));parity('unborn')
    (repo/'a').write_bytes(b'A\0'*8192);(repo/'b').write_bytes(b'B')
    d=t/'add0';d.mkdir();must(native('add',repo,d,'--file','a','--file','b'));parity('unborn staged')
    d=t/'commit0';d.mkdir();must(native('commit',repo,d,'A','a@invalid.example','A','a@invalid.example','0','0','+0000','first'))
    priorref=head_ref(repo).read_bytes();parity('neutral head')
    (repo/'a').write_bytes(b'B\xff'*8192)
    d=t/'add1';d.mkdir();must(native('add',repo,d,'--file','a'));parity('staged head and index tree/base union')
    index=repo/'.pebble/index';staged=index.read_bytes();body,offset,base,tree=payload(index)
    d=t/'commit1';d.mkdir();must(native('commit',repo,d,'A','a@invalid.example','A','a@invalid.example','1','0','+0000','second'))
    newref=head_ref(repo).read_bytes();newid=newref[-33:]
    parity('neutral second head')
    canonical_install_index(index,body,offset,newid);parity('prepared consumed')
    head_ref(repo).write_bytes(priorref);parity('prepared pending')
    head_ref(repo).write_bytes(newref);index.write_bytes(b'pebble-index 1\nempty\n')
    parity('neutral restored')
    for label,change in [('corrupt pack',mutate_pack),
                         ('invalid hidden pack name',lambda r:os.close(os.open(os.fsencode(r/'.pebble')+b'/pack-\xff',os.O_CREAT|os.O_WRONLY,0o600))),
                         ('corrupt index',lambda r:(r/'.pebble/index').write_bytes(b'corrupt')),
                         ('legacy journal',lambda r:(r/'.pebble/worktree-journal').mkdir())]:
        r=t/label.replace(' ','-');shutil.copytree(repo,r);change(r);reject(label,r)
    # A correct packed duplicate exposed through mixed store: old strict
    # fallback resolves identical bytes, corrupt duplicate cannot hide.
    r=t/'mixed-valid';shutil.copytree(repo,r)
    pack=max((r/'.pebble').glob('pack-*.pack'),key=lambda x:x.stat().st_size).read_bytes()
    ident=pack[12:45];size=int.from_bytes(pack[54:62],'big')
    wire=pack[62:62+size];assert wire[4:5]==ident[:1] and hashlib.sha256(wire).digest()==ident[1:]
    loose=r/'.pebble/objects'/f'0{ident[0]}-{ident[1:].hex()}.obj'
    loose.write_bytes(wire);parity('mixed valid duplicate strict fallback',r)
    loose.write_bytes(wire[:-1]+bytes([wire[-1]^1]));reject('mixed corrupt duplicate',r)
    # Deterministic mid-read races at final anchored named metadata re-open.
    # No mutation in native candidate itself. Require clean refusal and no
    # stdout; separate observed mutation remains visible.
    def race(label,change):
        r=t/('race-'+label.replace(' ','-'));shutil.copytree(repo,r)
        e={**os.environ,'LD_PRELOAD':str(shim),'STAGE_TEST_REPEAT_PAUSE':'1'}
        proc=subprocess.Popen([str(cand),'inspect',str(r)],cwd=r,env=e,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        ready,_,_=select.select([proc.stderr],[],[],30)
        try:
            assert ready,'did not observe end session checkpoint'
            line=proc.stderr.readline();assert line==b'SESSION-END-ANCHOR\n',line
            change(r);changed=snap(r)
            stdout,stderr=proc.communicate(b'x',timeout=30)
            record('race '+label,proc.returncode!=0 and not stdout and snap(r)==changed,stderr.decode().strip())
        finally:
            if proc.poll() is None:proc.kill();proc.communicate()
    race('pack data change',mutate_pack)
    race('index valid change',lambda r:(r/'.pebble/index').write_bytes(staged))
    race('branch update',lambda r:head_ref(r).write_bytes(priorref))
    race('marker change',lambda r:(r/'.pebble/format').write_bytes(b'pebble-format 2\nrequires filesystem-v1\n'))
    race('hidden namespace',lambda r:os.close(os.open(os.fsencode(r/'.pebble')+b'/pack-\xff',os.O_CREAT|os.O_WRONLY,0o600)))
    race('loose entry',lambda r:(r/'.pebble/objects'/'junk').write_bytes(b'changed'))
    race('journal appeared',lambda r:(r/'.pebble/worktree-journal').mkdir())
    race('HEAD symbolic change',lambda r:(r/'.pebble/HEAD').write_bytes(b'ref: heads/other\n'))
    def replace_index_same(r):
        p=r/'.pebble/index';tmp=p.with_name('temp-index');tmp.write_bytes(p.read_bytes());os.replace(tmp,p)
    race('index same bytes replaced',replace_index_same)
    def replace_meta(r):
        old=r/'.pebble';new=r/'old-meta';old.rename(new);shutil.copytree(new,old)
    race('metadata directory rebound',replace_meta)
    race('pack index cache change',lambda r:next((r/'.pebble').glob('pack-*.idx')).write_bytes(b'broken cache'))
    race('catalog cache change',lambda r:(r/'.pebble/pack-catalog').write_bytes(b'broken catalog'))
a.report.write_text(json.dumps(results,indent=2)+'\n')
assert all(x['pass'] for x in results)
print(f'{len(results)}/{len(results)}')
