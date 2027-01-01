"""Actual process-kill recovery for versioned fast ADD; synthetic disposable only."""
import argparse,hashlib,json,os,pathlib,shutil,subprocess,sys,tempfile,select,fcntl,signal,re
P=pathlib.Path;r=P(__file__).resolve().parent;t=r.parent/'pebble-toolchain-dec30';sys.path.insert(0,str(t/'add-audit'));import fixture,verify_raw_history as audit
p=argparse.ArgumentParser();p.add_argument('--fast',type=P,required=True);p.add_argument('--fast-codec',type=P,required=True);p.add_argument('--report',type=P,required=True);a=p.parse_args();a.fast=a.fast.resolve();a.fast_codec=a.fast_codec.resolve();a.report=a.report.resolve();assert not a.report.exists()
src=t/'add-audit/result-long1-reader-verified';source=src/'source';seed=src/'seed.bin';rev=20;marker=b'pebble-format 2\nrequires incremental-integrity-v2\nrequires staging-v1\n';oldmarker=(source/'.pebble/format').read_bytes();oldcli=r.parent/'pebble-add-next-dec30/actual-full-bundle/pebble-blood';intent_name='incremental-add-intent.bin'
def add_feature(repo):
 refs=repo/'.pebble/refs'; main=refs/(hashlib.sha256(b'heads/main').hexdigest()+'.ref')
 wire=main.read_bytes();assert wire[4:-33]==b'heads/main' and wire[-33]==5
 name=b'heads/feature'
 path=refs/(hashlib.sha256(name).hexdigest()+'.ref')
 new=len(name).to_bytes(4,'big')+name+wire[-33:];path.write_bytes(new)
 return new
def feature_ref(repo):
 return repo/'.pebble/refs'/(hashlib.sha256(b'heads/feature').hexdigest()+'.ref')

def snapshot(repo):return {x.relative_to(repo).as_posix():fixture.digest(x) for x in repo.rglob('*') if x.is_file()}
def physical(repo):
 d={}
 for name,val in snapshot(repo).items():
  if not name.startswith('.pebble/'):continue
  rel=name[len('.pebble/'):];leaf=rel.split('/')[-1]
  if rel in ('format','HEAD','index','pack-catalog') or re.fullmatch(r'pack-[0-9a-f]{64}\.(idx|pack)',rel) or re.fullmatch(r'refs/[0-9a-f]{64}\.ref',rel):d[name]=val
  elif rel in ('worktree.guard','write.guard'):continue
  else:assert leaf.startswith(('.pebble-tmp-','.pb-','.pebble-')) and (repo/name).is_file() and not (repo/name).is_symlink(),('unexpected file',name)
 return d
def worktree(repo):return {name:val for name,val in snapshot(repo).items() if not name.startswith('.pebble/')}
def run(cmd,repo,env):
 q=subprocess.run(list(map(str,cmd)),cwd=repo,env=env,capture_output=True,timeout=180);assert q.returncode==0,(cmd,q.returncode,q.stdout,q.stderr);return q
def prepare(where):
 where.mkdir();repo=where/'repo';shutil.copytree(source,repo);(repo/'.pebble/format').write_bytes(marker);add_feature(repo);fixture.change(repo,rev,seed.stat().st_size);(repo/'src/file001.py').write_bytes(b'dirty unselected\n');(repo/'ignored.log').write_bytes(b'ignored\n');intent=where/'intent';intent.mkdir(mode=0o700);return repo,intent
def cmd(repo,intent,*more):return [a.fast,'fast-add-snapshot-lab',repo,intent,'--file','assets/scene.bin','--file','src/file000.py',*more]
def resume(repo,intent):return [a.fast,'fast-add-resume',repo,intent]
def guard_free(repo):
 for leaf in ['worktree.guard','write.guard']:
  with (repo/'.pebble'/leaf).open('rb') as f:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);fcntl.flock(f,fcntl.LOCK_UN)
