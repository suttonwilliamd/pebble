"""Actual public marker-selected routes, explicit fast-init remains opt-in."""
from pathlib import Path
import hashlib,json,os,select,signal,subprocess,sys,tempfile
r=Path(__file__).resolve().parent;sys.path.insert(0,str(r.parent/'pebble-toolchain-dec30/add-audit'));import fixture,verify_raw_history_bootstrap as audit
p=r/'multibranch-restored-integrated-bundle/pebble-blood';out=r/'multibranch-restored-integrated-route-public-gate.json';assert p.is_file() and not out.exists()
fast=b"pebble-format 2\nrequires incremental-integrity-v1\nrequires staging-v1\n"
legacy=b"pebble-format 2\nrequires filesystem-v1\n"
rows=[]
def save(**v):
 rows.append(v);out.write_text(json.dumps({'rows':rows,'scope':'normal aliases on explicit new experimental format and legacy route; no real repo migration'},indent=2)+'\n');print(v,flush=True)
def run(repo,*args,ok=True):
 q=subprocess.run([str(p),*map(str,args)],cwd=repo,env=env,capture_output=True,timeout=120);assert (q.returncode==0)==ok,(args,q.returncode,q.stdout,q.stderr);return q
def intent(where,n):q=where/n;q.mkdir(mode=0o700);return q
def snap(repo):
 return {x.relative_to(repo).as_posix():hashlib.sha256(x.read_bytes()).hexdigest() for x in repo.rglob('*') if x.is_file()}
def pause(repo,cmd,seam):
 proc=subprocess.Popen([str(p),*map(str,cmd)],cwd=repo,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
 try:
  ready,_,_=select.select([proc.stdout],[],[],60);assert ready and proc.stdout.readline()==f'PAUSED {seam}\n'.encode()
  os.killpg(proc.pid,signal.SIGKILL);proc.communicate(timeout=10);assert proc.returncode<0
 except BaseException:
  if proc.poll() is None:os.killpg(proc.pid,signal.SIGKILL);proc.communicate()
  raise
def proof(repo):
 objects,_,_=audit.raw_objects(repo);return objects,(repo/'.pebble/index').read_bytes(),{x.name:x.read_bytes() for x in (repo/'.pebble/refs').iterdir()}
with tempfile.TemporaryDirectory(prefix='pebble-normal-route-') as td:
 w=Path(td);env=fixture.environment(w/'home',w/'tmp');reference=None
 for explicit in (True,False):
  where=w/f'fast-{explicit}';where.mkdir();repo=where/'repo';repo.mkdir();run(repo,'fast-init');assert (repo/'.pebble/format').read_bytes()==fast
  (repo/'src').mkdir();(repo/'src/a').write_text('alpha\n');(repo/'src/b').write_text('beta\n')
  ad=intent(where,'add');ci=intent(where,'commit');ad2=intent(where,'delete');ci2=intent(where,'commit2')
  add='fast-add' if explicit else 'add';commit='fast-commit' if explicit else 'commit';ra='fast-add-resume' if explicit else 'resume-add';rc='fast-resume' if explicit else 'resume-commit'
  assert run(repo,add,repo,ad,'--file','src/a','--file','src/b').stdout.startswith(b'OK incremental')
  assert (ad/'incremental-add-intent.bin').is_file() and not (ad/'intent.bin').exists()
  old=snap(repo);run(repo,ra,repo,ad);assert snap(repo)==old
  assert run(repo,commit,repo,ci,*fixture.identity(0,'initial')).stdout.startswith(b'OK incremental')
  assert (ci/'incremental-commit-intent.bin').is_file()
  old=snap(repo);run(repo,rc,repo,ci);assert snap(repo)==old
  (repo/'src/a').unlink();(repo/'src/b').write_text('changed beta\n')
  if explicit:run(repo,add,repo,ad2,'--file','src/b','--delete','src/a')
  else:
   pause(repo,[add,repo,ad2,'--file','src/b','--delete','src/a','--pause=after-bundle'],'after-bundle')
   run(repo,ra,repo,ad2)
  assert b'D  src/a' in run(repo,'status',repo).stdout
  if explicit:run(repo,commit,repo,ci2,*fixture.identity(1,'second'))
  else:
   pause(repo,[commit,repo,ci2,*fixture.identity(1,'second'),'--commit-pause=ref-visible'],'ref-visible')
   run(repo,rc,repo,ci2)
  run(repo,'fsck',repo);assert (repo/'.pebble/format').read_bytes()==fast and not (repo/'src/a').exists()
  state=proof(repo)
  if explicit:reference=state
  else:assert state==reference;save(fast_normal_exact_explicit_parity=True,add_and_commit_process_kill_recovery=True,actual_delete=True)
 # Legacy default init and ordinary commands remain on original marker.
 where=w/'legacy';where.mkdir();repo=where/'repo';repo.mkdir();run(repo,'init');assert (repo/'.pebble/format').read_bytes()==legacy
 (repo/'a').write_bytes(b'legacy');ad=intent(where,'add');ci=intent(where,'commit');assert run(repo,'add',repo,ad,'--file','a').stdout.startswith(b'OK staged');assert (ad/'intent.bin').is_file()
 old=snap(repo);run(repo,'resume-add',repo,ad);assert snap(repo)==old
 assert run(repo,'commit',repo,ci,*fixture.identity(0,'initial')).stdout.startswith(b'OK ')
 old=snap(repo);run(repo,'resume-commit',repo,ci);assert snap(repo)==old
 run(repo,'fsck',repo);assert b'incremental-integrity-v1' not in (repo/'.pebble/format').read_bytes();save(legacy_ordinary_route=True,legacy_resume=True,legacy_marker_retained=True)
 for label,marker in [('modified-fast',fast+b'unknown\n'),('unrecognized',b'pebble-format 99\n')]:
  where=w/label;where.mkdir();repo=where/'repo';repo.mkdir();run(repo,'fast-init');(repo/'.pebble/format').write_bytes(marker);(repo/'a').write_bytes(b'a');ad=intent(where,'add');before=snap(repo);run(repo,'add',repo,ad,'--file','a',ok=False);assert snap(repo)==before and not list(ad.iterdir());save(malformed_marker=label,no_mutation=True)
print('PASS',len(rows),'public marker-selector gates')
