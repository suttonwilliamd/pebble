"""Differential real ADD capture ancestor-proof gates, disposable only."""
import argparse,hashlib,json,os,pathlib,select,shutil,signal,subprocess,sys,tempfile
P=pathlib.Path;p=argparse.ArgumentParser();p.add_argument('--base',type=P,required=True);p.add_argument('--candidate',type=P,required=True);p.add_argument('--audit-dir',type=P,required=True);p.add_argument('--interposer',type=P,required=True);p.add_argument('--report',type=P,required=True);a=p.parse_args();assert not a.report.exists()
base=a.base.resolve();candidate=a.candidate.resolve();interposer=a.interposer.resolve();sys.path.insert(0,str(a.audit_dir.resolve()));import fixture
rows=[]
def snap(repo):return {x.relative_to(repo).as_posix():hashlib.sha256(x.read_bytes()).hexdigest() for x in sorted(repo.rglob('*')) if x.is_file()}
def run(cmd,repo,env):return subprocess.run(list(map(str,cmd)),cwd=repo,env=env,capture_output=True,timeout=120)
def must(q):assert q.returncode==0,(q.args,q.returncode,q.stderr[-1000:]);return q.stdout
def setup(w,name,ndir,env):
 d=w/name;d.mkdir();repo=d/'repo';repo.mkdir();intent=d/'intent';intent.mkdir(mode=0o700)
 paths=[f'src/d{i//2:03}/f{i:04}.py' for i in range(ndir*2)]
 # Include a Kelvin-sign fold adversary's ASCII parent under the same prefix.
 paths[-1]=f'src/k000/f{ndir*2-1:04}.py'
 for i,n in enumerate(paths):
  q=repo/n;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(f'file {i}\n'.encode())
 must(run([base,'fast-init-branches'],repo,env))
 return repo,intent,paths
def cmd(cli,repo,intent,paths,*extra):return [cli,'add',repo,intent,*[x for n in paths for x in ('--file',n)],*extra]
def mark(case,**kw):
 rows.append(dict(case=case,**kw));a.report.write_text(json.dumps({'rows':rows},indent=2)+'\n');print(rows[-1],flush=True)
with tempfile.TemporaryDirectory(prefix='pebble-write-ancestor-') as td:
 w=P(td);env=fixture.environment(w/'home',w/'tmp')
 for ndir in (80,150):
  for name,alias,ok in [('clean',None,True),('root-alias','SRC',False),('subdir-alias','src/D000',False),('unicode-ancestor-alias','src/K000',False),('nonascii-sibling','src/é',True),('late-alias',f'src/D{ndir-1:03}',False)]:
   results={}
   for lane,cli in [('base',base),('candidate',candidate)]:
    repo,d,paths=setup(w,f'{ndir}-{name}-{lane}',ndir,env)
    if alias:(repo/alias).write_bytes(b'alias')
    before=snap(repo);q=run(cmd(cli,repo,d,paths),repo,env)
    assert (q.returncode==0)==ok,(ndir,name,lane,q.stderr)
    if ok:
     must(run([base,'fsck',repo],repo,env));after=snap(repo);state={k:v for k,v in after.items() if k.startswith('.pebble/')}
     results[lane]=state
    else:
     assert snap(repo)==before,(name,lane,'mutation on refusal');results[lane]=q.stderr.decode(errors='replace')
   assert results['base']==results['candidate'] or not ok,(ndir,name,'different exact native result')
   mark(f'{ndir}-{name}',accepted=ok,exact_native_state=ok)
 for lane,cli in [('base',base),('candidate',candidate)]:
  repo,d,paths=setup(w,f'open-race-{lane}',80,env);before=snap(repo)
  q=run(cmd(cli,repo,d,paths),repo,{**env,'LD_PRELOAD':str(interposer),'PEBBLE_DIFF_LAB_OPEN_MUTATE':'src','PEBBLE_DIFF_LAB_OPEN_COUNT':'162','PEBBLE_DIFF_LAB_ALIAS':'SRC'})
  assert (repo/'SRC').is_file(),(lane,'test-only actual open mutation missed',q.stderr)
  assert q.returncode!=0,(lane,q.stdout,q.stderr)
  after=snap(repo);assert {k for k in before.keys()|after.keys() if before.get(k)!=after.get(k)}=={'SRC'},(lane,'unexpected repository mutation')
  mark(f'actual-ancestor-open-race-{lane}',refused=True,actual_mutation=True,index_unchanged=True)
 for lane,cli in [('base',base),('candidate',candidate)]:
  repo,d,paths=setup(w,f'paused-race-{lane}',80,env);before=snap(repo)
  helper=cli.parent/'pebble-native-add'
  args=[helper,'fast-add',repo,d,*[x for n in paths for x in ('--file',n)],'--pause=after-transport']
  q=subprocess.Popen(list(map(str,args)),cwd=repo,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
  try:
   ready,_,_=select.select([q.stdout],[],[],60);assert ready,(lane,'no pause',q.poll())
   line=q.stdout.readline();assert line==b'PAUSED after-transport\n',(lane,line,q.poll())
   (repo/'src/D000').write_bytes(b'actual ancestor alias')
   out,err=q.communicate(b'\n',timeout=120);assert q.returncode!=0,(lane,out,err)
   after=snap(repo);assert before['.pebble/index']==after['.pebble/index'] and before['.pebble/HEAD']==after['.pebble/HEAD']
   must(run([base,'fsck',repo],repo,env));mark(f'paused-ancestor-alias-{lane}',refused=True,actual_pause=True,index_unchanged=True)
  finally:
   if q.poll() is None:os.killpg(q.pid,signal.SIGKILL);q.communicate()
assert len(rows)==16
print('PASS',len(rows),'actual ancestor proof policy cases')
