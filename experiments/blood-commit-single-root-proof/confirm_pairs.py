#!/usr/bin/env python3
"""Second independent paired timing group; fresh synthetic clones, verify before removing each."""
import argparse,hashlib,json,os,pathlib,random,shutil,statistics,subprocess,sys,tempfile,time
P=pathlib.Path;p=argparse.ArgumentParser()
for k in ('base','candidate','template','seed','benchmark','go','out'):p.add_argument('--'+k,type=P,required=True)
p.add_argument('--pairs',type=int,default=7);a=p.parse_args();sys.path.insert(0,str(a.benchmark));import fixture,verify_raw_history as audit
bins={'base':a.base.resolve(),'candidate':a.candidate.resolve()}
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def meta(r):
 m=r/'.pebble';return {p.relative_to(m).as_posix():digest(p) for p in m.rglob('*') if p.is_file() and not p.is_symlink() and not p.name.endswith('.guard') and not p.relative_to(m).as_posix().startswith('worktree-')}
def must(cmd,cwd,env):
 q=subprocess.run(list(map(str,cmd)),cwd=cwd,env=env,capture_output=True,timeout=120);assert q.returncode==0,(q.args,q.returncode,q.stderr);return q.stdout.decode()
assert 3<=a.pairs<=9;a.out.mkdir();hashes={k:{p.name:digest(p) for p in b.parent.iterdir() if p.is_file()} for k,b in bins.items()};assert [k for k in hashes['base'] if hashes['base'][k]!=hashes['candidate'][k]]==['pebble-native-commit'];source=a.template;staged=meta(source);asset=digest(source/'assets/scene.bin');order=[False]*(a.pairs//2)+[True]*(a.pairs-a.pairs//2);random.Random(202612290514).shuffle(order);ref=None
report={'scope':'Independent confirmation group, full native repeat commit (16 MiB sixth revision), fresh identical staged source, candidate single prospective branch only; timed external intent creation and all required phases, verification outside timing, identical hardware, balanced seeded randomized order; no Git/Go timing','hashes':hashes,'go_sha256':digest(a.go),'staged_metadata':staged,'staged_asset':asset,'trials':[],'pairs':[],'verified':False}
def save():(a.out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
save()
for j,flip in enumerate(order,1):
 pair=[]
 for v in (['candidate','base'] if flip else ['base','candidate']):
  root=a.out/f'{v}-{j}';root.mkdir();repo=root/'repo';shutil.copytree(source,repo);assert meta(repo)==staged and digest(repo/'assets/scene.bin')==asset;env=fixture.environment(root/'home',root/'tmp');ci=root/'commit';argv=[str(bins[v]),'commit',str(repo),str(ci),*fixture.identity(5,'edit 5')]
  with tempfile.TemporaryFile() as stdout,tempfile.TemporaryFile() as stderr:
   start=time.monotonic();ci.mkdir();task=subprocess.Popen(argv,cwd=repo,env=env,stdout=stdout,stderr=stderr);deadline=start+180
   while True:
    pid,status,usage=os.wait4(task.pid,os.WNOHANG)
    if pid:break
    if time.monotonic()>deadline:task.kill();os.wait4(task.pid,0);raise RuntimeError('commit timeout')
    time.sleep(.005)
   elapsed=time.monotonic()-start;task.returncode=os.waitstatus_to_exitcode(status);stdout.seek(0);stderr.seek(0);out=stdout.read();err=stderr.read()
  row={'variant':v,'trial':j,'elapsed_s':elapsed,'rss_kib':usage.ru_maxrss,'user_cpu_s':usage.ru_utime,'system_cpu_s':usage.ru_stime,'exit':task.returncode,'stdout':out.decode(),'stderr':err.decode()};assert task.returncode==0 and out.startswith(b'OK mode=new ') and b'file_syncs=32 directory_syncs=6' in out;pair.append((root,row));print(v,j,round(elapsed,4),flush=True)
 # Verification outside both paired timings. Record persistent independent audit
 # before removing exactly our freshly created disposable copies.
 for root,row in pair:
  repo=root/'repo';data=meta(repo);ref=ref or data;assert data==ref;row['raw_history']=audit.verify(repo,a.seed,5);assert row['raw_history']['historical_file_hash_checks']==396;venv=fixture.environment(root/'verify-home',root/'verify-tmp');row['go_fsck']=must([a.go,'fsck'],repo,venv);row['blood_fsck']=must([bins[row['variant']],'fsck',repo],repo,venv);row['verified']=True;report['trials'].append(row);save()
 b=next(row for _,row in pair if row['variant']=='base');c=next(row for _,row in pair if row['variant']=='candidate');assert b['stdout']==c['stdout'];report['pairs'].append({'trial':j,'order':[x['variant'] for _,x in pair],'relative_latency':c['elapsed_s']/b['elapsed_s'],'relative_cpu':c['user_cpu_s']/b['user_cpu_s']});save()
 for root,row in pair:assert row['verified'] and root.parent==a.out and not root.is_symlink();shutil.rmtree(root)
report['summary']={v:{k:{'samples':[r[k] for r in report['trials'] if r['variant']==v],'median':statistics.median(r[k] for r in report['trials'] if r['variant']==v)}for k in ('elapsed_s','rss_kib','user_cpu_s','system_cpu_s')}for v in bins};report['verified']=len(report['trials'])==2*a.pairs and all(r['verified'] for r in report['trials']);save();print('paired confirmed',report['summary'],flush=True)
