#!/usr/bin/env python3
"""Disposable exact neutral single-root fast path, strict fallback and mid-proof race gates."""
import argparse,hashlib,json,os,pathlib,shutil,subprocess,tempfile,selectors
P=pathlib.Path
ap=argparse.ArgumentParser();ap.add_argument('--old',type=P,required=True);ap.add_argument('--new',type=P,required=True);ap.add_argument('--shim',type=P,required=True);ap.add_argument('--report',type=P,required=True);a=ap.parse_args();results=[]
def record(name):results.append(name);a.report.write_text(json.dumps(results,indent=2)+'\n')
def run(b,*args,expect=0,env=None,cwd=None):
 r=subprocess.run([b,*map(str,args)],capture_output=True,env=env,cwd=cwd,timeout=120);assert r.returncode==expect,(args,r.returncode,r.stdout,r.stderr);return r
def raw_ref(name,typed):
 n=name.encode();return len(n).to_bytes(4,'big')+n+typed
def refpath(repo,name):return repo/'.pebble/refs'/(hashlib.sha256(name.encode()).hexdigest()+'.ref')
def branch(repo):return refpath(repo,'heads/main')
def addref(repo,name='heads/secondary',target=None):refpath(repo,name).write_bytes(raw_ref(name,target or branch(repo).read_bytes()[-33:]))
def metadata(repo):
 m=repo/'.pebble';return {p.relative_to(m).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in m.rglob('*') if p.is_file() and not p.is_symlink() and not p.name.endswith('.guard') and not p.relative_to(m).as_posix().startswith('worktree-')}
