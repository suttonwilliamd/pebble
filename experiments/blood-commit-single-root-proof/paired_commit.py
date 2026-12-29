#!/usr/bin/env python3
"""Strict identical staged-history repeat-commit paired diagnostic, release timing only by approval."""
import argparse,hashlib,json,os,pathlib,random,shutil,statistics,subprocess,sys,tempfile,time
P=pathlib.Path
p=argparse.ArgumentParser();p.add_argument('--base',type=P,required=True);p.add_argument('--candidate',type=P,required=True);p.add_argument('--fixture',type=P,required=True);p.add_argument('--benchmark',type=P,required=True);p.add_argument('--go',type=P,required=True);p.add_argument('--out',type=P,required=True);p.add_argument('--mode',choices=('prepare','timing','verify'),required=True);p.add_argument('--approved-timing',action='store_true');a=p.parse_args();sys.path.insert(0,str(a.benchmark));import fixture,verify_raw_history as audit
bins={'base':a.base.resolve(),'candidate':a.candidate.resolve()}
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def meta(r):
 m=r/'.pebble';return {p.relative_to(m).as_posix():digest(p) for p in m.rglob('*') if p.is_file() and not p.is_symlink() and not p.name.endswith('.guard') and not p.relative_to(m).as_posix().startswith('worktree-')}
def run(exe,*args,cwd=None,env=None):
 q=subprocess.run([exe,*map(str,args)],cwd=cwd,env=env,capture_output=True,timeout=180);assert q.returncode==0,(q.args,q.returncode,q.stderr);return q.stdout
hashes={k:{p.name:digest(p) for p in v.parent.iterdir() if p.is_file()}for k,v in bins.items()};assert set(hashes['base'])==set(hashes['candidate']) and [k for k in hashes['base'] if hashes['base'][k]!=hashes['candidate'][k]]==['pebble-native-commit']
if a.mode=='prepare':
 a.out.mkdir(parents=True,exist_ok=False);source=a.out/'template';shutil.copytree(a.fixture/'new-1/repo',source);fixture.change(source,5,1<<24);stage=a.out/'add';stage.mkdir();env=fixture.environment(a.out/'home',a.out/'tmp');run(bins['base'],'add',source,stage,'--file','assets/scene.bin','--file','src/file000.py',env=env)
 d={'scope':'full public repeat commit only, exact bytes of identical staged sixth revision copied from prior large-policy 16MiB five-revision history; current source ccf4bb9c plus the existing opt-in large-policy add, strict identical single prospective root semantic proof sharing; all exact physical byte checkpoints retained. Three fresh randomized interleaved clones each, all required commit phases and external intent creation measured, preparation and verification excluded; no Go/Git timing.','hashes':hashes,'staged_metadata':meta(source),'staged_asset':digest(source/'assets/scene.bin'),'trials':[],'timing_complete':False,'verified':False}
 (a.out/'report.json').write_text(json.dumps(d,indent=2)+'\n');print('prepared identical staged history');sys.exit(0)
d=json.loads((a.out/'report.json').read_text());assert d['hashes']==hashes;source=a.out/'template';assert meta(source)==d['staged_metadata'] and digest(source/'assets/scene.bin')==d['staged_asset']
if a.mode=='timing':
 assert a.approved_timing and not d['trials'];rng=random.Random(20261228)
 for j in range(1,4):
  order=list(bins);rng.shuffle(order)
  for v in order:
   root=a.out/f'{v}-{j}';root.mkdir();repo=root/'repo';shutil.copytree(source,repo);assert meta(repo)==d['staged_metadata'] and digest(repo/'assets/scene.bin')==d['staged_asset'];env=fixture.environment(root/'home',root/'tmp');ci=root/'commit';argv=[bins[v],'commit',repo,ci,*fixture.identity(5,'edit 5')]
   with tempfile.TemporaryFile() as stdout,tempfile.TemporaryFile() as stderr:
    start=time.monotonic();ci.mkdir();task=subprocess.Popen(argv,cwd=repo,env=env,stdout=stdout,stderr=stderr);deadline=start+180
    while True:
     pid,status,usage=os.wait4(task.pid,os.WNOHANG)
     if pid:break
     if time.monotonic()>deadline:task.kill();os.wait4(task.pid,0);raise RuntimeError('commit timed out')
     time.sleep(.005)
    elapsed=time.monotonic()-start;task.returncode=os.waitstatus_to_exitcode(status);stdout.seek(0);stderr.seek(0);out=stdout.read();err=stderr.read()
   row={'variant':v,'trial':j,'elapsed_s':elapsed,'rss_kib':usage.ru_maxrss,'user_cpu_s':usage.ru_utime,'system_cpu_s':usage.ru_stime,'exit':task.returncode,'stdout':out.decode(),'stderr':err.decode()};d['trials'].append(row);(a.out/'report.json').write_text(json.dumps(d,indent=2)+'\n');assert task.returncode==0 and out.startswith(b'OK mode=new '),row;print(row,flush=True)
 d['timing_complete']=True;d['summary']={v:{k:{'samples':[r[k]for r in d['trials'] if r['variant']==v],'median':statistics.median(r[k]for r in d['trials']if r['variant']==v)} for k in ('elapsed_s','rss_kib','user_cpu_s','system_cpu_s')}for v in bins};(a.out/'report.json').write_text(json.dumps(d,indent=2)+'\n');print('TIMING COMPLETE, release exclusive slot; verify later');sys.exit(0)
assert d['timing_complete'] and len(d['trials'])==6
reference=None
for r in d['trials']:
 root=a.out/f"{r['variant']}-{r['trial']}";repo=root/'repo';data=meta(repo);reference=reference or data;assert data==reference
 r['raw_history']=audit.verify(repo,a.fixture/'seed.bin',5);r['go_fsck']=run(a.go,'fsck',cwd=repo,env=fixture.environment(root/'verify-home-latest',root/'verify-tmp-latest')).decode();r['verified']=True;assert r['raw_history']['historical_file_hash_checks']==396
 d['verified']=all(x.get('verified') for x in d['trials']);(a.out/'report.json').write_text(json.dumps(d,indent=2)+'\n')
print('Six exact identical metadata and full historical audits, adopted Go fsck passed.')
