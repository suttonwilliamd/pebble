#!/usr/bin/env python3
"""Synthetic-only actual native marker exchange protocol, no GC."""
import argparse,fcntl,hashlib,os,pathlib,select,stat,subprocess,tempfile
p=argparse.ArgumentParser()
for k in ('helper','bundle','seal','compact','go','preopened'):p.add_argument('--'+k,type=pathlib.Path,required=True)
a=p.parse_args()
H=a.helper.resolve();B=a.bundle.resolve();G=a.go.resolve();P=a.preopened.resolve();S=a.seal.resolve();C=a.compact.resolve()
INIT=B/'pebble-repo';ADD=B/'pebble-native-add';NATIVE=B/'pebble-blood'
PREP='experimental-retention-prepare-v1';SWAP='experimental-retention-marker-v1';REQUIRED=b'requires retention-v1\n'
cases=0
os.environ.update(PEBBLE_AUTHOR="Fixture",PEBBLE_EMAIL="fixture@example.invalid")
def run(r,b,*args,ok=True):
 q=subprocess.run([str(b),*map(str,args)],cwd=r,capture_output=True,timeout=90)
 assert (q.returncode==0)==ok,(args,q.returncode,q.stdout,q.stderr)
 return q
def snap(*paths,ignore=()):
 ans={}
 for base in paths:
  for p in [base,*base.rglob('*')]:
   if p.name in ignore:continue
   s=p.lstat()
   if not stat.S_ISREG(s.st_mode):continue
   ans[str(p)]=(s.st_ino,s.st_dev,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns,hashlib.sha256(p.read_bytes()).hexdigest())
 return ans
def check(label,v):
 global cases
 assert v,label
 cases+=1;print('PASS',label,flush=True)
def fixture(stack):
 t=pathlib.Path(stack.enter_context(tempfile.TemporaryDirectory(prefix='pebble-retention-activation-')))
 r=t/'repo';r.mkdir();run(r,INIT,'init')
 (r/'a').write_bytes(b'activation fixture\0\xff')
 e=t/'intent';e.mkdir(mode=0o700)
 run(r,ADD,'add',r,e,'--file','a');run(r,S,'seal',r,e);run(r,C,'compact',r,e,'--retain-pins-no-gc')
 return r,e
def activate(r,e,*opts,ok=True):
 return run(r,H,'activate-disposable',r,'--experimental-no-gc',e,*opts,ok=ok)
