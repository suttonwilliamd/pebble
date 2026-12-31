"""Actual root fast restore, canonical v4 recovery, no production repos."""
import argparse,json,os,pathlib as P,shutil,subprocess,sys,tempfile,select,signal,fcntl
r=P.Path(__file__).resolve().parent;t=r.parent/'pebble-toolchain-dec30';sys.path.insert(0,str(t/'add-audit'));import fixture
p=argparse.ArgumentParser();p.add_argument('--bundle',type=P.Path,required=True);p.add_argument('--report',type=P.Path,required=True);a=p.parse_args();assert not a.report.exists()
cli=a.bundle/'pebble-blood';base=r/'integrated-bundle';codec=base/'pv2-codec';leaf='root.bin';want=b'first root\x00file\n'*16;new=b'second root\x00file\n'*16;dirty=b'preserve dirty root\n'
def snap(repo):return {x.relative_to(repo).as_posix():('link:'+os.readlink(x) if x.is_symlink() else fixture.digest(x)) for x in repo.rglob('*') if x.is_file() or x.is_symlink()}
def work(repo):return {k:v for k,v in snap(repo).items() if not k.startswith('.pebble/') and k!=leaf}
def meta(repo):return {k:v for k,v in snap(repo).items() if k.startswith('.pebble/') and not k.startswith('.pebble/worktree-') and not k.endswith('.guard')}
def run(cmd,repo,ok=True):
 q=subprocess.run(list(map(str,cmd)),cwd=repo,env=env,capture_output=True,timeout=120)
 assert (q.returncode==0)==ok,(cmd,q.returncode,q.stdout[-200:],q.stderr[-500:])
 return q
def guard_free(repo):
 for name in ('worktree.guard','write.guard'):
  with (repo/'.pebble'/name).open('rb') as f:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);fcntl.flock(f,fcntl.LOCK_UN)
def final(repo,metadata,other):
 assert not (repo/'.pebble/worktree-journal').exists() and (repo/leaf).read_bytes()==want and work(repo)==other and meta(repo)==metadata
 arcs=list((repo/'.pebble').glob('worktree-completed-*'));assert len(arcs)==1
 for n in ('before-000000','old-000000'):assert (arcs[0]/n).read_bytes()==dirty
 j=json.loads((arcs[0]/'intent.json').read_text());assert j['Version']==4 and j['Intent']['Directories'] is None and j['Intent']['RestorePath']==leaf
 run([codec,'fsck',repo],repo);guard_free(repo)
rows=[]
def save(**row):
 rows.append(row);print(row,flush=True);a.report.write_text(json.dumps({'rows':rows,'scope':'root regular replacement; exact original dirty bytes and peer, canonical root v4 journal, actual SIGKILL recovery'},indent=2)+'\n')
