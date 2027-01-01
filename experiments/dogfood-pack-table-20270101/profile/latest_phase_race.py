"""Actual table-pack ADD/COMMIT race; disposable fixtures only. Exact typed identities required. Independent table/index/catalog verification and lossless conversion to strict v1 layout on audit copies only."""
import argparse,hashlib,io,json,os,pathlib,shutil,subprocess,tarfile,tempfile,time,signal,platform,sys,stat
P=pathlib.Path;r=P(__file__).resolve().parent;t=r.parent/'pebble-toolchain-dec30';sys.path.insert(0,str(t/'add-audit'));import fixture,verify_raw_history_bootstrap as audit
p=argparse.ArgumentParser();p.add_argument('--case',choices=['first16','edit16','long1'],required=True);p.add_argument('--report',type=P,required=True);p.add_argument('--pairs',type=int,default=5);p.add_argument('--shift',action='store_true');a=p.parse_args();assert not a.report.exists() and a.pairs==1
rev={'first16':0,'edit16':5,'long1':20}[a.case];assert not a.shift or a.case=='edit16'
seed=t/'add-audit'/('result-long1-reader-verified' if a.case=='long1' else 'result-dec30-qualified')/'seed.bin'
base=r/'checkout-pin-integrated-bundle';candidate=r/'table-writer-lab-bundle';strict=r/'verify-actual-full-bundle/pebble-blood';go=t/'go-verified-reader';git=shutil.which('git');initial=fixture.select_initial();selected=['assets/scene.bin','src/file000.py']
# A 4 KiB insertion near the front plus a same-length truncation at the tail.
# Logical size stays unchanged, but almost all later content shifts offsets.
# Exact expected histories are independently constructed from the original seed.
def shift_bytes(raw,n):
 at=4096+8192*n
 patch=hashlib.shake_256(b'pebble shifted edit '+str(n).encode()).digest(4096)
 return raw[:at]+patch+raw[at:-4096]
def shift_change(repo,n,size):
 p=repo/'assets/scene.bin';raw=p.read_bytes();assert len(raw)==size;p.write_bytes(shift_bytes(raw,n))
 with (repo/'src/file000.py').open('ab') as f:f.write(f'# revision {n}\n'.encode())
def shift_history(seed,n):
 data=seed.read_bytes();src=fixture.source_bytes(0)
 out=[{'assets/scene.bin':fixture.sha(data),'src/file000.py':fixture.sha(src)}]
 for i in range(1,n+1):
  data=shift_bytes(data,i);src+=f'# revision {i}\n'.encode();out.append({'assets/scene.bin':fixture.sha(data),'src/file000.py':fixture.sha(src)})
 return out
if a.shift:fixture.change=shift_change;fixture.expected_history=shift_history
def add_helper(lane):
 return (candidate if lane=='table' else base)/'pebble-native-add'
def commit_helper(lane):
 return (candidate if lane=='table' else base)/'pebble-native-commit'
newmarker=b'pebble-format 2\nrequires incremental-integrity-v2\nrequires staging-v1\n';oldmarker=b'pebble-format 2\nrequires filesystem-v1\nrequires staging-v1\n'
tablemarker=b'pebble-format 2\nrequires incremental-integrity-v2\nrequires pack-table-lab-v1\nrequires staging-v1\n'
assert (candidate/'pebble-native-add').is_file()
def checked(x):return x+hashlib.sha256(x).digest()
def normalize_table_copy(cp):
 m=cp/'.pebble';packs=sorted(m.glob('pack-*.pack'));old=[];new=[];table_count=0;records=0
 for p in packs:
  raw=p.read_bytes();assert len(raw)>=44 and raw[:7]==b'PBPACK\0' and raw[7] in (1,2) and checked(raw[:-32])==raw and p.stem=='pack-'+raw[-32:].hex()
  old.append(raw[-32:]);n=int.from_bytes(raw[8:12],'big');assert 0<n<=8192
  if raw[7]==1:new.append(raw[-32:]);continue
  table_count+=1;records+=n
  off=12+50*n;previous=b'';indexes=[];newindex=[];body=bytearray(b'PBPACK\0\1'+raw[8:12])
  assert off<=len(raw)-32
  for i in range(n):
   h=raw[12+50*i:62+50*i];addr=h[:33];sz=int.from_bytes(h[34:42],'big');stored=int.from_bytes(h[42:50],'big')
   assert len(h)==50 and addr>previous and 1<=addr[0]<=5 and h[33]==0 and 13<=sz==stored<=len(raw)-32-off
   wire=raw[off:off+stored];assert wire[:4]==b'PB2\0' and wire[4:5]+hashlib.sha256(wire).digest()==addr and int.from_bytes(wire[5:13],'big')==len(wire)-13
   indexes.append(h+off.to_bytes(8,'big'));newindex.append(h+(len(body)+50).to_bytes(8,'big'));body+=h+wire;off+=stored;previous=addr
  assert off==len(raw)-32
  ix=p.with_suffix('.idx');assert ix.read_bytes()==checked(b'PBINDX\0\1'+raw[8:12]+raw[-32:]+b''.join(indexes))
  b=checked(body);digest=b[-32:];new.append(digest);stem='pack-'+digest.hex()
  assert not (m/(stem+'.pack')).exists() and not (m/(stem+'.idx')).exists()
  (m/(stem+'.pack')).write_bytes(b);(m/(stem+'.idx')).write_bytes(checked(b'PBINDX\0\1'+raw[8:12]+digest+b''.join(newindex)));p.unlink();ix.unlink()
 cat=m/'pack-catalog';assert cat.read_bytes()==checked(b'PBCATL\0\1'+len(old).to_bytes(4,'big')+b''.join(sorted(old)))
 cat.write_bytes(checked(b'PBCATL\0\1'+len(new).to_bytes(4,'big')+b''.join(sorted(new))))
 assert table_count>0
 return table_count,records

