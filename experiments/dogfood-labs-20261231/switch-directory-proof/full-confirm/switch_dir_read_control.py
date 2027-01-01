"""Qualified ordinary read commands: same-host selected text diff and history.
Different display formats; compare equivalent selected content semantics, not byte-identical Git output."""
import argparse,hashlib,json,os,pathlib,random,shutil,signal,subprocess,tempfile,time,sys,platform,re
P=pathlib.Path
p=argparse.ArgumentParser();p.add_argument('--mib',type=int,required=True);p.add_argument('--revisions',type=int,required=True);p.add_argument('--pairs',type=int,default=5);p.add_argument('--report',type=P,required=True);p.add_argument('--base',type=P,required=True);p.add_argument('--candidate',type=P,required=True);p.add_argument('--audit-dir',type=P,required=True);p.add_argument('--go-reader',type=P,required=True);p.add_argument('--bootstrap-audit-dir',type=P,required=True)
a=p.parse_args();assert not a.report.exists();base=a.base.resolve();candidate=a.candidate.resolve();go=a.go_reader.resolve();git=shutil.which('git')
sys.path.insert(0,str(a.audit_dir.resolve()));sys.path.insert(0,str(a.bootstrap_audit_dir.resolve()));import fixture,verify_raw_history_bootstrap as audit
size=a.mib<<20
def run(argv,repo,env):
 q=subprocess.run(list(map(str,argv)),cwd=repo,env=env,capture_output=True,timeout=180);assert q.returncode==0,(argv,q.returncode,q.stderr[-500:]);return q.stdout
def timed(argv,repo,env):
 with tempfile.TemporaryFile() as out,tempfile.TemporaryFile() as err:
  at=time.perf_counter_ns();q=subprocess.Popen(list(map(str,argv)),cwd=repo,env=env,stdout=out,stderr=err,start_new_session=True)
  def timeout(*_):raise TimeoutError('read command')
  old=signal.signal(signal.SIGALRM,timeout);signal.alarm(180)
  try:_,status,ru=os.wait4(q.pid,0)
  except TimeoutError:os.killpg(q.pid,signal.SIGKILL);os.wait4(q.pid,0);raise
  finally:signal.alarm(0);signal.signal(signal.SIGALRM,old)
  wall=(time.perf_counter_ns()-at)/1e9;q.returncode=os.waitstatus_to_exitcode(status);out.seek(0);err.seek(0);o=out.read();e=err.read();assert q.returncode==0,(argv,e)
  return {'wall_s':wall,'cpu_s':ru.ru_utime+ru.ru_stime,'maxrss_kib':ru.ru_maxrss,'output_bytes':len(o),'output_sha256':hashlib.sha256(o).hexdigest()},o
def snap(repo):return {x.relative_to(repo).as_posix():fixture.digest(x) for x in repo.rglob('*') if x.is_file()}
def intent(d,n):q=d/n;q.mkdir(mode=0o700);return q
def add(lane,repo,d,n,files,env):
 if lane=='native':run([base,'add',repo,intent(d,f'add{n}'),*[v for f in files for v in ('--file',f)]],repo,env)
 else:run([git,'add','--',*files],repo,env)
def commit(lane,repo,d,n,env):
 msg='initial' if n==0 else f'edit {n}'
 if lane=='native':run([base,'commit',repo,intent(d,f'commit{n}'),*fixture.identity(n,msg)],repo,env)
 else:
  date=f'@{fixture.BLOOD_EPOCH+n} +0000';run([git,'commit','--quiet','-m',msg],repo,{**env,'GIT_AUTHOR_DATE':date,'GIT_COMMITTER_DATE':date})
def audit_native(repo,seed,env):
 run([base,'fsck',repo],repo,env);cp=repo.parent/'audit-copy';shutil.copytree(repo,cp)
 try:
  (cp/'.pebble/format').write_bytes(b'pebble-format 2\nrequires filesystem-v1\nrequires staging-v1\n')
  v=audit.verify(cp,seed,a.revisions+1,allow_partial=True,check_worktree=False)
  assert v['historical_file_hash_checks']==66*(a.revisions+1) and v['staged_file_hash_checks']==66,v.keys()
  run([go,'fsck'],cp,env);return v['native_commit_ids_newest_first']
 finally:shutil.rmtree(cp)
