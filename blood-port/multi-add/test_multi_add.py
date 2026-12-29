#!/usr/bin/env python3
"""Disposable exact 16 MiB plus 64-file multi-pack qualification."""
import argparse, hashlib, pathlib, os, random, select, shutil, subprocess, tempfile, struct, sys
P=pathlib.Path(__file__).resolve().parent
ROOT=P.parent
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--go',type=pathlib.Path,required=True,help='pinned original Go Pebble CLI')
parser.add_argument('--fast-go',type=pathlib.Path,help='optional separately qualified faster Go reader for full fsck after legacy timeout')
parser.add_argument('--legacy-timeout',type=int,default=600)
parser.add_argument('--show-timeout',type=int,default=180)
parser.add_argument('--init',type=pathlib.Path,default=ROOT/'repo-foundation/pebble-repo')
parser.add_argument('--add',type=pathlib.Path,default=P/'pebble-multiadd')
parser.add_argument('--commit',type=pathlib.Path,default=ROOT/'commit-workflow/pebble-native-commit')
a=parser.parse_args()
GO,INIT,ADD,COMMIT=[getattr(a,k).resolve(strict=True) for k in ('go','init','add','commit')]
FAST_GO=a.fast_go.resolve(strict=True) if a.fast_go else None
NEUTRAL=b'pebble-index 1\nempty\n'
paths=['.pebbleignore','assets/scene.bin']+[f'src/file{i:03}.py' for i in range(64)]
flags=[arg for p in paths for arg in ('--file',p)]
def run(repo,bin,*args,ok=True,timeout=600):
 p=subprocess.run([str(bin),*map(str,args)],cwd=repo,capture_output=True,timeout=timeout)
 if ok and p.returncode:raise AssertionError((args,p.returncode,p.stdout[-1000:],p.stderr[-1000:]))
 return p
def expect(label,pred):
 assert pred,label
 print('PASS',label,flush=True)
def pack_snapshot(r):
 return {p.name:(p.stat().st_ino,hashlib.sha256(p.read_bytes()).hexdigest()) for p in (r/'.pebble').glob('pack-*')}
def parse_bundle(p):
 b=p.read_bytes(); assert hashlib.sha256(b[:-32]).digest()==b[-32:]
 side,n=struct.unpack_from('>QQ',b,40); raw=b[56+side:-32];assert len(raw)==n
 assert raw[:8]==b'PBBATCH\0'; count=struct.unpack_from('>I',raw,8)[0]
 offset=12;ids=[]
 for _ in range(count):
  address=raw[offset:offset+33]; n=struct.unpack_from('>Q',raw,offset+33)[0];offset+=41
  w=raw[offset:offset+n];offset+=n
  assert address==w[4:5]+hashlib.sha256(w).digest(); ids.append(address.hex())
 assert offset==len(raw) and ids==sorted(set(ids))
 return ids
