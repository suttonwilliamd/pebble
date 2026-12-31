"""Matched explicit deletion and mixed add/delete on existing synthetic histories."""
import argparse,hashlib,io,json,os,pathlib,shutil,subprocess,tarfile,tempfile,time,signal,platform,sys
P=pathlib.Path;r=P(__file__).resolve().parent;t=r.parent/'pebble-toolchain-dec30';sys.path.insert(0,str(t/'add-audit'));import fixture,verify_raw_history_bootstrap as audit
p=argparse.ArgumentParser();p.add_argument('--case',choices=['default16','long1'],required=True);p.add_argument('--report',type=P,required=True);a=p.parse_args();assert not a.report.exists()
rev=5 if a.case=='default16' else 20;src=t/'add-audit'/('result-dec30-qualified' if rev==5 else 'result-long1-reader-verified');seed=src/'seed.bin';source=src/'source';git_source=r.parent/'pebble-range-profile-dec30'/a.case/'git-source';strict=r/'verify-actual-full-bundle/pebble-blood';fast=r/'delete-bundle/pebble-blood';git=shutil.which('git');go=t/'go-verified-reader';go_source=r.parent/'pebble-range-profile-dec30'/('triple16' if rev==5 else 'triple1long')/'go-source'
marker=b'pebble-format 2\nrequires incremental-integrity-v1\nrequires staging-v1\n';oldmarker=(source/'.pebble/format').read_bytes();assert marker!=oldmarker
def snapshot(repo):return {x.relative_to(repo).as_posix():fixture.digest(x) for x in repo.rglob('*') if x.is_file()}
def worktree(repo):return {n:v for n,v in snapshot(repo).items() if not n.startswith(('.pebble/','.git/'))}
def run(cmd,repo,env,ok=True):
 q=subprocess.run(list(map(str,cmd)),cwd=repo,env=env,capture_output=True,timeout=240);assert (q.returncode==0)==ok,(cmd[:5],q.returncode,q.stdout[-400:],q.stderr[-500:]);return q
def timed(cmd,repo,env):
 with tempfile.TemporaryFile() as so,tempfile.TemporaryFile() as se:
  at=time.perf_counter_ns();q=subprocess.Popen(list(map(str,cmd)),cwd=repo,env=env,stdout=so,stderr=se,start_new_session=True)
  def timeout(*_):raise TimeoutError('fast add/commit timeout')
  old=signal.signal(signal.SIGALRM,timeout);signal.alarm(240)
  try:_,status,ru=os.wait4(q.pid,0)
  except TimeoutError:os.killpg(q.pid,signal.SIGKILL);os.wait4(q.pid,0);raise
  finally:signal.alarm(0);signal.signal(signal.SIGALRM,old)
  wall=(time.perf_counter_ns()-at)/1e9;q.returncode=os.waitstatus_to_exitcode(status);so.seek(0);se.seek(0);out=so.read();err=se.read();assert q.returncode==0,(cmd[:5],q.returncode,out[-300:],err[-500:]);return {'wall_s':wall,'cpu_s':ru.ru_utime+ru.ru_stime,'maxrss_kib':ru.ru_maxrss},out.decode()

def content(objects,manifest):
 m=audit.Reader(objects[manifest]);n=m.n64();digest=m.take(32);pages=m.n32();sha=hashlib.sha256();total=0
 for _ in range(pages):
  page=m.link(2);length=m.n64();q=audit.Reader(objects[page]);at=total
  for _ in range(q.n32()):
   ch=q.link(1);size=q.n64();payload=objects[ch];assert len(payload)==size;sha.update(payload);total+=size
  q.end();assert total-at==length
 m.end();assert total==n and sha.digest()==digest
 return sha.hexdigest()
def tree_hashes(objects,tree):
 q=audit.Reader(objects[tree]);out={}
 for _ in range(q.n32()):
  name=q.text(4096);assert name not in out and q.take(1)==b"\0";m=q.link(3);out[name]=content(objects,m)
 q.end();return out
def native_proof(repo,where,env,lane,stage,expected,old_expected):
 cli=fast if lane=='fast' else strict if lane=='strict' else go
 run([cli,'fsck',repo] if lane!='go' else [cli,'fsck'],repo,env)
 if lane=='fast':
  copy=where/'audit-copy';shutil.copytree(repo,copy);(copy/'.pebble/format').write_bytes(oldmarker)
  run([strict,'fsck',copy],copy,env);run([go,'fsck'],copy,env)
 else:copy=repo
 objects,_,_=audit.raw_objects(copy) if lane!='go' else audit.loose_objects(copy)
 meta=copy/'.pebble';head=b'heads/main';ref=meta/'refs'/(hashlib.sha256(head).hexdigest()+'.ref');q=audit.Reader(ref.read_bytes());assert q.take(q.n32())==head;tip=q.link(5);q.end()
 index=(meta/'index').read_bytes()
 if stage:
  assert hashlib.sha256(index[:-32]).digest()==index[-32:]
  q=audit.Reader(index[len(b'pebble-index 1\n'):-32]);assert q.take(q.n32())==head and q.take(33)==tip;tree=q.link(4);assert q.take(33)==bytes(33);q.end();assert tree_hashes(objects,tree)==expected
  wants=old_expected
 else:
  assert index==fixture.NEUTRAL_INDEX;wants=old_expected+[expected]
 ids=[];cur=tip
 for exp in reversed(wants):
  assert cur not in ids;ids.append(cur);q=audit.Reader(objects[cur]);tree=q.link(4);n=q.n32();assert n<=1 and tree_hashes(objects,tree)==exp
  cur=q.link(5) if n else None
 assert cur is None
 proof=(objects,index,ids) if lane!='go' else None
 if lane=='fast':shutil.rmtree(copy)
 return proof
