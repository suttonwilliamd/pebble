#!/usr/bin/env python3
"""Native Git metadata inventory exact against stock Git, source remains read-only."""
import argparse,hashlib,json,os,pathlib,random,shutil,subprocess,tempfile,select,stat
P=pathlib.Path
p=argparse.ArgumentParser()
for k in ('reader','git','report','shim'):p.add_argument('--'+k,type=P,required=True)
a=p.parse_args();rows=[]
K={1:'commit',2:'tree',3:'blob',4:'tag'}
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def snap(root):
 r=[]
 for parent,dirs,files in os.walk(root,followlinks=False):
  for n in dirs+files:
   p=P(parent)/n;s=p.lstat();r.append((p.relative_to(root).as_posix(),s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns,digest(p) if stat.S_ISREG(s.st_mode) else os.readlink(p) if stat.S_ISLNK(s.st_mode) else None))
 return sorted(r)
def decode(raw):
 assert hashlib.sha256(raw[:-32]).digest()==raw[-32:]
 data=memoryview(raw[:-32]);i=0
 def take(n):
  nonlocal i
  assert i+n<=len(data);v=bytes(data[i:i+n]);i+=n;return v
 def u32():return int.from_bytes(take(4),'big')
 def string():return take(u32()).decode()
 assert take(10)==b'PBGITREPO\0' and u32()==1
 head=string();refs={}
 for _ in range(u32()):
  name=string();h=string();assert name not in refs;refs[name]=h
 assert list(refs)==sorted(refs) and head in refs
 objects={}
 for _ in range(u32()):
  k=K[take(1)[0]];h=take(20).hex();n=int.from_bytes(take(8),'big');body=take(n);assert hashlib.sha1(f'{k} {n}\0'.encode()+body).hexdigest()==h;objects[h]=(k,body)
 assert list(objects)==sorted(objects) and i==len(data)
 return head,refs,objects
def call(*args,cwd=None,env=None):
 return subprocess.run(list(map(str,args)),cwd=cwd,env=env,capture_output=True,timeout=120)
