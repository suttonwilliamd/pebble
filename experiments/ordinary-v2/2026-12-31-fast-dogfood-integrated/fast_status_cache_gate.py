"""Optional external cache qualification; no real repository, no timing."""
import argparse,pathlib as P,json,os,shutil,subprocess,sys,tempfile,struct,time,re,hashlib
r=P.Path(__file__).resolve().parent;t=r.parent/'pebble-toolchain-dec30';sys.path.insert(0,str(t/'add-audit'));import fixture
p=argparse.ArgumentParser();p.add_argument('--bundle',type=P.Path,required=True);p.add_argument('--report',type=P.Path,required=True);a=p.parse_args();assert not a.report.exists()
cli=a.bundle/'pebble-blood';src=t/'add-audit/result-dec30-qualified';source=src/'source';staged=r/'probe-default16'/'staged';marker=b'pebble-format 2\nrequires incremental-integrity-v1\nrequires staging-v1\n';leaf='assets/scene.bin'
def snapshot(repo):return {x.relative_to(repo).as_posix():fixture.digest(x) for x in repo.rglob('*') if x.is_file() and not x.is_symlink()}
def run(cmd,repo,env,ok=True):
 q=subprocess.run(list(map(str,cmd)),cwd=repo,env=env,capture_output=True,timeout=120)
 if ok:assert q.returncode==0,(cmd,q.returncode,q.stdout[:200],q.stderr[:300])
 return q
def prepare(dest,staged_mode=False):
 shutil.copytree(staged if staged_mode else source,dest);(dest/'.pebble/format').write_bytes(marker)
 return dest
def export(repo,path,env):
 q=run([cli,'status',repo,'--export-cache-v1'],repo,env);raw=q.stdout;assert raw[:8]==b'PBSTATC1' and len(raw)>=84
 assert hashlib.sha256(raw[:-32]).digest()==raw[-32:];path.write_bytes(raw);path.chmod(0o600);return struct.unpack_from('>I',raw,48)[0],raw
def verify(repo,path,env,filter='',allow_fallback=False):
 before=snapshot(repo);f=[filter] if filter else []
 full=run([cli,'status',repo,*f],repo,env,ok=False);cached=run([cli,'status',repo,'--cache-v1',path,*f],repo,env,ok=False)
 assert cached.returncode==full.returncode,(filter,cached.returncode,full.returncode,cached.stderr,full.stderr)
 if full.returncode==0:assert cached.stdout==full.stdout,(filter,full.stdout,cached.stdout)
 assert snapshot(repo)==before
 return full.returncode,cached.stdout.decode(errors='replace')
def read_bytes(trace):
 n=0
 for line in trace.read_text(errors='replace').splitlines():
  if '/assets/scene.bin>' not in line or not re.search(r'\b(?:read|pread64)\(',line):continue
  m=re.search(r'=\s*(\d+)\s*$',line)
  if m:n+=int(m.group(1))
 return n
rows=[];frozen=snapshot(source)
with tempfile.TemporaryDirectory(prefix='pebble-status-cache-gate-') as td:
 w=P.Path(td);env=fixture.environment(w/'home',w/'tmp');repo=prepare(w/'repo');cache=w/'cache';n0,raw0=export(repo,w/'racy',env);assert 0<=n0<=66
 time.sleep(2.2)
 n,raw=export(repo,cache,env);assert n==66,(n,'cache hit eligibility');assert verify(repo,cache,env)[0]==0
 # Instrument actual reads, not timing. If strace unavailable/denied, report clearly.
 traces={}
 if shutil.which('strace'):
  for label,args in [('cold',[cli,'status',repo]),('cached',[cli,'status',repo,'--cache-v1',cache])]:
   pth=w/(label+'.trace');q=run(['strace','-f','-yy','-e','trace=read,pread64,openat','-o',pth,*args],repo,env,ok=False)
   if q.returncode!=0:traces={'blocked':q.stderr.decode(errors='replace')[:200]};break
   traces[label]=read_bytes(pth)
  if 'blocked' not in traces:assert traces['cold']>=seed.stat().st_size and traces['cached']==0,traces
 rows.append({'case':'clean-cache-verified','exported_rows':n,'racy_initial_rows':n0,'trace_worktree_asset_bytes':traces,'exact_status':True})
 # same-size selected byte edit restoring mtime must be detected by ctime.
 f=repo/leaf;st=f.stat()
 with f.open('r+b') as fd: b=fd.read(1);fd.seek(0);fd.write(bytes([b[0]^1]));fd.flush();os.fsync(fd.fileno())
 os.utime(f,ns=(st.st_atime_ns,st.st_mtime_ns));assert f.stat().st_ctime_ns!=st.st_ctime_ns
 rc,out=verify(repo,cache,env);assert rc==0 and leaf in out;rows.append({'case':'same-size-preserved-mtime','exact_status':True})
 # Change executable bit, deleted/recreated identity, untracked + ignored, and corrupt external cache.
 (repo/'src/file000.py').chmod(0o755);rc,out=verify(repo,cache,env);assert rc==0 and 'src/file000.py' in out;rows.append({'case':'mode-flip','exact_status':True})
 old=repo/'src/file001.py';data=old.read_bytes();st=old.stat();old.unlink();old.write_bytes(data+b'x');os.utime(old,ns=(st.st_atime_ns,st.st_mtime_ns));rc,out=verify(repo,cache,env);assert 'src/file001.py' in out;rows.append({'case':'delete-recreate','exact_status':True})
 (repo/'src/file002.py').unlink();(repo/'src/new-cache-test.txt').write_bytes(b'untracked\n');(repo/'ignored.log').write_bytes(b'ignored\n');rc,out=verify(repo,cache,env);assert 'src/file002.py' in out and 'src/new-cache-test.txt' in out and 'ignored.log' not in out;rows.append({'case':'delete-untracked-ignore','exact_status':True})
 for label,content in [('truncated',raw[:45]),('checksum',raw[:-1]+bytes([raw[-1]^1])),('future-clock',raw[:40]+((1<<63)-1).to_bytes(8,'big')+raw[48:-32])]:
  bad=w/label
  if label=='future-clock':content+=hashlib.sha256(content).digest()
  bad.write_bytes(content);verify(repo,bad,env);rows.append({'case':label,'exact_fallback':True})
 bad=w/'symlink';bad.symlink_to(cache);verify(repo,bad,env);verify(repo,w/'missing',env);rows.append({'case':'missing-or-nofollow-cache','exact_fallback':True})
 other=prepare(w/'other');verify(other,cache,env);rows.append({'case':'foreign-root','exact_fallback':True})
 fresh=prepare(w/'staged',True);(fresh/'src/file000.py').write_bytes(b'later staged-path change');time.sleep(2.2);stagecache=w/'staged-cache';n2,_=export(fresh,stagecache,env);assert 0<n2<66
 for flag in ('','--staged','--unstaged'):assert verify(fresh,stagecache,env,flag)[0]==0
 verify(fresh,cache,env);rows.append({'case':'staged-dirty-and-stale-tree','exported_rows':n2,'exact_status':True})
assert snapshot(source)==frozen
a.report.write_text(json.dumps({'rows':rows,'source_unchanged':True,'limitations':'External optional stat cache; exact ordinary filesystem stamp semantics, no coherent same-user cache tamper protection, full/no-cache retained; no repository mutation.'},indent=2)+'\n');print('PASS',len(rows),'status cache exact cases')
