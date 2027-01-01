"""Actual v2 branch read commands with independently known contents."""
import hashlib,json,os,pathlib as P,shutil,subprocess,sys,tempfile,fcntl
r=P.Path(__file__).resolve().parent;t=r.parent/'pebble-toolchain-dec30';sys.path.insert(0,str(t/'add-audit'));import fixture
b=r/'multibranch-restored-integrated-bundle';codec=b/'pv2-codec';ins=b/'pebble-inspect';diff=b/'pebble-diff-log';cli=b/'pebble-blood'
def snap(repo):return {x.relative_to(repo).as_posix():hashlib.sha256(x.read_bytes()).hexdigest() for x in repo.rglob('*') if x.is_file()}
def run(cmd,repo,env,ok=True,pin=True):
 before=snap(repo) if pin else None
 q=subprocess.run(list(map(str,cmd)),cwd=repo,env=env,capture_output=True,timeout=120);assert (q.returncode==0)==ok,(cmd,q.returncode,q.stdout[:300],q.stderr)
 if not ok:assert q.stdout==b'',q.stdout
 if pin:assert snap(repo)==before,(cmd,'read changed repo')
 return q.stdout
def request(repo,env,args,ok=True):return run([cli,*args],repo,env,ok)
rows=[]
with tempfile.TemporaryDirectory(prefix='pb-v2-read-') as d:
 w=P.Path(d);repo=w/'repo';repo.mkdir();env=fixture.environment(w/'home',w/'tmp')
 run([cli,'fast-init-branches'],repo,env,pin=False)
 (repo/'a.txt').write_bytes(b'old branch\n');(repo/'b.txt').write_bytes(b'peer\n')
 def commit(i):
  ad=w/f'add{i}';co=w/f'commit{i}';ad.mkdir(mode=0o700);co.mkdir(mode=0o700)
  run([cli,'add',repo,ad,'--file','a.txt','--file','b.txt',*(['--file','.pebbleignore'] if i==0 else [])],repo,env,pin=False)
  run([cli,'commit',repo,co,*fixture.identity(i,f'branch read {i}')],repo,env,pin=False)
 commit(0)
 old=request(repo,env,['resolve',repo,'HEAD']).strip()
 ip=w/'branch';ip.mkdir(mode=0o700);run([cli,'branch-create',repo,ip,'heads/feature'],repo,env,pin=False)
 (repo/'a.txt').write_bytes(b'new main\n');commit(1)
 new=request(repo,env,['resolve',repo,'HEAD']).strip();assert old!=new
 for name,want,payload in [('HEAD',new,b'new main\n'),('main',new,b'new main\n'),('heads/main',new,b'new main\n'),('feature',old,b'old branch\n'),('heads/feature',old,b'old branch\n'),('HEAD~1',old,b'old branch\n'),('feature^0',old,b'old branch\n')]:
  assert request(repo,env,['resolve',repo,name]).strip()==want
  assert request(repo,env,['show',repo,name,'--','a.txt'])==payload
  rows.append({'case':'revision','name':name,'exact':True})
 refs=request(repo,env,['list-refs',repo]);assert b'heads/main' in refs and b'heads/feature' in refs and old in refs and new in refs
 assert request(repo,env,['get-ref',repo,'heads/feature']).strip()==old
 head=request(repo,env,['head',repo]);assert b'heads/main' in head and new in head
 log=request(repo,env,['log',repo,'feature']);assert b'branch read 0' in log and b'branch read 1' not in log
 patch=request(repo,env,['diff',repo,'feature','main','--','a.txt']);assert b'-old branch' in patch and b'+new main' in patch
 clean=request(repo,env,['status',repo]);assert b'Working tree clean' in clean,clean
 (repo/'a.txt').write_bytes(b'dirty main\n')
 assert b'M a.txt' in request(repo,env,['status',repo])
 assert b'+dirty main' in request(repo,env,['diff',repo,'--','a.txt'])
 assert request(repo,env,['show',repo,'feature','--','a.txt'])==b'old branch\n'
 rows.append({'case':'read-operations','refs_head_history_diff_status':True,'dirty_separate':True})
 # Corrupt unselected ref address; all operations use verified exact canonical catalog and membership.
 f=repo/'.pebble/refs'/(hashlib.sha256(b'heads/feature').hexdigest()+'.ref');wire=f.read_bytes();f.write_bytes(wire[:-1]+bytes([wire[-1]^1]))
 for args in (['status',repo],['show',repo,'HEAD','--','a.txt'],['resolve',repo,'heads/feature'],['list-refs',repo]):
  request(repo,env,args,False)
 f.write_bytes(wire)
 with (repo/'.pebble/write.guard').open('rb') as g:
  fcntl.flock(g,fcntl.LOCK_EX|fcntl.LOCK_NB);request(repo,env,['show',repo,'feature','--','a.txt'],False)
 rows.append({'case':'hostile','missing_other_ref_target_refused':True,'held_guard_refused':True})
 request(repo,env,['fsck',repo])
(r/'multibranch-restored-integrated-read-gate.json').write_text(json.dumps({'rows':rows,'scope':'new synthetic repo, explicit v2, actual public command routing'},indent=2)+'\n')
print('PASS',len(rows),'actual branch read groups')
