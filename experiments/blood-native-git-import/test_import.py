#!/usr/bin/env python3
"""Read-only native Git import plan, independently materialize disposable Pebble v2 and roundtrip actual stock Git."""
import argparse, hashlib,json,os,pathlib,random,shutil,struct,subprocess,tempfile,stat
P=pathlib.Path
p=argparse.ArgumentParser()
for k in ('reader','git','native','go','export','report'):p.add_argument('--'+k,type=P,required=True)
a=p.parse_args();rows=[]
def sha(b):return hashlib.sha256(b).digest()
def call(*cmd,cwd=None,env=None,inp=None):return subprocess.run(list(map(str,cmd)),cwd=cwd,env=env,input=inp,capture_output=True,timeout=120)
def must(q):assert q.returncode==0,(q.args,q.returncode,q.stderr[:1000]);return q.stdout
def snap(d):return sorted((x.relative_to(d).as_posix(),x.lstat().st_ino,x.lstat().st_mtime_ns,x.lstat().st_size,sha(x.read_bytes()).hex() if x.is_file() and not x.is_symlink() else None) for x in d.rglob('*'))
def decode(raw):
 assert sha(raw[:-32])==raw[-32:];r=memoryview(raw[:-32]);i=0
 def take(n):
  nonlocal i
  assert i+n<=len(r);v=bytes(r[i:i+n]);i+=n;return v
 def u32():return int.from_bytes(take(4),'big')
 def text():return take(u32()).decode()
 assert take(12)==b'PBGITIMPORT\0' and u32()==1;fs=take(1)[0];assert fs in (0,1);head=text();refs={}
 for _ in range(u32()):
  n=text();v=text();assert n not in refs;refs[n]=v
 mapping={}
 for _ in range(u32()):
  n=text();v=text();assert n not in mapping;mapping[n]=v
 obs={}
 for _ in range(u32()):
  k=take(1)[0];h=take(32);n=int.from_bytes(take(8),'big');w=take(n);assert w[:5]==b'PB2\0'+bytes([k]) and int.from_bytes(w[5:13],'big')==len(w)-13 and sha(w)==h;assert (k,h) not in obs;obs[k,h]=w
 assert i==len(r) and head in refs and list(obs)==sorted(obs)
 return fs,head,refs,mapping,obs
