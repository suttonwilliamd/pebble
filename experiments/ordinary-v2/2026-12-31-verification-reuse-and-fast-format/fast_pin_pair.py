"""Disposable experimental fast COMMIT versus current native helper and stock Git commit. Staging outside timing; policy differs. No production fixture."""
import argparse,hashlib,io,json,os,pathlib,shutil,subprocess,tarfile,tempfile,time,signal,platform
P=pathlib.Path;r=P(__file__).resolve().parent;t=r.parent/'pebble-toolchain-dec30';import sys;sys.path.insert(0,str(t/'add-audit'));import fixture,verify_raw_history as audit
p=argparse.ArgumentParser();p.add_argument('--case',choices=['default16','long1'],required=True);p.add_argument('--fast',type=P,required=True);p.add_argument('--prior-fast',type=P,required=True);p.add_argument('--fast-codec',type=P,required=True);p.add_argument('--pairs',type=int,default=3);p.add_argument('--report',type=P,required=True);a=p.parse_args();assert a.pairs>=4 and not a.report.exists()
rev=5 if a.case=='default16' else 20;seed=t/'add-audit'/('result-dec30-qualified' if rev==5 else 'result-long1-reader-verified')/'seed.bin';source=r/f'probe-{a.case}'/'staged';git_source=r.parent/'pebble-range-profile-dec30'/a.case/'git-source';base=r.parent/'pebble-add-next-dec30/actual-full-bundle/pebble-native-commit';oldcli=base.parent/'pebble-blood';git=shutil.which('git');marker=b'pebble-format 2\nrequires incremental-integrity-v1\nrequires staging-v1\n';oldmarker=(source/'.pebble/format').read_bytes();assert marker!=oldmarker
assert audit.verify(source,seed,rev,allow_partial=True,check_worktree=False)['staged_file_hash_checks']==66

def snapshot(repo):return {x.relative_to(repo).as_posix():fixture.digest(x) for x in repo.rglob('*') if x.is_file()}
def physical(repo):
 return {name:val for name,val in snapshot(repo).items() if name.startswith('.pebble/') and name not in ('.pebble/format','.pebble/worktree.guard','.pebble/write.guard')}
def worktree(repo):return {name:val for name,val in snapshot(repo).items() if not name.startswith(('.pebble/','.git/'))}
def run(cmd,repo,env,ok=True):
 q=subprocess.run(list(map(str,cmd)),cwd=repo,env=env,capture_output=True,timeout=240);assert (q.returncode==0)==ok,(cmd[:4],q.returncode,q.stdout[-300:],q.stderr[-500:]);return q

def timed(cmd,repo,env):
 with tempfile.TemporaryFile() as so,tempfile.TemporaryFile() as se:
  at=time.perf_counter_ns();q=subprocess.Popen(list(map(str,cmd)),cwd=repo,env=env,stdout=so,stderr=se,start_new_session=True)
  def timeout(*_):raise TimeoutError('fast commit timeout')
  old=signal.signal(signal.SIGALRM,timeout);signal.alarm(240)
  try:_,status,ru=os.wait4(q.pid,0)
  except TimeoutError:os.killpg(q.pid,signal.SIGKILL);os.wait4(q.pid,0);raise
  finally:signal.alarm(0);signal.signal(signal.SIGALRM,old)
  wall=(time.perf_counter_ns()-at)/1e9;q.returncode=os.waitstatus_to_exitcode(status);so.seek(0);se.seek(0);out=so.read();err=se.read();assert q.returncode==0,(cmd[:4],q.returncode,out[-300:],err[-500:]);return {'wall_s':wall,'cpu_s':ru.ru_utime+ru.ru_stime,'maxrss_kib':ru.ru_maxrss},out.decode()

def normalized_audit(repo,where,env):
 # Only a disposable audit COPY receives prior exact v2 marker so the unchanged external oracle can independently read identical wire objects/refs. The actual fast repo is audited with strict new-marker fsck first.
 run([a.fast_codec,'fsck',repo],repo,env);run([oldcli,'fsck',repo],repo,env,ok=False)
 copy=where/'audit-copy';shutil.copytree(repo,copy);(copy/'.pebble/format').write_bytes(oldmarker);v=audit.verify(copy,seed,rev,check_worktree=False);run([oldcli,'fsck',copy],copy,env);run([t/'go-verified-reader','fsck'],copy,env);shutil.rmtree(copy);return v