def packfile(repo):return max((repo/'.pebble').glob('pack-*.pack'),key=lambda p:p.stat().st_size)
def mutate_pack(repo):
 p=packfile(repo);x=bytearray(p.read_bytes());x[len(x)//2]^=1;p.write_bytes(x)
def duplicate(repo,corrupt=False):
 pack=packfile(repo).read_bytes();ident=pack[12:45];size=int.from_bytes(pack[54:62],'big');wire=pack[62:62+size];assert wire[4:5]==ident[:1] and hashlib.sha256(wire).digest()==ident[1:]
 out=repo/'.pebble/objects'/f'0{ident[0]}-{ident[1:].hex()}.obj';out.write_bytes(wire[:-1]+bytes([wire[-1]^1]) if corrupt else wire)
def replace(repo,leaf):
 p=repo/'.pebble'/leaf;t=p.with_name('replacement');t.write_bytes(p.read_bytes());os.replace(t,p)
def replacedir(repo,leaf):
 p=repo/leaf;t=p.with_name(p.name+'-old');p.rename(t);shutil.copytree(t,p)
with tempfile.TemporaryDirectory(prefix='restore-snapshot-proof-') as tmp:
 root=P(tmp);t=root/'template';t.mkdir();(t/'outer').mkdir();leaf='outer/file';(t/leaf).write_bytes(b'older\0');run(a.old,'init',cwd=t)
 def addcommit(rev):
  d=root/f'add{rev}';d.mkdir();run(a.old,'add',t,d,'--file',leaf);staged=(t/'.pebble/index').read_bytes();d=root/f'commit{rev}';d.mkdir();run(a.old,'commit',t,d,'Test','qa@example.invalid','Test','qa@example.invalid',str(1700000000+rev),'0','+0000',str(rev));return staged
 addcommit(0);prior=branch(t).read_bytes();(t/leaf).write_bytes(b'new\xff');staged=addcommit(1);newref=branch(t).read_bytes();newid=newref[-33:];(t/leaf).write_bytes(b'dirty');(t/'untracked').write_bytes(b'untouched')
 def clone(name):r=root/name;shutil.copytree(t,r);return r
 def expectgood(b,name,change=lambda r:None,revision='HEAD',want=b'new\xff'):
  r=clone(name);change(r);before=metadata(r);run(b,'restore',r,revision,leaf);assert (r/leaf).read_bytes()==want and metadata(r)==before and not (r/'.pebble/worktree-journal').exists() and (r/'untracked').read_bytes()==b'untouched';record(name)
 def reject(b,name,change):
  r=clone(name);change(r);before=metadata(r);run(b,'restore',r,'HEAD',leaf,expect=1);assert (r/leaf).read_bytes()==b'dirty' and metadata(r)==before and not (r/'.pebble/worktree-journal').exists();record(name)
 def prepared(r):
  body=staged[:-65]+newid;(r/'.pebble/index').write_bytes(body+hashlib.sha256(body).digest());assert (r/'.pebble/index').stat().st_size==len(staged)
 def pending(r):prepared(r);branch(r).write_bytes(prior)
 for label,b in [('old',a.old),('new',a.new)]:
  expectgood(b,label+'-neutral')
  expectgood(b,label+'-different-source',revision='HEAD~1',want=b'older\0')
  expectgood(b,label+'-multi-ref',lambda r:addref(r))
  expectgood(b,label+'-multi-ref-distinct',lambda r:addref(r,target=prior[-33:]))
  expectgood(b,label+'-mixed-valid',duplicate)
  expectgood(b,label+'-prepared-consumed',prepared)
  expectgood(b,label+'-prepared-pending',pending,want=b'older\0')
  # A regular staged tree plus current, another strict fallback.
  def stage(r):
   (r/leaf).write_bytes(b'staged');d=root/(label+'-intent');d.mkdir();run(a.old,'add',r,d,'--file',leaf);(r/leaf).write_bytes(b'dirty')
  expectgood(b,label+'-staged',stage)
  reject(b,label+'-mixed-corrupt',lambda r:duplicate(r,True))
  reject(b,label+'-corrupt-pack',mutate_pack)
  reject(b,label+'-invalid-ref',lambda r:refpath(r,'heads/bad').write_bytes(b'bad'))
 # Race exactly third .pebble directory open: entry anchor, proof anchor,
 # post-graph reanchor. Candidate must reject before journal/file mutation.
 def race(label,change):
  r=clone('race-'+label);e={**os.environ,'LD_PRELOAD':str(a.shim),'RESTORE_SESSION_PAUSE':'1'}
  p=subprocess.Popen([a.new.parent/'pebble-nestedrestore','restore',r,'HEAD',leaf],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=e)
  try:
   with selectors.DefaultSelector() as s:s.register(p.stderr,selectors.EVENT_READ);assert s.select(timeout=30),label
   line=p.stderr.readline();assert line==b'SESSION-END-ANCHOR\n',(label,line,p.poll())
   change(r);changed=metadata(r);out,err=p.communicate(b'x',timeout=30)
   assert p.returncode==1 and not out and (r/leaf).read_bytes()==b'dirty' and metadata(r)==changed and not (r/'.pebble/worktree-journal').exists(),(label,p.returncode,out,err)
   record('race-'+label)
  finally:
   if p.poll() is None:p.kill();p.communicate()
 race('pack-data',mutate_pack)
 race('pack-index',lambda r:next((r/'.pebble').glob('pack-*.idx')).write_bytes(b'invalid'))
 race('pack-catalog',lambda r:(r/'.pebble/pack-catalog').write_bytes(b'invalid'))
 race('hidden-pack-name',lambda r:os.close(os.open(os.fsencode(r/'.pebble')+b'/pack-\xff',os.O_CREAT|os.O_WRONLY,0o600)))
 race('loose-duplicate',duplicate)
 race('branch-replaced-target',lambda r:branch(r).write_bytes(prior))
 race('branch-same-bytes-replaced',lambda r:replace(r,'refs/'+branch(r).name))
 race('extra-valid-ref',lambda r:addref(r))
 race('HEAD-change',lambda r:(r/'.pebble/HEAD').write_bytes(b'ref: heads/other\n'))
 race('index-changed',lambda r:(r/'.pebble/index').write_bytes(staged))
 race('index-same-bytes-replaced',lambda r:replace(r,'index'))
 race('format-changed',lambda r:(r/'.pebble/format').write_bytes(b'pebble-format 2\n'))
 race('metadata-rebound',lambda r:replacedir(r,'.pebble'))
 race('refs-rebound',lambda r:replacedir(r,'.pebble/refs'))
 race('objects-rebound',lambda r:replacedir(r,'.pebble/objects'))
print(f'{len(results)} passed')
