"""Explicit process-local sealed snapshot lab; normal default and resume stay strict."""
from pathlib import Path
import tempfile,subprocess,os,hashlib,select,json,signal,sys
r=Path(__file__).resolve().parent;t=r.parent/'pebble-toolchain-dec30';sys.path.insert(0,str(t/'add-audit'));import fixture as fx
b=r/'sealed-snapshot-bundle';cli=b/'pebble-blood';report=r/'sealed-snapshot-gate.json';assert not report.exists()
rows=[];paths=[f'src/f{i:03}.py' for i in range(128)];old=b'file 0\n';new=b'local edit after seal\n'
def run(argv,repo,env,ok=None):
 q=subprocess.run(list(map(str,argv)),cwd=repo,env=env,capture_output=True,timeout=120)
 if ok is not None:assert (q.returncode==0)==ok,(argv[:5],q.returncode,q.stdout[-1000:],q.stderr[-1000:])
 return q
def fixture(p,env):
 repo=p/'repo';repo.mkdir();(repo/'src').mkdir()
 for i,f in enumerate(paths):(repo/f).write_bytes(f'file {i}\n'.encode())
 run([cli,'fast-init-branches'],repo,env,True);d=p/'intent';d.mkdir(mode=0o700);return repo,d
def add(repo,d,mode,*extra):return [cli,mode,repo,d,*[x for n in paths for x in ('--file',n)],*extra]
def commit(repo,p,env):
 ci=p/'commit';ci.mkdir(mode=0o700);run([cli,'commit',repo,ci,*fx.identity(0,'initial')],repo,env,True)
def record(row):
 rows.append(row);print(row,flush=True);report.write_text(json.dumps({'rows':rows},indent=2)+'\n')
with tempfile.TemporaryDirectory(prefix='pebble-sealed-snapshot-gate-') as td:
 w=Path(td);env=fx.environment(w/'home',w/'tmp')
 # Explicit snapshot stage accepts edits only after its durable pre-capture
 # seal (after-bundle check is still performed). The default always refuses.
 for event,flag in [('after-bundle','--pause=after-bundle'),('before-pack','--pause=before-pack'),('before-publish','--stage-pause=before-publish')]:
  for mode in ['add','fast-add-snapshot-lab']:
   p=w/(event+'-'+mode);p.mkdir();repo,d=fixture(p,env);idx=(repo/'.pebble/index').read_bytes()
   q=subprocess.Popen(list(map(str,add(repo,d,mode,flag))),cwd=repo,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
   try:
    ready,_,_=select.select([q.stdout],[],[],60);assert ready,(event,mode,q.poll())
    line=q.stdout.readline();assert line==('PAUSED '+event+'\n').encode(),(event,mode,line,q.poll())
    (repo/paths[0]).write_bytes(new)
    out,err=q.communicate(b'\n',timeout=120)
    success=(mode=='fast-add-snapshot-lab' and event!='after-bundle')
    assert (q.returncode==0)==success,(event,mode,q.returncode,out,err)
    assert (repo/paths[0]).read_bytes()==new
    if success:
     assert (repo/'.pebble/index').read_bytes()!=idx;commit(repo,p,env)
     result=run([cli,'show',repo,'HEAD','--',paths[0]],repo,env,True);assert result.stdout==old,(event,result.stdout)
     assert (repo/paths[0]).read_bytes()==new
     # Native status must expose later worktree edit.
     result=run([cli,'status',repo],repo,env,True);assert paths[0].encode() in result.stdout,(event,result.stdout)
    else:
     assert (repo/'.pebble/index').read_bytes()==idx
     if event=='before-publish':
      # A durable pack may already exist while the unborn index remains
      # neutral; strict fsck must refuse this known incomplete state.
      audit=run([cli,'fsck',repo],repo,env,False)
      assert b'incremental-audit-unborn-neutral-pack' in audit.stderr
      # Restore exact original worktree bytes, then prove strict recovery.
      (repo/paths[0]).write_bytes(old)
      run([cli,'resume-add',repo,d],repo,env,True)
    run([cli,'fsck',repo],repo,env,True)
    record({'case':event,'mode':mode,'accepted_snapshot':success,'captured_bytes_verified':success,'worktree_preserved':True,'refusal':err.decode(errors='replace')[-200:] if not success else ''})
   finally:
    if q.poll() is None:os.killpg(q.pid,signal.SIGKILL);q.communicate()
 # Strict resume may not rely on a previous process' in-memory provenance.
 p=w/'strict-resume';p.mkdir();repo,d=fixture(p,env);idx=(repo/'.pebble/index').read_bytes()
 q=run(add(repo,d,'fast-add-snapshot-lab','--fail=after-bundle'),repo,env,False)
 assert (d/'incremental-add-intent.bin').is_file()
 (repo/paths[0]).write_bytes(new)
 q=run([cli,'resume-add',repo,d],repo,env,False);assert (repo/'.pebble/index').read_bytes()==idx;run([cli,'fsck',repo],repo,env,True)
 record({'case':'interrupted-lab-strict-resume','refused':True,'index_unchanged':True,'error':q.stderr.decode(errors='replace')[-200:]})
 # External intent tampering still refuses before index publication.
 p=w/'tamper';p.mkdir();repo,d=fixture(p,env);idx=(repo/'.pebble/index').read_bytes()
 q=subprocess.Popen(list(map(str,add(repo,d,'fast-add-snapshot-lab','--stage-pause=before-publish'))),cwd=repo,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
 try:
  ready,_,_=select.select([q.stdout],[],[],60);assert ready
  assert q.stdout.readline()==b'PAUSED before-publish\n'
  target=d/'incremental-add-intent.bin';original=target.read_bytes();raw=bytearray(original);raw[70]^=1;target.write_bytes(raw)
  out,err=q.communicate(b'\n',timeout=120);assert q.returncode!=0,(out,err)
  assert (repo/'.pebble/index').read_bytes()==idx
  audit=run([cli,'fsck',repo],repo,env,False);assert b'incremental-audit-unborn-neutral-pack' in audit.stderr
  # Restore the test-owned original intent, then require strict recovery.
  target.write_bytes(original);run([cli,'resume-add',repo,d],repo,env,True);run([cli,'fsck',repo],repo,env,True)
  record({'case':'tampered-durable-intent','refused':True,'index_unchanged':True,'strict_recovery_verified':True,'error':err.decode(errors='replace')[-200:]})
 finally:
  if q.poll() is None:os.killpg(q.pid,signal.SIGKILL);q.communicate()
print('PASS',len(rows),'explicit sealed snapshot policy and strict-default groups')
