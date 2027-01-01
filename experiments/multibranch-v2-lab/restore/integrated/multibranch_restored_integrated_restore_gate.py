"""Explicit v2 selected restore on a different branch; actual interruption and stale ref binding."""
import pathlib as P,sys,os,hashlib,json,shutil,tempfile,subprocess,select,signal,fcntl
r=P.Path(__file__).resolve().parent;t=r.parent/'pebble-toolchain-dec30';sys.path.insert(0,str(t/'add-audit'));import fixture
b=r/'multibranch-restored-integrated-bundle';cli=b/'pebble-blood';out=r/'multibranch-restored-integrated-restore-gate.json';assert not out.exists()
marker=b'pebble-format 2\nrequires incremental-integrity-v2\nrequires staging-v1\n'
leaves=('root.bin','src/nested.bin');want={p:('old '+p+'\n').encode()*20 for p in leaves};new={p:('new '+p+'\n').encode()*20 for p in leaves};dirty={p:('dirty '+p+'\n').encode()*20 for p in leaves}
def snap(w):return {f.relative_to(w).as_posix():('link:'+os.readlink(f) if f.is_symlink() else hashlib.sha256(f.read_bytes()).hexdigest()) for f in w.rglob('*') if f.is_file() or f.is_symlink()}
def work(w,leaf):return {k:v for k,v in snap(w).items() if not k.startswith('.pebble/') and k!=leaf}
def meta(w):return {k:v for k,v in snap(w).items() if k.startswith('.pebble/') and not k.startswith('.pebble/worktree-') and not k.endswith('.guard')}
def run(a,w,env,ok=True,reason=None):
 q=subprocess.run([str(cli),*map(str,a)],cwd=w,env=env,capture_output=True,timeout=120);text=(q.stdout+q.stderr).decode(errors='replace')
 assert (q.returncode==0)==ok,(a,q.returncode,text[-2000:])
 if reason:assert reason in text,(reason,text)
 return q
def kill(a,w,env,seam):
 q=subprocess.Popen([str(cli),*map(str,a),'--pause='+seam],cwd=w,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
 try:
  ready,_,_=select.select([q.stdout],[],[],120);assert ready,(seam,q.poll())
  line=q.stdout.readline();assert line==f'PAUSED {seam}\n'.encode(),(seam,line,q.poll(),q.stderr.read() if q.poll() is not None else b'')
  os.killpg(q.pid,signal.SIGKILL);q.communicate(timeout=20)
 finally:
  if q.poll() is None:os.killpg(q.pid,signal.SIGKILL);q.communicate()
def guards(w):
 for f in ('worktree.guard','write.guard'):
  with (w/'.pebble'/f).open('rb') as fd:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);fcntl.flock(fd,fcntl.LOCK_UN)
def ref(w,name):return w/'.pebble/refs'/(hashlib.sha256(name.encode()).hexdigest()+'.ref')
def refwire(name,id):raw=name.encode();return len(raw).to_bytes(4,'big')+raw+id
def verify(w,leaf,m,others,env):
 assert not (w/'.pebble/worktree-journal').exists() and (w/leaf).read_bytes()==want[leaf] and work(w,leaf)==others and meta(w)==m
 arcs=list((w/'.pebble').glob('worktree-completed-*'));assert len(arcs)==1
 for n in ('before-000000','old-000000'):assert (arcs[0]/n).read_bytes()==dirty[leaf]
 j=json.loads((arcs[0]/'intent.json').read_text());assert j['Version']==5 and len(j['Intent']['RestoreRefCatalog'])==32 and j['Intent']['RestorePath']==leaf
 run(['fsck',w],w,env);guards(w)
