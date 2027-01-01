"""Actual disposable status differential around batch threshold, corruption and cache."""
import argparse,hashlib,json,os,pathlib,shutil,struct,subprocess,sys,tempfile,time
P=pathlib.Path
p=argparse.ArgumentParser()
p.add_argument('--base',type=P,required=True);p.add_argument('--candidate',type=P,required=True);p.add_argument('--audit-dir',type=P,required=True);p.add_argument('--report',type=P,required=True)
a=p.parse_args();a.base=a.base.resolve();a.candidate=a.candidate.resolve();a.report=a.report.resolve();assert not a.report.exists()
sys.path.insert(0,str(a.audit_dir.resolve()));import fixture,verify_raw_history as audit
rows=[]
def run(args,repo,env,ok=None):
 q=subprocess.run(list(map(str,args)),cwd=repo,env=env,capture_output=True,timeout=180)
 if ok is not None:assert (q.returncode==0)==ok,(args,q.returncode,q.stderr[-500:])
 return q
def snap(repo):
 return {q.relative_to(repo).as_posix():(q.is_symlink(),hashlib.sha256(q.read_bytes()).hexdigest()) for q in repo.rglob('*') if q.is_file() and not q.is_symlink()}
def status(repo,env,ok,extra=()):
 before=snap(repo);qs=[run([x,'status',repo,*extra],repo,env,ok) for x in [a.base,a.candidate]]
 assert (qs[0].returncode==0)==(qs[1].returncode==0)
 if ok:assert qs[0].stdout==qs[1].stdout,(qs[0].stdout,qs[1].stdout)
 assert snap(repo)==before
 return qs
def intent(w,n):d=w/n;d.mkdir(mode=0o700);return d
def make(w,n,env,multi=False):
 w.mkdir();repo=w/'repo';repo.mkdir();(repo/'src').mkdir()
 paths=[f'src/k{i:03}.py' for i in range(n)]
 for i,f in enumerate(paths):(repo/f).write_bytes(f'# unique status content {i}\n'.encode())
 run([a.base,'fast-init-branches'],repo,env,True)
 def commit(r,files):
  run([a.base,'add',repo,intent(w,f'add{r}'),*[v for f in files for v in ('--file',f)]],repo,env,True)
  run([a.base,'commit',repo,intent(w,f'commit{r}'),*fixture.identity(r,f'fixture {r}')],repo,env,True)
 commit(0,paths)
 if multi:
  changed=paths[:n//4]
  for i,f in enumerate(changed):(repo/f).write_bytes(f'# distinct edited status content {i}\n'.encode())
  commit(1,changed)
 run([a.base,'fsck',repo],repo,env,True);return repo,paths
def current_manifests(repo):
 objs,_,_=audit.raw_objects(repo);meta=repo/'.pebble';name=(meta/'HEAD').read_bytes().strip()[5:];ref=(meta/'refs'/f'{hashlib.sha256(name).hexdigest()}.ref').read_bytes()
 r=audit.Reader(ref);assert r.take(r.n32())==name;tip=r.link(5);r.end()
 commit=audit.Reader(objs[tip]);tree=commit.link(4);r=audit.Reader(objs[tree]);result=[]
 for _ in range(r.n32()):
  path=r.text(4096);assert r.take(1)[0]==0;mid=r.link(3);result.append(mid)
 r.end();return set(result)
def locate(repo,ids):
 out={}
 for pack in (repo/'.pebble').glob('pack-*.pack'):
  b=pack.read_bytes();off=12
  for _ in range(struct.unpack_from('>I',b,8)[0]):
   addr=b[off:off+33];size,stored=struct.unpack_from('>QQ',b,off+34);assert size==stored
   pos=off+50
   if addr in ids:out[addr]=(pack,pos,b[pos:pos+stored])
   off=pos+stored
  assert off==len(b)-32
 assert out.keys()==ids
 return out
def rec(case,**detail):rows.append({'case':case,**detail});print(rows[-1],flush=True);a.report.write_text(json.dumps({'rows':rows},indent=2)+'\n')
with tempfile.TemporaryDirectory(prefix='pebble-batched-status-hostile-') as td:
 root=P(td);env=fixture.environment(root/'home',root/'tmp');env.pop('LD_PRELOAD',None)
 for n in (31,32,256):
  repo,paths=make(root/str(n),n,env,n==256);ids=current_manifests(repo);assert len(ids)==n;where=locate(repo,ids);packs=set(x[0].name for x in where.values());assert len(packs)>=2 if n==256 else len(packs)==1
  q=status(repo,env,True);rec(f'clean-{n}',manifests=n,selected_packs=len(packs),exact=True)
  # Corrupt a currently selected manifest in every pack containing one.
  for i,pack in enumerate(sorted(packs)):
   mid=next(k for k,v in where.items() if v[0].name==pack);q,pos,wire=where[mid];raw=q.read_bytes()
   b=bytearray(raw);b[pos+14]^=1;q.write_bytes(b)
   status(repo,env,False);q.write_bytes(raw);run([a.base,'fsck',repo],repo,env,True)
   rec(f'current-manifest-corruption-{n}-{i}',both_refuse=True,restored_fixture=True)
  mid=next(iter(ids));_,_,wire=where[mid];leaf=repo/'.pebble/objects'/f'03-{mid[1:].hex()}.obj'
  leaf.write_bytes(wire);status(repo,env,False);leaf.unlink();rec(f'loose-duplicate-{n}',both_refuse=True)
  old=(repo/paths[0]).read_bytes();(repo/paths[0]).write_bytes(old+b' later');q=status(repo,env,True);assert paths[0].encode() in q[0].stdout
  (repo/paths[0]).write_bytes(old);rec(f'live-change-{n}',exact=True)
  # Cache output and ordinary status must agree; late modification invalidates cached hint.
  if n==256:
   time.sleep(2.2);cache=root/'external-cache';q=run([a.candidate,'status',repo,'--export-cache-v1'],repo,env,True)
   assert q.stdout.startswith(b'PBSTATC1') and hashlib.sha256(q.stdout[:-32]).digest()==q.stdout[-32:]
   cache.write_bytes(q.stdout);cache.chmod(0o600)
   q=status(repo,env,True,('--cache-v1',cache));assert q[0].stdout==status(repo,env,True)[0].stdout;rec('external-cache-exact',exact=True)
   (repo/paths[0]).write_bytes(old+b' cache change');q=status(repo,env,True,('--cache-v1',cache));assert q[0].stdout==status(repo,env,True)[0].stdout and paths[0].encode() in q[0].stdout;rec('external-cache-post-edit',exact=True)
 print('PASS',len(rows),'actual threshold and hostile status groups')
