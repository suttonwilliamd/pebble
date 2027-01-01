"""Matched actual v2 bounded checkout vs stock Git switch. Archive guarantees differ."""
import argparse, pathlib as P, sys, os, hashlib, json, shutil, tempfile, subprocess, time, signal, platform, statistics
r=P.Path(__file__).resolve().parent;t=r.parent/'pebble-toolchain-dec30';sys.path.insert(0,str(t/'add-audit'));import fixture
ap=argparse.ArgumentParser();ap.add_argument('--size',type=int,required=True);ap.add_argument('--pairs',type=int,default=6);ap.add_argument('--report',type=P.Path,required=True);a=ap.parse_args();assert not a.report.exists() and a.pairs>=6 and 0<a.size<=16777216
cli=r/'multibranch-checked-integrated-bundle/pebble-blood';candidate=r/'checkout-pin-optimization-bundle/pebble-blood';git=shutil.which('git');leaves=['a.bin','b.bin','c.bin'];data={name:hashlib.shake_256(('checkout race:'+name).encode()).digest(a.size) for name in leaves}
def modify(raw,name):
 off=len(raw)//4;count=min(4096,max(1,len(raw)//32));return raw[:off]+hashlib.shake_256(('edit:'+name).encode()).digest(count)+raw[off+count:]
new={name:modify(raw,name) for name,raw in data.items()}
def put(repo,values,first_mode):
 for k,v in values.items():(repo/k).write_bytes(v);(repo/k).chmod(first_mode if k==leaves[0] else 0o644)
def run(cmd,repo,env):
 q=subprocess.run(list(map(str,cmd)),cwd=repo,env=env,capture_output=True,timeout=300);assert q.returncode==0,(cmd,q.returncode,q.stdout[-500:],q.stderr[-500:]);return q
def timed(cmd,repo,env):
 with tempfile.TemporaryFile() as out,tempfile.TemporaryFile() as err:
  at=time.perf_counter_ns();q=subprocess.Popen(list(map(str,cmd)),cwd=repo,env=env,stdout=out,stderr=err,start_new_session=True)
  def expired(*_):raise TimeoutError('checkout timed out')
  old=signal.signal(signal.SIGALRM,expired);signal.alarm(300)
  try:_,status,usage=os.wait4(q.pid,0)
  except TimeoutError:os.killpg(q.pid,signal.SIGKILL);os.wait4(q.pid,0);raise
  finally:signal.alarm(0);signal.signal(signal.SIGALRM,old)
  wall=(time.perf_counter_ns()-at)/1e9;q.returncode=os.waitstatus_to_exitcode(status);out.seek(0);err.seek(0);assert q.returncode==0,(cmd,q.returncode,out.read()[-500:],err.read()[-500:])
  return dict(wall_s=wall,cpu_s=usage.ru_utime+usage.ru_stime,maxrss_kib=usage.ru_maxrss)
