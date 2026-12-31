"""Actual working DIFF comparisons with selected small paths; outputs verified."""
from pathlib import Path as P
import argparse,hashlib,json,os,re,shutil,subprocess,sys,tempfile,time,signal
r=P(__file__).resolve().parent;t=r.parent/'pebble-toolchain-dec30';sys.path.insert(0,str(t/'add-audit'));import fixture
p=argparse.ArgumentParser();p.add_argument('--case',choices=['default16','long1'],required=True);p.add_argument('--bundle',type=P,required=True);p.add_argument('--report',type=P,required=True);a=p.parse_args();assert not a.report.exists()
rev=5 if a.case=='default16' else 20
source=t/'add-audit'/('result-dec30-qualified' if rev==5 else 'result-long1-reader-verified')/'source'
git_source=r.parent/'pebble-range-profile-dec30'/a.case/'git-source';go_source=r.parent/'pebble-range-profile-dec30'/('triple16' if rev==5 else 'triple1long')/'go-source'
cli=a.bundle/'pebble-diff-log';strict=r/'integrated-bundle/pebble-diff-log';leaves=['src/file000.py','src/file001.py'];go=t/'go-verified-reader';git=shutil.which('git');marker=b'pebble-format 2\nrequires incremental-integrity-v1\nrequires staging-v1\n'
def snap(repo):return {x.relative_to(repo).as_posix():fixture.digest(x) for x in repo.rglob('*') if x.is_file()}
def timed(cmd,repo,env):
 with tempfile.TemporaryFile() as so,tempfile.TemporaryFile() as se:
  at=time.perf_counter_ns();q=subprocess.Popen(list(map(str,cmd)),cwd=repo,env=env,stdout=so,stderr=se,start_new_session=True)
  def timeout(*_):raise TimeoutError('diff timeout')
  old=signal.signal(signal.SIGALRM,timeout);signal.alarm(150)
  try:_,status,ru=os.wait4(q.pid,0)
  except TimeoutError:os.killpg(q.pid,signal.SIGKILL);os.wait4(q.pid,0);raise
  finally:signal.alarm(0);signal.signal(signal.SIGALRM,old)
  wall=(time.perf_counter_ns()-at)/1e9;q.returncode=os.waitstatus_to_exitcode(status);so.seek(0);se.seek(0);out=so.read();err=se.read();assert q.returncode==0,(cmd,q.returncode,out[-300:],err[-500:])
  return {'wall_s':wall,'cpu_s':ru.ru_utime+ru.ru_stime,'maxrss_kib':ru.ru_maxrss},out
frozen={str(s):snap(s) for s in (source,git_source,go_source)};rows=[];ref={}
with tempfile.TemporaryDirectory(prefix='pebble-log-bench-') as td:
 w=P(td);env=fixture.environment(w/'home',w/'tmp')
 for kind in ('clean','dirty'):
  expected=[b'new selected source alpha',b'new selected source beta']
  for pair in range(4):
   lanes=('strict','fast','go','git')
   for lane in lanes[pair:]+lanes[:pair]:
    where=w/f'{kind}-{pair}-{lane}';where.mkdir();repo=where/'repo';shutil.copytree(git_source if lane=='git' else go_source if lane=='go' else source,repo)
    if lane=='fast':(repo/'.pebble/format').write_bytes(marker)
    if kind=='dirty':
     for f,new in zip(leaves,expected):(repo/f).write_bytes(new+b'\n')
    old=snap(repo)
    cmd=[git,'--no-pager','diff','--no-ext-diff','--no-color','--',*leaves] if lane=='git' else [go,'diff','--',*leaves] if lane=='go' else [cli if lane=='fast' else strict,'diff',repo,'--',*leaves]
    val,out=timed(cmd,repo,env)
    if kind=='clean':assert out==b'',(lane,out[:300])
    else:
     assert all(b'+'+x in out for x in expected) and all(x.encode() in out for x in leaves),(lane,out[:300])
     assert len(re.findall(rb'^diff --(?:git|pebble) ',out,re.M))==2,(lane,out[:300])
    if lane in ('strict','fast'):
     if kind in ref:assert out==ref[kind]
     else:ref[kind]=out
    after=snap(repo)
    if lane=='git':
     assert {k:v for k,v in old.items() if k!='.git/index'}=={k:v for k,v in after.items() if k!='.git/index'}
    else:assert after==old
    row={'kind':kind,'pair':pair,'lane':lane,'diff':val,'files_changed':0 if kind=='clean' else 2};rows.append(row);print(row,flush=True)
    assert all(snap(s)==frozen[str(s)] for s in (source,git_source,go_source));a.report.write_text(json.dumps({'case':a.case,'rows':rows,'scope':'Working DIFF selected two small tracked files clean or modified; logical changes and exact native patch output verified. Git and Pebble use different patch encodings; comparison limited to selected same paths, no binary payload. Fresh disposable copies, setup and validation excluded.','source_unchanged':True},indent=2)+'\n');shutil.rmtree(where)
print('PASS',len(rows),'matched selected working DIFF trials')
