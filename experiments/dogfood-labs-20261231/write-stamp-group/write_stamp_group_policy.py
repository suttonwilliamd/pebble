"""Differential disposable actual ADD parent-stamp group tests."""
import argparse,hashlib,json,os,pathlib,select,shutil,signal,subprocess,sys,tempfile
P=pathlib.Path;p=argparse.ArgumentParser();p.add_argument('--base',type=P,required=True);p.add_argument('--candidate',type=P,required=True);p.add_argument('--audit-dir',type=P,required=True);p.add_argument('--interposer',type=P,required=True);p.add_argument('--report',type=P,required=True);a=p.parse_args();assert not a.report.exists()
base=a.base.resolve();candidate=a.candidate.resolve();interposer=a.interposer.resolve();sys.path.insert(0,str(a.audit_dir.resolve()));import fixture
rows=[]
def snap(repo):return {x.relative_to(repo).as_posix():hashlib.sha256(x.read_bytes()).hexdigest() for x in sorted(repo.rglob('*')) if x.is_file() and not x.is_symlink()}
def run(cmd,repo,env):return subprocess.run(list(map(str,cmd)),cwd=repo,env=env,capture_output=True,timeout=120)
def must(q):assert q.returncode==0,(q.args,q.returncode,q.stderr[-1000:]);return q.stdout
def setup(w,name,layout,env):
 d=w/name;d.mkdir();repo=d/'repo';repo.mkdir();intent=d/'intent';intent.mkdir(mode=0o700)
 paths=[(f'src/d{i//8:03}/f{i:04}.py' if layout=='nested' else f'src/f{i:04}.py') for i in range(160)]
 for i,n in enumerate(paths):
  q=repo/n;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(f'file {i}\n'.encode())
 must(run([base,'fast-init-branches'],repo,env))
 return repo,intent,paths
def cmd(cli,repo,intent,paths,*extra):return [cli,'add',repo,intent,*[x for n in paths for x in ('--file',n)],*extra]
def mark(case,**kw):
 rows.append(dict(case=case,**kw));a.report.write_text(json.dumps({'rows':rows},indent=2)+'\n');print(rows[-1],flush=True)
with tempfile.TemporaryDirectory(prefix='pebble-write-stamp-group-') as td:
 w=P(td);env=fixture.environment(w/'home',w/'tmp')
 for layout in ('nested','flat'):
  for case in ('clean','missing-leaf','symlink-parent','alias-leaf','shuffled-selection'):
   out={};observed={}
   for lane,cli in [('base',base),('candidate',candidate)]:
    repo,d,paths=setup(w,f'{layout}-{case}-{lane}',layout,env)
    parent=(repo/paths[0]).parent
    if case=='missing-leaf':(repo/paths[3]).unlink()
    if case=='symlink-parent':
     backup=parent.with_name(parent.name+'.detached');parent.rename(backup);parent.symlink_to(backup,target_is_directory=True)
    if case=='alias-leaf':(parent/'F0000.PY').write_bytes(b'alias')
    if case=='shuffled-selection':paths=paths[::2]+paths[1::2]
    before=snap(repo);q=run(cmd(cli,repo,d,paths),repo,env)
    ok=q.returncode==0;observed[lane]=ok
    if case!='shuffled-selection':assert ok==(case=='clean'),(layout,case,lane,q.stderr)
    if ok:
     must(run([base,'fsck',repo],repo,env));out[lane]={k:v for k,v in snap(repo).items() if k.startswith('.pebble/')}
    else:assert snap(repo)==before,(case,lane,'unexpected mutation')
   assert observed['base']==observed['candidate'],(layout,case,observed)
   if observed['base']:assert out['base']==out['candidate'],(layout,case,'different exact native bytes')
   mark(f'{layout}-{case}',accepted=observed['base'],exact_native_state=observed['base'])
  for lane,cli in [('base',base),('candidate',candidate)]:
   repo,d,paths=setup(w,f'{layout}-parent-race-{lane}',layout,env);parent=(repo/paths[0]).parent;backup=parent.with_name(parent.name+'.detached')
   before=snap(repo)
   q=run(cmd(cli,repo,d,paths),repo,{**env,'LD_PRELOAD':str(interposer),'PEBBLE_STAMP_PARENT':str(parent.resolve()),'PEBBLE_STAMP_LEAF':'f0000.py'})
   assert parent.is_symlink() and backup.is_dir(),(layout,lane,'actual parent mutation missed',q.stderr)
   assert q.returncode!=0,(layout,lane,q.stdout,q.stderr)
   parent.unlink();backup.rename(parent)
   assert snap(repo)==before,(layout,lane,'unexpected repository mutation after undoing test-only mutation')
   must(run([base,'fsck',repo],repo,env));mark(f'{layout}-parent-open-race-{lane}',refused=True,actual_mutation=True,index_unchanged=True)
assert len(rows)==14
print('PASS',len(rows),'actual grouped parent stamp policy cases')