with tempfile.TemporaryDirectory(prefix='pebble-root-restore-') as td:
 w=P.Path(td);env=fixture.environment(w/'home',w/'tmp');source=w/'source';source.mkdir()
 run([base/'pebble-blood','fast-init'],source)
 (source/'src').mkdir();(source/'src/nested').write_bytes(b'peer\n')
 for i,val in enumerate((want,new)):
  (source/leaf).write_bytes(val)
  ad=w/f'add{i}';ci=w/f'commit{i}';ad.mkdir(mode=0o700);ci.mkdir(mode=0o700)
  args=['--file',leaf]+(['--file','src/nested'] if i==0 else [])
  run([base/'pebble-blood','add',source,ad,*args],source);run([base/'pebble-blood','commit',source,ci,*fixture.identity(i,f'root {i}')],source)
 (source/leaf).write_bytes(dirty);(source/'src/nested').write_bytes(b'unselected dirty\n');frozen=snap(source)
 def prep(name):
  repo=w/name;shutil.copytree(source,repo);return repo,meta(repo),work(repo)
 repo,metadata,other=prep('direct');run([cli,'restore',repo,'HEAD~1',leaf],repo);final(repo,metadata,other);save(case='direct',exact=True)
 for seam in ['prepare-file','stage-sync','journal-publish','journal-published','retain','retain-renamed','retain-published','install','ticket-write','ticket-sync','ticket-close','install-ticket','install-renamed','install-published','namespace-sync','head','head-published','complete','complete-published']:
  repo,metadata,other=prep(seam);cmd=[cli,'restore',repo,'HEAD~1',leaf]
  q=subprocess.Popen(list(map(str,cmd+['--pause='+seam])),cwd=repo,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
  try:
   ready,_,_=select.select([q.stdout],[],[],120);assert ready,(seam,q.poll());line=q.stdout.readline();assert line==f'PAUSED {seam}\n'.encode(),(seam,line,q.poll(),q.stderr.read() if q.poll() is not None else b'')
   os.killpg(q.pid,signal.SIGKILL);q.communicate(timeout=20);guard_free(repo)
   journal=(repo/'.pebble/worktree-journal').exists()
   if journal:
    before=snap(repo);run([cli,'recover-nested',repo],repo,False);assert snap(repo)==before
    run([cli,'recover-root',repo],repo)
   elif seam!='complete-published':
    assert (repo/leaf).read_bytes()==dirty and meta(repo)==metadata;run(cmd,repo)
   final(repo,metadata,other);save(case=seam,actual_kill=True,active_journal=journal,verified_original=True)
  finally:
   if q.poll() is None:os.killpg(q.pid,signal.SIGKILL);q.communicate()
  shutil.rmtree(repo)
 for label,alter,args in [
  ('untracked',lambda p:(p/'absent').write_bytes(b'x'),['HEAD','absent']),
  ('symlink',lambda p:((p/leaf).unlink(),(p/leaf).symlink_to('src/nested')),['HEAD',leaf]),
  ('alias',lambda p:(p/'ROOT.BIN').write_bytes(b'alias'),['HEAD',leaf]),
  ('bad-revision',lambda p:None,['HEAD~2',leaf])]:
  repo,_,_=prep(label);alter(repo);before=snap(repo);run([cli,'restore',repo,*args],repo,False);assert snap(repo)==before;save(case=label,refused=True)
 # Existing strict marker still dispatches the original root helper and preserves legacy recovery.
 repo,_,other=prep('strict-root');(repo/'.pebble/format').write_bytes(b'pebble-format 2\nrequires filesystem-v1\nrequires staging-v1\n')
 run([cli,'restore',repo,'HEAD~1',leaf],repo);assert (repo/leaf).read_bytes()==want and work(repo)==other
 run([codec,'fsck',repo],repo);save(case='strict-original-route',exact=True)
 repo,metadata,other=prep('missing-root');(repo/leaf).unlink();run([cli,'restore',repo,'HEAD~1',leaf],repo)
 assert (repo/leaf).read_bytes()==want and work(repo)==other and meta(repo)==metadata
 run([codec,'fsck',repo],repo);save(case='absent-root-recreated',exact=True)
 # A selected staged modification must be refused; unrelated staged work is retained.
 for label,path in [('staged-selected',leaf),('staged-peer','src/nested')]:
  repo,_,_=prep(label);ad=w/f'add-{label}';ad.mkdir(mode=0o700)
  run([base/'pebble-blood','add',repo,ad,'--file',path],repo);before=snap(repo);metadata=meta(repo);other=work(repo)
  if path==leaf:
   run([cli,'restore',repo,'HEAD~1',leaf],repo,False);assert snap(repo)==before;save(case=label,refused=True)
  else:
   run([cli,'restore',repo,'HEAD~1',leaf],repo);final(repo,metadata,other);save(case=label,exact_staged_peer_preserved=True)
 assert snap(source)==frozen
print('PASS',len(rows),'actual fast root restore gates')
