"""Compare explicit metadata-only status plus existing external stat hints. Not equal payload audits or cache trust."""
import argparse,hashlib,json,os,pathlib,random,shutil,signal,subprocess,tempfile,time,sys,platform
P=pathlib.Path
p=argparse.ArgumentParser();p.add_argument('--mib',type=int,choices=[1,16],required=True);p.add_argument('--pairs',type=int,default=5);p.add_argument('--report',type=P,required=True);p.add_argument('--base',type=P,required=True);p.add_argument('--candidate',type=P,required=True);p.add_argument('--audit-dir',type=P,required=True);p.add_argument('--go-reader',type=P,required=True);p.add_argument('--bootstrap-audit-dir',type=P,required=True)
a=p.parse_args();assert a.pairs>=5 and not a.report.exists();base=a.base.resolve();candidate=a.candidate.resolve();go=a.go_reader.resolve();git=shutil.which('git')
sys.path.insert(0,str(a.audit_dir.resolve()));sys.path.insert(0,str(a.bootstrap_audit_dir.resolve()));import fixture,verify_raw_history_bootstrap as audit
size=a.mib<<20
def run(argv,repo,env,ok=True):
 q=subprocess.run(list(map(str,argv)),cwd=repo,env=env,capture_output=True,timeout=180);assert (q.returncode==0)==ok,(argv,q.returncode,q.stderr[-500:]);return q
def timed(argv,repo,env):
 with tempfile.TemporaryFile() as out,tempfile.TemporaryFile() as err:
  at=time.perf_counter_ns();q=subprocess.Popen(list(map(str,argv)),cwd=repo,env=env,stdout=out,stderr=err,start_new_session=True)
  def timeout(*_):raise TimeoutError('status')
  old=signal.signal(signal.SIGALRM,timeout);signal.alarm(180)
  try:_,status,ru=os.wait4(q.pid,0)
  except TimeoutError:os.killpg(q.pid,signal.SIGKILL);os.wait4(q.pid,0);raise
  finally:signal.alarm(0);signal.signal(signal.SIGALRM,old)
  wall=(time.perf_counter_ns()-at)/1e9;q.returncode=os.waitstatus_to_exitcode(status);out.seek(0);err.seek(0);o=out.read();e=err.read();assert q.returncode==0,(argv,e)
  return {'wall_s':wall,'cpu_s':ru.ru_utime+ru.ru_stime,'maxrss_kib':ru.ru_maxrss},o,e
def snap(repo,meta=True):
 return {x.relative_to(repo).as_posix():fixture.digest(x) for x in repo.rglob('*') if x.is_file() and (meta or not x.relative_to(repo).as_posix().startswith(('.git/','.pebble/')))}
def entries(o):return sorted(x for x in o.decode().splitlines() if len(x)>3 and x[2]==' ' and all(c in ' MADRCU?!' for c in x[:2]))
def intent(where,n):d=where/n;d.mkdir(mode=0o700);return d
def add(repo,where,r,files,env):run([base,'add',repo,intent(where,f'add{r}'),*[v for f in files for v in ('--file',f)]],repo,env)
def commit(repo,where,r,env):run([base,'commit',repo,intent(where,f'commit{r}'),*fixture.identity(r,'initial' if r==0 else f'edit {r}')],repo,env)
def genv(env,r):
 date=f'@{fixture.BLOOD_EPOCH+r} +0000';return {**env,'GIT_AUTHOR_DATE':date,'GIT_COMMITTER_DATE':date}
def ga(repo,env,files):run([git,'add','--',*files],repo,env)
def gc(repo,env,r):run([git,'commit','--quiet','-m','initial' if r==0 else f'edit {r}'],repo,genv(env,r))
def actual_audit(repo,seed,staged,env):
 run([base,'fsck',repo],repo,env);cp=repo.parent/'audit-copy';shutil.copytree(repo,cp)
 try:
  (cp/'.pebble/format').write_bytes(b'pebble-format 2\nrequires filesystem-v1\nrequires staging-v1\n')
  v=audit.verify(cp,seed,1 if staged else 0,allow_partial=staged,check_worktree=False);assert v['historical_file_hash_checks']==66 and v['staged_file_hash_checks']==(66 if staged else 0)
  run([go,'fsck'],cp,env)
 finally:shutil.rmtree(cp)
