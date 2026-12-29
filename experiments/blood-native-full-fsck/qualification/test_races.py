#!/usr/bin/env python3
"""Only disposable copies: deterministic observed namespace/metadata changes."""
import argparse,base64,hashlib,json,os,pathlib,select,shutil,stat,struct,subprocess,tempfile
P=pathlib.Path
p=argparse.ArgumentParser()
for k in ('binary','preload','loose','packed-fixture','report'):p.add_argument('--'+k,type=P,required=True)
a=p.parse_args();b,shim,loose,packed,report=[getattr(a,k).resolve() for k in ('binary','preload','loose','packed_fixture','report')]
sha=lambda b:hashlib.sha256(b).digest()
def snap(root):
    d={}
    for parent,dirs,files in os.walk(root,followlinks=False):
        for name in dirs+files:
            f=P(parent)/name;s=f.lstat();v=sha(f.read_bytes()).hex() if stat.S_ISREG(s.st_mode) else os.readlink(f) if stat.S_ISLNK(s.st_mode) else None
            d[str(f.relative_to(root))]=(s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns,v)
    return d
def corrupt_file(f):raw=f.read_bytes();f.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
def add_loose(r):
    body=b'new object appeared';w=b'PB2\0\1'+struct.pack('>Q',len(body))+body
    (r/'.pebble/objects'/('01-'+sha(w).hex()+'.obj')).write_bytes(w)
def replace_meta(r):
    m=r/'.pebble';old=r/'old-meta';m.rename(old);shutil.copytree(old,m)
def replace_directory(r,name):
    m=r/'.pebble'/name;old=r/'.pebble'/('old-'+name);m.rename(old);shutil.copytree(old,m)
def replace_guard(r):
    f=r/'.pebble/write.guard';a=f.with_name('replacement');a.write_bytes(f.read_bytes());os.replace(a,f)
def add_ref(r):
    id=next((r/'.pebble/refs').glob('*.ref')).read_bytes()[-33:];name=b'heads/extra'
    (r/'.pebble/refs'/(sha(name).hex()+'.ref')).write_bytes(struct.pack('>I',len(name))+name+id)
results=[]
with tempfile.TemporaryDirectory(prefix='fsck-race-')as t:
    t=P(t);data=json.loads((packed/'fixture.json').read_text())
    def race(name,source,change,setup=None):
        repo=t/name;shutil.copytree(source,repo,symlinks=True)
        if setup:setup(repo)
        env={**os.environ,'LD_PRELOAD':str(shim),'FSCK_TEST_PAUSE':'1'}
        proc=subprocess.Popen([str(b),'fsck',str(repo)],cwd=repo,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env)
        try:
            assert select.select([proc.stderr],[],[],20)[0],(name,proc.poll())
            line=proc.stderr.readline();assert line==b'FSCK-END-ANCHOR\n',(name,line,proc.poll())
            change(repo);after=snap(repo);out,err=proc.communicate(b'x',timeout=30)
            assert proc.returncode!=0 and not out and snap(repo)==after,(name,proc.returncode,out,err)
            results.append({'name':name,'pass':True,'reason':err.decode().strip()[:120]})
            print('PASS',name,flush=True)
        finally:
            if proc.poll() is None:proc.kill();proc.communicate()
    race('loose-payload-changed',loose,lambda r:corrupt_file(next((r/'.pebble/objects').glob('*.obj'))))
    race('new-valid-orphan',loose,add_loose)
    race('loose-file-removed',loose,lambda r:next((r/'.pebble/objects').glob('*.obj')).unlink())
    race('hidden-loose-name',loose,lambda r:os.close(os.open(os.fsencode(r/'.pebble/objects')+b'/x-\xff',os.O_CREAT|os.O_WRONLY,0o600)))
    source=packed/'compound'
    race('physical-pack-changed',source,lambda r:corrupt_file(next((r/'.pebble').glob('pack-*.pack'))))
    race('derived-cache-changed',source,lambda r:corrupt_file(next((r/'.pebble').glob('pack-*.idx'))))
    race('catalog-changed',source,lambda r:corrupt_file(r/'.pebble/pack-catalog'))
    race('ref-added',source,add_ref)
    branch=next(k for k in data['base'] if k.startswith('refs/') and data['base'][k]!=data['final'][k])
    race('valid-ref-target-moved',source,lambda r:(r/'.pebble'/branch).write_bytes(base64.b64decode(data['base'][branch])))
    race('valid-index-state-changed',source,lambda r:(r/'.pebble/index').write_bytes(base64.b64decode(data['prepared_index'])))
    race('head-symbolic-changed',source,lambda r:(r/'.pebble/HEAD').write_bytes(b'ref: heads/other\n'))
    race('format-marker-changed',source,lambda r:(r/'.pebble/format').write_bytes(b'pebble-format 2\n'))
    race('metadata-dir-rebound',source,replace_meta)
    race('objects-dir-rebound',source,lambda r:replace_directory(r,'objects'))
    race('refs-dir-rebound',source,lambda r:replace_directory(r,'refs'))
    race('existing-guard-replaced',source,replace_guard)
    race('absent-guard-created',source,lambda r:(r/'.pebble/write.guard').write_bytes(b''),lambda r:(r/'.pebble/write.guard').unlink())
    race('recovery-journal-appeared',source,lambda r:(r/'.pebble/worktree-journal').mkdir())
report.write_text(json.dumps({'passed':len(results),'cases':results,'test_only_observed_boundary':True},indent=2)+'\n')
print('PASS',len(results),'observed race cases')
