#!/usr/bin/env python3
"""Actual strict-vs-fast Studio query qualification; exclusively disposable repos."""
import argparse,fcntl,hashlib,json,os,pathlib,shutil,subprocess,tempfile
P=pathlib.Path
p=argparse.ArgumentParser();p.add_argument('--base',type=P,required=True);p.add_argument('--candidate',type=P,required=True);p.add_argument('--go',type=P,required=True);p.add_argument('--interposer',type=P,required=True);p.add_argument('--report',type=P,required=True);a=p.parse_args()
b=a.base.resolve();c=a.candidate.resolve();go=a.go.resolve();so=a.interposer.resolve()
rows=[]
def mark(name,**facts):
 rows.append(dict(case=name,**facts));a.report.write_text(json.dumps(rows,indent=2)+'\n');print(rows[-1],flush=True)
def snap(root):return {x.relative_to(root).as_posix():hashlib.sha256(x.read_bytes()).hexdigest() for x in root.rglob('*') if x.is_file()}
def run(cli,args,repo,ok=True,env=None):
 r=subprocess.run(list(map(str,[cli,*args])),cwd=repo,env=env,capture_output=True,timeout=180)
 assert (r.returncode==0)==ok,(r.args,r.returncode,r.stdout[-1000:],r.stderr[-1000:])
 if not ok:assert not r.stdout,(r.args,r.stdout)
 return r.stdout
def head(cli,repo,env):return run(cli,['head',repo],repo,env=env).decode().strip().split('\t')[1]
def fields(data):
 d={};rr=[]
 for line in data.decode().splitlines():
  t=line.split('\t')
  if t[0] in ('entry','change'):rr.append(t)
  else:d[t[0]]=t[1]
 return d,rr
