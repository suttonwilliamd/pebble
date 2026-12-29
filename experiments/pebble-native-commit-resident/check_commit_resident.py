#!/usr/bin/env python3
"""Actual pinned native/Go resume, duplicate physical record and mid-proof race gates."""
import argparse,hashlib,json,os,pathlib,shutil,struct,subprocess,tempfile,selectors,random
P=pathlib.Path
ap=argparse.ArgumentParser();ap.add_argument('--base',type=P,required=True);ap.add_argument('--candidate',type=P,required=True);ap.add_argument('--go',type=P,required=True);ap.add_argument('--shim',type=P,required=True);ap.add_argument('--report',type=P,required=True);a=ap.parse_args();results=[]
def record(name,**extra):results.append({'name':name,**extra});a.report.write_text(json.dumps(results,indent=2)+'\n')
def run(b,*args,expect=0,cwd=None,env=None):
 q=subprocess.run([b,*map(str,args)],cwd=cwd,env=env,capture_output=True,timeout=180);assert q.returncode in (expect if isinstance(expect,tuple) else (expect,)),(q.args,q.returncode,q.stdout,q.stderr);return q
def sha(x):return hashlib.sha256(x).digest()
def exact(repo):
 m=repo/'.pebble';return {p.relative_to(m).as_posix():sha(p.read_bytes()).hex() for p in m.rglob('*') if p.is_file() and not p.is_symlink() and not p.name.endswith('.guard')}
def pack_path(repo):return max((repo/'.pebble').glob('pack-*.pack'),key=lambda p:p.stat().st_size)
def pack_records(repo):
 out={}
 for p in (repo/'.pebble').glob('pack-*.pack'):
  raw=p.read_bytes();assert sha(raw[:-32])==raw[-32:];n=int.from_bytes(raw[8:12],'big');pos=12
  for _ in range(n):
   row=raw[pos:pos+50];z=int.from_bytes(row[34:42],'big');wire=raw[pos+50:pos+50+z];assert row[33]==0 and wire[4:5]+sha(wire)==row[:33];out[row[:33]]=(row,wire);pos+=50+z
  assert pos==len(raw)-32
 return out
def add_duplicate_pack(repo,corrupt=False):
 m=repo/'.pebble';records=pack_records(repo);keys=sorted(records);assert len(keys)>=3
 # Choose two existing logical records to form new immutable physical pack.
 # The raw stored copy is verified every time; corrupt variant recalculates
 # outer pack/index/catalog but leaves false typed address to be refused.
 for k in range(len(keys)-1):
  selection=[records[keys[k]],records[keys[k+1]]];body=b'PBPACK\0\1'+struct.pack('>I',2);ix=[]
  for i,(row,wire) in enumerate(selection):
   if corrupt and i==0:wire=wire[:-1]+bytes([wire[-1]^1])
   ix.append(row+struct.pack('>Q',len(body)+50));body+=row+wire
  digest=sha(body);name=digest.hex();path=m/f'pack-{name}.pack'
  if not path.exists():break
 else:raise AssertionError('no distinct duplicate pack')
 path.write_bytes(body+digest);index=b'PBINDX\0\1'+struct.pack('>I',2)+digest+b''.join(ix);(m/f'pack-{name}.idx').write_bytes(index+sha(index));names=sorted(bytes.fromhex(p.name[5:-5])for p in m.glob('pack-*.pack'));cat=b'PBCATL\0\1'+struct.pack('>I',len(names))+b''.join(names);(m/'pack-catalog').write_bytes(cat+sha(cat))
