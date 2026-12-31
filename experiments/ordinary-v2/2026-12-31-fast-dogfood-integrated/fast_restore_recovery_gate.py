"""Actual SIGKILL restore recovery, synthetic fixture only."""
import argparse,pathlib as P,json,os,shutil,subprocess,sys,tempfile,select,signal,fcntl
r=P.Path(__file__).resolve().parent;t=r.parent/'pebble-toolchain-dec30';sys.path.insert(0,str(t/'add-audit'));import fixture
p=argparse.ArgumentParser();p.add_argument('--fast-bundle',type=P.Path,required=True);p.add_argument('--report',type=P.Path,required=True);a=p.parse_args();assert not a.report.exists();fast=a.fast_bundle/'pebble-blood';codec=r/'fast-codec'
src=t/'add-audit/result-long1-reader-verified';source=src/'source';seed=src/'seed.bin';rev=20;marker=b'pebble-format 2\nrequires incremental-integrity-v1\nrequires staging-v1\n';leaf='assets/scene.bin';want=fixture.expected_history(seed,rev-1)[-3][leaf];revision='HEAD~2'
def snap(repo):return {x.relative_to(repo).as_posix():fixture.digest(x) for x in repo.rglob('*') if x.is_file()}
def work(repo):return {k:v for k,v in snap(repo).items() if not k.startswith('.pebble/') and k!=leaf}
def meta(repo):return {k:v for k,v in snap(repo).items() if k.startswith('.pebble/') and not k.startswith('.pebble/worktree-') and not k.endswith('.guard')}
def run(cmd,repo,env):
 q=subprocess.run(list(map(str,cmd)),cwd=repo,env=env,capture_output=True,timeout=240);assert q.returncode==0,(cmd,q.returncode,q.stdout,q.stderr);return q
def prepare(where):
 repo=where/'repo';where.mkdir();shutil.copytree(source,repo);(repo/'.pebble/format').write_bytes(marker);fixture.change(repo,rev,seed.stat().st_size);(repo/'src/file001.py').write_bytes(b'other dirty\n');(repo/'ignored.log').write_bytes(b'ignored\n');return repo
def guard_free(repo):
 for leaf in ('worktree.guard','write.guard'):
  with (repo/'.pebble'/leaf).open('rb') as f:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);fcntl.flock(f,fcntl.LOCK_UN)
def final(repo,env,metadata,other,pre):
 assert not (repo/'.pebble/worktree-journal').exists() and fixture.digest(repo/leaf)==want and work(repo)==other and meta(repo)==metadata
 arcs=list((repo/'.pebble').glob('worktree-completed-*'));assert len(arcs)==1
 for n in ('before-000000','old-000000'):assert fixture.digest(arcs[0]/n)==pre
 run([codec,'fsck',repo],repo,env);guard_free(repo)
frozen=snap(source);rows=[]
with tempfile.TemporaryDirectory(prefix='pebble-fast-restore-kill-') as td:
 w=P.Path(td);env=fixture.environment(w/'home',w/'tmp');env.pop('LD_PRELOAD',None)
 for seam in ['prepare-file','stage-sync','journal-publish','journal-published','retain','retain-renamed','retain-published','install','ticket-write','ticket-sync','ticket-close','install-ticket','install-renamed','install-published','namespace-sync','head','head-published','complete','complete-published']:
  where=w/seam;repo=prepare(where);metadata=meta(repo);other=work(repo);pre=fixture.digest(repo/leaf);assert pre!=want
  cmd=[fast,'restore',repo,revision,leaf];q=subprocess.Popen(list(map(str,cmd+['--pause='+seam])),cwd=repo,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
  try:
   ready,_,_=select.select([q.stdout],[],[],120);assert ready,(seam,q.poll());line=q.stdout.readline();assert line==f'PAUSED {seam}\n'.encode(),(seam,line,q.poll(),q.stderr.read() if q.poll() is not None else b'')
   os.killpg(q.pid,signal.SIGKILL);q.communicate(timeout=20);guard_free(repo)
   journal=(repo/'.pebble/worktree-journal').exists()
   if journal:run([fast,'recover-nested',repo],repo,env)
   elif seam!='complete-published':
    assert fixture.digest(repo/leaf)==pre and meta(repo)==metadata;run(cmd,repo,env)
   final(repo,env,metadata,other,pre)
   rows.append({'seam':seam,'actual_kill':True,'active_journal':journal,'exact_target_and_archive':True});print(rows[-1],flush=True);a.report.write_text(json.dumps({'rows':rows,'source_unchanged':snap(source)==frozen,'scope':'actual process kill, not loss of host power'},indent=2)+'\n')
  finally:
   if q.poll() is None:os.killpg(q.pid,signal.SIGKILL);q.communicate()
  shutil.rmtree(where)
print('PASS',len(rows),'actual restore crash seams')
