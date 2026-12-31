"""Actual previously initialized packed synthetic ADD+COMMIT versus strict native and stock Git.
Every recorded result is followed by independently verified staged and historical byte checks.
No production migration. New marker on disposable fixture copy only."""
import argparse,hashlib,io,json,os,pathlib,shutil,subprocess,tarfile,tempfile,time,signal,platform,sys
P=pathlib.Path;r=P(__file__).resolve().parent;t=r.parent/'pebble-toolchain-dec30';sys.path.insert(0,str(t/'add-audit'));import fixture,verify_raw_history as audit
p=argparse.ArgumentParser();p.add_argument('--case',choices=['default16','long1'],required=True);p.add_argument('--fast-add',type=P,required=True);p.add_argument('--prior-add',type=P,required=True);p.add_argument('--fast-commit',type=P,required=True);p.add_argument('--prior-commit',type=P,required=True);p.add_argument('--fast-codec',type=P,required=True);p.add_argument('--pairs',type=int,default=3);p.add_argument('--report',type=P,required=True);a=p.parse_args();assert a.pairs>=5 and not a.report.exists()
rev=5 if a.case=='default16' else 20;src=t/'add-audit'/('result-dec30-qualified' if rev==5 else 'result-long1-reader-verified');seed=src/'seed.bin';source=src/'source';git_source=r.parent/'pebble-range-profile-dec30'/a.case/'git-source';base=r/'verify-actual-full-bundle';cli=base/'pebble-blood';git=shutil.which('git');go=t/'go-verified-reader';go_source=r.parent/'pebble-range-profile-dec30'/('triple16' if rev==5 else 'triple1long')/'go-source';marker=b'pebble-format 2\nrequires incremental-integrity-v1\nrequires staging-v1\n';oldmarker=(source/'.pebble/format').read_bytes();sel=['assets/scene.bin','src/file000.py'];assert marker!=oldmarker
def snapshot(repo):return {x.relative_to(repo).as_posix():fixture.digest(x) for x in repo.rglob('*') if x.is_file()}
def worktree(repo):return {n:v for n,v in snapshot(repo).items() if not n.startswith(('.pebble/','.git/'))}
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
def exact_audit(repo,where,env,staged,fast):
 check=a.fast_codec if fast else cli
 run([check,'fsck',repo],repo,env)
 if fast:
  run([cli,'fsck',repo],repo,env,ok=False)
  copy=where/'audit-copy';shutil.copytree(repo,copy);(copy/'.pebble/format').write_bytes(oldmarker)
 else:copy=repo
 v=audit.verify(copy,seed,rev,allow_partial=staged,check_worktree=False);run([cli,'fsck',copy],copy,env);run([t/'go-verified-reader','fsck'],copy,env)
 objects,_,_=audit.raw_objects(copy);typed={k.hex():hashlib.sha256(raw).hexdigest() for k,raw in objects.items()}
 if fast:shutil.rmtree(copy)
 assert v['historical_file_hash_checks']==(rev if staged else rev+1)*66
 if staged:assert v['staged_file_hash_checks']==66
 else:assert v['index_neutral']
 return v,typed
def git_history(repo,env):
 ids=run([git,'rev-list','--reverse','HEAD'],repo,env).stdout.decode().split();exp=fixture.expected_history(seed,rev);assert len(ids)==len(exp)
 static={name:fixture.sha(fixture.IGNORE_BYTES if name=='.pebbleignore' else fixture.source_bytes(int(name.split('file')[1].split('.')[0]))) for name in fixture.select_initial() if name not in sel}
 for commit,changed in zip(ids,exp):
  raw=run([git,'archive','--format=tar',commit],repo,env).stdout
  with tarfile.open(fileobj=io.BytesIO(raw),mode='r:') as f:assert {m.name:fixture.sha(f.extractfile(m).read()) for m in f.getmembers() if m.isfile()}=={**static,**changed}
 run([git,'fsck','--full','--no-dangling'],repo,env);return ids
