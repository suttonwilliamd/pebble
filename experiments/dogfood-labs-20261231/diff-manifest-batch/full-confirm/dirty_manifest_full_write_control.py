import argparse,hashlib,io,json,os,pathlib,shutil,subprocess,tarfile,tempfile,time,signal,platform,sys,stat
P=pathlib.Path;r=P(__file__).resolve().parent;t=r/'pebble-toolchain-dec30';sys.path.insert(0,str(t/'add-audit'));import fixture,verify_raw_history_bootstrap as audit
p=argparse.ArgumentParser();p.add_argument('--case',choices=['first16','edit16','long1'],required=True);p.add_argument('--report',type=P,required=True);p.add_argument('--pairs',type=int,default=5);p.add_argument('--shift',action='store_true');a=p.parse_args();assert not a.report.exists() and a.pairs>=5
rev={'first16':0,'edit16':5,'long1':20}[a.case];assert not a.shift or a.case=='edit16'
seed=t/'add-audit'/('result-long1-reader-verified' if a.case=='long1' else 'result-dec30-qualified')/'seed.bin'
base=r/'diff-dir-full-bundle';candidate=r/'dirty-manifest-full-bundle';strict=r/'strict-qualification-bundle/pebble-blood';go=r/'go-verified-reader';git=shutil.which('git');initial=fixture.select_initial();selected=['assets/scene.bin','src/file000.py']
assert not a.shift
def cli(lane):return (candidate if lane=='candidate' else base)/'pebble-blood'
newmarker=b'pebble-format 2\nrequires incremental-integrity-v2\nrequires staging-v1\n';oldmarker=b'pebble-format 2\nrequires filesystem-v1\nrequires staging-v1\n'
assert candidate.is_dir()
def run(cmd,repo,env,ok=True):
 q=subprocess.run(list(map(str,cmd)),cwd=repo,env=env,capture_output=True,timeout=240);assert (q.returncode==0)==ok,(cmd[:5],q.returncode,q.stdout[-400:],q.stderr[-500:]);return q
def timed(cmd,repo,env):
 with tempfile.TemporaryFile() as so,tempfile.TemporaryFile() as se:
  at=time.perf_counter_ns();q=subprocess.Popen(list(map(str,cmd)),cwd=repo,env=env,stdout=so,stderr=se,start_new_session=True)
  def timeout(*_):raise TimeoutError('workflow timeout')
  old=signal.signal(signal.SIGALRM,timeout);signal.alarm(240)
  try:_,status,ru=os.wait4(q.pid,0)
  except TimeoutError:os.killpg(q.pid,signal.SIGKILL);os.wait4(q.pid,0);raise
  finally:signal.alarm(0);signal.signal(signal.SIGALRM,old)
  wall=(time.perf_counter_ns()-at)/1e9;q.returncode=os.waitstatus_to_exitcode(status);so.seek(0);se.seek(0);out=so.read();err=se.read();assert q.returncode==0,(cmd[:5],q.returncode,out[-300:],err[-500:]);return {'wall_s':wall,'cpu_s':ru.ru_utime+ru.ru_stime,'maxrss_kib':ru.ru_maxrss}
def snap(repo):return {x.relative_to(repo).as_posix():fixture.digest(x) for x in repo.rglob('*') if x.is_file()}
def work(repo):return {n:v for n,v in snap(repo).items() if not n.startswith(('.pebble/','.git/'))}
def command(repo,where,lane,n,op):
 sel=initial if n==0 else selected
 if lane=='git':return [git,'add','--',*sel] if op=='add' else [git,'commit','--quiet','-m','initial' if n==0 else f'edit {n}']
 if op=='add':
  ad=where/f'add-{n}';ad.mkdir();return [cli(lane),'add',repo,ad,*[v for f in sel for v in ('--file',f)]]
 ci=where/f'commit-{n}';ci.mkdir();return [cli(lane),'commit',repo,ci,*fixture.identity(n,'initial' if n==0 else f'edit {n}')]
def genv(env,n):
 return {**env,'GIT_AUTHOR_DATE':f'@{fixture.BLOOD_EPOCH+n} +0000','GIT_COMMITTER_DATE':f'@{fixture.BLOOD_EPOCH+n} +0000'}
