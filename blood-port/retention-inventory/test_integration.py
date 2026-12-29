#!/usr/bin/env python3
"""Disposable explicit read-only inventory qualification. No real repo input."""
import argparse,fcntl,hashlib,os,pathlib,random,select,stat,subprocess,tempfile
p=argparse.ArgumentParser()
for x in ('helper','bundle','seal','compact','go'):p.add_argument('--'+x,type=pathlib.Path,required=True)
a=p.parse_args()
B=a.bundle.resolve(strict=True);I=a.helper.resolve(strict=True);S=a.seal.resolve(strict=True);C=a.compact.resolve(strict=True);G=a.go.resolve(strict=True)
INIT=B/'pebble-repo';ADD=B/'pebble-native-add';COMMIT=B/'pebble-native-commit'
cases=0
def run(r,bin,*args,ok=True):
 q=subprocess.run([str(bin),*map(str,args)],cwd=r,capture_output=True,timeout=180)
 assert (q.returncode==0)==ok,(args,q.returncode,q.stdout,q.stderr)
 return q
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def snapshot(*paths):
 out={}
 for base in paths:
  for p in [base,*base.rglob('*')]:
   s=p.lstat()
   out[str(p)]=(s.st_ino,s.st_dev,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns,sha(p) if stat.S_ISREG(s.st_mode) else None)
 return out
def test(label,cond):
 global cases
 assert cond,label
 cases+=1;print('PASS',label,flush=True)
def parse(q):
 line=q.stdout.decode().splitlines()[-1];assert line.startswith('OK '),q.stdout
 v=dict(x.split('=',1) for x in line.split()[1:])
 return {k:int(x) if x.isdigit() else x for k,x in v.items()}
