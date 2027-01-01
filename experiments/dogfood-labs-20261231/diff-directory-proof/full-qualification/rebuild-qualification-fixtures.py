import pathlib,subprocess,shutil,sys,json,random
from pathlib import Path as P
r=P(__file__).resolve().parent;aud=r/'pebble-toolchain-dec30/add-audit';sys.path.insert(0,str(aud));import fixture,verify_raw_history_bootstrap as audit
b=r/'baseline-bundle/pebble-blood';go=r/'go-verified-reader'
def run(args,repo,env):
 q=subprocess.run(list(map(str,args)),cwd=repo,env=env,capture_output=True,timeout=240);assert q.returncode==0,(args,q.stderr[-1000:]);return q.stdout
for label,mib,rev,probe in [('result-long1-reader-verified',1,20,'probe-long1'),('result-dec30-qualified',16,5,'probe-default16')]:
 d=aud/label;d.mkdir();src=d/'source';seed=d/'seed.bin';seed.write_bytes(random.Random(fixture.SEED).randbytes(mib<<20));fixture.prepare_tree(src,seed);env=fixture.environment(d/'home',d/'tmp')
 run([b,'fast-init'],src,env)
 for n in range(rev):
  if n:fixture.change(src,n,seed.stat().st_size)
  a=d/f'a{n}';a.mkdir(mode=0o700);c=d/f'c{n}';c.mkdir(mode=0o700)
  files=fixture.select_initial() if n==0 else ['assets/scene.bin','src/file000.py']
  run([b,'add',src,a,*[v for x in files for v in ('--file',x)]],src,env);run([b,'commit',src,c,*fixture.identity(n,'initial' if n==0 else f'edit {n}')],src,env)
 run([b,'fsck',src],src,env)
 p=r/'diff-dir-qualification'/probe;p.mkdir();staged=p/'staged';shutil.copytree(src,staged);fixture.change(staged,rev,seed.stat().st_size)
 a=d/'last-stage';a.mkdir(mode=0o700);run([b,'add',staged,a,'--file','assets/scene.bin','--file','src/file000.py'],staged,env)
 run([b,'fsck',staged],staged,env)
 for path,st in [(src,False),(staged,True)]:
  (path/'.pebble/format').write_bytes(b'pebble-format 2\nrequires filesystem-v1\nrequires staging-v1\n')
  v=audit.verify(path,seed,rev if st else rev-1,allow_partial=st,check_worktree=not st)
  assert v['historical_file_hash_checks']==rev*66 and v['staged_file_hash_checks']==(66 if st else 0)
  run([go,'fsck'],path,env)
  print(label,path.name, v['historical_file_hash_checks'],v['staged_file_hash_checks'],flush=True)