def verify(repo,where,lane,n,staged,env):
 if lane=='git':
  expected=fixture.expected_history(seed,n);static={name:fixture.sha(fixture.IGNORE_BYTES if name=='.pebbleignore' else fixture.source_bytes(int(name.split('file')[1].split('.')[0]))) for name in initial if name not in selected}
  if staged:
   files=run([git,'ls-files','-z'],repo,env).stdout.decode().strip('\0').split('\0')
   assert {name:fixture.sha(run([git,'show',':'+name],repo,env).stdout) for name in files}=={**static,**expected[-1]};return {}
  ids=run([git,'rev-list','--reverse','HEAD'],repo,env).stdout.decode().split();assert len(ids)==len(expected)
  for cid,changed in zip(ids,expected):
   raw=run([git,'archive','--format=tar',cid],repo,env).stdout
   with tarfile.open(fileobj=io.BytesIO(raw),mode='r:') as f:assert {m.name:fixture.sha(f.extractfile(m).read()) for m in f.getmembers() if m.isfile()}=={**static,**changed}
  run([git,'fsck','--full','--no-dangling'],repo,env)
  return {'commits':len(ids),'physical_bytes':sum(x.stat().st_size for x in (repo/'.git/objects').rglob('*') if x.is_file())}
 assert (repo/'.pebble/format').read_bytes()==newmarker
 run([cli(lane),'fsck',repo],repo,env)
 cp=where/'audit-copy';shutil.copytree(repo,cp);(cp/'.pebble/format').write_bytes(oldmarker)
 try:
  v=audit.verify(cp,seed,n,allow_partial=staged,check_worktree=False);assert v['historical_file_hash_checks']==(n if staged else n+1)*66;assert v['staged_file_hash_checks']==(66 if staged else 0)
  run([strict,'fsck',cp],cp,env);run([go,'fsck'],cp,env)
  obj,counts,total=audit.raw_objects(cp)
  return {'typed_fingerprint':hashlib.sha256(b''.join(k+hashlib.sha256(obj[k]).digest() for k in sorted(obj))).hexdigest(),'records':len(obj),'chunks':sum(k[0]==1 for k in obj),'pack_records':counts,'pack_bytes':total,'physical_bytes':sum(x.stat().st_size for x in (repo/'.pebble').rglob('*') if x.is_file()),'commits':len(v['native_commit_ids_newest_first'])}
 finally:shutil.rmtree(cp)
rows=[];lanes=('base','candidate','git');seed_hash=fixture.digest(seed)
with tempfile.TemporaryDirectory(prefix='coarse-rock-disposable-') as td:
 w=P(td);env=fixture.environment(w/'home',w/'temp');env.pop('LD_PRELOAD',None)
 sources={};frozen={}
 for lane in ('base','git'):
  where=w/f'setup-{lane}';where.mkdir();repo=where/'repo';fixture.prepare_tree(repo,seed)
  run([git,'init','--initial-branch=main'] if lane=='git' else [base/'pebble-blood','fast-init-branches'],repo,env)
  for n in range(rev):
   if n:fixture.change(repo,n,seed.stat().st_size)
   e=genv(env,n) if lane=='git' else env
   for op in ('add','commit'):run(command(repo,where,lane,n,op),repo,e)
   # Intents never enter timed repo or contaminate snapshot.
   for q in (where/f'add-{n}',where/f'commit-{n}'):
    if q.exists():shutil.rmtree(q)
  if rev:verify(repo,where,lane,rev-1,False,env)
  sources[lane]=repo;frozen[lane]=snap(repo);print('setup',lane,rev,flush=True)
 for pair in range(a.pairs):
  order=lanes[pair%len(lanes):]+lanes[:pair%len(lanes)]
  # Eight pairs rotate each lane twice through every ordering position.
  for lane in order:
   where=w/f'{pair}-{lane}';where.mkdir();repo=where/'repo';shutil.copytree(sources['base' if lane!='git' else 'git'],repo)
   if rev:fixture.change(repo,rev,seed.stat().st_size)
   if rev:
    (repo/'src/file001.py').write_bytes(b'dirty unselected fixture\n');(repo/'ignored.log').write_text('ignored fixture\n')
   expected=work(repo);e=genv(env,rev) if lane=='git' else env
   ta=timed(command(repo,where,lane,rev,'add'),repo,e);staged=verify(repo,where,lane,rev,True,e)
   if lane!='git':
    ss=snap(repo);si=snap(where/f'add-{rev}');run([cli(lane),'resume-add',repo,where/f'add-{rev}'],repo,e);assert snap(repo)==ss and snap(where/f'add-{rev}')==si
   tc=timed(command(repo,where,lane,rev,'commit'),repo,e);final=verify(repo,where,lane,rev,False,e)
   if lane!='git':
    ss=snap(repo);si=snap(where/f'commit-{rev}');run([cli(lane),'resume-commit',repo,where/f'commit-{rev}'],repo,e);assert snap(repo)==ss and snap(where/f'commit-{rev}')==si
   assert work(repo)==expected and all(snap(sources[k])==v for k,v in frozen.items()) and fixture.digest(seed)==seed_hash
   row={'pair':pair,'lane':lane,'add':ta,'commit':tc,'combined_wall_s':ta['wall_s']+tc['wall_s'],'stage':staged,'final':final}
   if lane in ('base','candidate'):
    other=next((x for x in rows if x['pair']==pair and x['lane']==('base' if lane=='candidate' else 'candidate')),None)
    if other is not None:assert other['stage']['typed_fingerprint']==staged['typed_fingerprint'] and other['final']['typed_fingerprint']==final['typed_fingerprint'],('same native exact typed parity',lane,pair)
   rows.append(row);print(row,flush=True)
   a.report.write_text(json.dumps({'case':a.case,'offset_shift':a.shift,'rows':rows,'scope':'Full rebuilt switch-directory candidate vs adopted DIFF 7fc40d5 and stock Git. Exact ordinary public ADD and COMMIT, same synthetic stored inputs, same selection and raw/native/strict/Go verified canonical typed history and exact retries; no timing overlap, no policy change or migration.','host':platform.platform(),'source_unchanged':True},indent=2)+'\n');shutil.rmtree(where)
print('PASS',len(rows),'matched verified end-to-end workflows')