def verify(repo,intent,where,env,expected_work):
 assert feature_ref(repo).read_bytes()[4:-33]==b'heads/feature';assert worktree(repo)==expected_work and (repo/'.pebble/format').read_bytes()==marker;guard_free(repo)
 run([a.fast_codec,'fsck',repo],repo,env);copy=where/'audit-copy';shutil.copytree(repo,copy);(copy/'.pebble/format').write_bytes(oldmarker);run([oldcli,'fsck',copy],copy,env);run([t/'go-verified-reader','fsck'],copy,env);feature_ref(copy).unlink();v=audit.verify(copy,seed,rev,allow_partial=True,check_worktree=False);run([oldcli,'fsck',copy],copy,env);run([t/'go-verified-reader','fsck'],copy,env);shutil.rmtree(copy);assert v['staged_file_hash_checks']==66 and v['historical_file_hash_checks']==rev*66
 result=physical(repo);before=snapshot(repo);retained=snapshot(intent);run(resume(repo,intent),repo,env);assert snapshot(repo)==before and snapshot(intent)==retained;return result
rows=[];frozen=snapshot(source)
with tempfile.TemporaryDirectory(prefix='pebble-fast-add-kill-') as td:
 w=P(td);env=fixture.environment(w/'home',w/'tmp');env.pop('LD_PRELOAD',None)
 repo,intent=prepare(w/'uninterrupted');expected=worktree(repo);run(cmd(repo,intent),repo,env);reference=verify(repo,intent,w/'uninterrupted',env,expected);shutil.rmtree(w/'uninterrupted')
 seams=[('after-transport','--pause=',False),('after-bundle','--pause=',True),('pack-visible','--pack-pause=',True),('pack-durable','--pack-pause=',True),('indexes-visible','--pack-pause=',True),('catalog-visible','--pack-pause=',True),('metadata-durable','--pack-pause=',True),('before-stage','--pause=',True),('before-publish','--stage-pause=',True),('visible','--stage-pause=',True),('durable','--stage-pause=',True),('after-stage','--pause=',True)]
 for seam,flag,has_intent in seams:
  where=w/seam;repo,intent=prepare(where);expected=worktree(repo);initial=physical(repo)
  q=subprocess.Popen(list(map(str,cmd(repo,intent,flag+seam))),cwd=repo,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
  try:
   ready,_,_=select.select([q.stdout],[],[],60);assert ready,(seam,q.poll());line=q.stdout.readline();assert line==f'PAUSED {seam}\n'.encode(),(seam,line,q.poll(),q.stderr.read() if q.poll() is not None else b'')
   assert (intent/intent_name).is_file()==has_intent,(seam,'intent visibility');os.killpg(q.pid,signal.SIGKILL);q.communicate(timeout=20);guard_free(repo)
   if has_intent:run(resume(repo,intent),repo,env)
   else:
    assert physical(repo)==initial;run(cmd(repo,intent),repo,env)
   assert verify(repo,intent,where,env,expected)==reference
   rows.append({'seam':seam,'actual_kill':True,'resumed':has_intent,'exact_final':True});print(rows[-1],flush=True);assert snapshot(source)==frozen;a.report.write_text(json.dumps({'rows':rows,'source_unchanged':True,'scope':'actual process interruption, not power-loss; versioned synthetic fixtures only'},indent=2)+'\n')
  finally:
   if q.poll() is None:os.killpg(q.pid,signal.SIGKILL);q.communicate()
  shutil.rmtree(where)
 # Installed retry must preserve later changes to a selected worktree file.
 where=w/'installed-later-edit';repo,intent=prepare(where);run(cmd(repo,intent),repo,env);(repo/'src/file000.py').write_bytes(b'later unstaged work\n');expected=worktree(repo);assert verify(repo,intent,where,env,expected)==reference
 rows.append({'seam':'installed-later-edit','exact_final':True,'later_edit_preserved':True});a.report.write_text(json.dumps({'rows':rows,'source_unchanged':snapshot(source)==frozen,'scope':'actual process interruption, not power-loss; versioned synthetic fixtures only'},indent=2)+'\n');print('PASS',len(rows),'actual explicit sealed snapshot recovery checks')