def run(cmd,repo,env,ok=True):
 q=subprocess.run(list(map(str,cmd)),cwd=repo,env=env,capture_output=True,timeout=240);assert (q.returncode==0)==ok,(cmd[:5],q.returncode,q.stdout[-400:],q.stderr[-500:]);return q
def timed(cmd,repo,env):
 # Setup and resume use uninstrumented binaries; only this diagnostic
 # invocation executes the function-level probes. Never use its latency as a race.
 lane='table' if pathlib.Path(cmd[0]).parent==candidate else 'base'
 exe=pathlib.Path(cmd[0]).name
 cmd=[r/f'latest-phase-{lane}-bundle'/exe,*cmd[1:]]
 env={**env,'LD_PRELOAD':str(r/'phase.so')}
 with tempfile.TemporaryFile() as so,tempfile.TemporaryFile() as se:
  at=time.perf_counter_ns();q=subprocess.Popen(list(map(str,cmd)),cwd=repo,env=env,stdout=so,stderr=se,start_new_session=True)
  def timeout(*_):raise TimeoutError('workflow timeout')
  old=signal.signal(signal.SIGALRM,timeout);signal.alarm(240)
  try:_,status,ru=os.wait4(q.pid,0)
  except TimeoutError:os.killpg(q.pid,signal.SIGKILL);os.wait4(q.pid,0);raise
  finally:signal.alarm(0);signal.signal(signal.SIGALRM,old)
  wall=(time.perf_counter_ns()-at)/1e9;q.returncode=os.waitstatus_to_exitcode(status);so.seek(0);se.seek(0);out=so.read();err=se.read();assert q.returncode==0,(cmd[:5],q.returncode,out[-300:],err[-500:]);
  phases=[json.loads(line[10:]) for line in err.splitlines() if line.startswith(b'PBP_PHASE ')]
  assert phases and all('label' in f for f in phases),(lane,exe,err[-2000:])
  return {'wall_s':wall,'cpu_s':ru.ru_utime+ru.ru_stime,'maxrss_kib':ru.ru_maxrss,'phases':phases}
def snap(repo):return {x.relative_to(repo).as_posix():fixture.digest(x) for x in repo.rglob('*') if x.is_file()}
def work(repo):return {n:v for n,v in snap(repo).items() if not n.startswith(('.pebble/','.git/'))}
def command(repo,where,lane,n,op):
 sel=initial if n==0 else selected
 if lane=='git':return [git,'add','--',*sel] if op=='add' else [git,'commit','--quiet','-m','initial' if n==0 else f'edit {n}']
 if op=='add':
  ad=where/f'add-{n}';ad.mkdir();return [add_helper(lane),'fast-add',repo,ad,*[v for f in sel for v in ('--file',f)]]
 ci=where/f'commit-{n}';ci.mkdir();return [commit_helper(lane),'fast-commit',repo,ci,*fixture.identity(n,'initial' if n==0 else f'edit {n}')]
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
 assert (repo/'.pebble/format').read_bytes()==(tablemarker if lane=='table' else newmarker)
 run([(candidate if lane=='table' else base)/'pv2-codec','fsck',repo],repo,env)
 cp=where/'audit-copy';shutil.copytree(repo,cp);(cp/'.pebble/format').write_bytes(oldmarker)
 try:
  table_counts=normalize_table_copy(cp) if lane=='table' else (0,0)
  v=audit.verify(cp,seed,n,allow_partial=staged,check_worktree=False);assert v['historical_file_hash_checks']==(n if staged else n+1)*66;assert v['staged_file_hash_checks']==(66 if staged else 0)
  run([strict,'fsck',cp],cp,env);run([go,'fsck'],cp,env)
  obj,counts,total=audit.raw_objects(cp)
  return {'typed_fingerprint':hashlib.sha256(b''.join(k+hashlib.sha256(obj[k]).digest() for k in sorted(obj))).hexdigest(),'table_packs':table_counts[0],'table_records':table_counts[1],'records':len(obj),'chunks':sum(k[0]==1 for k in obj),'pack_records':counts,'pack_bytes':total,'physical_bytes':sum(x.stat().st_size for x in (repo/'.pebble').rglob('*') if x.is_file()),'commits':len(v['native_commit_ids_newest_first'])}
 finally:shutil.rmtree(cp)