def marker(r):return (r/'.pebble/format').read_bytes()
def active(r):return marker(r).endswith(REQUIRED)
def pause(r,e,at):
 q=subprocess.Popen([str(H),'activate-disposable',str(r),'--experimental-no-gc',str(e),'--pause='+at],cwd=r,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 ready,_,_=select.select([q.stdout],[],[],30);assert ready,at
 line=q.stdout.readline();assert line==('PAUSED '+at+'\n').encode(),(line,at,q.poll())
 return q
def finish(q):
 o,e=q.communicate(b'x',timeout=30);return q.returncode,o,e
def flip(p):
 x=p.read_bytes();p.write_bytes(x[:-1]+bytes([x[-1]^1]))
from contextlib import ExitStack
with ExitStack() as stack:
 r,e=fixture(stack);m=r/'.pebble';old=marker(r);oldino=(m/'format').stat().st_ino
 pre=snap(r,e,ignore=('format',PREP,SWAP))
 q=subprocess.Popen([str(P),str(r)],cwd=r,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 ready,_,_=select.select([q.stdout],[],[],30);assert ready and q.stdout.readline()==b'OPEN\n'
 go=run(r,G,'status');assert go.returncode==0
 run(r,NATIVE,'status',r)
 check('actual activation preserves former marker exact inode, all repo payloads unchanged',b'gc_authority=false' in activate(r,e).stdout and marker(r)==old+REQUIRED and (m/SWAP).read_bytes()==old and (m/SWAP).stat().st_ino==oldino and snap(r,e,ignore=('format',PREP,SWAP))==pre)
 frozen=snap(r,e)
 o,err=q.communicate(b'x',timeout=30)
 check('actual pre-opened pinned Go Store WriteIndex and RebuildPackIndexes both refused',q.returncode==0 and b'REFUSED index=' in o and snap(r,e)==frozen)
 print('PREOPENED',o.decode().strip(),flush=True)
 check('legacy Go read and valid commit mutation refused',run(r,G,'status',ok=False).returncode!=0 and run(r,G,'commit','-m','refuse',ok=False).returncode!=0 and snap(r,e)==frozen)
 check('current public native status and actual native add resume refused',run(r,NATIVE,'status',r,ok=False).returncode!=0 and run(r,ADD,'resume',r,e,ok=False).returncode!=0 and snap(r,e)==frozen)
 check('exact repeat activation only verifies and syncs existing evidence',b'active=true' in activate(r,e).stdout and snap(r,e)==frozen)
 for phase in ['prepare-write','prepare-sync','prepare-close','prepare-visible','prepare-durable','marker-write','marker-sync','marker-close','marker-visible','marker-durable','before-exchange','exchanged','exchange-durable']:
  r,e=fixture(stack);old=marker(r);ino=(r/'.pebble/format').stat().st_ino
  pre=snap(r,e,ignore=('format',PREP,SWAP))
  q=activate(r,e,'--fail='+phase,ok=False)
  expected=phase in ('exchanged','exchange-durable')
  assert active(r)==expected,(phase,q.returncode,q.stderr)
  activate(r,e)
  check('fault '+phase+' exact monotonic retry',active(r) and (r/'.pebble'/SWAP).read_bytes()==old and (r/'.pebble'/SWAP).stat().st_ino==ino and snap(r,e,ignore=('format',PREP,SWAP))==pre)
 for phase in ['prepare-visible','marker-durable','before-exchange','exchanged','exchange-durable']:
  r,e=fixture(stack);old=marker(r);q=pause(r,e,phase);q.kill();q.communicate(timeout=10)
  activate(r,e)
  check('SIGKILL '+phase+' exact retry',active(r) and (r/'.pebble'/SWAP).read_bytes()==old)
 for name,action in [
  ('corrupt-receipt',lambda r,e:flip(e/'completion.receipt')),
  ('missing-pin',lambda r,e:next((r/'.pebble').glob('retention-pin-*')).rename(r.parent/'hidden-pin')),
  ('missing-receipt',lambda r,e:(e/'completion.receipt').rename(r.parent/'hidden-receipt')),
  ('corrupt-pack',lambda r,e:flip(next((r/'.pebble').glob('*.pack')))),
  ('unknown-marker',lambda r,e:(r/'.pebble/format').write_bytes(marker(r)+b'requires unknown\n')),
  ('foreign-preparation',lambda r,e:(r/'.pebble'/PREP).write_bytes(b'unknown')),
  ('orphan-candidate',lambda r,e:(r/'.pebble'/SWAP).write_bytes(marker(r)+REQUIRED)),
 ]:
  r,e=fixture(stack);action(r,e);pre=snap(r,e)
  check(name+' fails closed without publication',activate(r,e,ok=False).returncode!=0 and snap(r,e)==pre and not active(r))
 r,e=fixture(stack);activate(r,e,'--fail=prepare-durable',ok=False)
 foreign,fe=fixture(stack)
 target=foreign/'.pebble'/PREP
 target.write_bytes((r/'.pebble'/PREP).read_bytes());target.chmod(0o600);pre=snap(foreign,fe)
 check('genuine prepared proof from another root refuses activation',activate(foreign,fe,ok=False).returncode!=0 and not active(foreign) and snap(foreign,fe)==pre)
 r,e=fixture(stack);activate(r,e,'--fail=prepare-durable',ok=False)
 oldmarker=r/'.pebble/format';replacement=r.parent/'same-marker';replacement.write_bytes(oldmarker.read_bytes());replacement.chmod(0o600);os.replace(replacement,oldmarker)
 pre=snap(r,e)
 check('same-byte foreign old marker inode invalidates genuine preparation',activate(r,e,ok=False).returncode!=0 and not active(r) and snap(r,e)==pre)
 r,e=fixture(stack);activate(r,e,'--fail=prepare-durable',ok=False);flip(e/'completion.receipt');pre=snap(r,e)
 check('stale prepared receipt refuses marker exchange',activate(r,e,ok=False).returncode!=0 and not active(r) and snap(r,e)==pre)
 r,e=fixture(stack);activate(r,e,'--fail=prepare-durable',ok=False)
 # Honest legacy writer can still mutate before actual required marker. Fingerprint must reject.
 pre=(r/'.pebble/index').read_bytes();run(r,G,'commit','-m','legacy mutation')
 assert (r/'.pebble/index').read_bytes()!=pre
 frozen=snap(r,e)
 check('legacy mutation after prepare makes proof stale; no silent marker activation',activate(r,e,ok=False).returncode!=0 and not active(r) and snap(r,e)==frozen)
 r,e=fixture(stack);activate(r,e);(r/'.pebble'/PREP).rename(r.parent/'hidden-prepare');pre=snap(r,e)
 check('active marker with missing preparation remains active and fails closed',activate(r,e,ok=False).returncode!=0 and active(r) and snap(r,e)==pre)
 r,e=fixture(stack);activate(r,e)
 oldmarker=r/'.pebble'/SWAP;replacement=r.parent/'same-retained-marker';replacement.write_bytes(oldmarker.read_bytes());replacement.chmod(0o600);os.replace(replacement,oldmarker)
 pre=snap(r,e)
 check('active retained old marker inode substitution fails closed',activate(r,e,ok=False).returncode!=0 and active(r) and snap(r,e)==pre)
 r,e=fixture(stack);activate(r,e);flip(e/'completion.receipt');pre=snap(r,e)
 check('active marker with damaged retained evidence fails closed; no downgrade',activate(r,e,ok=False).returncode!=0 and active(r) and snap(r,e)==pre)
 r,e=fixture(stack);q=pause(r,e,'before-exchange');flip(e/'completion.receipt');code,out,err=finish(q)
 check('foreign receipt change during held guards refused before exchange',code!=0 and not active(r))
 for guard in ('worktree.guard','write.guard'):
  r,e=fixture(stack)
  with (r/'.pebble'/guard).open('rb') as fd:
   fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);pre=snap(r,e)
   check('existing '+guard+' lease refuses activation',activate(r,e,ok=False).returncode!=0 and not active(r) and snap(r,e)==pre)
 r,e=fixture(stack)
 check('outside generated fixture path refused',run(r,H,'activate-disposable',r.parent,'--experimental-no-gc',e,ok=False).returncode!=0)
 print(f'PASS {cases}/{cases} synthetic actual checks',flush=True)