def git_history(repo,env):
 ids=run([git,'rev-list','--reverse','HEAD'],repo,env).stdout.decode().split();exp=fixture.expected_history(seed,rev);assert len(ids)==len(exp)
 static={name:fixture.sha(fixture.IGNORE_BYTES if name=='.pebbleignore' else fixture.source_bytes(int(name.split('file')[1].split('.')[0]))) for name in fixture.select_initial() if name not in ('assets/scene.bin','src/file000.py')}
 for commit,changed in zip(ids,exp):
  raw=run([git,'archive','--format=tar',commit],repo,env).stdout
  with tarfile.open(fileobj=io.BytesIO(raw),mode='r:') as f:assert {m.name:fixture.sha(f.extractfile(m).read()) for m in f.getmembers() if m.isfile()}=={**static,**changed}
 run([git,'fsck','--full','--no-dangling'],repo,env);return ids

frozen=snapshot(source);rows=[];reference=None;expected_work=worktree(source)
with tempfile.TemporaryDirectory(prefix='pebble-fast-commit-pair-') as td:
 w=P(td);env=fixture.environment(w/'home',w/'temp');env.pop('LD_PRELOAD',None);seconds=fixture.BLOOD_EPOCH+rev
 ge={**env,'GIT_AUTHOR_DATE':f'@{seconds} +0000','GIT_COMMITTER_DATE':f'@{seconds} +0000'}
 for pair in range(a.pairs):
  for lane in ('strict','prior-fast','fast','git')[pair%4:]+('strict','prior-fast','fast','git')[:pair%4]:
   where=w/f'{pair}-{lane}';where.mkdir();repo=where/'repo';shutil.copytree(git_source if lane=='git' else source,repo);intent=where/'intent';intent.mkdir(mode=0o700)
   if lane=='git':
    fixture.change(repo,rev,seed.stat().st_size);run([git,'add','--','assets/scene.bin','src/file000.py'],repo,ge)
    assert set(run([git,'ls-files','-z'],repo,ge).stdout.decode().strip('\0').split('\0'))==set(fixture.select_initial());assert all((repo/name).is_file() for name in fixture.select_initial())
    elapsed,out=timed([git,'commit','--quiet','-m',f'edit {rev}'],repo,ge);hist=git_history(repo,ge)
   else:
    assert snapshot(repo)==frozen
    if lane in ('fast','prior-fast'):(repo/'.pebble/format').write_bytes(marker);run([oldcli,'fsck',repo],repo,env,ok=False);run([a.fast_codec,'fsck',repo],repo,env)
    else:run([oldcli,'fsck',repo],repo,env)
    elapsed,out=timed([(a.fast if lane=='fast' else a.prior_fast) if lane in ('fast','prior-fast') else base,'fast-commit' if lane in ('fast','prior-fast') else 'commit',repo,intent,*fixture.identity(rev,f'edit {rev}')],repo,env)
    assert worktree(repo)==expected_work and (repo/'.pebble/format').read_bytes()==(marker if lane in ('fast','prior-fast') else oldmarker)
    if lane in ('fast','prior-fast'):v=normalized_audit(repo,where,env)
    else:v=audit.verify(repo,seed,rev,check_worktree=False);run([oldcli,'fsck',repo],repo,env);run([t/'go-verified-reader','fsck'],repo,env)
    assert v['historical_file_hash_checks']==(rev+1)*66 and v['index_neutral'];hist=v['native_commit_ids_newest_first'];proof=physical(repo)
    if reference is None:reference=proof
    else:assert proof==reference
    if lane in ('fast','prior-fast'):
     before=snapshot(repo);intent_before=snapshot(intent);run([a.fast if lane=='fast' else a.prior_fast,'fast-resume',repo,intent],repo,env);assert snapshot(repo)==before and snapshot(intent)==intent_before
   row={'pair':pair,'lane':lane,'commit':elapsed,'history':hist,'stdout':out};rows.append(row);print(row,flush=True)
   result={'case':a.case,'scope':'Actual native standalone COMMIT helper and stock Git, staging excluded. Fast policy intentionally defers unrelated old corruption; full strict audit after each operation outside timing. Synthetic staged fixtures only, no migration.','host':platform.platform(),'source_unchanged':snapshot(source)==frozen,'exact_native_physical_parity_excluding_version_marker_and_guards':reference,'rows':rows};assert result['source_unchanged'];a.report.write_text(json.dumps(result,indent=2)+'\n');shutil.rmtree(where)
print('PASS',len(rows),'verified paired actual commits')
