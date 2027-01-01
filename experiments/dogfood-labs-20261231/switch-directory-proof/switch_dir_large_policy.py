"""Guarded v2 same-tree branch-switch: public route, actual kills, exact HEAD-only result."""
import pathlib as P, tempfile,subprocess,os,select,signal,hashlib,json,shutil,sys
r=P.Path(__file__).resolve().parent;t=r/'pebble-toolchain-dec30';sys.path.insert(0,str(t/'add-audit'));import fixture
import argparse
p=argparse.ArgumentParser();p.add_argument('--bundle',type=P.Path,required=True);p.add_argument('--report',type=P.Path,required=True);p.add_argument('--interposer',type=P.Path,required=True);a=p.parse_args();assert not a.report.exists()
b=a.bundle.resolve();cli=b/'pebble-blood'
def snap(w,ignore=False):return {f.relative_to(w).as_posix():hashlib.sha256(f.read_bytes()).hexdigest() for f in w.rglob('*') if f.is_file() and not(ignore and f.name.startswith('.pebble-tmp-'))}
def run(args,w,env,ok=True,reason=None):
 q=subprocess.run([str(cli),*map(str,args)],cwd=w,env=env,capture_output=True,timeout=90);out=(q.stdout+q.stderr).decode(errors='replace')
 assert (q.returncode==0)==ok,(args,q.returncode,out)
 if reason:assert reason in out,(reason,out)
 return q.stdout
