"""Actual fresh repository first workflow, matched synthetic fixture; explicit fast format only."""
import argparse,hashlib,io,json,os,pathlib,shutil,subprocess,tarfile,tempfile,time,signal,platform,sys
P=pathlib.Path;r=P(__file__).resolve().parent;t=r.parent/'pebble-toolchain-dec30';sys.path.insert(0,str(t/'add-audit'));import fixture,verify_raw_history_bootstrap as audit
ap=argparse.ArgumentParser();ap.add_argument('--case',choices=['default16','small1'],required=True);ap.add_argument('--report',type=P,required=True);a=ap.parse_args();assert not a.report.exists()
seed=t/'add-audit'/('result-dec30-qualified' if a.case=='default16' else 'result-long1-reader-verified')/'seed.bin'
strict=r/'verify-actual-full-bundle/pebble-blood';fast=r/'recapture-plan-bundle/pebble-blood';prior=r/'route-bundle/pebble-blood';go=t/'go-verified-reader';git=shutil.which('git');selection=fixture.select_initial()
oldmarker=b'pebble-format 2\nrequires filesystem-v1\nrequires staging-v1\n'
newmarker=b'pebble-format 2\nrequires incremental-integrity-v1\nrequires staging-v1\n'
def run(cmd,repo,env,ok=True):
 q=subprocess.run(list(map(str,cmd)),cwd=repo,env=env,capture_output=True,timeout=240);assert (q.returncode==0)==ok,(cmd[:5],q.returncode,q.stdout[-400:],q.stderr[-500:]);return q
def timed(cmd,repo,env):
 with tempfile.TemporaryFile() as so,tempfile.TemporaryFile() as se:
  at=time.perf_counter_ns();q=subprocess.Popen(list(map(str,cmd)),cwd=repo,env=env,stdout=so,stderr=se,start_new_session=True)
  def timeout(*_):raise TimeoutError('fast add/commit timeout')
  old=signal.signal(signal.SIGALRM,timeout);signal.alarm(240)
  try:_,status,ru=os.wait4(q.pid,0)
  except TimeoutError:os.killpg(q.pid,signal.SIGKILL);os.wait4(q.pid,0);raise
  finally:signal.alarm(0);signal.signal(signal.SIGALRM,old)
  wall=(time.perf_counter_ns()-at)/1e9;q.returncode=os.waitstatus_to_exitcode(status);so.seek(0);se.seek(0);out=so.read();err=se.read();assert q.returncode==0,(cmd[:5],q.returncode,out[-300:],err[-500:]);return {'wall_s':wall,'cpu_s':ru.ru_utime+ru.ru_stime,'maxrss_kib':ru.ru_maxrss},out.decode()

def control(repo,where,env,lane,staged):
 cli=fast if lane=='fast' else prior if lane=='prior-fast' else strict if lane=='strict' else go
 run([cli,'fsck',repo] if lane!='go' else [cli,'fsck'],repo,env)
 if lane in ('fast','prior-fast'):
  assert (repo/'.pebble/format').read_bytes()==newmarker
  copy=where/'audit-copy';shutil.copytree(repo,copy);(copy/'.pebble/format').write_bytes(oldmarker)
 else:copy=repo
 v=audit.verify(copy,seed,0,allow_partial=staged,check_worktree=not staged,representation='loose' if lane=='go' else 'packed')
 assert v['staged_file_hash_checks']==(66 if staged else 0) and v['historical_file_hash_checks']==(0 if staged else 66)
 if lane!='go':
  objects,_,_=audit.raw_objects(copy);typed={k.hex():hashlib.sha256(raw).hexdigest() for k,raw in objects.items()}
  run([strict,'fsck',copy],copy,env);run([go,'fsck'],copy,env)
 else:typed=None
 if lane in ('fast','prior-fast'):shutil.rmtree(copy)
 return v,typed
rows=[];baseline={};frozen=fixture.digest(seed)
with tempfile.TemporaryDirectory(prefix='pebble-bootstrap-timing-') as td:
 w=P(td);env=fixture.environment(w/'home',w/'temp');env.pop('LD_PRELOAD',None);seconds=fixture.BLOOD_EPOCH
 ge={**env,'GIT_AUTHOR_DATE':f'@{seconds} +0000','GIT_COMMITTER_DATE':f'@{seconds} +0000'}
 for pair in range(5):
  lanes=('strict','prior-fast','fast','go','git')
  for lane in lanes[pair:]+lanes[:pair]:
   where=w/f'{pair}-{lane}';where.mkdir();repo=where/'repo';fixture.prepare_tree(repo,seed)
   expected={f:fixture.digest(repo/f) for f in selection}
   if lane=='git':
    ti,_=timed([git,'init','--initial-branch=main'],repo,ge)
    ta,_=timed([git,'add','--',*selection],repo,ge)
    files=run([git,'ls-files','-z'],repo,ge).stdout.decode().strip('\0').split('\0')
    assert {name:fixture.sha(run([git,'show',':'+name],repo,ge).stdout) for name in files}==expected
    tc,_=timed([git,'commit','--quiet','-m','initial'],repo,ge)
    ids=run([git,'rev-list','HEAD'],repo,ge).stdout.decode().split();assert len(ids)==1
    raw=run([git,'archive','--format=tar','HEAD'],repo,ge).stdout
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:') as f:assert {m.name:fixture.sha(f.extractfile(m).read()) for m in f.getmembers() if m.isfile()}==expected
    run([git,'fsck','--full','--no-dangling'],repo,ge)
   elif lane=='go':
    ti,_=timed([go,'init'],repo,env);ta,_=timed([go,'add','--',*selection],repo,env);control(repo,where,env,lane,True)
    tc,_=timed([go,'commit','-m','initial'],repo,env);control(repo,where,env,lane,False)
   else:
    cli=fast if lane=='fast' else prior if lane=='prior-fast' else strict
    ti,_=timed([cli,'fast-init' if lane in ('fast','prior-fast') else 'init'],repo,env)
    ad=where/'add-intent';ad.mkdir(mode=0o700);ci=where/'commit-intent';ci.mkdir(mode=0o700)
    ta,_=timed([cli,'add',repo,ad,*[q for f in selection for q in ('--file',f)]],repo,env)
    v,stage=control(repo,where,env,lane,True)
    tc,_=timed([cli,'commit',repo,ci,*fixture.identity(0,'initial')],repo,env)
    v,final=control(repo,where,env,lane,False)
    proof={'stage':stage,'final':final,'history':v['native_commit_ids_newest_first']}
    if not baseline:baseline=proof
    else:assert proof==baseline
   assert {f:fixture.digest(repo/f) for f in selection}==expected
   row={'pair':pair,'lane':lane,'init':ti,'add':ta,'commit':tc,'combined_wall_s':ta['wall_s']+tc['wall_s'],'full_wall_s':ti['wall_s']+ta['wall_s']+tc['wall_s']}
   rows.append(row);assert fixture.digest(seed)==frozen
   print(row,flush=True);a.report.write_text(json.dumps({'case':a.case,'rows':rows,'scope':'Five balanced cohorts; fresh fixture each trial, explicit selected files, strict Blood development verification reuse; explicit experimental fast init, prior exact marker-selected fast route and recapture-plan fast route; stock Git and optimized Go own loose default; native strict/fast exact typed history. Required external intent directory creation, audits and fixture setup excluded from timing.','source_unchanged':True},indent=2)+'\n');shutil.rmtree(where)
print('PASS',len(rows),'fresh workflows')