def must(q):assert q.returncode==0,(q.args,q.returncode,q.stderr[:500]);return q.stdout
with tempfile.TemporaryDirectory(prefix='git-repository-reader-') as t:
 t=P(t);repo=t/'r';repo.mkdir();env={**os.environ,'GIT_CONFIG_NOSYSTEM':'1','GIT_CONFIG_GLOBAL':'/dev/null','GIT_AUTHOR_NAME':'Fixture','GIT_AUTHOR_EMAIL':'test@example.invalid','GIT_COMMITTER_NAME':'Fixture','GIT_COMMITTER_EMAIL':'test@example.invalid'}
 def g(*args,cwd=repo):return must(call(a.git,*args,cwd=cwd,env=env))
 def record(name,**kw):
  rows.append({'case':name,'verified':True,**kw});a.report.write_text(json.dumps(rows,indent=2)+'\n');print(name,flush=True)
 def check(name,gitdir):
  # Use stock Git before snapshot, which may update ancillary caches.
  head=g('--git-dir',gitdir,'symbolic-ref','HEAD').strip().decode()
  refs=dict(x.decode().split() for x in g('--git-dir',gitdir,'for-each-ref','--format=%(refname) %(objectname)').splitlines())
  objects={}
  for line in g('--git-dir',gitdir,'cat-file','--batch-all-objects','--batch-check=%(objectname) %(objecttype) %(objectsize)').splitlines():
   h,k,n=line.decode().split();body=g('--git-dir',gitdir,'cat-file',k,h);assert len(body)==int(n);objects[h]=(k,body)
  before=snap(gitdir);one=must(call(a.reader,'repository',gitdir));two=must(call(a.reader,'repository',gitdir))
  assert one==two and snap(gitdir)==before;assert decode(one)==(head,refs,objects)
  record(name,objects=len(objects),refs=len(refs),exact=True)
 def refuse(name,gitdir,mut):
  dst=t/name;shutil.copytree(gitdir,dst,symlinks=True);mut(dst);before=snap(dst);q=call(a.reader,'repository',dst)
  assert q.returncode!=0 and not q.stdout and snap(dst)==before,(name,q.returncode,q.stderr)
  record(name,refused=True,reason=q.stderr.decode().strip())
 g('init','-q','-b','main','--object-format=sha1')
 data=bytearray(random.Random(17).randbytes(100000));(repo/'asset').write_bytes(data);(repo/'empty').write_bytes(b'');(repo/'link').symlink_to('asset');(repo/'run').write_bytes(b'run\n');(repo/'run').chmod(0o755)
 for i in range(5):
  if i:data[i*300:i*300+64]=bytes([i])*64;(repo/'asset').write_bytes(data)
  g('add','.');g('commit','-q','-m',f'edit {i}')
 g('branch','with/nested');g('tag','-a','annotated','-m','tag');g('tag','light')
 gd=repo/'.git';check('actual-loose-annotated-and-nested-refs',gd)
 g('gc','--aggressive','--prune=now');g('pack-refs','--all');check('actual-packed-delta-and-packed-refs',gd)
 data[100:180]=b'\x81'*80;(repo/'asset').write_bytes(data);g('add','asset');g('commit','-q','-m','mixed later')
 check('mixed-loose-packed-ref-override',gd)
 # Generate a second pack with same logical objects and different representation.
 temp=t/'extra';temp.mkdir();h=g('pack-objects','--all','--window=0',temp/'pack').decode().strip()
 for ext in ('pack','idx'):
  f=temp/f'pack-{h}.{ext}';shutil.copy2(f,gd/'objects/pack'/f.name)
 check('multiple-packs-exact-duplicates',gd)
 # A genuinely bare Git repository is directly supported too.
 bare=t/'bare.git';g('clone','-q','--bare',repo,bare);check('actual-bare',bare)
 def pack(d):return next((d/'objects/pack').glob('pack-*.pack'))
 def corrupt(d):p=pack(d);p.chmod(0o600);v=bytearray(p.read_bytes());v[15]^=1;p.write_bytes(v)
 def detached(d):(d/'HEAD').write_text('0'*40+'\n')
 def missing(d):(d/'refs/heads/main').parent.mkdir(parents=True,exist_ok=True);(d/'refs/heads/main').write_text('1'*40+'\n')
 refuse('pack-corrupt-refused',gd,corrupt)
 refuse('detached-head-refused',gd,detached)
 refuse('missing-ref-obj-refused',gd,missing)
 refuse('alternates-refused',gd,lambda d:(d/'objects/info/alternates').write_text('/not/used\n'))
 refuse('shallow-refused',gd,lambda d:(d/'shallow').write_text('0'*40+'\n'))
 refuse('commondir-refused',gd,lambda d:(d/'commondir').write_text('..\n'))
 refuse('symbolic-non-head-refused',gd,lambda d:(d/'refs/heads/alias').write_text('ref: refs/heads/main\n'))
 refuse('promisor-refused',gd,lambda d:(pack(d).with_suffix('.promisor')).write_bytes(b''))
 refuse('sha256-config-refused',gd,lambda d:(d/'config').write_text('[extensions]\nobjectformat = sha256\n'))
 def refsym(d):p=d/'refs/heads/alias';p.symlink_to('main')
 refuse('ref-symlink-refused',gd,refsym)
 def loosebad(d):
  fan=d/'objects/ab';fan.mkdir(exist_ok=True);(fan/('f'*38)).write_bytes(b'invalid')
 refuse('loose-corrupt-refused',gd,loosebad)
 # Source changed while second read of one actual pack is paused.
 d=t/'race';shutil.copytree(gd,d);f=pack(d)
 proc=subprocess.Popen([str(a.reader),'repository',str(d)],env={**env,'LD_PRELOAD':str(a.shim),'PB_STATUS_TEST_PAUSE_NAME':f.name,'PB_STATUS_TEST_PAUSE_COUNT':'2'},stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 try:
  assert select.select([proc.stderr],[],[],30)[0] and proc.stderr.readline()==b'STATUS-PAUSED\n'
  corrupt(d);changed=snap(d);out,err=proc.communicate(b'x',timeout=60);assert proc.returncode!=0 and not out and snap(d)==changed,(proc.returncode,err)
  record('late-repo-pack-mutation',refused=True,external_change_preserved=True)
 finally:
  if proc.poll() is None:proc.kill();proc.communicate()
print(len(rows),'actual Git repository reader cases passed')
