"""Combined public CLI qualification; fresh synthetic repos, no migration."""
import argparse,fcntl,hashlib,json,os,pathlib as P,re,shutil,struct,subprocess,sys,tempfile,time
r=P.Path(__file__).resolve().parent;t=r.parent/'pebble-toolchain-dec30';sys.path.insert(0,str(t/'add-audit'));import fixture
p=argparse.ArgumentParser();p.add_argument('--bundle',type=P.Path,required=True);p.add_argument('--report',type=P.Path,required=True);a=p.parse_args();assert not a.report.exists()
cli=a.bundle/'pebble-blood';go=t/'go-verified-reader';marker=b'pebble-format 2\nrequires incremental-integrity-v1\nrequires staging-v1\n';legacy=b'pebble-format 2\nrequires filesystem-v1\nrequires staging-v1\n';rows=[]
def save(case,**details):
 rows.append({'case':case,**details});a.report.write_text(json.dumps({'scope':'actual integrated public CLI, fresh explicit experimental repositories only','rows':rows},indent=2)+'\n'); print(rows[-1],flush=True)
def snap(repo):return {x.relative_to(repo).as_posix():('link:'+os.readlink(x) if x.is_symlink() else fixture.digest(x)) for x in repo.rglob('*') if x.is_file() or x.is_symlink()}
def run(repo,*args,ok=True,pin=True):
 before=snap(repo) if pin else None
 q=subprocess.run([cli,*map(str,args)],cwd=repo,env=env,capture_output=True,timeout=120)
 assert (q.returncode==0)==ok,(args,q.returncode,q.stdout[-300:],q.stderr[-500:])
 if pin:assert snap(repo)==before,(args,'repo changed')
 return q.stdout
def intent(where,name): d=where/name;d.mkdir(mode=0o700);return d
def export(repo,cache,expected):
 raw=run(repo,'status',repo,'--export-cache-v1');assert raw[:8]==b'PBSTATC1' and hashlib.sha256(raw[:-32]).digest()==raw[-32:]
 cache.write_bytes(raw);assert run(repo,'status',repo,'--cache-v1',cache)==expected
 return struct.unpack_from('>I',raw,48)[0]
def mutate_pack(repo,kind):
 for f in (repo/'.pebble').glob('pack-*.pack'):
  data=bytearray(f.read_bytes());n=struct.unpack_from('>I',data,8)[0];pos=12
  for _ in range(n):
   k=data[pos];stored=struct.unpack_from('>Q',data,pos+33+1+8)[0];payload=pos+50
   if k==kind:
    data[payload+min(stored-1,20)]^=1;f.write_bytes(data);return f
   pos=payload+stored
 raise AssertionError(kind)
