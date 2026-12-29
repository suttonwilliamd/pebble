#!/usr/bin/env python3
"""Small disposable native fixtures. Requires already-built native init/add/commit."""
import argparse, fcntl, hashlib, json, os, pathlib, shutil, subprocess, sys, tempfile
P=pathlib.Path(__file__).resolve().parent;ROOT=P.parent
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--init',type=pathlib.Path,default=ROOT/'repo-foundation/pebble-repo')
parser.add_argument('--add',type=pathlib.Path,default=ROOT/'add-workflow/pebble-native-add')
parser.add_argument('--commit',type=pathlib.Path,default=ROOT/'commit-workflow/pebble-native-commit')
a=parser.parse_args()
INIT,ADD,COMMIT=[getattr(a,k).resolve(strict=True) for k in ('init','add','commit')]
def run(cwd,*args,ok=True):
 p=subprocess.run(list(map(str,args)),cwd=cwd,capture_output=True,timeout=60)
 if ok:assert p.returncode==0,p.stderr
 return p
def snap(base):
 result={}
 for p in sorted(base.rglob('*')):
  s=p.lstat()
  result[str(p.relative_to(base))]=(s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,os.readlink(p) if p.is_symlink() else hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None)
 return result
count=0
def record(label,pred):
 global count
 assert pred,label
 count+=1;print('PASS',label)
with tempfile.TemporaryDirectory(prefix='pebble-retention-report-') as temp:
 t=pathlib.Path(temp)
 def fixture(name):
  repo=t/name;repo.mkdir();run(repo,INIT,'init');(repo/'f').write_bytes(b'example A\0\xff');return repo
 def intent(name):
  p=t/name;p.mkdir();return p
 def report(repo,*dirs,ok=True):
  p=run(repo,sys.executable,P/'report.py','--repo',repo,*[x for d in dirs for x in ('--intent',d)],ok=ok)
  return json.loads(p.stdout) if ok else p
 r=fixture('installed');i=intent('installed-intent');run(r,ADD,'add',r,i,'--file','f')
 before=snap(t);got=report(r,i);record('actual native exact installed candidate, no mutation',got['intents'][0]['review_candidate'] and not got['cleanup_authorized'] and before==snap(t))
 (r/'f').write_text('later working edit');before=snap(t);got=report(r,i);record('later unstaged edit not recaptured',got['intents'][0]['review_candidate'] and before==snap(t))
 got=report(r,i,i);record('duplicate explicit path allocated bytes deduplicated',got['external_recognized_intent_unique_allocated_bytes']==got['intents'][0]['allocated_bytes'])
 alias=intent('hardlinked');os.link(i/'intent.bin',alias/'intent.bin');got=report(r,i,alias)
 record('hardlinked bundle not review candidate',all(not z['review_candidate'] and z['potential_payload_bytes']==0 for z in got['intents']))
 (alias/'intent.bin').unlink()
 alias_dir=t/'symlink-dir';alias_dir.symlink_to(i,target_is_directory=True);record('symlink intent directory refused',report(r,alias_dir)['intents'][0]['observed_state']=='refused')
 inside=r/'inside';inside.mkdir();record('inside repo intent refused',report(r,inside)['intents'][0]['observed_state']=='refused')
 alias_file=intent('symlink-file');(alias_file/'intent.bin').symlink_to(i/'intent.bin');record('symlink intent file refused',report(r,alias_file)['intents'][0]['observed_state']=='refused')
 other=fixture('other');oi=intent('other-intent');run(other,ADD,'add',other,oi,'--file','f');record('wrong bound repo refused',report(other,i)['intents'][0]['observed_state']=='refused')
 corrupt=intent('corrupt-intent');raw=(i/'intent.bin').read_bytes();(corrupt/'intent.bin').write_bytes(raw[:-1]+bytes([raw[-1]^1]))
 record('tampered bundle refused',report(r,corrupt)['intents'][0]['observed_state']=='refused')
 pending=fixture('pending');pi=intent('pending-intent');assert run(pending,ADD,'add',pending,pi,'--file','f','--fail=after-bundle',ok=False).returncode!=0
 got=report(pending,pi)['intents'][0];record('prior-state pending with missing objects never candidate',got['observed_state']=='prior-state-observed' and got['missing_store_records']>0 and not got['review_candidate'])
 ri=intent('second-intent');run(r,ADD,'add',r,ri,'--file','f');got=report(r,i,ri)
 record('prior superseded stage not candidate, current stage candidate',got['intents'][0]['observed_state']=='stale-or-superseded' and not got['intents'][0]['review_candidate'] and got['intents'][1]['review_candidate'])
 ci=intent('commit-intent');run(r,COMMIT,'commit',r,ci,'Fixture','fixture@example.invalid','Fixture','fixture@example.invalid','1798416000','0','+0000','test')
 got=report(r,ri,ci);record('committed add stale; small commit bundle retain only',got['intents'][0]['observed_state']=='stale-or-superseded' and got['intents'][1]['observed_state']=='commit-intent-retain' and not any(x['review_candidate'] for x in got['intents']))
 m=r/'.pebble';archive=m/('worktree-completed-'+'a'*32);archive.mkdir();(archive/'old-000000').write_bytes(b'dirty-only');(archive/'link').symlink_to('/nonexistent')
 before=snap(t);got=report(r,ci);record('retired archive stat only includes symlink literal length, no cleanup',got['retired_archives'][0]['members']==2 and got['retired_archives'][0]['apparent_bytes']==len(b'dirty-only')+len('/nonexistent') and not got['retired_archives'][0]['cleanup_authorized'] and before==snap(t))
 with open(m/'worktree.guard','rb') as guard:
  fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
  record('nonblocking existing guard contention refuses',report(r,ci,ok=False).returncode!=0)
 active=m/'worktree-journal';active.mkdir()
 record('active worktree recovery refuses preview',report(r,ci,ok=False).returncode!=0);active.rmdir()
 pack=next(m.glob('*.pack'));raw=pack.read_bytes();pack.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
 before=snap(t);p=report(r,ci,ok=False);record('corrupt physical pack refuses whole preview, no repair',p.returncode!=0 and before==snap(t))
print(f'{count}/{count} passed')
