#!/usr/bin/env python3
"""Disposable exact guard admission, corruption, ABA, kill and strict recovery."""
from pathlib import Path as P
import sys,os,json,hashlib,shutil,subprocess as S,tempfile,select,fcntl,struct
root=P(__file__).resolve().parent;tc=root.parent/'pebble-toolchain-dec30';sys.path.insert(0,str(tc/'add-audit'));import fixture
sys.path.insert(0,str(root.parent/"pebble-add-next-dec30"));import audit
src=tc/'add-audit/result-long1-reader-verified';source=src/'source';seed=src/'seed.bin';rev=20
base=root.parent/'pebble-staged-historical-selection-dec30/full-bundle';candidate=root/'verify-fault-bundle';rows=[]
def snap(repo):
 return {str(p.relative_to(repo)):(p.lstat().st_ino,p.lstat().st_mode,p.read_bytes() if p.is_file() and not p.is_symlink() else os.readlink(p) if p.is_symlink() else 'dir') for p in repo.rglob('*')}
def run(argv,repo,env,ok=True):
 p=S.run(list(map(str,argv)),cwd=repo,env=env,capture_output=True,timeout=120);assert (p.returncode==0)==ok,(argv,p.returncode,p.stdout,p.stderr);return p
def mutation(repo,kind):
 m=repo/'.pebble';p=max(m.glob('pack-*.pack'),key=lambda v:v.stat().st_size);idx=next(m.glob('pack-*.idx'))
 if kind=='pack-aba':
  st=p.stat()
  with p.open('r+b') as f:
   f.seek(100);b=f.read(1);f.seek(100);f.write(bytes([b[0]^1]));f.flush();os.fsync(f.fileno());f.seek(100);f.write(b);f.flush();os.fsync(f.fileno())
  os.utime(p,ns=(st.st_atime_ns,st.st_mtime_ns));assert p.stat().st_ctime_ns!=st.st_ctime_ns;return
 if kind in ('pack-corrupt','asset-edit'):
  f=p if kind=='pack-corrupt' else repo/'assets/scene.bin';st=f.stat()
  with f.open('r+b') as file:file.seek(100);b=file.read(1);file.seek(100);file.write(bytes([b[0]^1]));file.flush();os.fsync(file.fileno())
  os.utime(f,ns=(st.st_atime_ns,st.st_mtime_ns));return
 names={'pack-inode':p,'index-pack-inode':idx,'catalog-inode':m/'pack-catalog','ref-inode':next((m/'refs').iterdir()),'index-inode':m/'index','head-inode':m/'HEAD','marker-inode':m/'format','worktree-guard':m/'worktree.guard','writer-guard':m/'write.guard'}
 if kind in names:
  x=names[kind];tmp=x.with_name('foreign-'+x.name);tmp.write_bytes(x.read_bytes());os.replace(tmp,x);return
 if kind=='loose':(m/'objects/foreign').write_bytes(b'invalid');return
 if kind=='journal':(m/'worktree-journal').mkdir();return
 if kind=='selected-mode':(repo/'src/file000.py').chmod(0o755);return
 if kind=='selected-parent':x=repo/'src';x.rename(repo/'foreign-src');shutil.copytree(repo/'foreign-src',x);return
 if kind=='new-ref':
  x=next((m/'refs').iterdir()).read_bytes();name=b'heads/other';new=(len(name)).to_bytes(4,'big')+name+x[-33:];(m/'refs'/(hashlib.sha256(name).hexdigest()+'.ref')).write_bytes(new);return
 if kind in ('meta-rebind','objects-rebind','refs-rebind'):
  x={'meta-rebind':m,'objects-rebind':m/'objects','refs-rebind':m/'refs'}[kind];foreign=x.with_name('held-'+x.name);x.rename(foreign);shutil.copytree(foreign,x);return
 if kind=='marker-change':(m/'format').write_bytes(b'pebble-format 2\n');return
 if kind=='head-change':(m/'HEAD').write_bytes(b'ref: heads/other\n');return
 raise ValueError(kind)
def expected(repo):return {f:((repo/f).stat().st_size,fixture.digest(repo/f)) for f in fixture.select_initial()}
def prepared(w):
 repo=w/'repo';shutil.copytree(source,repo);fixture.change(repo,rev,seed.stat().st_size);want=expected(repo);(repo/'src/file001.py').write_text('dirty unrelated file\n');intent=w/'intent';intent.mkdir(mode=0o700);return repo,intent,want
