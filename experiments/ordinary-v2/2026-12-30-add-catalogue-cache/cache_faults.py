#!/usr/bin/env python3
"""Test-only pause seams for the ordinary ADD cache, never production binary or real repository."""
import errno,fcntl,hashlib,json,os,pathlib,select,shutil,subprocess as S,signal
import fixture,verify_raw_history as audit
P=pathlib.Path;folder=P(__file__).resolve().parent;root=folder.parent;out=folder/'cache-fault-results';out.mkdir();src=folder/'result-dec30-qualified'/'source';seed=folder/'result-dec30-qualified'/'seed.bin';diagnostic=root.parent/'pebble-add-catalog-fault-dec30'/'blood-port'/'add-workflow'/'pebble-native-add';release=root/'add-candidate-bundle'/'pebble-native-add';go=root/'go-verified-reader';codec=root/'base-bundle'/'pv2-codec'; env=fixture.environment(out/'home',out/'temp');cases=[]

def snap(repo):
 m=repo/'.pebble';return {str(p.relative_to(m)):fixture.digest(p) for p in m.rglob('*') if p.is_file()}
source=snap(src)
def new(name):
 w=out/name;w.mkdir();repo=w/'repo';shutil.copytree(src,repo);assert snap(repo)==source;fixture.change(repo,5,seed.stat().st_size);intent=w/'intent';intent.mkdir(mode=0o700);return repo,intent

def process(repo,intent,seam):
 p=S.Popen([str(diagnostic),'add',str(repo),str(intent),'--file','assets/scene.bin','--file','src/file000.py','--pause='+seam],cwd=repo,env=env,stdin=S.PIPE,stdout=S.PIPE,stderr=S.PIPE)
 rr,_,_=select.select([p.stdout],[],[],45);assert rr,(seam,p.poll());line=p.stdout.readline();assert line==f'PAUSED {seam}\n'.encode(),(line,p.poll());return p

def mutate(repo,kind):
 m=repo/'.pebble';pack=sorted(m.glob('pack-*.pack'))[0];idx=sorted(m.glob('pack-*.idx'))[0];ref=next((m/'refs').iterdir());
 if kind=='corrupt-pack-restored-mtime':
  st=pack.stat();withopen=pack.open('r+b');withopen.seek(100);b=withopen.read(1);withopen.seek(100);withopen.write(bytes([b[0]^1]));withopen.flush();os.fsync(withopen.fileno());withopen.close();os.utime(pack,ns=(st.st_atime_ns,st.st_mtime_ns));return
 if kind=='replace-index-same-bytes':
  q=idx.with_suffix('.foreign');q.write_bytes(idx.read_bytes());os.replace(q,idx);return
 if kind=='replace-ref-with-old-commit':
  data=ref.read_bytes();old=b'\5'+bytes.fromhex('10c1fbc3bbdddefc8aebe34524d01f8c485de481692c9655b37044b1a87c8a20');ref.write_bytes(data[:-33]+old);return
 if kind=='replace-worktree-guard':
  p=m/'worktree.guard';q=m/'worktree.guard.foreign';q.write_bytes(p.read_bytes());os.replace(q,p);return
 raise ValueError(kind)

for seam in ['cache-before','cache-after']:
 for kind in ['corrupt-pack-restored-mtime','replace-index-same-bytes','replace-ref-with-old-commit','replace-worktree-guard']:
  repo,intent=new(f'{seam}-{kind}');before=snap(repo);p=process(repo,intent,seam)
  try:
   mutate(repo,kind);mutated=snap(repo);stdout,stderr=p.communicate(b'x',timeout=90);assert p.returncode==1 and b'uncertain=false' in stderr and not stdout and snap(repo)==mutated and not list(intent.iterdir()),(seam,kind,p.returncode,stdout,stderr);cases.append({'seam':seam,'case':kind,'pass':True,'stderr':stderr.decode()});print('PASS',seam,kind,stderr.decode().strip(),flush=True)
  finally:
   if p.poll() is None:p.kill();p.communicate()
 for kind in ['both-guards-contended','kill-and-exact-retry']:
  repo,intent=new(f'{seam}-{kind}');before=snap(repo);p=process(repo,intent,seam)
  try:
   if kind=='both-guards-contended':
    for n in ['worktree.guard','write.guard']:
     with (repo/'.pebble'/n).open('rb') as guard:
      try:fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB);raise AssertionError('guard not held: '+n)
      except BlockingIOError:pass
    stdout,stderr=p.communicate(b'x',timeout=90);assert p.returncode==0 and b'OK staged' in stdout,(stdout,stderr)
   else:
    p.kill();p.communicate(timeout=15);assert p.returncode==-signal.SIGKILL and snap(repo)==before and not list(intent.iterdir());r=S.run([str(release),'add',str(repo),str(intent),'--file','assets/scene.bin','--file','src/file000.py'],cwd=repo,env=env,capture_output=True,timeout=90);assert r.returncode==0,(r.stdout,r.stderr)
   proof=audit.verify(repo,seed,5,allow_partial=True,check_worktree=False);assert proof['historical_file_hash_checks']==330 and proof['staged_file_hash_checks']==66
   for argv in ([str(codec),'fsck',str(repo)],[str(go),'fsck']):S.run(argv,cwd=repo,env=env,check=True,capture_output=True,timeout=90)
   cases.append({'seam':seam,'case':kind,'pass':True,'audit':proof});print('PASS',seam,kind,flush=True)
  finally:
   if p.poll() is None:p.kill();p.communicate()
assert snap(src)==source
(out/'report.json').write_text(json.dumps({'scope':'test-only instrumented cache before/after pause seam, disposable actual packed five-commit history; baseline source unchanged','cases':cases,'passed':len(cases)},indent=2)+'\n');print(len(cases),'passed',flush=True)
