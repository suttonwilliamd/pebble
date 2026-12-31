"""Actual immutable SHOW on the explicit incremental format. Disposable repos only."""
from pathlib import Path as P
import argparse,fcntl,json,os,shutil,struct,subprocess,sys,tempfile
r=P(__file__).resolve().parent;t=r.parent/'pebble-toolchain-dec30';sys.path.insert(0,str(t/'add-audit'));import fixture
p=argparse.ArgumentParser();p.add_argument('--bundle',type=P,required=True);p.add_argument('--report',type=P,required=True);a=p.parse_args();assert not a.report.exists()
base=r/'integrated-bundle';cli=base/'pebble-blood';ins=a.bundle/'pebble-inspect';go=t/'go-verified-reader';diff=a.bundle/'pebble-diff-log';codec=a.bundle/'pv2-codec'
marker=b'pebble-format 2\nrequires incremental-integrity-v1\nrequires staging-v1\n';strict=b'pebble-format 2\nrequires filesystem-v1\nrequires staging-v1\n';rows=[]
def save(case,**details):
 rows.append(dict(case=case,**details));a.report.write_text(json.dumps({'scope':'actual incremental SHOW source and refusal gates, read-only exact bytes','rows':rows},indent=2)+'\n'); print(rows[-1],flush=True)
def snap(repo):
 return {x.relative_to(repo).as_posix():('link:'+os.readlink(x) if x.is_symlink() else fixture.digest(x)) for x in repo.rglob('*') if x.is_file() or x.is_symlink()}
def run(bin,repo,args,ok=True,pin=True):
 before=snap(repo) if pin else None
 q=subprocess.run([bin,*map(str,args)],cwd=repo,env=env,capture_output=True,timeout=120)
 assert (q.returncode==0)==ok,(args,q.returncode,q.stderr[-800:],q.stdout[:160])
 if not ok:assert q.stdout==b'',(args,q.stdout[:200])
 if pin:assert snap(repo)==before,(args,'repo changed')
 return q.stdout
def show(repo,rev,path,ok=True):
 return run(ins,repo,['show',repo,rev,'--',path],ok)
def corrupt_chunk(repo,needle):
 for f in (repo/'.pebble').glob('pack-*.pack'):
  data=bytearray(f.read_bytes());count=struct.unpack_from('>I',data,8)[0];pos=12
  for _ in range(count):
   kind=data[pos];stored=struct.unpack_from('>Q',data,pos+42)[0];off=pos+50
   if kind==1:
    at=data.find(needle,off,off+stored)
    if at!=-1:data[at]^=1;f.write_bytes(data);return
   pos=off+stored
 raise AssertionError(needle)