def cmd(repo,intent,*args):return [candidate/'pebble-native-add','add',repo,intent,'--file','assets/scene.bin','--file','src/file000.py',*args]
def pause(repo,intent,seam,env):
 p=S.Popen(list(map(str,cmd(repo,intent,'--pause='+seam))),cwd=repo,env=env,stdin=S.PIPE,stdout=S.PIPE,stderr=S.PIPE)
 try:
  ready,_,_=select.select([p.stdout],[],[],30);assert ready,(seam,p.poll())
  l=p.stdout.readline();assert l==f'PAUSED {seam}\n'.encode(),(seam,l,p.poll());return p
 except BaseException:
  p.kill();p.communicate();raise
def guard_free(repo):
 for leaf in ('worktree.guard','write.guard'):
  with (repo/'.pebble'/leaf).open('rb') as f:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);fcntl.flock(f,fcntl.LOCK_UN)
def verify(repo,intent,want,env):
 a=audit.verify(repo,seed,rev-1,allow_partial=True,check_worktree=False,expected_staged=want);assert a['historical_file_hash_checks']==rev*66 and a['staged_file_hash_checks']==66 and (repo/'src/file001.py').read_text()=='dirty unrelated file\n'
 run([base/'pebble-blood','fsck',repo],repo,env);run([tc/'go-verified-reader','fsck'],repo,env)
 before=snap(repo);wire=(intent/'intent.bin').read_bytes();run([candidate/'pebble-native-add','resume',repo,intent],repo,env);assert snap(repo)==before and (intent/'intent.bin').read_bytes()==wire
 return a
orig=snap(source)
# Test all actual pre-intent checkpoints; selected path changes before first
# worktree observation are legal, so restrict them to after initial stamps.
with tempfile.TemporaryDirectory(prefix='pebble-guarded-capture-fault-') as td:
 w=P(td);env=fixture.environment(w/'home',w/'temp')
 for seam in ('fresh-before-graph','fresh-after-graph','fresh-before-plan','fresh-after-plan','fresh-after-recapture'):
  cases=['pack-corrupt','pack-inode','index-pack-inode','catalog-inode','ref-inode','index-inode','head-inode','marker-inode','worktree-guard','writer-guard','new-ref','loose','journal','meta-rebind','objects-rebind','refs-rebind','marker-change','head-change','kill','contention']
  if seam in ('fresh-before-plan','fresh-after-plan','fresh-after-recapture'):cases+=['asset-edit','selected-mode','selected-parent']
  if seam=='fresh-after-graph':cases+=['pack-aba']
  for kind in cases:
   x=w/f'{seam}-{kind}';x.mkdir();repo,intent,want=prepared(x);p=pause(repo,intent,seam,env)
   try:
    assert not list(intent.iterdir());before=snap(repo)
    if kind=='kill':
     p.kill();p.communicate(timeout=15);assert snap(repo)==before and not list(intent.iterdir());guard_free(repo);run(cmd(repo,intent),repo,env);verify(repo,intent,want,env)
    elif kind=='contention':
     for leaf in ('worktree.guard','write.guard'):
      with (repo/'.pebble'/leaf).open('rb') as f:
       try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);raise AssertionError('guard not held')
       except BlockingIOError:pass
     o,e=p.communicate(b'x',timeout=120);assert p.returncode==0,(o,e);verify(repo,intent,want,env)
    else:
     mutation(repo,kind);mutated=snap(repo);o,e=p.communicate(b'x',timeout=120)
     assert p.returncode!=0 and b'OK ' not in o and snap(repo)==mutated and not list(intent.iterdir()),(seam,kind,p.returncode,o,e)
    rows.append((seam,kind));print('PASS',rows[-1],flush=True)
   finally:
    if p.poll() is None:p.kill();p.communicate()
   shutil.rmtree(x)
 # Actual after-enable and after-bundle kill: old no-op capability then fresh
 # retry or exact raw durable external resume. Installed-state retry unaltered.
 for seam in ('after-enable','after-transport','after-bundle'):
  x=w/seam;x.mkdir();repo,intent,want=prepared(x);p=pause(repo,intent,seam,env);before=snap(repo);present=(intent/'intent.bin').exists();assert present==(seam=='after-bundle');p.kill();p.communicate();assert snap(repo)==before;guard_free(repo)
  if present:run([candidate/'pebble-native-add','resume',repo,intent,'--fail=fresh-before-plan'],repo,env)
  else:run(cmd(repo,intent),repo,env)
  verify(repo,intent,want,env);rows.append(('kill',seam));print('PASS',rows[-1],flush=True);shutil.rmtree(x)
 # Exact root transient ABA: switch pathname to alternate invalid metadata while
 # original opened descriptors remain valid; restore path at second pause via
 # an independent LD_PRELOAD seam, handled separately in dedicated test below.
assert snap(source)==orig
(root/'verify-fault-results.json').write_text(json.dumps({'passed':len(rows),'cases':rows},indent=2)+'\n')
