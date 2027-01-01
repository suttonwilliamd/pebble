"""Bounded explicit v2 different-tree checkout, all-file archive & actual kills."""
import pathlib as P,sys,os,hashlib,json,shutil,tempfile,subprocess,select,signal,fcntl
r=P.Path(__file__).resolve().parent;t=r.parent/'pebble-toolchain-dec30';sys.path.insert(0,str(t/'add-audit'));import fixture
b=r/'multibranch-checked-integrated-bundle';cli=b/'pebble-blood';out=r/'multibranch-checked-integrated-legacy-checkout-gate.json';assert not out.exists()
leaves=('a.bin','b.bin','c.bin');old={'a.bin':(b'old A\x00',0o755),'b.bin':(b'',0o644),'c.bin':(b'old C',0o644)};new={'a.bin':(b'new A',0o644),'b.bin':(b'new B\xff',0o755),'c.bin':(b'',0o755)}
def put(repo,files):
 for name,(data,mode) in files.items():(repo/name).write_bytes(data);(repo/name).chmod(mode)
def snap(w):return {f.relative_to(w).as_posix():('link:'+os.readlink(f) if f.is_symlink() else (hashlib.sha256(f.read_bytes()).hexdigest(),f.stat().st_mode&0o777)) for f in w.rglob('*') if f.is_file() or f.is_symlink()}
def work(w):return {k:v for k,v in snap(w).items() if not k.startswith('.pebble/') and k not in leaves}
def meta(w):return {k:v for k,v in snap(w).items() if k.startswith('.pebble/') and not k.startswith('.pebble/worktree-') and not k.endswith('.guard') and k!='.pebble/HEAD' and not k.startswith('.pebble/.pebble-tmp-')}
def run(a,w,env,ok=True,reason=None):
 q=subprocess.run([str(cli),*map(str,a)],cwd=w,env=env,capture_output=True,timeout=180);text=(q.stdout+q.stderr).decode(errors='replace')
 assert (q.returncode==0)==ok,(a,q.returncode,text[-2000:])
 if reason:assert reason in text,(reason,text)
 return q
def kill(a,w,env,seam):
 q=subprocess.Popen([str(cli),*map(str,a),'--pause='+seam],cwd=w,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
 try:
  ready,_,_=select.select([q.stdout],[],[],180);assert ready,(seam,q.poll())
  line=q.stdout.readline();assert line==f'PAUSED {seam}\n'.encode(),(seam,line,q.poll(),q.stderr.read() if q.poll() is not None else b'')
  os.killpg(q.pid,signal.SIGKILL);q.communicate(timeout=20)
 finally:
  if q.poll() is None:os.killpg(q.pid,signal.SIGKILL);q.communicate()
def guards(w):
 for f in ('worktree.guard','write.guard'):
  with (w/'.pebble'/f).open('rb') as fd:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);fcntl.flock(fd,fcntl.LOCK_UN)
def ref(w,name):return w/'.pebble/refs'/(hashlib.sha256(name.encode()).hexdigest()+'.ref')
def refwire(name,id):raw=name.encode();return len(raw).to_bytes(4,'big')+raw+id
def verify(w,m,others,env,dest='feature',expected=old,previous=new,count=1):
 assert not (w/'.pebble/worktree-journal').exists() and work(w)==others and meta(w)==m,(w.name,{k:v for k,v in meta(w).items() if m.get(k)!=v},{k:v for k,v in m.items() if meta(w).get(k)!=v},work(w)==others)
 assert (w/'.pebble/HEAD').read_bytes()==f'ref: heads/{dest}\n'.encode()
 for f in (w/'.pebble').glob('.pebble-tmp-*'):
  assert f.is_file() and not f.is_symlink() and f.stat().st_mode&0o777==0o600 and f.read_bytes() in (b'ref: heads/main\n',b'ref: heads/feature\n')
 for name,(data,mode) in expected.items():assert (w/name).read_bytes()==data and (w/name).stat().st_mode&0o777==mode
 arcs=list((w/'.pebble').glob('worktree-completed-*'));assert len(arcs)==count
 for arc in arcs:
  j=json.loads((arc/'intent.json').read_text());assert j['Version']==5 and 'CheckoutRefCatalog' not in j['Intent'] and [x['Path'] for x in j['Intent']['Files']]==list(leaves)
  for i,name in enumerate(leaves):
   orig=j['Intent']['Files'][i]['Original'];data=(arc/f'before-{i:06}').read_bytes();assert hashlib.sha256(data).digest()==bytes(orig['Sum'])
   assert (arc/f'old-{i:06}').read_bytes()==data
 run(['fsck',w],w,env);guards(w)