def expected_output(op,o,lane,ids):
 if op=='log':
  msgs=[x.strip() for x in o.decode().splitlines() if re.fullmatch(r'    (initial|edit [0-9]+)',x)]
  assert msgs==[f'edit {i}' for i in range(a.revisions,0,-1)]+['initial'],msgs
  if lane!='git':assert [x.split(' ',1)[1] for x in o.decode().splitlines() if x.startswith('commit ')]==ids
 elif op=='clean':
  assert not o,o[:1000]
 else:
  target={'pair':f'# revision {a.revisions}','staged':f'# revision {a.revisions+1}','unstaged':'# later unstaged edit'}[op]
  assert ('+'+target).encode() in o and b'src/file000.py' in o and b'assets/scene.bin' not in o,(lane,op,o[:1000])
rows=[];result={'basis':'adopted DIFF 7fc40d5 vs full switch-dir 0b9cdcd; same-host ordinary read command selected text and full log; display formats differ; no cache flush; Git may refresh disposable index stat data even with GIT_OPTIONAL_LOCKS=0; exact staged paths/modes/object IDs checked independently','mib':a.mib,'revisions':a.revisions,'rows':rows,'platform':platform.platform()}
with tempfile.TemporaryDirectory(prefix='pebble-ordinary-read-') as td:
 w=P(td);env=fixture.environment(w/'home',w/'tmp');env['GIT_OPTIONAL_LOCKS']='0';seed=w/'seed';seed.write_bytes(random.Random(fixture.SEED).randbytes(size));sources={};frozen={}
 for lane in ('native','git'):
  d=w/lane;d.mkdir();repo=d/'repo';fixture.prepare_tree(repo,seed)
  run([base,'fast-init-branches'] if lane=='native' else [git,'init','--quiet','--initial-branch=main'],repo,env)
  for i in range(a.revisions+1):
   if i:fixture.change(repo,i,size)
   add(lane,repo,d,i,fixture.select_initial() if i==0 else ['assets/scene.bin','src/file000.py'],env);commit(lane,repo,d,i,env)
  fixture.change(repo,a.revisions+1,size);add(lane,repo,d,a.revisions+1,['assets/scene.bin','src/file000.py'],env)
  with (repo/'src/file000.py').open('ab') as f:f.write(b'# later unstaged edit\n')
  if lane=='native':ids=audit_native(repo,seed,env)
  else:run([git,'fsck','--full','--no-dangling'],repo,env);assert len(run([git,'rev-list','HEAD'],repo,env).splitlines())==a.revisions+1
  sources[lane]=repo;frozen[lane]=snap(repo)
 ops={'log':['log'],'pair':['diff','HEAD~1','HEAD','--','src/file000.py'],'staged':['diff','--staged','--','src/file000.py'],'unstaged':['diff','--','src/file000.py'],'clean':['diff','--','src/file001.py']}
 exact={}
 for pair in range(a.pairs):
  for lane in ('native','candidate','git')[pair%3:]+('native','candidate','git')[:pair%3]:
   d=w/f'{pair}-{lane}';d.mkdir();repo=d/'repo';shutil.copytree(sources['native' if lane!='git' else 'git'],repo);before=snap(repo);git_index=run([git,'ls-files','--stage','-z'],repo,env) if lane=='git' else None
   for op in list(ops)[pair%5:]+list(ops)[:pair%5]:
    args=ops[op];cmd=[base if lane=='native' else candidate,args[0],repo,*args[1:]] if lane!='git' else [git,'--no-pager',*args]
    if lane=='git' and op=='staged':cmd[3]='--cached'
    warm=run(cmd,repo,env);timing,o=timed(cmd,repo,env);assert o==warm
    expected_output(op,o,lane,ids)
    key=('native' if lane!='git' else 'git',op)
    if key in exact:assert exact[key]==timing['output_sha256']
    exact[key]=timing['output_sha256']
    row={'pair':pair,'lane':lane,'operation':op,**timing};rows.append(row);a.report.write_text(json.dumps(result,indent=2)+'\n');print(row,flush=True)
   after=snap(repo)
   changed=[k for k in sorted(set(before)|set(after)) if before.get(k)!=after.get(k)]
   if lane=='git':
    assert set(changed)<= {'.git/index'} and run([git,'ls-files','--stage','-z'],repo,env)==git_index,changed
    print({'pair':pair,'lane':lane,'git_stat_index_refresh':bool(changed),'logical_index_sha256':hashlib.sha256(git_index).hexdigest()},flush=True)
   else:assert not changed,changed
   if lane!='git':
    assert audit_native(repo,seed,env)==ids
    if lane=='candidate':run([candidate,'fsck',repo],repo,env)
   else:run([git,'fsck','--full','--no-dangling'],repo,env)
   assert all(snap(sources[k])==v for k,v in frozen.items());shutil.rmtree(d)
print('PASS',len(rows),'exact ordinary read timing samples')
