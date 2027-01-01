"""Actual v2 ADD/COMMIT two-branch and stale/replay gates; isolated test fixtures."""
import hashlib,json,os,pathlib as P,shutil,subprocess,sys,tempfile,select,signal
r=P.Path(__file__).resolve().parent;t=r.parent/'pebble-toolchain-dec30';sys.path.insert(0,str(t/'add-audit'));import fixture
source=t/'add-audit/result-long1-reader-verified/source';seed=source.parent/'seed.bin'
bundle=r/'multibranch-restored-integrated-bundle';base=r/'featurefinal-bundle'
marker=b'pebble-format 2\nrequires incremental-integrity-v2\nrequires staging-v1\n'
legacy=(source/'.pebble/format').read_bytes();v1=marker.replace(b'integrity-v2',b'integrity-v1')
rows=[]
def leaf(repo,name):return repo/'.pebble/refs'/(hashlib.sha256(name.encode()).hexdigest()+'.ref')
def ref(repo,name):return leaf(repo,name).read_bytes()
def setref(repo,name,wire):n=name.encode();leaf(repo,name).write_bytes(len(n).to_bytes(4,'big')+n+wire[-33:])
def snapshot(root):return {f.relative_to(root).as_posix():hashlib.sha256(f.read_bytes()).hexdigest() for f in root.rglob('*') if f.is_file()}
def capture(cmd,repo,env):return subprocess.run(list(map(str,cmd)),cwd=repo,env=env,capture_output=True,timeout=120)
def good(cmd,repo,env):
 q=capture(cmd,repo,env);assert q.returncode==0,(cmd,q.stdout,q.stderr);return q
def bad(cmd,repo,env,why):
 before=snapshot(repo);q=capture(cmd,repo,env);out=(q.stdout+q.stderr).decode(errors='replace');assert q.returncode!=0 and why in out,(cmd,why,out);assert snapshot(repo)==before,(why,'changed on refusal')
def report(case):rows.append(case);print(case,flush=True)
def audit(repo,env):
 good([bundle/'pv2-codec','fsck',repo],repo,env)
 with tempfile.TemporaryDirectory() as d:
  copy=P.Path(d)/'copy';shutil.copytree(repo,copy);(copy/'.pebble/format').write_bytes(legacy)
  good([t/'go-verified-reader','fsck'],copy,env)
def setup(w):
 repo=w/'repo';w.mkdir();shutil.copytree(source,repo);(repo/'.pebble/format').write_bytes(marker)
 main=ref(repo,'heads/main');setref(repo,'heads/feature',main)
 add=w/'add';add.mkdir(mode=0o700);commit=w/'commit';commit.mkdir(mode=0o700)
 return repo,add,commit
def addcmd(repo,intent,*more):return [bundle/'pebble-native-add','add',repo,intent,'--file','assets/scene.bin','--file','src/file000.py',*more]
def commitcmd(repo,intent,*more):return [bundle/'pebble-native-commit','commit',repo,intent,*fixture.identity(20,'edit multibranch'),*more]
def addresume(repo,intent):return [bundle/'pebble-native-add','resume',repo,intent]
def commitresume(repo,intent):return [bundle/'pebble-native-commit','resume',repo,intent]
def kill_at(cmd,repo,env,seam):
 q=subprocess.Popen(list(map(str,cmd)),cwd=repo,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
 try:
  ready,_,_=select.select([q.stdout],[],[],60);assert ready,(seam,q.poll())
  line=q.stdout.readline();assert line==f'PAUSED {seam}\n'.encode(),(line,q.poll(),q.stderr.read() if q.poll() is not None else None)
  os.killpg(q.pid,signal.SIGKILL);q.communicate(timeout=20)
 finally:
  if q.poll() is None:os.killpg(q.pid,signal.SIGKILL);q.communicate()
frozen=snapshot(source)
with tempfile.TemporaryDirectory(prefix='pb-multibranch-route-') as td:
 w=P.Path(td);env=fixture.environment(w/'home',w/'scratch');env.pop('LD_PRELOAD',None)
 # Feature selected by synthetic fixture HEAD, not a branch checkout implementation.
 for selected in ('main','feature'):
  repo,a,c=setup(w/f'normal-{selected}')
  head='heads/'+selected;other='heads/'+('feature' if selected=='main' else 'main')
  (repo/'.pebble/HEAD').write_text('ref: '+head+'\n')
  orig=ref(repo,head);unchanged=ref(repo,other);fixture.change(repo,20,seed.stat().st_size)
  good(addcmd(repo,a),repo,env);assert (a/'incremental-add-intent.bin').read_bytes().startswith(b'PBIADD2\0')
  assert ref(repo,head)==orig and ref(repo,other)==unchanged
  good(commitcmd(repo,c),repo,env);assert (c/'incremental-commit-intent.bin').read_bytes().startswith(b'PBICMT2\0')
  assert ref(repo,head)!=orig and ref(repo,other)==unchanged
  audit(repo,env)
  before=snapshot(repo);good(commitresume(repo,c),repo,env);assert snapshot(repo)==before
  # Unselected branch changes after successful commit must invalidate replay.
  setref(repo,other,ref(repo,head));bad(commitresume(repo,c),repo,env,'incremental-ref-intent-changed')
  report({'case':f'ordinary-{selected}','selected_ref_advanced':True,'other_preserved':True,'full_audit':True,'stale_completed_ref_refused':True})
  shutil.rmtree(repo.parent)
 for op in ('add','commit'):
  repo,a,c=setup(w/f'stale-{op}')
  fixture.change(repo,20,seed.stat().st_size)
  if op=='add':kill_at(addcmd(repo,a,'--pause=after-bundle'),repo,env,'after-bundle');resume=addresume(repo,a)
  else:
   good(addcmd(repo,a),repo,env);kill_at(commitcmd(repo,c,'--pause=after-bundle'),repo,env,'after-bundle');resume=commitresume(repo,c)
  intact=ref(repo,'heads/feature');leaf(repo,'heads/feature').unlink()
  bad(resume,repo,env,'incremental-ref-intent-changed');leaf(repo,'heads/feature').write_bytes(intact)
  setref(repo,'heads/extra',intact);bad(resume,repo,env,'incremental-ref-intent-changed');leaf(repo,'heads/extra').unlink()
  good(resume,repo,env);audit(repo,env)
  report({'case':f'resume-{op}','actual_kill':True,'unrelated_deletion_refused':True,'unrelated_addition_refused':True,'exact_restored_resumes':True})
  shutil.rmtree(repo.parent)
 # Check malformed branch target kind and case collision, and v1 refusal of v2 intent.
 repo,a,c=setup(w/'hostile')
 fixture.change(repo,20,seed.stat().st_size)
 setref(repo,'heads/Feature',ref(repo,'heads/feature'));bad(addcmd(repo,a),repo,env,'ref-collision');leaf(repo,'heads/Feature').unlink()
 kill_at(addcmd(repo,a,'--pause=after-bundle'),repo,env,'after-bundle')
 leaf(repo,'heads/feature').unlink();(repo/'.pebble/format').write_bytes(v1)
 bad(addresume(repo,a),repo,env,'incremental-sidecar-marker')
 report({'case':'hostile','case_collision_refused':True,'v2_in_v1_refused':True})
assert snapshot(source)==frozen
(r/'multibranch-restored-integrated-route-gate.json').write_text(json.dumps({'rows':rows,'source_unchanged':True,'scope':'synthetic, explicit successor marker, branch fixture setup only; no checkout/create implemented'},indent=2)+'\n')
print('PASS',len(rows),'actual multibranch workflow and hostile cases')