def kill(args,w,env,seam):
 q=subprocess.Popen([str(cli),*map(str,args)],cwd=w,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
 try:
  ready,_,_=select.select([q.stdout],[],[],30);assert ready,(seam,q.poll());line=q.stdout.readline();assert line==f'PAUSED {seam}\n'.encode(),(line,q.poll(),q.stderr.read() if q.poll() is not None else b'');os.killpg(q.pid,signal.SIGKILL);q.communicate(timeout=15)
 finally:
  if q.poll() is None:os.killpg(q.pid,signal.SIGKILL);q.communicate()
def commit(w,repo,env,i):
 a=w/f'a{i}';c=w/f'c{i}';a.mkdir(mode=0o700);c.mkdir(mode=0o700)
 names=['a.txt']+[f'src/f{k:04}.py' for k in range(128)] if i==0 else ['a.txt']
 run(['add',repo,a,*[v for f in names for v in ('--file',f)]],repo,env);run(['commit',repo,c,*fixture.identity(i,f'switch {i}')],repo,env)
def create_fixture(w,env):
 w.mkdir();repo=w/'repo';repo.mkdir();run(['fast-init-branches'],repo,env)
 (repo/'a.txt').write_bytes(b'original\n');(repo/'src').mkdir()
 for k in range(128):(repo/f'src/f{k:04}.py').write_bytes(f'original {k}\n'.encode())
 commit(w,repo,env,0)
 br=w/'br';br.mkdir(mode=0o700);run(['branch-create',repo,br,'heads/feature'],repo,env)
 (repo/'untracked').write_bytes(b'preserved\n')
 ip=w/'switch';ip.mkdir(mode=0o700)
 return repo,ip
def verify(repo,ip,before,env):
 assert (repo/'.pebble/HEAD').read_bytes()==b'ref: heads/feature\n'
 assert {k:v for k,v in snap(repo,True).items() if k!='.pebble/HEAD'}=={k:v for k,v in before.items() if k!='.pebble/HEAD'}
 run(['fsck',repo],repo,env);old=snap(repo);intent=snap(ip);run(['branch-switch-resume',repo,ip],repo,env);assert old==snap(repo) and intent==snap(ip)
rows=[]
with tempfile.TemporaryDirectory(prefix='pb-switch-') as d:
 w=P.Path(d);env=fixture.environment(w/'home',w/'tmp')
 repo,ip=create_fixture(w/'normal',env);before=snap(repo,True)
 run(['branch-switch',repo,ip,'heads/feature'],repo,env);verify(repo,ip,before,env);assert (ip/'incremental-switch-intent.bin').read_bytes().startswith(b'PBISWT2\0')
 back=w/'back';back.mkdir(mode=0o700);run(['branch-switch',repo,back,'heads/main'],repo,env);assert snap(repo,True)==before
 rows.append({'case':'normal','head_only':True,'full_audit':True,'reverse_exact':True,'untracked_preserved':True});shutil.rmtree(repo.parent)
 for seam in ('bundle-before-publish','bundle-visible','bundle-durable','after-bundle','switch-before','switch-visible','switch-durable'):
  repo,ip=create_fixture(w/seam,env);before=snap(repo,True)
  kill(['branch-switch',repo,ip,'heads/feature','--pause='+seam],repo,env,seam)
  if seam=='bundle-before-publish':
   run(['branch-switch-resume',repo,ip],repo,env,False,'switch-intent-missing');run(['branch-switch',repo,ip,'heads/feature'],repo,env)
  else:run(['branch-switch-resume',repo,ip],repo,env)
  verify(repo,ip,before,env);rows.append({'case':seam,'actual_kill':True,'head_only':True,'exact_retry':True});print(rows[-1],flush=True);shutil.rmtree(repo.parent)
 repo,ip=create_fixture(w/'dirty',env);(repo/'a.txt').write_bytes(b'dirty\n');before=snap(repo);run(['branch-switch',repo,ip,'heads/feature'],repo,env,False,'switch-dirty-tracked');assert snap(repo)==before and not snap(ip)
 (repo/'a.txt').unlink();before=snap(repo);run(['branch-switch',repo,ip,'heads/feature'],repo,env,False,'switch-dirty-tracked');assert snap(repo)==before and not snap(ip)
 (repo/'a.txt').write_bytes(b'new committed\n');commit(w/'dirty',repo,env,1);before=snap(repo);run(['branch-switch',repo,ip,'heads/feature'],repo,env,False,'switch-different-tree-unsupported');assert snap(repo)==before and not snap(ip)
 rows.append({'case':'dirty/different','dirty_refused':True,'missing_refused':True,'different_tree_refused':True})
 repo,ip=create_fixture(w/'stale',env);before=snap(repo,True);kill(['branch-switch',repo,ip,'heads/feature','--pause=after-bundle'],repo,env,'after-bundle')
 ref=repo/'.pebble/refs'/(hashlib.sha256(b'heads/feature').hexdigest()+'.ref');raw=ref.read_bytes();ref.unlink();pre=snap(repo)
 run(['branch-switch-resume',repo,ip],repo,env,False);assert snap(repo)==pre;ref.write_bytes(raw)
 run(['branch-switch-resume',repo,ip],repo,env);verify(repo,ip,before,env)
 rows.append({'case':'stale','ref_removal_refused':True,'restored_resumes':True})
 # Explicit >128 selected path alias and actual mid-proof mutation; branch HEAD and intent untouched.
 repo,ip=create_fixture(w/'namespace-alias',env);(repo/'src/F0000.PY').write_bytes(b'case alias')
 before=snap(repo);run(['branch-switch',repo,ip,'heads/feature'],repo,env,False);assert snap(repo)==before and not snap(ip)
 rows.append({'case':'large selected case alias','refused':True,'unchanged':True})
 repo,ip=create_fixture(w/'mid-proof-alias',env);before={k:v for k,v in snap(repo).items() if k.startswith('.pebble/')}
 q=subprocess.run([str(cli),'branch-switch',str(repo),str(ip),'heads/feature'],cwd=repo,env={**env,'LD_PRELOAD':str(a.interposer.resolve()),'PEBBLE_DIFF_LAB_MUTATE':'f0000.py'},capture_output=True,timeout=90)
 after={k:v for k,v in snap(repo).items() if k.startswith('.pebble/')}
 print({'actual_alias':(repo/'src/F0000.PY').is_file(),'returncode':q.returncode,'stdout':q.stdout.decode(errors='replace'),'stderr':q.stderr.decode(errors='replace'),'changed_metadata':[k for k in sorted(set(before)|set(after)) if before.get(k)!=after.get(k)],'intent':list(snap(ip))},flush=True)
 assert q.returncode!=0 and not q.stdout and (repo/'src/F0000.PY').is_file() and after==before
 retained=snap(ip)
 # Mutation may land after the valid durable intent is installed but before HEAD publication.
 # Accept only a canonical pending intent (not ignored), refuse resume while the alias exists,
 # and prove exact HEAD-only recovery after removing the test-owned alias.
 if retained:
  assert set(retained)=={'incremental-switch-intent.bin'} and (ip/'incremental-switch-intent.bin').read_bytes().startswith(b'PBISWT2\0')
  frozen=snap(repo);run(['branch-switch-resume',repo,ip],repo,env,False)
  assert snap(repo)==frozen and snap(ip)==retained
 (repo/'src/F0000.PY').unlink();original=snap(repo,True);run(['fsck',repo],repo,env)
 if retained:run(['branch-switch-resume',repo,ip],repo,env)
 else:run(['branch-switch',repo,ip,'heads/feature'],repo,env)
 verify(repo,ip,original,env)
 rows.append({'case':'large mid-proof alias','actual_mutation':True,'refused':True,'metadata_unchanged':True,'intent_retained':bool(retained),'exact_recovery':True})
 repo,ip=create_fixture(w/'unicode-fallback',env);(repo/'src/é-untracked.txt').write_bytes(b'stay')
 before=snap(repo,True);run(['branch-switch',repo,ip,'heads/feature'],repo,env);verify(repo,ip,before,env)
 rows.append({'case':'large Unicode untracked fallback','exact_head_only':True})
a.report.write_text(json.dumps({'rows':rows,'scope':'public commands in synthetic fixtures, same-tree only'},indent=2)+'\n');print('PASS',len(rows),'actual branch-switch groups')
