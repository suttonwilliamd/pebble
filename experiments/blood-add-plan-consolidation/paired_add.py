#!/usr/bin/env python3
"""Fresh disposable same-source actual native add. Timed selected two-file edit,
independent raw history and staged tree proof, native and frozen Go fsck."""
import argparse,hashlib,json,os,pathlib as P,random,shutil,statistics as S,subprocess as SP,sys,tempfile,time
p=argparse.ArgumentParser()
for k in ('base','candidate','history','seed','benchmark','go','out'):p.add_argument('--'+k,type=P.Path,required=True)
p.add_argument('--pairs',type=int,default=3);p.add_argument('--order-seed',type=int,default=20261229);p.add_argument('--profile',type=P.Path);a=p.parse_args()
sys.path.insert(0,str(a.benchmark));import fixture,verify_raw_history as audit
bins={'base':a.base.resolve(),'candidate':a.candidate.resolve()}
def sha(f):
 with f.open('rb') as q:return hashlib.file_digest(q,'sha256').hexdigest()
def meta(r):
 m=r/'.pebble';return {f.relative_to(m).as_posix():sha(f) for f in m.rglob('*') if f.is_file() and not f.is_symlink() and not f.name.endswith('.guard')}
def work(r):return {f.relative_to(r).as_posix():sha(f) for f in r.rglob('*') if f.is_file() and '.pebble' not in f.relative_to(r).parts}
def intent(f):
 b=f.read_bytes();assert b[:8]==b'PBADD\0\0\1' and hashlib.sha256(b[:-32]).digest()==b[-32:];n=int.from_bytes(b[40:48],'big');m=int.from_bytes(b[48:56],'big');assert 56+n+m+32==len(b)
 return dict(sidecar_sha256=hashlib.sha256(b[56:56+n]).hexdigest(),batch_sha256=hashlib.sha256(b[56+n:-32]).hexdigest(),sidecar_bytes=n,batch_bytes=m)
def run(cmd,cwd,env):
 q=SP.run(list(map(str,cmd)),cwd=cwd,env=env,capture_output=True,timeout=120);assert q.returncode==0,(q.args,q.returncode,q.stderr);return q.stdout.decode()
assert a.pairs>=1 and a.pairs<=9
a.out.mkdir();hashes={k:{f.name:sha(f) for f in b.parent.iterdir() if f.is_file()} for k,b in bins.items()};assert [k for k in hashes['base'] if hashes['base'][k]!=hashes['candidate'][k]]==['pebble-native-add']
expected=meta(a.history);w=work(a.history);report={'scope':'Actual repeat public add, sixth revision 16 MiB deterministic 4096-byte XOR edit and one appended source line, same opt-in large ROCK; independent prior history and staged tree, native and frozen Go fsck, exact metadata/inner intent/working bytes parity. Only add timed includes external intent directory creation; fresh serial randomized pairs, no commit time or Git claim.','hashes':hashes,'go_sha256':sha(a.go),'fixture':expected,'trials':[],'pairs':[],'verified':False}
def save():(a.out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
save();orders=[False]*(a.pairs//2)+[True]*(a.pairs-a.pairs//2);random.Random(a.order_seed).shuffle(orders);ref=None
for i,flip in enumerate(orders,1):
 pair=[]
 for k in (['candidate','base'] if flip else ['base','candidate']):
  with tempfile.TemporaryDirectory(prefix='pebble-add-plan-pair-') as t:
   root=P.Path(t);r=root/'repo';shutil.copytree(a.history,r);assert meta(r)==expected and work(r)==w
   fixture.change(r,5,16<<20);edited=work(r);want=audit.fixture_expected(a.seed,5)[-1];assert all(edited[f]==v for f,v in want.items())
   env=fixture.environment(root/'home',root/'tmp')
   if a.profile:env.update(LD_PRELOAD=str(a.profile.resolve()),PEBBLE_IO_PROFILE=str(a.out/f'{k}.json'))
   d=root/'intent'
   with tempfile.TemporaryFile() as out,tempfile.TemporaryFile() as err:
    t0=time.monotonic();d.mkdir();q=SP.Popen([bins[k],'add',str(r),str(d),'--file','assets/scene.bin','--file','src/file000.py'],cwd=r,env=env,stdout=out,stderr=err)
    pid,status,u=os.wait4(q.pid,0);elapsed=time.monotonic()-t0;q.returncode=os.waitstatus_to_exitcode(status);out.seek(0);err.seek(0);stdout=out.read().decode();stderr=err.read().decode()
   assert q.returncode==0,(k,q.returncode,stdout,stderr);assert work(r)==edited
   audit_result=audit.verify(r,a.seed,5,allow_partial=True,check_worktree=False);assert audit_result['historical_file_hash_checks']==330 and audit_result['staged_file_hash_checks']==66 and not audit_result['index_neutral']
   venv=fixture.environment(root/'verify-home',root/'verify-tmp');g=run([a.go,'fsck'],r,venv);native=run([bins[k],'fsck',r],r,venv)
   state=meta(r);iv=intent(d/'intent.bin');sig=(state,iv,edited,stdout,stderr,g,native);ref=ref or sig;assert ref==sig
   row={'variant':k,'trial':i,'elapsed_s':elapsed if not a.profile else None,'user_cpu_s':u.ru_utime,'system_cpu_s':u.ru_stime,'rss_kib':u.ru_maxrss,'stdout':stdout,'stderr':stderr,'go_fsck':g,'native_fsck':native,'intent':iv,'metadata_sha256':hashlib.sha256(json.dumps(state,sort_keys=True).encode()).hexdigest(),'audit':audit_result,'verified':True}
   report['trials'].append(row);pair.append(row);save();print(k,i,round(elapsed,4),flush=True)
 b=next(r for r in pair if r['variant']=='base');c=next(r for r in pair if r['variant']=='candidate');report['pairs'].append({'order':[r['variant'] for r in pair],'relative_latency':c['elapsed_s']/b['elapsed_s'] if not a.profile else None,'relative_cpu':c['user_cpu_s']/b['user_cpu_s']});save()
report['verified']=True
if not a.profile:report['summary']={k:{m:S.median(x[m] for x in report['trials'] if x['variant']==k)for m in ('elapsed_s','user_cpu_s','system_cpu_s','rss_kib')}for k in bins}
save();print(report.get('summary'),flush=True)
