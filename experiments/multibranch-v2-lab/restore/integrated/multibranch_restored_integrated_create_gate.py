"""Actual packed branch creation under explicit v2 marker, disposable fixtures."""
import argparse,hashlib,json,os,pathlib as P,shutil,subprocess,sys,tempfile,select,signal
r=P.Path(__file__).resolve().parent;t=r.parent/'pebble-toolchain-dec30';sys.path.insert(0,str(t/'add-audit'));import fixture
src=t/'add-audit/result-long1-reader-verified/source';legacy=(src/'.pebble/format').read_bytes();v2=b'pebble-format 2\nrequires incremental-integrity-v2\nrequires staging-v1\n';v1=v2.replace(b'integrity-v2',b'integrity-v1')
tool=r/'multibranch-restored-integrated-bundle/pebble-native-commit';codec=r/'multibranch-restored-integrated-bundle/pv2-codec'
def file(repo,name):return repo/'.pebble/refs'/(hashlib.sha256(name.encode()).hexdigest()+'.ref')
def reflink(repo,name):return file(repo,name).read_bytes()[-33:]
def wire(name,id):n=name.encode();return len(n).to_bytes(4,'big')+n+id
def snap(path,ignore_temp=False):
 return {x.relative_to(path).as_posix():hashlib.sha256(x.read_bytes()).hexdigest() for x in path.rglob('*') if x.is_file() and not(ignore_temp and x.name.startswith('.pebble-tmp-'))}
def run(cmd,w,env,ok=True,reason=None):
 q=subprocess.run(list(map(str,cmd)),cwd=w,env=env,capture_output=True,timeout=120);out=(q.stdout+q.stderr).decode(errors='replace')
 assert (q.returncode==0)==ok,(cmd,q.returncode,out)
 if reason:assert reason in out,(reason,out)
 return q
def create(repo,ip,name='heads/feature',*flags):return [tool,'branch-create',repo,ip,name,*flags]
def resume(repo,ip):return [tool,'branch-resume',repo,ip]
def kill(cmd,repo,env,seam):
 q=subprocess.Popen(list(map(str,cmd)),cwd=repo,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
 try:
  ready,_,_=select.select([q.stdout],[],[],90);assert ready,(seam,q.poll())
  line=q.stdout.readline();assert line==f'PAUSED {seam}\n'.encode(),(seam,line,q.poll(),q.stderr.read() if q.poll() is not None else None)
  os.killpg(q.pid,signal.SIGKILL);q.communicate(timeout=20)
 finally:
  if q.poll() is None:os.killpg(q.pid,signal.SIGKILL);q.communicate()
def fresh(w,marker=v2):
 w.mkdir();repo=w/'repo';shutil.copytree(src,repo);(repo/'.pebble/format').write_bytes(marker);ip=w/'intent';ip.mkdir(mode=0o700);return repo,ip
def verify(repo,expected,env):
 name='heads/feature';target=reflink(repo,'heads/main');assert file(repo,name).read_bytes()==wire(name,target)
 key=file(repo,name).relative_to(repo).as_posix()
 assert {k:v for k,v in snap(repo,True).items() if k!=key}==expected
 run([codec,'fsck',repo],repo,env)
 with tempfile.TemporaryDirectory() as d:
  cp=P.Path(d)/'copy';shutil.copytree(repo,cp);(cp/'.pebble/format').write_bytes(legacy);run([t/'go-verified-reader','fsck'],cp,env)
rows=[];frozen=snap(src)
with tempfile.TemporaryDirectory(prefix='pb-branch-create-') as d:
 w=P.Path(d);env=fixture.environment(w/'home',w/'scratch');env.pop('LD_PRELOAD',None)
 repo,ip=fresh(w/'normal');before=snap(repo,True)
 run(create(repo,ip),repo,env);assert (ip/'incremental-branch-intent.bin').read_bytes().startswith(b'PBIBRC2\0');verify(repo,before,env)
 old=snap(repo);oldintent=snap(ip);run(resume(repo,ip),repo,env);assert snap(repo)==old and snap(ip)==oldintent
 run(create(repo,ip),repo,env,False,'incremental-branch-cas');assert snap(repo)==old
 extra=w/'newintent';extra.mkdir(mode=0o700);run(create(repo,extra),repo,env,False,'incremental-branch-cas');assert snap(repo)==old and not snap(extra)
 for n in ('heads/Feature','heads/feature/sub','tags/no','heads/../bad'):
  run(create(repo,extra,n),repo,env,False);assert snap(repo)==old and not snap(extra)
 rows.append({'case':'normal','only_new_ref':True,'native_go_audit':True,'completed_retry':True,'duplicate_collision_invalid_refused':True})
 shutil.rmtree(repo.parent)
 for seam in ('bundle-before-publish','bundle-visible','bundle-durable','after-bundle','branch-before','branch-visible','branch-durable'):
  repo,ip=fresh(w/seam);before=snap(repo,True)
  kill(create(repo,ip,'heads/feature','--pause='+seam),repo,env,seam)
  if seam=='bundle-before-publish':
   assert not (ip/'incremental-branch-intent.bin').exists();run(resume(repo,ip),repo,env,False,'branch-intent-missing');run(create(repo,ip),repo,env)
  else:
   assert (ip/'incremental-branch-intent.bin').exists();run(resume(repo,ip),repo,env)
  verify(repo,before,env);old=snap(repo);oldintent=snap(ip);run(resume(repo,ip),repo,env);assert snap(repo)==old and snap(ip)==oldintent
  rows.append({'case':seam,'actual_kill':True,'exact_final':True,'idempotent':True});print(rows[-1],flush=True);shutil.rmtree(repo.parent)
 repo,ip=fresh(w/'stale');before=snap(repo,True);target=reflink(repo,'heads/main')
 kill(create(repo,ip,'heads/feature','--pause=after-bundle'),repo,env,'after-bundle')
 file(repo,'heads/other').write_bytes(wire('heads/other',target));old=snap(repo);run(resume(repo,ip),repo,env,False,'incremental-ref-intent-changed');assert snap(repo)==old;file(repo,'heads/other').unlink()
 # Wrong repository binding with byte-identical contents.
 wrong,wip=fresh(w/'wrong');shutil.copy2(ip/'incremental-branch-intent.bin',wip/'incremental-branch-intent.bin');old=snap(wrong);run(resume(wrong,wip),wrong,env,False,'branch-repository-or-pack-changed');assert snap(wrong)==old
 run(resume(repo,ip),repo,env);verify(repo,before,env)
 rows.append({'case':'stale','unrelated_ref_refused':True,'other_repo_refused':True,'exact_restored_resumed':True})
 repo,ip=fresh(w/'v1',v1);old=snap(repo);run(create(repo,ip),repo,env,False,'multibranch-marker-required');assert snap(repo)==old and not snap(ip)
 repo,ip=fresh(w/'pending');(ip/'incremental-add-intent.bin').write_bytes(b'x');old=snap(repo);run(create(repo,ip),repo,env,False,'branch-intent-conflict');assert snap(repo)==old
 rows.append({'case':'refusal','v1_refused':True,'conflicting_intent_refused':True})
assert frozen==snap(src)
(r/'multibranch-restored-integrated-create-gate.json').write_text(json.dumps({'rows':rows,'source_unchanged':True},indent=2)+'\n')
print('PASS',len(rows),'actual guarded branch create groups')