rows=[]
def record(**row):rows.append(row);print(row,flush=True);out.write_text(json.dumps({'rows':rows,'scope':'Explicit v2 bounded three changed root regular files (+ mode changes and empty file); exact all-file archive, full ref catalog, index and peer worktree; actual process kills.'},indent=2)+'\n')
with tempfile.TemporaryDirectory(prefix='pb-v2-checkout-') as td:
 w=P.Path(td);env=fixture.environment(w/'home',w/'tmp');src=w/'source';src.mkdir()
 run(['fast-init-branches'],src,env)
 (src/'src').mkdir();(src/'src/nested.bin').write_bytes(b'unchanged nested');(src/'peer.txt').write_bytes(b'clean peer')
 def commit(repo,label,paths,i):
  ad=w/(label+'a');ci=w/(label+'c');ad.mkdir(mode=0o700);ci.mkdir(mode=0o700);run(['add',repo,ad,*[x for p in paths for x in ('--file',p)]],repo,env);run(['commit',repo,ci,*fixture.identity(i,label)],repo,env)
 put(src,old);commit(src,'initial',list(leaves)+['peer.txt','src/nested.bin'],0)
 for name in ('feature','unrelated'):
  ip=w/name;ip.mkdir(mode=0o700);run(['branch-create',src,ip,'heads/'+name],src,env)
 put(src,new);commit(src,'tip',list(leaves),1)
 (src/'peer.txt').write_bytes(b'dirty peer');(src/'untracked').write_bytes(b'untouched');(src/'.pebble/format').write_bytes(b'pebble-format 2\nrequires filesystem-v1\nrequires staging-v1\n');frozen=snap(src)
 def prep(name):
  repo=w/name;shutil.copytree(src,repo);return repo,meta(repo),work(repo)
 cmd=lambda repo:['checkout',repo,'feature']
 repo,m,others=prep('direct');run(cmd(repo),repo,env);verify(repo,m,others,env)
 run(['checkout',repo,'main'],repo,env);verify(repo,m,others,env,'main',new,old,2);record(case='direct-roundtrip',exact=True)
 shutil.rmtree(repo)
 seams=['prepare-file-000000','prepare-file-000001','prepare-file-000002','stage-sync','journal-publish','journal-published']
 for stem in ('retain','retain-renamed','retain-published','install','install-ticket','install-renamed','install-published'):
  seams.extend(stem+f'-{i:06}' for i in range(3))
 seams+=['namespace-sync','head','head-before','head-visible','head-published','complete','complete-published']
 for seam in seams:
  repo,m,others=prep(seam);kill(cmd(repo),repo,env,seam);guards(repo)
  active=(repo/'.pebble/worktree-journal').exists()
  if active:run(['recover-checkout',repo],repo,env)
  elif seam!='complete-published':
   for name,(data,mode) in new.items():assert (repo/name).read_bytes()==data
   run(cmd(repo),repo,env)
  verify(repo,m,others,env);record(case=seam,actual_kill=True,active_journal=active,exact=True);shutil.rmtree(repo)
 assert frozen==snap(src)
print('PASS',len(rows),'actual legacy v5 checkout gate groups')