rows=[];lanes=('base','table');seed_hash=fixture.digest(seed)
with tempfile.TemporaryDirectory(prefix='pack-table-disposable-') as td:
 w=P(td);env=fixture.environment(w/'home',w/'temp');env.pop('LD_PRELOAD',None)
 sources={};frozen={}
 for lane in lanes:
  where=w/f'setup-{lane}';where.mkdir();repo=where/'repo';fixture.prepare_tree(repo,seed)
  run([git,'init','--initial-branch=main'] if lane=='git' else [base/'pebble-repo','fast-init-branches'],repo,env)
  if lane=='table':
   m=repo/'.pebble';assert (m/'format').read_bytes()==newmarker and not list(m.glob('pack-*.pack')) and not list((m/'refs').iterdir()) and not list((m/'objects').iterdir());(m/'format').write_bytes(tablemarker)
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
   where=w/f'{pair}-{lane}';where.mkdir();repo=where/'repo';shutil.copytree(sources[lane],repo)
   if rev:fixture.change(repo,rev,seed.stat().st_size)
   if rev:
    (repo/'src/file001.py').write_bytes(b'dirty unselected fixture\n');(repo/'ignored.log').write_text('ignored fixture\n')
   expected=work(repo);e=genv(env,rev) if lane=='git' else env
   ta=timed(command(repo,where,lane,rev,'add'),repo,e);staged=verify(repo,where,lane,rev,True,e)
   if lane!='git':
    ss=snap(repo);si=snap(where/f'add-{rev}');run([add_helper(lane),'fast-add-resume',repo,where/f'add-{rev}'],repo,e);assert snap(repo)==ss and snap(where/f'add-{rev}')==si
   tc=timed(command(repo,where,lane,rev,'commit'),repo,e);final=verify(repo,where,lane,rev,False,e)
   if lane!='git':
    ss=snap(repo);si=snap(where/f'commit-{rev}');run([commit_helper(lane),'fast-resume',repo,where/f'commit-{rev}'],repo,e);assert snap(repo)==ss and snap(where/f'commit-{rev}')==si
   assert work(repo)==expected and snap(sources[lane])==frozen[lane] and fixture.digest(seed)==seed_hash
   row={'pair':pair,'lane':lane,'add':ta,'commit':tc,'combined_wall_s':ta['wall_s']+tc['wall_s'],'stage':staged,'final':final}
   reference='base'
   if lane in (reference,'table'):
    other=next((x for x in rows if x['pair']==pair and x['lane']==(reference if lane=='table' else 'table')),None)
    if other is not None:assert other['stage']['typed_fingerprint']==staged['typed_fingerprint'] and other['final']['typed_fingerprint']==final['typed_fingerprint'],('table typed identity parity',lane,pair)
   rows.append(row);print({k:v if k not in ('add','commit') else {m:n for m,n in v.items() if m!='phases'} for k,v in row.items()},flush=True)
   a.report.write_text(json.dumps({'case':a.case,'offset_shift':a.shift,'rows':rows,'scope':'DIAGNOSTIC ONLY, function-level probe overhead precludes clean latency claims. Base=qualified multibranch checkout-pins v1 interleaved pack layout, table=new contiguous PBPACK v2 ADD writer and reader. Commit frames still v1; all typed object identities exact. Independent full table wire/index/footer/catalog check; separately normalize disposable audit copy for Go+strict fsck, no claim that they read v2 table natively. Exact resume/worktree/history checks. No migration, no release.','host':platform.platform(),'source_unchanged':True},indent=2)+'\n');shutil.rmtree(where)
print('PASS',len(rows),'matched verified end-to-end workflows')