with tempfile.TemporaryDirectory(prefix='pebble-inventory-') as tmp:
 t=pathlib.Path(tmp);home=t/'home';home.mkdir();os.environ.update(HOME=str(home),XDG_CONFIG_HOME=str(home),PEBBLE_AUTHOR='Fixture',PEBBLE_EMAIL='fixture@example.invalid')
 def fixture(name,large=False):
  r=t/name;r.mkdir();run(r,INIT,'init')
  (r/'a').write_bytes(random.Random(20261228).randbytes(16<<20) if large else b'first\0\xff')
  e=t/(name+'-external');e.mkdir(mode=0o700)
  run(r,ADD,'add',r,e,'--file','a')
  run(r,S,'seal',r,e);run(r,C,'compact',r,e,'--retain-pins-no-gc')
  return r,e
 def preview(r,*dirs,ok=True):
  return run(r,I,'preview',r,'--advisory-no-gc',*dirs,ok=ok)
 def commit(r,name):
  e=t/(name+'-commit');e.mkdir()
  run(r,COMMIT,'commit',r,e,'Fixture','fixture@example.invalid','Fixture','fixture@example.invalid','1798416000','0','+0000',name)
 def change(p):
  x=p.read_bytes();p.write_bytes(x[:-1]+bytes([x[-1]^1]))
 def pause(r,*dirs):
  q=subprocess.Popen([str(I),'preview',str(r),'--advisory-no-gc',*map(str,dirs),'--pause=before-recheck'],cwd=r,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
  ready,_,_=select.select([q.stdout],[],[],30);assert ready
  assert q.stdout.readline()==b'PAUSED before-recheck\n'
  return q
 def finish(q):
  o,e=q.communicate(b'x',timeout=30);return q.returncode,o,e
 r,e=fixture('normal');before=snapshot(r,e)
 q=preview(r,e);v=parse(q);test('exact staged compact inventory, no filesystem mutation',v['pins']==1 and v['deletable']==0 and v['protected_objects']==v['distinct_objects'] and snapshot(r,e)==before)
 test('explicit opt-in required',run(r,I,'preview',r,e,ok=False).returncode==2)
 test('omitted receipt fails closed',preview(r,ok=False).returncode!=0)
 test('duplicate receipt fails closed',preview(r,e,e,ok=False).returncode!=0)
 commit(r,'normal');before=snapshot(r,e);v=parse(preview(r,e))
 test('historical complete receipt validated after commit',v['pins']==1 and v['protected_objects']==v['distinct_objects'] and before==snapshot(r,e))
 test('legacy Go status accepts advisory marker and prior compact',run(r,G,'status').returncode==0)
 marker=r/'.pebble/format';old=marker.read_bytes()
 marker.write_bytes(old+b'requires retention-v1\n');before=snapshot(r,e)
 test('proposed required marker rejected by pinned Go read',run(r,G,'status',ok=False).returncode!=0)
 test('proposed required marker rejected by pinned Go write',run(r,G,'commit','-m','must refuse',ok=False).returncode!=0 and snapshot(r,e)==before)
 test('inventory refuses unknown future required marker',preview(r,e,ok=False).returncode!=0)
 marker.write_bytes(old)
 for name,damage in [('pin',lambda r,e:change(next((r/'.pebble').glob('retention-pin-*')))),('receipt',lambda r,e:change(e/'completion.receipt')),('compact',lambda r,e:change(e/'intent.bin')),('missing-pin',lambda r,e:next((r/'.pebble').glob('retention-pin-*')).rename(t/'held-missing-pin')),('missing-receipt',lambda r,e:(e/'completion.receipt').rename(t/'held-missing-receipt')),('pack',lambda r,e:change(next((r/'.pebble').glob('*.pack')))),('missing-pack',lambda r,e:next((r/'.pebble').glob('*.pack')).rename(t/'held-missing-pack')),('unknown-namespace',lambda r,e:(r/'.pebble/retention-future').write_bytes(b'unknown')),('malformed-name',lambda r,e:(r/'.pebble/retention-pin-bad').write_bytes(b'bad')),('hardlink',lambda r,e:os.link(e/'intent.bin',t/'held-hardlink')),('public-directory',lambda r,e:e.chmod(0o755)),('missing-guard',lambda r,e:(r/'.pebble/write.guard').rename(t/'held-missing-guard'))]:
  r,e=fixture(name);damage(r,e);before=snapshot(r,e)
  test(name+' fails closed without repair or mutation',preview(r,e,ok=False).returncode!=0 and before==snapshot(r,e))
 r,e=fixture('race');q=pause(r,e);change(e/'completion.receipt');code,out,err=finish(q)
 test('receipt replaced during preview refused',code!=0 and b'OK ' not in out)
 r,e=fixture('namespace-race');q=pause(r,e);(r/'.pebble/retention-future').write_bytes(b'x');code,out,err=finish(q)
 test('new retention namespace during preview refused',code!=0 and b'OK ' not in out)
 r,e=fixture('guard');f=(r/'.pebble/write.guard').open('rb');fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
 test('writer contention refused',preview(r,e,ok=False).returncode!=0);f.close()
 r,e=fixture('large',True);commit(r,'large')
 # A second compacted stage whose tree is no longer live. Resetting the
 # disposable index to the original neutral bytes models an abandoned stage,
 # not a real GC and not an operation of the inventory.
 neutral=(r/'.pebble/index').read_bytes()
 with (r/'a').open('r+b') as f:f.seek(4<<20);f.write(b'pin-only revision'*256)
 e2=t/'large-external-2';e2.mkdir(mode=0o700)
 run(r,ADD,'add',r,e2,'--file','a');run(r,S,'seal',r,e2);run(r,C,'compact',r,e2,'--retain-pins-no-gc')
 (r/'.pebble/index').write_bytes(neutral)
 before=snapshot(r,e,e2);q=preview(r,e,e2);v=parse(q)
 test('16MiB historical plus abandoned staged compact both exact and pin-only closure distinguished',v['pins']==2 and v['additionally_protected']>0 and v['protected_objects']==v['distinct_objects'] and v['deletable']==0 and before==snapshot(r,e,e2))
 print(q.stdout.decode(),flush=True)
 # Even when no receipt/pin was supplied, legacy format never licenses GC.
 test('missing external historical lease cannot yield eligible preview',preview(r,e,ok=False).returncode!=0)
 # Unsealed abandoned stage adds objects outside every proven root. The
 # preview must not conflate unreachable with safely collectible.
 (r/'other').write_bytes(b'unsealed abandoned object')
 e3=t/'unsealed-large';e3.mkdir(mode=0o700)
 run(r,ADD,'add',r,e3,'--file','other')
 (r/'.pebble/index').write_bytes(neutral)
 before=snapshot(r,e,e2,e3)
 v=parse(preview(r,e,e2))
 test('unsealed abandoned objects are outside proven roots, but never deletable',v['outside_proven_roots']>0 and v['deletable']==0 and v['gate']=='blocked_legacy_advisory_v1' and before==snapshot(r,e,e2,e3))
 print(f'PASS {cases}/{cases} disposable checks',flush=True)