rows=[]
def record(**row):rows.append(row);print(row,flush=True);out.write_text(json.dumps({'rows':rows,'scope':'Explicit v2 root and nested existing regular restoration; catalog bound before/after recovery; exact branch revision, worktree and archives; actual process kills, not host power failure.'},indent=2)+'\n')
with tempfile.TemporaryDirectory(prefix='pb-v2-restore-') as td:
 w=P.Path(td);env=fixture.environment(w/'home',w/'tmp');src=w/'source';src.mkdir()
 run(['fast-init-branches'],src,env);assert (src/'.pebble/format').read_bytes()==marker
 (src/'src').mkdir();(src/'peer.txt').write_bytes(b'clean peer')
 for i,contents in enumerate((want,new)):
  for leaf,value in contents.items():(src/leaf).write_bytes(value)
  ad=w/f'a{i}';ci=w/f'c{i}';ad.mkdir(mode=0o700);ci.mkdir(mode=0o700)
  args=['--file','root.bin','--file','src/nested.bin']+(['--file','peer.txt'] if i==0 else [])
  run(['add',src,ad,*args],src,env);run(['commit',src,ci,*fixture.identity(i,f'restore {i}')],src,env)
  if i==0:
   for name in ('feature','unrelated'):
    ip=w/name;ip.mkdir(mode=0o700);run(['branch-create',src,ip,'heads/'+name],src,env)
 for leaf,val in dirty.items():(src/leaf).write_bytes(val)
 (src/'peer.txt').write_bytes(b'dirty peer');(src/'untracked').write_bytes(b'untouched')
 frozen=snap(src)
 def prep(name,leaf):
  repo=w/name;shutil.copytree(src,repo);return repo,meta(repo),work(repo,leaf)
 for idx,leaf in enumerate(leaves):
  recovery='recover-nested' if '/' in leaf else 'recover-root';wrong='recover-root' if '/' in leaf else 'recover-nested'
  repo,m,others=prep(f'direct-{idx}',leaf);run(['restore',repo,'heads/feature' if idx else 'feature',leaf],repo,env);verify(repo,leaf,m,others,env);record(case='cross-branch-direct',leaf=leaf,exact=True)
  shutil.rmtree(repo)
  for seam in ['prepare-file','stage-sync','journal-publish','journal-published','retain','retain-renamed','retain-published','install','ticket-write','ticket-sync','ticket-close','install-ticket','install-renamed','install-published','namespace-sync','head','head-published','complete','complete-published']:
   repo,m,others=prep(f'{idx}-{seam}',leaf);cmd=['restore',repo,'feature',leaf];kill(cmd,repo,env,seam);guards(repo)
   active=(repo/'.pebble/worktree-journal').exists()
   if active:
    initial=snap(repo);run([wrong,repo],repo,env,False);assert initial==snap(repo)
    run([recovery,repo],repo,env)
   elif seam!='complete-published':
    assert (repo/leaf).read_bytes()==dirty[leaf] and meta(repo)==m;run(cmd,repo,env)
   verify(repo,leaf,m,others,env);record(case=seam,leaf=leaf,actual_kill=True,active_journal=active,exact=True);shutil.rmtree(repo)
  for mutate in ('remove','advance','add','marker-downgrade','v4-downgrade'):
   repo,m,others=prep(f'{idx}-stale-{mutate}',leaf);kill(['restore',repo,'feature',leaf],repo,env,'journal-published')
   if mutate=='remove':p=ref(repo,'heads/unrelated');raw=p.read_bytes();p.unlink()
   elif mutate=='advance':p=ref(repo,'heads/unrelated');raw=p.read_bytes();p.write_bytes(refwire('heads/unrelated',ref(repo,'heads/main').read_bytes()[-33:]))
   elif mutate=='add':p=ref(repo,'heads/extra');raw=None;p.write_bytes(refwire('heads/extra',ref(repo,'heads/main').read_bytes()[-33:]))
   elif mutate=='marker-downgrade':p=repo/'.pebble/format';raw=p.read_bytes();p.write_bytes(raw.replace(b'integrity-v2',b'integrity-v1'))
   else:
    p=repo/'.pebble/worktree-journal/intent.json';raw=p.read_bytes();q=json.loads(raw);q['Version']=4;q['Intent'].pop('RestoreRefCatalog');q['SHA256']=hashlib.sha256(json.dumps(q['Intent'],separators=(',',':')).encode()).hexdigest();p.write_text(json.dumps(q,separators=(',',':')))
   before=snap(repo);run([recovery,repo],repo,env,False);assert snap(repo)==before
   if raw is None:p.unlink()
   else:p.write_bytes(raw)
   run([recovery,repo],repo,env);verify(repo,leaf,m,others,env);record(case='stale-'+mutate,leaf=leaf,refused_no_mutation=True,exact_resume=True);shutil.rmtree(repo)
  for target in (leaf,'peer.txt'):
   name=f'{idx}-staged-{target.replace("/","_")}';repo,_,_=prep(name,leaf);intent=w/(name+'-intent');intent.mkdir(mode=0o700)
   run(['add',repo,intent,'--file',target],repo,env);before=snap(repo);m=meta(repo);others=work(repo,leaf)
   if target==leaf:run(['restore',repo,'feature',leaf],repo,env,False);assert before==snap(repo);record(case='selected-staged-refusal',leaf=leaf,exact=True)
   else:run(['restore',repo,'feature',leaf],repo,env);verify(repo,leaf,m,others,env);record(case='peer-staged-preserved',leaf=leaf,exact=True)
   shutil.rmtree(repo)
 assert frozen==snap(src)
print('PASS',len(rows),'actual multibranch restore gates')