def git_verify(repo,env,expected,old_expected,staged):
 if staged:
  paths=run([git,'ls-files','-z'],repo,env).stdout.decode().strip('\0').split('\0')
  assert {name:fixture.sha(run([git,'show',':'+name],repo,env).stdout) for name in paths}==expected;wants=old_expected
 else:wants=old_expected+[expected]
 ids=run([git,'rev-list','--reverse','HEAD'],repo,env).stdout.decode().split();assert len(ids)==len(wants)
 for commit,exp in zip(ids,wants):
  raw=run([git,'archive','--format=tar',commit],repo,env).stdout
  with tarfile.open(fileobj=io.BytesIO(raw),mode='r:') as f:assert {m.name:fixture.sha(f.extractfile(m).read()) for m in f.getmembers() if m.isfile()}==exp
 run([git,'fsck','--full','--no-dangling'],repo,env)
frozen=snapshot(source);frozen_go=snapshot(go_source);frozen_git=snapshot(git_source);rows=[];reference={}
static={name:fixture.sha(fixture.IGNORE_BYTES if name=='.pebbleignore' else fixture.source_bytes(int(name.split('file')[1].split('.')[0]))) for name in fixture.select_initial() if name not in ('assets/scene.bin','src/file000.py')}
old_expected=[{**static,**d} for d in fixture.expected_history(seed,rev-1)]
with tempfile.TemporaryDirectory(prefix='pebble-fast-delete-timing-') as td:
 w=P(td);env=fixture.environment(w/'home',w/'temp');env.pop('LD_PRELOAD',None);seconds=fixture.BLOOD_EPOCH+rev
 ge={**env,'GIT_AUTHOR_DATE':f'@{seconds} +0000','GIT_COMMITTER_DATE':f'@{seconds} +0000'}
 for kind in ('delete-asset','mixed'):
  for pair in range(4):
   lanes=('strict','fast','go','git')
   for lane in lanes[pair:]+lanes[:pair]:
    where=w/f'{kind}-{pair}-{lane}';where.mkdir();repo=where/'repo';shutil.copytree(git_source if lane=='git' else go_source if lane=='go' else source,repo)
    expected=old_expected[-1].copy()
    if kind=='delete-asset':files=[];deletes=['assets/scene.bin']
    else:
     files=['assets/scene.bin','src/file000.py'];deletes=['src/file002.py'];fixture.change(repo,rev,seed.stat().st_size)
     expected.update({f:fixture.digest(repo/f) for f in files})
    for f in deletes:(repo/f).unlink();del expected[f]
    (repo/'src/file001.py').write_bytes(b'dirty unselected fixture\n');(repo/'ignored.log').write_text('ignored fixture\n');live=worktree(repo)
    if lane=='git':
     ta,_=timed([git,'add','--',*files,*deletes],repo,ge);git_verify(repo,ge,expected,old_expected,True)
     tc,_=timed([git,'commit','--quiet','-m',f'{kind} {rev}'],repo,ge);git_verify(repo,ge,expected,old_expected,False)
    elif lane=='go':
     ta,_=timed([go,'add','--',*files,*deletes],repo,env);native_proof(repo,where,env,lane,True,expected,old_expected)
     tc,_=timed([go,'commit','-m',f'{kind} {rev}'],repo,env);native_proof(repo,where,env,lane,False,expected,old_expected)
    else:
     if lane=='fast':(repo/'.pebble/format').write_bytes(marker)
     ad=where/'add';ad.mkdir(mode=0o700);ci=where/'commit';ci.mkdir(mode=0o700);cli=fast if lane=='fast' else strict
     ta,_=timed([cli,'fast-add' if lane=='fast' else 'add',repo,ad,*[q for f in files for q in ('--file',f)],*[q for f in deletes for q in ('--delete',f)]],repo,env)
     before=native_proof(repo,where,env,lane,True,expected,old_expected)
     tc,_=timed([cli,'fast-commit' if lane=='fast' else 'commit',repo,ci,*fixture.identity(rev,f'{kind} {rev}')],repo,env)
     after=native_proof(repo,where,env,lane,False,expected,old_expected)
     if kind not in reference:reference[kind]=(before,after)
     else:assert (before,after)==reference[kind]
    assert worktree(repo)==live
    row={'kind':kind,'pair':pair,'lane':lane,'add':ta,'commit':tc,'combined_wall_s':ta['wall_s']+tc['wall_s']}
    rows.append(row);assert snapshot(source)==frozen and snapshot(go_source)==frozen_go and snapshot(git_source)==frozen_git
    print(row,flush=True);a.report.write_text(json.dumps({'case':a.case,'rows':rows,'scope':'Existing packed synthetic history; delete binary asset only or localized asset/source edit plus selected source deletion. Four balanced same-host pairs, verified every historical file hash and changed index/commit, unchanged dirty unselected file. Native strict vs fast exact typed state, Go own loose default, stock Git. Setup/audit/intent directory creation excluded.','source_unchanged':True},indent=2)+'\n');shutil.rmtree(where)
print('PASS',len(rows),'matched selected deletion trials')
