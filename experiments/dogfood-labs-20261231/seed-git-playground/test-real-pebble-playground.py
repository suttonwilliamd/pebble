#!/usr/bin/env python3
"""Run wrapper on disposable copy of separately verified real Git seed."""
import hashlib,json,pathlib,shutil,subprocess,sys,tempfile
P=pathlib.Path
base=P(__file__).resolve().parent
bundle=P(sys.argv[1]).resolve();seed=P(sys.argv[2]).resolve()
m=json.loads((seed/'snapshot-manifest.json').read_text());assert m['verified_committed_content'] and len(m['files'])==400
def run(args,cwd,success=True):
 r=subprocess.run(list(map(str,args)),cwd=cwd,capture_output=True)
 assert (r.returncode==0)==success,(r.args,r.returncode,r.stdout[-1000:],r.stderr[-1000:])
 return r.stdout
def ds(b):return hashlib.sha256(b).hexdigest()
def files(root):return {str(x.relative_to(root)):ds(x.read_bytes()) for x in root.rglob('*') if x.is_file()}
before=files(seed)
with tempfile.TemporaryDirectory(prefix='pebble-real-playground-') as tmp:
 dest=P(tmp)/'copy';shutil.copytree(seed,dest);repo=dest/'repo'
 cli=[sys.executable,base/'pebble-playground.py','--bundle',bundle,'--playground',dest]
 chosen=[x for x in m['files'] if x['path'].endswith('.md') and x['bytes']<16000]
 assert len(chosen)>=3
 edit,dirty,delete=[x['path'] for x in chosen[:3]]
 edited=(repo/edit).read_bytes()+b'\nDogfood test controlled selected edit.\n'
 unselected=(repo/dirty).read_bytes()+b'\nUnselected working edit.\n'
 (repo/edit).write_bytes(edited);(repo/dirty).write_bytes(unselected);(repo/delete).unlink()
 new='dogfood-test-new.bin';newbytes=b'\x00\x80\xffcontrolled sample';(repo/new).write_bytes(newbytes)
 run([*cli,'status'],repo);run([*cli,'diff'],repo)
 run([*cli,'add',edit,new,'--delete',delete],repo)
 run([*cli,'commit','Actual seed playground selected edit, add, delete'],repo)
 run([*cli,'fsck'],repo);run([*cli,'log'],repo)
 for row in m['files']:
  path=row['path']
  if path==delete:run([*cli,'show','HEAD',path],repo,False);continue
  data=run([*cli,'show','HEAD',path],repo)
  assert ds(data)==(ds(edited) if path==edit else row['sha256']),path
 assert run([*cli,'show','HEAD',new],repo)==newbytes
 assert (repo/dirty).read_bytes()==unselected
 print('PASS 400 committed files after actual edit/add/delete: all committed SHA-256 exact, unrelated dirty bytes preserved, full fsck')
 assert files(seed)==before
 print('PASS original verified seed and retained original intents untouched')
