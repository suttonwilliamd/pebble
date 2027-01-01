"""Actual new-path proof and index/no-publication parity on >=32 selections."""
from pathlib import Path
import tempfile,subprocess,os,hashlib,json,shutil
r=Path(__file__).resolve().parent
bundles={'base':r/'dir-batch-bounded-bundle','candidate':r/'expansion-scoped-bundle'}
report=r/'expansion-scoped-hostile-gate.json';assert not report.exists()
rows=[]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def snap(repo):return {p.relative_to(repo).as_posix():sha(p) for p in (repo/'.pebble').rglob('*') if p.is_file()}
def run(argv,repo,env,ok=None):
 q=subprocess.run(list(map(str,argv)),cwd=repo,env=env,capture_output=True,timeout=120)
 if ok is not None:assert (q.returncode==0)==ok,(argv[:5],q.returncode,q.stdout[-1000:],q.stderr[-1000:])
 return q
def stage(b,repo,intent,paths):return [b/'pebble-native-add','fast-add',repo,intent,*[x for n in paths for x in ('--file',n)]]
def file(repo,path,data):p=repo/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
def fixture(p,b,env):
 repo=p/'repo';repo.mkdir()
 paths=[f'src/f{i:03}.py' for i in range(128)]+['anchor/child.py','oldleaf','CaseDir/Leaf']
 for i,f in enumerate(paths):file(repo,f,f'initial {i}\n'.encode())
 run([b/'pebble-repo','fast-init-branches'],repo,env,True)
 d=p/'init-add';d.mkdir(mode=0o700);run(stage(b,repo,d,paths),repo,env,True)
 commit=p/'init-commit';commit.mkdir(mode=0o700)
 import sys
 t=r.parent/'pebble-toolchain-dec30';sys.path.insert(0,str(t/'add-audit'));import fixture as fx
 run([b/'pebble-native-commit','fast-commit',repo,commit,*fx.identity(0,'initial')],repo,env,True)
 run([b/'pv2-codec','fsck',repo],repo,env,True)
 d=p/'new-add';d.mkdir(mode=0o700)
 return repo,d
def record(row):
 rows.append(row);print(row,flush=True);report.write_text(json.dumps({'rows':rows},indent=2)+'\n')
with tempfile.TemporaryDirectory(prefix='pebble-expansion-hostile-') as td:
 w=Path(td);home=w/'home';home.mkdir();env={**os.environ,'HOME':str(home),'XDG_CONFIG_HOME':str(home)}
 for case,target in [('ancestor','anchor'),('descendant','oldleaf/child.py'),('case-alias','casedir/leaf'),('valid-prefix','oldleaf-other.py'),('valid-sibling','CaseDir/LeafOther')]:
  observed={}
  for lane,b in bundles.items():
   p=w/f'{case}-{lane}';p.mkdir();repo,d=fixture(p,b,env)
   if case=='ancestor':shutil.rmtree(repo/'anchor')
   if case=='descendant':(repo/'oldleaf').unlink()
   files=[f'src/new{i:03}.py' for i in range(32)]+[target]
   for i,f in enumerate(files):file(repo,f,f'new {i}\n'.encode())
   before=snap(repo);q=run(stage(b,repo,d,files),repo,env)
   expect=case.startswith('valid')
   assert (q.returncode==0)==expect,(case,lane,q.returncode,q.stderr[-1000:])
   if not expect:assert snap(repo)==before,(case,lane,'published on refusal')
   else:run([b/'pv2-codec','fsck',repo],repo,env,True)
   observed[lane]={'returncode':q.returncode,'error':q.stderr.decode(errors='replace')[-300:],'state':snap(repo)}
  assert observed['base']['state']==observed['candidate']['state'],(case,'native raw parity')
  record({'case':case,'base':observed['base']['returncode'],'candidate':observed['candidate']['returncode'],'index_and_raw_parity':True,'base_error':observed['base']['error'],'candidate_error':observed['candidate']['error']})
print('PASS',len(rows),'actual expansion path conflict groups')