with tempfile.TemporaryDirectory(prefix='pebble-show-gate-') as td:
 w=P(td);env=fixture.environment(w/'home',w/'tmp');repo=w/'repo';repo.mkdir()
 run(cli,repo,['fast-init'],pin=False);show(repo,'HEAD','missing',False);save('unborn',refused=True)
 assert run(diff,repo,['diff',repo])==b'' and run(diff,repo,['diff',repo,'--staged'])==b''
 save('unborn-diff-empty',exact=True)
 assert run(codec,repo,['list-refs',repo])==b''
 run(codec,repo,['head',repo])
 run(codec,repo,['get-ref',repo,'heads/main'],False)
 save('unborn-ref-read',exact=True)
 (repo/'src').mkdir()
 aold=b'first selected chunk\n';anew=b'second selected chunk\n';peer=b'independent unrelated chunk\n'
 contents={'root-bin.dat':bytes(range(256))*40,'src/a':aold,'src/b':peer,'empty':b''}
 for path,data in contents.items():(repo/path).write_bytes(data)
 for i in range(2):
  if i:(repo/'src/a').write_bytes(anew)
  ad=w/f'add{i}';co=w/f'commit{i}';ad.mkdir(mode=0o700);co.mkdir(mode=0o700)
  names=list(contents) if i==0 else ['src/a']
  run(cli,repo,['add',repo,ad,*[v for f in names for v in ('--file',f)]],pin=False);run(cli,repo,['commit',repo,co,*fixture.identity(i,f'show {i}')],pin=False)
 normalized=w/'strict';shutil.copytree(repo,normalized);(normalized/'.pebble/format').write_bytes(strict)
 head=run(cli,repo,['resolve',repo,'HEAD']).decode().strip();parent=run(cli,repo,['resolve',repo,'HEAD~1']).decode().strip()
 for verb,args in [('head',[]),('list-refs',[]),('get-ref',['heads/main'])]:
  assert run(codec,repo,[verb,repo,*args])==run(codec,normalized,[verb,normalized,*args])
  save('read-ref-parity',verb=verb,exact=True)
 run(codec,repo,['get-ref',repo,'heads/missing'],False)
 for rev,update in [('HEAD',anew),('main',anew),('heads/main',anew),('HEAD^0',anew),('HEAD~1',aold),('HEAD^',aold),(head,anew),(parent,aold)]:
  for path,raw in {**contents,'src/a':update}.items():
   assert show(repo,rev,path)==raw==show(normalized,rev,path)
  save('revision-parity',rev=rev,files=4,exact=True)
 # Full show and explicit pair patch exact native strict parity. Include first commit,
 # binary addition and filtered prefixes, reverse comparison, empty diff.
 for rev in ('HEAD','HEAD~1',head,parent):
  assert run(ins,repo,['show',repo,rev])==run(ins,normalized,['show',normalized,rev])
  save('full-show',rev=rev,exact=True)
 for left,right,paths in [('HEAD~1','HEAD',[]),('HEAD','HEAD~1',[]),('HEAD','HEAD',[]),('HEAD~1','HEAD',['src']),('HEAD~1','HEAD',['src/a']),('HEAD~1','HEAD',['root-bin.dat'])]:
  tail=['--',*paths] if paths else []
  assert run(diff,repo,['diff',repo,left,right,*tail])==run(diff,normalized,['diff',normalized,left,right,*tail])
  save('immutable-diff',left=left,right=right,paths=paths,exact=True)
 # Working and staged versions must not leak into immutable SHOW.
 (repo/'src/a').write_bytes(b'uncommitted\n');assert show(repo,'HEAD','src/a')==anew
 ad=w/'dirty-add';ad.mkdir(mode=0o700);run(cli,repo,['add',repo,ad,'--file','src/a'],pin=False)
 assert show(repo,'HEAD','src/a')==anew;save('staged-not-read',exact=True)
 stage=w/'normalized-stage';shutil.copytree(repo,stage);(stage/'.pebble/format').write_bytes(strict)
 for tail in (['--staged'],['--staged','HEAD~1'],['--staged','--','src/a'],['--staged','--','root-bin.dat']):
  assert run(diff,repo,['diff',repo,*tail])==run(diff,stage,['diff',stage,*tail])
  save('staged-diff',args=tail,exact=True)
 # Ordinary tracked working diff: clean against index, unstaged modification,
 # deletion, live symlink replacing tracked binary, explicitly selected prefixes
 # and ignored untracked leaf; strict native patch byte-identical.
 for tail in ([],['HEAD'],['HEAD~1'],['--','src/a'],['HEAD','--','src']):
  assert run(diff,repo,['diff',repo,*tail])==run(diff,stage,['diff',stage,*tail])
  save('working-diff-before-extra-dirt',args=tail,exact=True)
 for c in (repo,stage):
  (c/'src/a').write_bytes(b'dirty after staging\n')
  (c/'src/b').unlink();(c/'root-bin.dat').unlink();(c/'root-bin.dat').symlink_to('src/a')
  (c/'untracked.txt').write_text('not tracked')
 for tail in ([],['HEAD'],['HEAD~1'],['--','src'],['--','root-bin.dat'],['HEAD','--','src/a']):
  assert run(diff,repo,['diff',repo,*tail])==run(diff,stage,['diff',stage,*tail])
  save('working-diff-dirty',args=tail,exact=True)
 for tail in (['--','../bad'],['--','no-such'],['HEAD~2']):
  run(diff,repo,['diff',repo,*tail],False);save('working-diff-invalid',args=tail)
 # Restore clean baseline of worktree changes for existing selected corrupt tests;
 # staged status does not affect immutable reads.
 (repo/'root-bin.dat').unlink();(repo/'root-bin.dat').write_bytes(contents['root-bin.dat'])
 (repo/'src/b').write_bytes(peer);(repo/'untracked.txt').unlink()
 for rev,path in [('HEAD','../secret'),('HEAD','src/missing'),('HEAD~2','src/a'),('HEAD^2','src/a')]:show(repo,rev,path,False);save('invalid',rev=rev,path=path)
 with (repo/'.pebble/write.guard').open('rb') as guard:
  fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB);show(repo,'HEAD','src/a',False)
  run(diff,repo,['diff',repo,'HEAD','--','src/a'],False)
  run(diff,repo,['diff',repo,'--staged'],False)
 save('held-guard',refused=True)
 for label,needle,expected in [('changed-selected',anew,False),('old-selected',aold,True),('unrelated',peer,True)]:
  c=w/label;shutil.copytree(repo,c);corrupt_chunk(c,needle)
  got=show(c,'HEAD','src/a',expected)
  if expected:assert got==anew
  run(diff,c,['diff',c,'HEAD','--','src/a'],expected)
  if label=='old-selected':
   show(c,'HEAD~1','src/a',False)
   run(diff,c,['diff',c,'HEAD~1','--','src/a'],False)
  run(cli,c,['fsck',c],False)
  save(label,head_read=expected,full_audit_refused=True)
 c=w/'bad-ref';shutil.copytree(repo,c);ref=next((c/'.pebble/refs').glob('*.ref'));raw=bytearray(ref.read_bytes());raw[-1]^=1;ref.write_bytes(raw);show(c,'HEAD','src/a',False);run(diff,c,['diff',c],False);save('ref-corrupt',refused=True)
 c=w/'bad-marker';shutil.copytree(repo,c);(c/'.pebble/format').write_bytes(marker+b'\n');show(c,'HEAD','src/a',False);save('marker-corrupt',refused=True)
print('PASS',len(rows),'actual SHOW file cases')