with tempfile.TemporaryDirectory(prefix='studio-fast-policy-') as tmp:
 root=P(tmp);repo=root/'repo';repo.mkdir();home=root/'home';home.mkdir()
 env={**os.environ,'HOME':str(home),'XDG_CONFIG_HOME':str(home),'PEBBLE_AUTHOR_NAME':'Fixture','PEBBLE_AUTHOR_EMAIL':'fixture@example.invalid','PEBBLE_COMMITTER_NAME':'Fixture','PEBBLE_COMMITTER_EMAIL':'fixture@example.invalid'}
 cli=b/'pebble-blood';candidate=c/'pebble-blood'
 (repo/'nested').mkdir();names=[f'nested/f{i:03}.txt' for i in range(70)]
 for i,n in enumerate(names):(repo/n).write_bytes(f'old {i}\n'.encode())
 run(cli,['fast-init-branches'],repo,env=env)
 def intent(n):x=root/n;x.mkdir(mode=0o700);return x
 def add(n,files,deletes=()):
  run(cli,['add',repo,intent(n),*[v for f in files for v in ('--file',f)],*[v for f in deletes for v in ('--delete',f)]],repo,env=env)
 def commit(n,ts):
  run(cli,['commit',repo,intent(n),'Fixture','fixture@example.invalid','Fixture','fixture@example.invalid',str(ts),'0','+0000',n],repo,env=env)
 add('add1',names);commit('commit1',1800000000);first=head(cli,repo,env)
 for i,n in enumerate(names[:-1]):(repo/n).write_bytes(f'new {i}\n'.encode())
 (repo/names[0]).chmod(0o755);(repo/names[-1]).unlink();(repo/'added.dat').write_bytes(b'\x00\xff')
 add('add2',names[:-1]+['added.dat'],[names[-1]]);commit('commit2',1800000001);second=head(cli,repo,env)
 before=snap(repo);commands=[['commit-meta',repo,second],['tree-page',repo,second,'0','64'],['review-page',repo,first,second,'0','64']]
 for command in commands:run(cli,command,repo,ok=False,env=env)
 assert snap(repo)==before;mark('baseline-fast-marker-refusals',count=3)
 cm=run(candidate,commands[0],repo,env=env);d,_=fields(cm);assert d['schema']=='pebble-commit-meta-v1' and d['revision']==second and d['parents']=='1'
 mark('commit-meta-fast-exact',revision=second)
 d,entries=fields(run(candidate,commands[1],repo,env=env));d2,entries2=fields(run(candidate,['tree-page',repo,second,'64','64'],repo,env=env));all_entries=entries+entries2
 assert d['total']=='70' and d['next']=='64' and d2['next']=='none' and len(all_entries)==70
 assert {bytes.fromhex(r[1]).decode() for r in all_entries}==set(names[:-1]+['added.dat'])
 assert next(x for x in all_entries if bytes.fromhex(x[1]).decode()==names[0])[2]=='1'
 mark('tree-page-fast-pagination',count=70)
 h,x=fields(run(candidate,commands[2],repo,env=env));h2,y=fields(run(candidate,['review-page',repo,first,second,'64','64'],repo,env=env));allrows=x+y
 assert h['total']=='71' and h['unchanged']=='0' and h['next']=='64' and h2['next']=='none' and len(allrows)==71
 lookup={bytes.fromhex(r[1]).decode():r for r in allrows};assert lookup[names[0]][2]=='content+mode' and lookup[names[-1]][2]=='removed' and lookup['added.dat'][2]=='added'
 for i,n in enumerate(names[:-1]):
  rr=lookup[n];assert rr[6]==hashlib.sha256(f'old {i}\n'.encode()).hexdigest() and rr[10]==hashlib.sha256(f'new {i}\n'.encode()).hexdigest()
 h,z=fields(run(candidate,['review-page',repo,second,second,'0','64'],repo,env=env));assert h['total']=='0' and h['unchanged']=='70' and not z
 assert snap(repo)==before;mark('review-fast-pagination-and-exact-content-mode',count=71,unchanged=70,read_only=True)
 # Every hostile fixture must fail with zero partial stdout and unchanged bytes.
 for kind in ('bad-id','bad-page','lock-write','lock-worktree','missing-guard','bad-index','bad-catalog','bad-pack','loose-foreign','journal','bad-marker'):
  d=root/kind;shutil.copytree(repo,d);m=d/'.pebble';cmd=['review-page',d,first,second,'0','64'];lock=None
  if kind=='bad-id':cmd[2]='HEAD'
  elif kind=='bad-page':cmd[-1]='65'
  elif kind.startswith('lock-'):
   name='write.guard' if kind=='lock-write' else 'worktree.guard';lock=(m/name).open('rb');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  elif kind=='missing-guard':(m/'write.guard').unlink()
  elif kind=='bad-index':
   q=next(m.glob('pack-*.idx'));data=q.read_bytes();q.write_bytes(data[:-1]+bytes([data[-1]^1]))
  elif kind=='bad-catalog':
   q=m/'pack-catalog';data=q.read_bytes();q.write_bytes(data[:-1]+bytes([data[-1]^1]))
  elif kind=='bad-pack':
   q=next(m.glob('pack-*.pack'));data=q.read_bytes();q.write_bytes(data[:80]+bytes([data[80]^1])+data[81:])
  elif kind=='loose-foreign':(m/'objects'/'foreign').write_bytes(b'foreign')
  elif kind=='journal':(m/'worktree-journal').mkdir()
  elif kind=='bad-marker':(m/'format').write_bytes(b'pebble-format 2\nrequires unknown\n')
  before_bad=snap(d)
  try:run(candidate,cmd,d,ok=False,env=env);assert snap(d)==before_bad
  finally:
   if lock:lock.close()
  mark('refuse-'+kind,zero_stdout=True,unchanged=True)
 # Real writer-independent pack mutation through existing test-only interposer.
 d=root/'mid-read';shutil.copytree(repo,d);pack=max((d/'.pebble').glob('pack-*.pack'),key=lambda x:x.stat().st_size);raw=pack.read_bytes();snap_before=snap(d)
 env2={**env,'LD_PRELOAD':str(so),'PEBBLE_PACK_MUTATE':str(pack),'PEBBLE_PACK_MUTATE_OFFSET':'80'}
 run(candidate,['review-page',d,first,second,'0','64'],d,ok=False,env=env2)
 expected=bytearray(raw);expected[80]^=1;assert pack.read_bytes()==expected,'actual mutation did not trigger'
 after=snap(d);assert {k for k in snap_before.keys()|after.keys() if snap_before.get(k)!=after.get(k)}=={pack.relative_to(d).as_posix()}
 mark('actual-mid-read-pack-mutation',zero_stdout=True,only_injected_pack_changed=True)
 # The strict legacy route must remain byte-identical to original.
 legacy=root/'strict';legacy.mkdir();(legacy/'a').write_bytes(b'old literal')
 run(go,['init'],legacy,env=env);run(go,['add','a'],legacy,env=env);run(go,['commit','-m','first'],legacy,env=env);old=head(cli,legacy,env)
 (legacy/'a').write_bytes(b'new literal');run(go,['add','a'],legacy,env=env);run(go,['commit','-m','second'],legacy,env=env);new=head(cli,legacy,env)
 snap_legacy=snap(legacy)
 for cmd in (['commit-meta',legacy,new],['tree-page',legacy,new,'0','64'],['review-page',legacy,old,new,'0','64']):
  assert run(cli,cmd,legacy,env=env)==run(candidate,cmd,legacy,env=env)
 assert snap(legacy)==snap_legacy;mark('strict-original-byte-identical',commands=3,unchanged=True)
assert len(rows)==17,len(rows)
print('PASS',len(rows),'actual fast Studio and strict parity policy groups')