def corrupt(repo):
 p=pack_path(repo);x=bytearray(p.read_bytes());x[len(x)//2]^=1;p.write_bytes(x)
def ref(repo,name='heads/main'):return repo/'.pebble/refs'/(sha(name.encode()).hex()+'.ref')
def addref(repo):
 n=b'heads/extra';ref(repo,n.decode()).write_bytes(struct.pack('>I',len(n))+n+ref(repo).read_bytes()[-33:])
def loose(repo):
 addr,(_,wire)=next(iter(pack_records(repo).items()));(repo/'.pebble/objects'/f'0{addr[0]}-{addr[1:].hex()}.obj').write_bytes(wire)
def replace(repo,leaf):
 p=repo/'.pebble'/leaf;t=p.with_name('replacement');t.write_bytes(p.read_bytes());os.replace(t,p)
def rebind(repo,leaf):
 p=repo/leaf;t=p.with_name(p.name+'-old');p.rename(t);shutil.copytree(t,p)
with tempfile.TemporaryDirectory(prefix='resident-commit-test-') as temp:
 root=P(temp);t=root/'prepared';t.mkdir();(t/'a').write_bytes(b'initial');run(a.base,'init',cwd=t)
 def stagecommit(rev,finish=True):
  add=root/f'add{rev}';add.mkdir();run(a.base,'add',t,add,'--file','a');ci=root/f'commit{rev}';ci.mkdir();args=['commit',t,ci,'Test','qa@example.invalid','Test','qa@example.invalid',str(1700000000+rev),'0','+0000',str(rev)];run(a.base,*args,expect=0) if finish else run(a.base,*args,'--commit-fail=prepare-durable',expect=3)
 stagecommit(0);(t/'a').write_bytes(b'second');stagecommit(1,False);prepared=(t/'.pebble/index').read_bytes();assert prepared!=b'pebble-index 1\nempty\n';head=ref(t).read_bytes()
 def copy(name):r=root/name;shutil.copytree(t,r);return r
 for label,b in [('base',a.base),('candidate',a.candidate)]:
  for case in ('ordinary','valid-duplicates','multi-ref'):
   r=copy(label+'-'+case)
   if case=='valid-duplicates':add_duplicate_pack(r)
   if case=='multi-ref':addref(r)
   run(b,'resume-prepared',r);assert (r/'.pebble/index').read_bytes()==b'pebble-index 1\nempty\n';assert run(a.go,'show','HEAD','--','a',cwd=r).stdout==b'second';run(a.go,'fsck',cwd=r);record(label+'-'+case)
  for case,mutate in [('corrupt-duplicate',lambda r:add_duplicate_pack(r,True)),('corrupt-pack',corrupt),('loose-duplicate',loose)]:
   r=copy(label+'-'+case);mutate(r);before=exact(r);run(b,'resume-prepared',r,expect=(1,3));assert exact(r)==before and ref(r).read_bytes()==head and (r/'.pebble/index').read_bytes()==prepared;record(label+'-'+case)
 # Prepared branch/index already durable before resume. Shim arms only after
 # successful fsync of real pack-catalog in reaffirm_all, then pauses first
 # ordinary pack open in upcoming all_pins physical proof. No fake code hook.
 def race(label,change):
  r=copy('race-'+label);env={**os.environ,'LD_PRELOAD':str(a.shim),'PEBBLE_RESIDENT_PAUSE':'1'};p=subprocess.Popen([a.candidate,'resume-prepared',r],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env)
  try:
   with selectors.DefaultSelector() as s:s.register(p.stderr,selectors.EVENT_READ);assert s.select(timeout=30),label
   line=p.stderr.readline();assert line==b'RESIDENT-CHECKPOINT\n',(label,line,p.poll())
   change(r);changed=exact(r);out,err=p.communicate(b'x',timeout=30);assert p.returncode in (1,3) and not out and exact(r)==changed,(label,p.returncode,out,err);assert (r/'a').read_bytes()==b'second';record('race-'+label,exit=p.returncode,reason=err.decode().strip())
  finally:
   if p.poll() is None:p.kill();p.communicate()
 race('pack-data',corrupt)
 race('pack-index',lambda r:next((r/'.pebble').glob('pack-*.idx')).write_bytes(b'invalid'))
 race('pack-catalog',lambda r:(r/'.pebble/pack-catalog').write_bytes(b'invalid'))
 race('new-valid-pack',add_duplicate_pack)
 race('loose-duplicate',loose)
 race('new-ref',addref)
 race('branch-identity',lambda r:replace(r,'refs/'+ref(r).name))
 race('HEAD',lambda r:(r/'.pebble/HEAD').write_bytes(b'ref: heads/extra\n'))
 race('index',lambda r:(r/'.pebble/index').write_bytes(b'pebble-index 1\nempty\n'))
 race('index-identity',lambda r:replace(r,'index'))
 race('marker',lambda r:(r/'.pebble/format').write_bytes(b'pebble-format 2\n'))
 race('metadata-rebind',lambda r:rebind(r,'.pebble'))
 race('refs-rebind',lambda r:rebind(r,'.pebble/refs'))
 race('objects-rebind',lambda r:rebind(r,'.pebble/objects'))
 # Actual >32MiB packed store uses unchanged streaming fallback. Each fixture
 # data byte generated deterministically, no live repo or special device.
 for label,b in [('base',a.base),('candidate',a.candidate)]:
  r=root/(label+'-large');r.mkdir();asset=random.Random(20261229).randbytes(33<<20);(r/'asset').write_bytes(asset);run(a.base,'init',cwd=r);d=root/(label+'-large-add');d.mkdir();run(a.base,'add',r,d,'--file','asset');assert sum(p.stat().st_size for p in (r/'.pebble').glob('pack-*.pack'))>32<<20;d=root/(label+'-large-commit');d.mkdir();run(b,'commit',r,d,'Test','qa@example.invalid','Test','qa@example.invalid','1700000000','0','+0000','large fallback');assert run(b,'show',r,'HEAD','--','asset').stdout==asset;record(label+'-above-cap-exact')
print(f'{len(results)} passed')
