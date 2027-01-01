"""Actual native alias and live rename differential with >=128 selections."""
from pathlib import Path
import tempfile,subprocess,os,hashlib,select,json,signal,shutil
r=Path(__file__).resolve().parent
bundles={'base':r/'dir-batch-bounded-bundle','candidate':r/'capture-parent-scoped-bundle'}
report=r/'capture-parent-scoped-hostile-gate.json';assert not report.exists()
rows=[]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def snap(repo):return {p.relative_to(repo).as_posix():(p.is_symlink(),sha(p)) for p in (repo/'.pebble').rglob('*') if p.is_file()}
def run(argv,repo,env,ok=None):
 q=subprocess.run(list(map(str,argv)),cwd=repo,env=env,capture_output=True,timeout=120)
 if ok is not None:assert (q.returncode==0)==ok,(argv[:5],q.returncode,q.stdout[-1000:],q.stderr[-1000:])
 return q
def stage(b,repo,intent,paths,*extra):return [b/'pebble-native-add','fast-add',repo,intent,*[x for n in paths for x in ('--file',n)],*extra]
paths=[f'src/f{i:03}.py' for i in range(128)]+['src/k000.py']
def fixture(p,b,env):
 repo=p/'repo';repo.mkdir();(repo/'src').mkdir()
 for i,f in enumerate(paths):(repo/f).write_bytes(f'file {i}\n'.encode())
 run([b/'pebble-repo','fast-init-branches'],repo,env,True)
 d=p/'intent';d.mkdir(mode=0o700)
 return repo,d
def record(row): rows.append(row);print(row,flush=True);report.write_text(json.dumps({'rows':rows},indent=2)+'\n')
with tempfile.TemporaryDirectory(prefix='pebble-directory-hostile-') as td:
 w=Path(td);home=w/'home';home.mkdir();env={**os.environ,'HOME':str(home),'XDG_CONFIG_HOME':str(home)}
 for case,name in [('ascii-alias','src/F000.py'),('unicode-fold-alias','src/K000.py'),('nonascii-other','src/é-unselected.py')]:
  observed={}
  for lane,b in bundles.items():
   p=w/f'{case}-{lane}';p.mkdir();repo,d=fixture(p,b,env);(repo/name).write_bytes(b'unselected')
   before=snap(repo);q=run(stage(b,repo,d,paths),repo,env);observed[lane]=(q.returncode,q.stderr.decode(errors='replace')[-300:])
   if q.returncode:assert snap(repo)==before,(case,lane,'published on refusal')
   else:run([b/'pv2-codec','fsck',repo],repo,env,True)
  assert (observed['base'][0]==0)==(observed['candidate'][0]==0),(case,observed)
  assert (observed['candidate'][0]==0)==(case=='nonascii-other'),(case,observed)
  record({'case':case,'equivalent':True,'base':observed['base'],'candidate':observed['candidate']})
 for lane,b in bundles.items():
  p=w/f'live-alias-{lane}';p.mkdir();repo,d=fixture(p,b,env);before=snap(repo)
  q=subprocess.Popen(list(map(str,stage(b,repo,d,paths,'--pause=after-transport'))),cwd=repo,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
  try:
   ready,_,_=select.select([q.stdout],[],[],60);assert ready,(lane,'no pause',q.poll())
   line=q.stdout.readline();assert line==b'PAUSED after-transport\n',(lane,line,q.poll())
   (repo/'src/F000.py').write_bytes(b'new alias')
   stdout,err=q.communicate(b'\n',timeout=120)
   assert q.returncode!=0,(lane,stdout,err)
   # Failure must not publish index/ref. An exact durable external intent/pack
   # can exist if the guarded operation reached replay; audit remains valid.
   after=snap(repo)
   assert before['.pebble/index']==after['.pebble/index'] and before['.pebble/HEAD']==after['.pebble/HEAD']
   run([b/'pv2-codec','fsck',repo],repo,env,True)
   record({'case':'live-alias-after-transport','lane':lane,'actual_pause':True,'refused':True,'index_unchanged':True})
  finally:
   if q.poll() is None:os.killpg(q.pid,signal.SIGKILL);q.communicate()
 # Actual deterministic group-internal stamp seam; interposer only pauses a
 # disposable fixture after the first actual f064.py content open.
 for case in ('parent-replacement','parent-ABA','leaf-replacement'):
  lane='candidate';b=bundles[lane];p=w/f'{case}-{lane}';p.mkdir();repo,d=fixture(p,b,env);before=snap(repo)
  pe={**env,'LD_PRELOAD':str(r/'capture_parent_pause.so')}
  q=subprocess.Popen(list(map(str,stage(b,repo,d,paths))),cwd=repo,env=pe,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
  try:
   ready,_,_=select.select([q.stdout],[],[],60);assert ready,(case,'no observed seam',q.poll())
   line=q.stdout.readline();assert line==b'CAPTURE_PAUSE f064.py\n',(case,line,q.poll())
   if case=='parent-replacement':
    (repo/'src').rename(repo/'oldsrc');shutil.copytree(repo/'oldsrc',repo/'src')
   elif case=='parent-ABA':
    (repo/'src').rename(repo/'oldsrc');(repo/'oldsrc').rename(repo/'src')
   else:
    target=repo/'src/f000.py';tmp=repo/'src/temp';tmp.write_bytes(target.read_bytes());tmp.replace(target)
   out,err=q.communicate(b'\n',timeout=120)
   assert q.returncode!=0,(case,out,err)
   after=snap(repo);assert before['.pebble/index']==after['.pebble/index'] and before['.pebble/HEAD']==after['.pebble/HEAD']
   run([b/'pv2-codec','fsck',repo],repo,env,True)
   record({'case':case,'lane':lane,'actual_capture_pause':True,'refused':True,'index_unchanged':True,'error':err.decode(errors='replace')[-300:]})
  finally:
   if q.poll() is None:os.killpg(q.pid,signal.SIGKILL);q.communicate()
print('PASS',len(rows),'actual directory hostile groups')