with tempfile.TemporaryDirectory(prefix='pebble-integrated-public-') as td:
 w=P.Path(td);env=fixture.environment(w/'home',w/'tmp')
 repo=w/'repo';repo.mkdir();run(repo,'fast-init',pin=False);assert (repo/'.pebble/format').read_bytes()==marker
 assert run(repo,'log',repo)==b'No commits yet\n';assert run(repo,'history',repo)==b''
 run(repo,'resolve',repo,'HEAD',ok=False)
 clean=run(repo,'status',repo);assert b'?? .pebbleignore' in clean
 assert export(repo,w/'unborn-cache',clean)==0
 save('unborn-history-and-cache',empty_log=True,explicit_head_refused=True)
 (repo/'src').mkdir();(repo/'src/a').write_bytes(b'first\n');(repo/'src/b').write_bytes(b'unrelated\n')
 for n in range(2):
  if n:(repo/'src/a').write_bytes(b'second\n')
  ad=intent(w,f'add{n}');ci=intent(w,f'commit{n}')
  args=['--file','src/a']+(['--file','src/b','--file','.pebbleignore'] if n==0 else [])
  run(repo,'add',repo,ad,*args,pin=False)
  st=run(repo,'status',repo);assert b'A  src/a' in st or b'M  src/a' in st
  run(repo,'commit',repo,ci,*fixture.identity(n,f'fixture message {n}'),pin=False)
  run(repo,'fsck',repo)
 ids=[run(repo,'resolve',repo,x).strip() for x in ('HEAD','HEAD~1')];assert all(re.fullmatch(rb'pv2:commit:sha256:[0-9a-f]{64}',i) for i in ids)
 assert ids[0]!=ids[1] and run(repo,'resolve',repo,'main').strip()==ids[0] and run(repo,'resolve',repo,'heads/main').strip()==ids[0] and run(repo,'resolve',repo,'HEAD^').strip()==ids[1] and run(repo,'resolve',repo,'HEAD^0').strip()==ids[0] and run(repo,'resolve',repo,'HEAD~0').strip()==ids[0]
 run(repo,'resolve',repo,'HEAD~2',ok=False);run(repo,'resolve',repo,'HEAD^2',ok=False)
 normalized=w/'normalized';shutil.copytree(repo,normalized);(normalized/'.pebble/format').write_bytes(legacy)
 for verb in ('log','history'):
  for rev in (None,'HEAD','HEAD~1','HEAD^0','HEAD^','main','heads/main',ids[0].decode(),ids[1].decode()):
   args=[verb,repo]+([rev] if rev else []);other=[verb,normalized]+([rev] if rev else [])
   assert run(repo,*args)==run(normalized,*other),(verb,rev)
 run(normalized,'fsck',normalized);assert subprocess.run([go,'fsck'],cwd=normalized,env=env,capture_output=True).returncode==0
 save('actual-log-history-and-resolve',legacy_exact_output=True,full_audit=True,commits=2)
 # Cache hit after quiescence; external-only cache, staged/dirty exact no-cache parity.
 time.sleep(2.2);count=export(repo,w/'clean-cache',run(repo,'status',repo));assert count>=3
 (repo/'src/a').write_bytes(b'dirty\n');(repo/'src/b').write_bytes(b'unrelated dirty\n')
 dirty=run(repo,'status',repo);assert run(repo,'status',repo,'--cache-v1',w/'clean-cache')==dirty
 save('status-cache-on-integrated-format',cached_rows=count,dirty_fallback_exact=True)
 # Explicit selected historical restore, unrelated dirty work preserved, dirty original archived.
 keep=fixture.digest(repo/'src/b');old=fixture.digest(repo/'src/a')
 run(repo,'restore',repo,'HEAD~1','src/a',pin=False)
 assert (repo/'src/a').read_bytes()==b'first\n' and fixture.digest(repo/'src/b')==keep
 archives=list((repo/'.pebble').glob('worktree-completed-*'));assert len(archives)==1
 for n in ('before-000000','old-000000'):assert fixture.digest(archives[0]/n)==old
 run(repo,'fsck',repo);save('historical-nested-restore',actual_archive=True,unselected_dirty_preserved=True)
 # Held write guard should block new incremental history; no writes.
 guard=repo/'.pebble/write.guard'
 with guard.open('rb') as f:
  fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
  run(repo,'log',repo,ok=False);run(repo,'resolve',repo,'HEAD',ok=False)
 save('history-write-guard-refusal',no_mutation=True)
 for name,kind in [('commit-corrupt',5),('unrelated-chunk-corrupt',1)]:
  c=w/name;shutil.copytree(repo,c);mutate_pack(c,kind)
  run(c,'log',c,ok=kind==1)
  if kind==1:assert run(c,'log',c)==run(repo,'log',repo)
  run(c,'fsck',c,ok=False)
  save(name,log_refused=kind==5,full_audit_refused=True,no_mutation=True)
 # Corrupt exact current ref; history must refuse.
 c=w/'ref-corrupt';shutil.copytree(repo,c);ref=next((c/'.pebble/refs').glob('*.ref'));raw=bytearray(ref.read_bytes());raw[-1]^=1;ref.write_bytes(raw);run(c,'log',c,ok=False);save('history-ref-corruption',no_mutation=True)
print('PASS',len(rows),'integrated public gates')