def snapshot(repo):return {x.relative_to(repo).as_posix():(fixture.digest(x),x.stat().st_mode&0o777) for x in repo.rglob('*') if x.is_file()}
def peers(repo):return {k:v for k,v in snapshot(repo).items() if not k.startswith(('.pebble/','.git/')) and k not in leaves}
def imm(repo):return {k:v for k,v in snapshot(repo).items() if k.startswith('.pebble/') and k!='.pebble/HEAD' and not k.startswith('.pebble/worktree-') and not k.endswith('.guard')}
rows=[]
with tempfile.TemporaryDirectory(prefix='pb-checkout-race-') as td:
 w=P.Path(td);env=fixture.environment(w/'home',w/'temp');env.pop('LD_PRELOAD',None)
 sources={};frozen={}
 for lane in ('git','pebble'):
  d=w/lane;d.mkdir();repo=d/'repo';repo.mkdir()
  run([git,'init','--initial-branch=main'] if lane=='git' else [cli,'fast-init-branches'],repo,env)
  (repo/'peer.txt').write_bytes(b'clean peer')
  for i,values in enumerate((data,new)):
   put(repo,values,0o755 if not i else 0o644)
   sel=leaves+(['peer.txt'] if not i else [])
   e={**env,'GIT_AUTHOR_DATE':f'@{fixture.BLOOD_EPOCH+i} +0000','GIT_COMMITTER_DATE':f'@{fixture.BLOOD_EPOCH+i} +0000'}
   if lane=='git':
    run([git,'add','--',*sel],repo,e);run([git,'commit','--quiet','-m',f'edit {i}'],repo,e)
    if not i:run([git,'branch','feature'],repo,e)
   else:
    ad=d/f'a{i}';ci=d/f'c{i}';ad.mkdir(mode=0o700);ci.mkdir(mode=0o700)
    run([cli,'add',repo,ad,*[x for k in sel for x in ('--file',k)]],repo,env)
    run([cli,'commit',repo,ci,*fixture.identity(i,f'edit {i}')],repo,env)
    if not i:br=d/'branch';br.mkdir(mode=0o700);run([cli,'branch-create',repo,br,'heads/feature'],repo,env)
  (repo/'peer.txt').write_bytes(b'unrelated dirty peer');(repo/'untracked').write_bytes(b'keep me')
  run([git,'fsck','--full','--no-dangling'] if lane=='git' else [cli,'fsck',repo],repo,env)
  sources[lane]=repo;frozen[lane]=snapshot(repo)
 for pair in range(a.pairs):
  lanes=('git','pebble','pin');order=lanes[pair%3:]+lanes[:pair%3]
  for lane in order:
   source_lane='pebble' if lane=='pin' else lane; executable=candidate if lane=='pin' else cli
   repo=w/f'{pair}-{lane}';shutil.copytree(sources[source_lane],repo);before=peers(repo);metadata=imm(repo)
   metrics=timed([git,'switch','--quiet','feature'] if lane=='git' else [executable,'checkout',repo,'feature'],repo,env)
   assert peers(repo)==before and snapshot(sources[source_lane])==frozen[source_lane]
   for name,raw in data.items():assert (repo/name).read_bytes()==raw
   assert (repo/leaves[0]).stat().st_mode&0o111 and all(not ((repo/k).stat().st_mode&0o111) for k in leaves[1:])
   if lane=='git':
    assert run([git,'branch','--show-current'],repo,env).stdout.strip()==b'feature'
    for name in leaves:assert run([git,'show','main:'+name],repo,env).stdout==new[name]
    run([git,'fsck','--full','--no-dangling'],repo,env);archive=0
   else:
    assert (repo/'.pebble/HEAD').read_bytes()==b'ref: heads/feature\n' and not (repo/'.pebble/worktree-journal').exists() and imm(repo)==metadata
    arcs=list((repo/'.pebble').glob('worktree-completed-*'));assert len(arcs)==1
    j=json.loads((arcs[0]/'intent.json').read_text());assert j['Version']==6 and len(j['Intent']['CheckoutRefCatalog'])==32
    for i,name in enumerate(leaves):
     assert (arcs[0]/f'before-{i:06}').read_bytes()==new[name] and (arcs[0]/f'old-{i:06}').read_bytes()==new[name]
     assert run([executable,'show',repo,'main','--',name],repo,env).stdout==new[name]
    run([executable,'fsck',repo],repo,env);archive=sum(x.stat().st_size for x in arcs[0].rglob('*') if x.is_file())
   row=dict(pair=pair,lane=lane,**metrics,archive_bytes=archive,verified=True);rows.append(row);print(row,flush=True)
   a.report.write_text(json.dumps(dict(size_each=a.size,files=3,pairs=a.pairs,host=platform.platform(),rows=rows,scope='Matched actual clean changed root files, three lanes: Git switch, full integrated baseline v2 checkout, held selected-wire proof candidate; native lanes copy exact same source.; dirty/untracked peers preserved in both. Pebble archives exact prior files durably, Git default switch does not; distinct recovery guarantees. Only operation elapsed timed; setup and audits excluded.'),indent=2)+'\n')
   shutil.rmtree(repo)
print('PASS',len(rows),'actual matched checkout trials')
