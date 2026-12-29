#!/usr/bin/env python3
"""Un-timed, diagnostic matched public repeat-commit counts; fresh synthetic six-history copies."""
import argparse,hashlib,json,os,pathlib,re,shutil,subprocess,sys,tempfile,time
P=pathlib.Path
p=argparse.ArgumentParser();p.add_argument('--base',type=P,required=True);p.add_argument('--candidate',type=P,required=True);p.add_argument('--fixture',type=P,required=True);p.add_argument('--benchmark',type=P,required=True);p.add_argument('--go',type=P,required=True);p.add_argument('--out',type=P,required=True);p.add_argument('--interposer',type=P,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
sys.path.insert(0,str(a.benchmark));import fixture,verify_raw_history as audit
r={'scope':'diagnostic wrapped libc counts only; exact identical previous 16 MiB five-revision large-policy history, sixth deterministic 4096-byte edit and source append; same baseline public add untimed, whole public commit instrumented, exact Go compatibility and independent raw audit afterwards; no uninstrumented timing claims','trials':{},'verified':False}
def run(exe,*args,cwd=None,env=None):
 q=subprocess.run([exe,*map(str,args)],cwd=cwd,env=env,capture_output=True,timeout=180);assert q.returncode==0,(q.args,q.returncode,q.stderr[-300:]);return q.stdout
for label,b in [('base',a.base),('candidate',a.candidate)]:
 root=a.out/label;root.mkdir();repo=root/'repo';shutil.copytree(a.fixture/'new-1/repo',repo);fixture.change(repo,5,1<<24);add=root/'add';add.mkdir();ci=root/'commit';ci.mkdir()
 env=fixture.environment(root/'home',root/'tmp');run(a.base,'add',repo,add,'--file','assets/scene.bin','--file','src/file000.py',env=env)
 e={**env,'LD_PRELOAD':str(a.interposer),'PEBBLE_IO_PROFILE':str(root/'counts.json')}
 with tempfile.TemporaryFile() as stdout,tempfile.TemporaryFile() as stderr:
  task=subprocess.Popen([b,'commit',repo,ci,*fixture.identity(5,'edit 5')],env=e,stdout=stdout,stderr=stderr)
  deadline=time.monotonic()+180
  while True:
   pid,status,usage=os.wait4(task.pid,os.WNOHANG)
   if pid:break
   if time.monotonic()>deadline:task.kill();os.wait4(task.pid,0);raise RuntimeError('diagnostic timed out')
   time.sleep(.02)
  task.returncode=os.waitstatus_to_exitcode(status);stdout.seek(0);stderr.seek(0);out=stdout.read();assert task.returncode==0,stderr.read()
  (root/'rss-kib.txt').write_text(str(usage.ru_maxrss))
 counts=json.loads((root/'counts.json').read_text());go_fsck=run(a.go,'fsck',cwd=repo,env=env).decode();v=audit.verify(repo,a.fixture/'seed.bin',5)
 r['trials'][label]={'commit_stdout':out.decode(),'counts':counts,'rss_kib_instrumented':int((root/'rss-kib.txt').read_text().strip()),'pack_bytes':sum(x['bytes'] for k,x in counts.items() if k in ('pread/pack_data','read/pack_data')),'pack_preads':counts.get('pread/pack_data',{}).get('calls',0),'pack_reads':counts.get('read/pack_data',{}).get('calls',0),'pack_opens':sum(x['calls'] for k,x in counts.items() if k in ('open/pack_data','openat/pack_data')),'fsync_calls':sum(x['calls'] for k,x in counts.items() if k.startswith('fsync/')),'go_fsck':go_fsck,'raw_history':v};print(label,{k:v for k,v in r['trials'][label].items() if k not in ('counts','raw_history')},flush=True)
 (a.out/'report.json').write_text(json.dumps(r,indent=2)+'\n')
def metadata(repo):
 m=repo/'.pebble';return {p.relative_to(m).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in m.rglob('*') if p.is_file() and not p.is_symlink() and not p.name.endswith('.guard') and not p.relative_to(m).as_posix().startswith('worktree-')}
x,y=[a.out/k/'repo' for k in ('base','candidate')];assert metadata(x)==metadata(y);assert audit.raw_objects(x)==audit.raw_objects(y);r['verified']=True;(a.out/'report.json').write_text(json.dumps(r,indent=2)+'\n')