frozen=snapshot(source);rows=[];reference=None
with tempfile.TemporaryDirectory(prefix='pebble-fast-add-commit-pair-') as td:
 w=P(td);env=fixture.environment(w/'home',w/'temp');env.pop('LD_PRELOAD',None);seconds=fixture.BLOOD_EPOCH+rev
 ge={**env,'GIT_AUTHOR_DATE':f'@{seconds} +0000','GIT_COMMITTER_DATE':f'@{seconds} +0000'}
 for pair in range(a.pairs):
  for lane in ('strict','prior-fast','fast','go','git')[pair%5:]+('strict','prior-fast','fast','go','git')[:pair%5]:
   where=w/f'{pair}-{lane}';where.mkdir();repo=where/'repo';shutil.copytree(git_source if lane=='git' else go_source if lane=='go' else source,repo)
   if lane not in ('git','go'):assert snapshot(repo)==frozen
   fixture.change(repo,rev,seed.stat().st_size);(repo/'src/file001.py').write_bytes(b'dirty unselected fixture\n');(repo/'ignored.log').write_text('ignored fixture\n');expected_work=worktree(repo)
   if lane=='git':
    ta,oa=timed([git,'add','--',*sel],repo,ge)
    expected=fixture.expected_history(seed,rev)[-1]
    static={name:fixture.sha(fixture.IGNORE_BYTES if name=='.pebbleignore' else fixture.source_bytes(int(name.split('file')[1].split('.')[0]))) for name in fixture.select_initial() if name not in sel}
    files=run([git,'ls-files','-z'],repo,ge).stdout.decode().strip('\0').split('\0')
    assert {name:fixture.sha(run([git,'show',':'+name],repo,ge).stdout) for name in files}=={**static,**expected}
    tc,oc=timed([git,'commit','--quiet','-m',f'edit {rev}'],repo,ge);hist=git_history(repo,ge)
   elif lane=='go':
    ta,oa=timed([go,'add','--',*sel],repo,env)
    stage=audit.verify(repo,seed,rev,allow_partial=True,check_worktree=False,representation='loose');assert stage['staged_file_hash_checks']==66 and stage['historical_file_hash_checks']==rev*66;run([go,'fsck'],repo,env)
    tc,oc=timed([go,'commit','-m',f'edit {rev}'],repo,env);final=audit.verify(repo,seed,rev,check_worktree=False,representation='loose');assert final['historical_file_hash_checks']==(rev+1)*66;run([go,'fsck'],repo,env);hist=final['native_commit_ids_newest_first']
   else:
    fast=lane in ('fast','prior-fast');add_bin=a.fast_add if lane=='fast' else a.prior_add;ad=where/'add-intent';ad.mkdir(mode=0o700);ci=where/'commit-intent';ci.mkdir(mode=0o700)
    if fast:(repo/'.pebble/format').write_bytes(marker)
    run([a.fast_codec if fast else cli,'fsck',repo],repo,env)
    ta,oa=timed([add_bin if fast else cli,'fast-add' if fast else 'add',repo,ad,*[v for f in sel for v in ('--file',f)]],repo,env)
    stage,stage_objects=exact_audit(repo,where,env,True,fast)
    if fast:
     snap=snapshot(repo);intent_snap=snapshot(ad);run([add_bin,'fast-add-resume',repo,ad],repo,env);assert snapshot(repo)==snap and snapshot(ad)==intent_snap
    tc,oc=timed([(a.fast_commit if lane=='fast' else a.prior_commit) if fast else cli,'fast-commit' if fast else 'commit',repo,ci,*fixture.identity(rev,f'edit {rev}')],repo,env)
    final,final_objects=exact_audit(repo,where,env,False,fast);hist=final['native_commit_ids_newest_first']
    proof={'stage':stage_objects,'final':final_objects,'history':hist}
    if reference is None:reference=proof
    else:assert proof==reference
    if fast:
     snap=snapshot(repo);intent_snap=snapshot(ci);run([(a.fast_commit if lane=='fast' else a.prior_commit),'fast-resume',repo,ci],repo,env);assert snapshot(repo)==snap and snapshot(ci)==intent_snap
   assert worktree(repo)==expected_work
   row={'pair':pair,'lane':lane,'add':ta,'commit':tc,'combined_wall_s':ta['wall_s']+tc['wall_s'],'history':hist,'add_stdout':oa,'commit_stdout':oc};rows.append(row);print({k:v for k,v in row.items() if k!='history'},flush=True)
   result={'case':a.case,'scope':'Five-lane actual ADD and COMMIT; Go verified operation-local reader uses own loose default layout and clock identities, stock Git; strict and fast native packed identical typed history, comparable logical bytes but storage/durability/check timing differ. Independent audits outside timing; synthetic fixtures only.','host':platform.platform(),'source_unchanged':snapshot(source)==frozen,'typed_wire_parity':reference,'rows':rows};assert result['source_unchanged'];a.report.write_text(json.dumps(result,indent=2)+'\n');shutil.rmtree(where)
print('PASS',len(rows),'verified end-to-end trials')