def record(name,**kw):rows.append(dict(case=name,verified=True,**kw));a.report.write_text(json.dumps(rows,indent=2)+'\n');print(name,flush=True)
with tempfile.TemporaryDirectory(prefix='pb-import-plan-') as t:
 t=P(t);repo=t/'source';repo.mkdir();env={**os.environ,'GIT_CONFIG_NOSYSTEM':'1','GIT_CONFIG_GLOBAL':'/dev/null','GIT_AUTHOR_NAME':'Fixture Ü','GIT_AUTHOR_EMAIL':'author@example.invalid','GIT_COMMITTER_NAME':'Other Fixture','GIT_COMMITTER_EMAIL':'committer@example.invalid'}
 def g(*cmd,cwd=repo,extra=None,inp=None):return must(call(a.git,*cmd,cwd=cwd,env={**env,**(extra or {})},inp=inp))
 def commit(msg,n):
  d=f'{1700000000+n} +0530';g('commit','-q','-m',msg,extra={'GIT_AUTHOR_DATE':d,'GIT_COMMITTER_DATE':d})
 def inventory(gitdir):
  head=g('--git-dir',gitdir,'symbolic-ref','HEAD').strip();refs=g('--git-dir',gitdir,'for-each-ref','--format=%(refname) %(objectname)').splitlines();obs={}
  for line in g('--git-dir',gitdir,'cat-file','--batch-all-objects','--batch-check=%(objectname) %(objecttype) %(objectsize)').splitlines():
   h,k,n=line.decode().split();raw=g('--git-dir',gitdir,'cat-file',k,h);assert len(raw)==int(n);obs[h]=(k,raw)
  return head,refs,obs
 def plan(gitdir):
  before=snap(gitdir);r=must(call(a.reader,'plan-import',gitdir));assert snap(gitdir)==before and r==must(call(a.reader,'plan-import',gitdir));return r
 def materialize(raw,d):
  fs,head,refs,mapping,obs=decode(raw);d.mkdir();must(call(a.native,'init',cwd=d));m=d/'.pebble';(m/'format').write_text('pebble-format 2\n'+('requires filesystem-v1\n' if fs else '')+'requires staging-v1\n');(m/'HEAD').write_text('ref: '+head+'\n');(m/'index').write_text('pebble-index 1\nempty\n');(m/'objects').mkdir(exist_ok=True);(m/'refs').mkdir(exist_ok=True)
  for (k,h),wire in obs.items():(m/'objects'/f'{k:02x}-{h.hex()}.obj').write_bytes(wire)
  for n,v in refs.items():
   b=n.encode();assert v.startswith('pv2:commit:sha256:');h=bytes.fromhex(v.split(':')[-1]);(m/'refs'/(sha(b).hex()+'.ref')).write_bytes(struct.pack('>I',len(b))+b+b'\x05'+h)
  return fs,head,refs,mapping,obs
 g('init','-q','-b','main','--object-format=sha1');(repo/'empty').write_bytes(b'');(repo/'asset').write_bytes(random.Random(1).randbytes(20000));(repo/'run').write_bytes(b'#!/bin/sh\n');(repo/'run').chmod(0o755);(repo/'link').symlink_to('asset');(repo/'a').mkdir();(repo/'a'/'nested').write_text('café');(repo/'a.x').write_text('sort');g('add','.');commit('initial é',1);g('branch','feature');(repo/'main.txt').write_text('main');g('add','.');commit('main',2);g('checkout','-q','feature');(repo/'feature.txt').write_text('feature');g('add','.');commit('feature',3);g('checkout','-q','main');d='1700000004 +0530';g('merge','--no-ff','-m','merge','feature',extra={'GIT_AUTHOR_DATE':d,'GIT_COMMITTER_DATE':d});g('tag','v1')
 gitdir=repo/'.git';original=inventory(gitdir);raw=plan(gitdir);data=decode(raw);record('loose-merge-plan',objects=len(data[-1]),commits=len(data[-2]),refs=len(data[2]))
 g('gc','--prune=now');assert inventory(gitdir)==original;assert plan(gitdir)==raw;record('packed-plan-identical')
 dest=t/'pebble';fs,head,refs,mapping,obs=materialize(raw,dest);print('GO FSCK',must(call(a.go,'fsck',cwd=dest)).decode()[:300]);print('BLOOD FSCK',must(call(a.native,'fsck',dest)).decode()[:300]);record('independent-pebble-materialization-verified',objects=len(obs))
 must(call(a.export,'export',dest,t,'roundtrip'));roundtrip=t/'roundtrip';print(g('--git-dir',roundtrip,'fsck','--full','--strict','--no-reflogs').decode());assert inventory(roundtrip)==original;record('exact-stock-git-roundtrip',git_objects=len(original[2]),refs=len(original[1]))
 # Actual native publication, no independently synthesized files in this destination.
 before=snap(gitdir);new=t/'published';out=must(call(a.reader,'import-metadata',gitdir,t,new.name));assert b'working tree not materialized' in out and snap(gitdir)==before
 assert {x.name for x in new.iterdir()}=={'.pebble'}
 assert (new/'.pebble'/'import-map').read_text().startswith('PBGITIMPORT 1\n')
 for (k,h),wire in obs.items():assert (new/'.pebble'/'objects'/f'{k:02x}-{h.hex()}.obj').read_bytes()==wire
 must(call(a.go,'fsck',cwd=new));must(call(a.native,'fsck',new));record('native-metadata-publication-full-fsck',objects=len(obs))
 must(call(a.export,'export',new,t,'native-roundtrip'));assert inventory(t/'native-roundtrip')==original;record('native-publication-exact-roundtrip',git_objects=len(original[2]))
 for name,parent,leaf in [('existing-target',t,new.name),('inside-source-metadata',gitdir,'illegal'),('inside-source-worktree',repo,'illegal'),('invalid-leaf',t,'.git')]:
  b=snap(new);source_before=snap(gitdir);q=call(a.reader,'import-metadata',gitdir,parent,leaf);assert q.returncode!=0 and not q.stdout and snap(new)==b and snap(gitdir)==source_before,(name,q.returncode,q.stderr);record(name,refused=True)
 alias=t/'alias';alias.symlink_to(t,target_is_directory=True);q=call(a.reader,'import-metadata',gitdir,alias,'illegal');assert q.returncode!=0 and not (t/'illegal').exists();record('symlink-parent-refused',refused=True)
 def reject(name,mut):
  target=t/name;shutil.copytree(repo,target,symlinks=True);mut(target);before=snap(target/'.git');q=call(a.reader,'plan-import',target/'.git');assert q.returncode!=0 and not q.stdout and snap(target/'.git')==before,(name,q.returncode,q.stderr);record(name,refused=True,reason=q.stderr.decode().strip())
 reject('annotated-tag',lambda d:g('tag','-a','annotated','-m','unsupported',cwd=d))
 def distinct(d):
  (d/'new').write_text('new');g('add','.',cwd=d);g('commit','-qm','distinct',cwd=d,extra={'GIT_AUTHOR_DATE':'1700000005 +0000','GIT_COMMITTER_DATE':'1700000006 +0000'})
 reject('distinct-times',distinct)
 def unsupported_remote(d):g('update-ref','refs/remotes/origin/main','HEAD',cwd=d)
 reject('remote-ref',unsupported_remote)
 def badpath(d):
  (d/'CON.txt').write_text('x');g('add','.',cwd=d);g('commit','-qm','bad path',cwd=d,extra={'GIT_AUTHOR_DATE':'1700000005 +0000','GIT_COMMITTER_DATE':'1700000005 +0000'})
 reject('nonportable-path',badpath)
 def fakecommit(d,tree,header=b''):
  raw=b'tree '+tree+b'\nparent '+g('rev-parse','HEAD',cwd=d).strip()+b'\nauthor Fixture <a@example.invalid> 1700000005 +0000\ncommitter Fixture <a@example.invalid> 1700000005 +0000\n'+header+b'\nmessage\n';h=g('hash-object','-w','-t','commit','--stdin',cwd=d,inp=raw).strip();g('update-ref','refs/heads/main',h.decode(),cwd=d)
 reject('extra-header',lambda d:fakecommit(d,g('rev-parse','HEAD^{tree}',cwd=d).strip(),b'encoding UTF-8\n'))
 def empty_dir(d):
  empty=g('mktree',cwd=d,inp=b'').strip();tree=g('mktree',cwd=d,inp=b'040000 tree '+empty+b'\tempty-dir\n').strip();fakecommit(d,tree)
 reject('empty-directory',empty_dir)
 def submodule(d):
  h=g('rev-parse','HEAD',cwd=d).strip();tree=g('mktree',cwd=d,inp=b'160000 commit '+h+b'\tsub\n').strip();fakecommit(d,tree)
 reject('submodule',submodule)
print(len(rows),'verified import plan cases')
