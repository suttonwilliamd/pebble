"""Actual selected SHOW file comparisons, byte-identical payloads."""
from pathlib import Path as P
import argparse,hashlib,json,os,re,shutil,subprocess,sys,tempfile,time,signal
r=P(__file__).resolve().parent;t=r.parent/'pebble-toolchain-dec30';sys.path.insert(0,str(t/'add-audit'));import fixture
p=argparse.ArgumentParser();p.add_argument('--case',choices=['default16','long1'],required=True);p.add_argument('--bundle',type=P,required=True);p.add_argument('--leaf',choices=['src/file000.py','assets/scene.bin'],required=True);p.add_argument('--report',type=P,required=True);a=p.parse_args();assert not a.report.exists()
rev=5 if a.case=='default16' else 20
source=t/'add-audit'/('result-dec30-qualified' if rev==5 else 'result-long1-reader-verified')/'source'
git_source=r.parent/'pebble-range-profile-dec30'/a.case/'git-source';go_source=r.parent/'pebble-range-profile-dec30'/('triple16' if rev==5 else 'triple1long')/'go-source'
seed=source.parent/'seed.bin';cli=a.bundle/'pebble-inspect';strict=r/'integrated-bundle/pebble-inspect';go=t/'go-verified-reader';git=shutil.which('git');marker=b'pebble-format 2\nrequires incremental-integrity-v1\nrequires staging-v1\n'
def snap(repo):return {x.relative_to(repo).as_posix():fixture.digest(x) for x in repo.rglob('*') if x.is_file()}
def timed(cmd,repo,env):
 with tempfile.TemporaryFile() as so,tempfile.TemporaryFile() as se:
  at=time.perf_counter_ns();q=subprocess.Popen(list(map(str,cmd)),cwd=repo,env=env,stdout=so,stderr=se,start_new_session=True)
  def timeout(*_):raise TimeoutError('show timeout')
  old=signal.signal(signal.SIGALRM,timeout);signal.alarm(150)
  try:_,status,ru=os.wait4(q.pid,0)
  except TimeoutError:os.killpg(q.pid,signal.SIGKILL);os.wait4(q.pid,0);raise
  finally:signal.alarm(0);signal.signal(signal.SIGALRM,old)
  wall=(time.perf_counter_ns()-at)/1e9;q.returncode=os.waitstatus_to_exitcode(status);so.seek(0);se.seek(0);out=so.read();err=se.read();assert q.returncode==0,(cmd,q.returncode,out[-300:],err[-500:])
  return {'wall_s':wall,'cpu_s':ru.ru_utime+ru.ru_stime,'maxrss_kib':ru.ru_maxrss},out
frozen={str(s):snap(s) for s in (source,git_source,go_source)};rows=[];ref={}
with tempfile.TemporaryDirectory(prefix='pebble-log-bench-') as td:
 w=P(td);env=fixture.environment(w/'home',w/'tmp')
 for kind,revision in [('head','HEAD'),('historical','HEAD~2')]:
  expected=fixture.expected_history(seed,rev-1)[-3 if kind=='historical' else -1][a.leaf]
  for pair in range(4):
   lanes=('strict','fast','go','git')
   for lane in lanes[pair:]+lanes[:pair]:
    where=w/f'{kind}-{pair}-{lane}';where.mkdir();repo=where/'repo';shutil.copytree(git_source if lane=='git' else go_source if lane=='go' else source,repo)
    if lane=='fast':(repo/'.pebble/format').write_bytes(marker)
    old=snap(repo)
    cmd=[git,'--no-pager','show',revision+':'+a.leaf] if lane=='git' else [go,'show',revision,'--',a.leaf] if lane=='go' else [cli if lane=='fast' else strict,'show',repo,revision,'--',a.leaf]
    val,out=timed(cmd,repo,env)
    assert fixture.sha(out)==expected,(lane,kind,fixture.sha(out),expected)
    assert snap(repo)==old
    row={'kind':kind,'pair':pair,'lane':lane,'show':val,'bytes':len(out),'payload_sha256':fixture.sha(out)};rows.append(row);print(row,flush=True)
    assert all(snap(s)==frozen[str(s)] for s in (source,git_source,go_source));a.report.write_text(json.dumps({'case':a.case,'leaf':a.leaf,'rows':rows,'scope':'Actual selected file SHOW for HEAD and HEAD~2, exact expected payload SHA for all engines, default Git/Go layout, strict and explicit fast native copies; read-only. Fresh disposable copies, setup and audit excluded; native direct helper used for both strict and fast.','source_unchanged':True},indent=2)+'\n');shutil.rmtree(where)
print('PASS',len(rows),'matched selected file SHOW trials')