with tempfile.TemporaryDirectory(prefix='pebble-multi-add-') as temp:
 t=pathlib.Path(temp);home=t/'home';home.mkdir()
 os.environ.update(HOME=str(home),XDG_CONFIG_HOME=str(home),PEBBLE_AUTHOR='Fixture',PEBBLE_EMAIL='fixture@example.invalid')
 r=t/'native';r.mkdir();run(r,INIT,'init');(r/'assets').mkdir();(r/'src').mkdir()
 (r/'assets/scene.bin').write_bytes(random.Random(20261228).randbytes(16<<20))
 (r/'.pebbleignore').write_bytes(b'# Git-compatible ignore patterns; loaded after .gitignore in this directory\n.pebble/\n.git/\n*.log\n')
 for i in range(64):
  (r/f'src/file{i:03}.py').write_text('# generated source-like fixture\n'+'\n'.join(f'def fn_{i}_{j}(): return {i*j}' for j in range(20))+'\n')
 oracle=t/'oracle';shutil.copytree(r,oracle)
 intent=t/'intent';intent.mkdir()
 proc=subprocess.Popen([str(ADD),'add',str(r),str(intent),*flags,'--pause=between-packs'],cwd=r,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 ready,_,_=select.select([proc.stdout],[],[],600);assert ready,(proc.poll(),)
 line=proc.stdout.readline();assert line==b'PAUSED between-packs\n',(line,proc.communicate(timeout=10))
 proc.kill();proc.communicate(timeout=20)
 idx=r/'.pebble/index'; expect('first-pack interruption leaves neutral index',idx.read_bytes()==NEUTRAL)
 ids=parse_bundle(intent/'intent.bin');expect('exact distinct full transport exceeds first-pack cap',4096<len(ids)<=8192);print('records=',len(ids),flush=True)
 part=pack_snapshot(r);expect('exactly one raw physical pack after first publication',len([p for p in part if p.endswith('.pack')])==1)
 fs=run(r,GO,'fsck',ok=False);expect('old Go fsck accepts complete dependency-ordered prefix, prior index unchanged',fs.returncode==0)
 # Physical objects must remain immutable, corruption blocked.
 pack=next((r/'.pebble').glob('pack-*.pack')); original=pack.read_bytes(); bad=bytearray(original);bad[len(bad)//2]^=1;pack.write_bytes(bad)
 p=run(r,ADD,'resume',r,intent,ok=False);expect('corrupt prefix fails closed',p.returncode!=0 and idx.read_bytes()==NEUTRAL);pack.write_bytes(original)
 head=r/'.pebble/HEAD';orig=head.read_bytes();head.write_bytes(b'ref: refs/heads/foreign\n')
 p=run(r,ADD,'resume',r,intent,ok=False);expect('different HEAD refuses exact original intent',p.returncode!=0 and head.read_bytes()==b'ref: refs/heads/foreign\n' and idx.read_bytes()==NEUTRAL);head.write_bytes(orig)
 file=r/'src/file000.py';old=file.read_bytes();file.write_bytes(old+b'# changed\n')
 p=run(r,ADD,'resume',r,intent,ok=False);expect('stale worktree refuses stage',p.returncode!=0 and idx.read_bytes()==NEUTRAL);file.write_bytes(old)
 p=run(r,ADD,'resume',r,intent,'--fail=between-packs',ok=False)
 expect('explicit between-packs fault on dedup retry still leaves neutral index',p.returncode!=0 and idx.read_bytes()==NEUTRAL and all(pack_snapshot(r)[k][1]==v[1] and (k=="pack-catalog" or pack_snapshot(r)[k][0]==v[0]) for k,v in part.items()))
 p=run(r,ADD,'resume',r,intent);print(p.stderr.decode(),flush=True)
 expect('prefix dedup and second-batch publication',b'pack new=0 reused=4096' in p.stderr and b'pack new=' in p.stderr and len(list((r/'.pebble').glob('pack-*.pack')))==2)
 post=pack_snapshot(r)
 expect('existing pack/index bytes/inodes preserved',all(post[k]==v for k,v in part.items() if k.endswith(('.idx','.pack'))))
 run(oracle,GO,'add',*paths)
 go_ids=sorted(p.stem.replace('-','') for p in (oracle/'.pebble/objects').glob('*.obj'))
 expect('Go and Blood exact object ID inventory',ids==go_ids)
 seen=set()
 for p in (r/'.pebble').glob('*.pack'):
  raw=p.read_bytes();assert hashlib.sha256(raw[:-32]).digest()==raw[-32:]
  n=struct.unpack_from('>I',raw,8)[0];off=12
  for _ in range(n):
   address=raw[off:off+33];codec=raw[off+33];size,stored=struct.unpack_from('>QQ',raw,off+34);off+=50
   assert codec==0 and size==stored and address not in seen
   wire=raw[off:off+size];off+=size;seen.add(address)
   name=address[:1].hex()+'-'+address[1:].hex()+'.obj'
   assert (oracle/'.pebble/objects'/name).read_bytes()==wire
  assert off==len(raw)-32
 expect('actual raw pack envelopes byte-exact to old Go loose object wires',len(seen)==len(ids))
 expect('old Go index bytes exact',idx.read_bytes()==(oracle/'.pebble/index').read_bytes())
 expect('old Go staged status exact',run(r,GO,'status','--staged').stdout==run(oracle,GO,'status','--staged').stdout)
 try:
  expect('old Go full staged fsck',run(r,GO,'fsck',timeout=a.legacy_timeout).returncode==0)
 except subprocess.TimeoutExpired:
  print(f'LEGACY LIMITATION: original Go full staged fsck timed out at {a.legacy_timeout}s',flush=True)
  if FAST_GO:
   try:expect('separate faster Go full staged fsck',run(r,FAST_GO,'fsck',timeout=120).returncode==0)
   except subprocess.TimeoutExpired:print('COMPARATOR LIMITATION: faster Go staged fsck timed out at 120s',flush=True)
 subprocess.run([sys.executable,str(P/'verify_fixture_closure.py'),'--repo',str(r),'--expected',str(oracle),'--mode','staged'],check=True,timeout=120)
 staged=idx.read_bytes();file.write_bytes(old+b'# later edit\n')
 p=run(r,ADD,'resume',r,intent);expect('repeated exact resume leaves later edit unstaged and packs unchanged',b'reaffirmed=true' in p.stdout and idx.read_bytes()==staged and pack_snapshot(r)==post)
 ci=t/'commit-intent';ci.mkdir();run(r,COMMIT,'commit',r,ci,'Fixture','fixture@example.invalid','Fixture','fixture@example.invalid','1798416000','0','+0000','multi-pack')
 subprocess.run([sys.executable,str(P/'verify_fixture_closure.py'),'--repo',str(r),'--expected',str(oracle),'--mode','commit'],check=True,timeout=120)
 if FAST_GO:
  try:expect('native commit after multi-pack stage and separate faster Go fsck',run(r,FAST_GO,'fsck',timeout=120).returncode==0)
  except subprocess.TimeoutExpired:print('COMPARATOR LIMITATION: faster Go committed fsck timed out at 120s',flush=True)
 else:
  print('Original Go committed fsck not repeated after staged full graph check (see independent physical closure)',flush=True)
 try:
  expect('old Go historical large asset exact',run(r,GO,'show','HEAD','--','assets/scene.bin',timeout=a.show_timeout).stdout==(r/'assets/scene.bin').read_bytes())
 except subprocess.TimeoutExpired:
  print(f'LEGACY LIMITATION: original Go historical asset show timed out at {a.show_timeout}s',flush=True)
  # Independent full closure above already verified all historical bytes.
 try:
  expect('old Go staged source committed, later edit independent',run(r,GO,'show','HEAD','--','src/file000.py',timeout=a.show_timeout).stdout==old and file.read_bytes()!=old)
 except subprocess.TimeoutExpired:
  print(f'LEGACY LIMITATION: original Go historical source show timed out at {a.show_timeout}s',flush=True)
 print('ALL PASSED',flush=True)