rows=[];result={'policy':'Explicit status summary lab does not audit staged child payload graphs; normal status unchanged; optional external stat hints trust ordinary Linux per-file identity/timestamps; healthy worktree equivalence only','mib':a.mib,'rows':rows,'platform':platform.platform()}
with tempfile.TemporaryDirectory(prefix='pebble-summary-race-') as td:
 w=P(td);env=fixture.environment(w/'home',w/'tmp');seed=w/'seed';seed.write_bytes(random.Random(fixture.SEED).randbytes(size));files=fixture.select_initial();sources={};frozen={}
 for lane in ('base','git'):
  d=w/f'setup-{lane}';d.mkdir();repo=d/'repo';fixture.prepare_tree(repo,seed)
  if lane=='git':run([git,'init','--quiet','--initial-branch=main'],repo,env);ga(repo,env,files);gc(repo,env,0);run([git,'fsck','--full','--no-dangling'],repo,env)
  else:run([base,'fast-init-branches'],repo,env);add(repo,d,0,files,env);commit(repo,d,0,env);actual_audit(repo,seed,False,env)
  sources[lane,'clean']=repo;frozen[lane,'clean']=snap(repo)
  sp=d/'staged';shutil.copytree(repo,sp);fixture.change(sp,1,size)
  selected=['assets/scene.bin','src/file000.py']
  if lane=='git':ga(sp,env,selected)
  else:add(sp,d,1,selected,env);actual_audit(sp,seed,True,env)
  (sp/'src/file000.py').write_bytes(b'later selected edit\n');(sp/'src/file001.py').write_bytes(b'unrelated dirty\n');(sp/'src/file002.py').unlink();(sp/'src/new.txt').write_bytes(b'untracked\n');(sp/'ignored.log').write_bytes(b'ignored\n')
  sources[lane,'mixed']=sp;frozen[lane,'mixed']=snap(sp)
 lanes=('base','normal-cache','summary','summary-cache','git')
 expected={'clean':[],'mixed':sorted(['M  assets/scene.bin','MM src/file000.py',' M src/file001.py',' D src/file002.py','?? src/new.txt'])}
 for kind in ('clean','mixed'):
  for pair in range(a.pairs):
   native=None
   for lane in lanes[pair%5:]+lanes[:pair%5]:
    d=w/f'{kind}-{pair}-{lane}';d.mkdir();repo=d/'repo';shutil.copytree(sources['git' if lane=='git' else 'base',kind],repo)
    cli=base if lane in ('base','normal-cache') else candidate
    verb='status' if lane in ('base','normal-cache') else 'fast-status-summary-lab' if lane=='summary' else 'fast-status-summary-cache-lab'
    cmd=[git,'status','--porcelain=v1','--untracked-files=all'] if lane=='git' else [cli,verb,repo]
    cache_rows=None
    if lane in ('normal-cache','summary-cache'):
     # Fresh copy ctime falls inside normal racy window, wait outside timing.
     time.sleep(2.2);cache=d/'external-cache.bin'
     q=run([cli,verb,repo,'--export-cache-v1'],repo,env);assert q.stdout[:8]==b'PBSTATC1' and hashlib.sha256(q.stdout[:-32]).digest()==q.stdout[-32:]
     cache_rows=int.from_bytes(q.stdout[48:52],'big');assert cache_rows>0
     cache.write_bytes(q.stdout);cache.chmod(0o600)
     cmd += ['--cache-v1',cache]
    # Git doesn't read .pebbleignore; apply the same ignore policy externally.
    if lane=='git':
     with (repo/'.git/info/exclude').open('a') as f:f.write('\n*.log\n')
    warm=run(cmd,repo,env);before=snap(repo,lane!='git');timing,out,err=timed(cmd,repo,env);got=entries(out)
    assert got==expected[kind] and entries(warm.stdout)==got,(kind,lane,got,expected[kind])
    if lane!='git':
     filters=[run(cmd+[f],repo,env).stdout for f in ('--staged','--unstaged')]
     if native is None:native=(out,filters)
     else:assert (out,filters)==native
     if lane in ('summary','summary-cache'):assert b'LAB: metadata-only status' in err
     assert snap(repo)==before;actual_audit(repo,seed,kind=='mixed',env)
    else:
     assert snap(repo,False)==before
     run([git,'fsck','--full','--no-dangling'],repo,env)
    assert all(snap(sources[k])==v for k,v in frozen.items())
    row={'kind':kind,'pair':pair,'lane':lane,'status':timing,'entries':got,'external_cache_rows':cache_rows};rows.append(row);a.report.write_text(json.dumps(result,indent=2)+'\n');print(row,flush=True);shutil.rmtree(d)
print('PASS',len(rows),'exact healthy-worktree summary cache status comparisons')
