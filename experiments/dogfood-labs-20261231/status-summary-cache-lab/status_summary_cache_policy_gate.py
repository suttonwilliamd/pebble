"""Explicit policy boundary: staged payload corruption deferred ONLY in summary."""
import argparse,hashlib,json,os,pathlib,random,shutil,struct,subprocess,sys,tempfile,time
P=pathlib.Path
p=argparse.ArgumentParser();p.add_argument('--base',type=P,required=True);p.add_argument('--candidate',type=P,required=True);p.add_argument('--audit-dir',type=P,required=True);p.add_argument('--report',type=P,required=True)
a=p.parse_args();assert not a.report.exists();base=a.base.resolve();cand=a.candidate.resolve()
sys.path.insert(0,str(a.audit_dir));import fixture,verify_raw_history as audit
rows=[]
def run(cmd,repo,env,ok=None):
 q=subprocess.run(list(map(str,cmd)),cwd=repo,env=env,capture_output=True,timeout=180)
 if ok is not None:assert (q.returncode==0)==ok,(cmd,q.returncode,q.stderr[-500:])
 return q
def snap(repo):return {x.relative_to(repo).as_posix():fixture.digest(x) for x in repo.rglob('*') if x.is_file()}
cache=None;normalcache=None
def status(repo,env,normal,summary):
 before=snap(repo);old=run([base,'status',repo],repo,env,normal);same=run([cand,'status',repo],repo,env,normal);lab=run([cand,'fast-status-summary-lab',repo],repo,env,summary)
 if normal:assert old.stdout==same.stdout
 if summary:assert b'LAB: metadata-only status' in lab.stderr
 if cache is not None:
  q=run([cand,'fast-status-summary-cache-lab',repo,'--cache-v1',cache],repo,env,summary)
  n=run([base,'status',repo,'--cache-v1',normalcache],repo,env,normal)
  if summary:assert q.stdout==lab.stdout and b'LAB: metadata-only status plus external stat hints' in q.stderr
  if normal:assert n.stdout==old.stdout
 assert snap(repo)==before
 return same,lab
def mark(case,**detail):rows.append({'case':case,**detail});a.report.write_text(json.dumps({'rows':rows},indent=2)+'\n');print(rows[-1],flush=True)
def locate(repo,oid):
 for pack in (repo/'.pebble').glob('pack-*.pack'):
  raw=pack.read_bytes();off=12
  for _ in range(struct.unpack_from('>I',raw,8)[0]):
   addr=raw[off:off+33];size,stored=struct.unpack_from('>QQ',raw,off+34);assert size==stored;pos=off+50
   if addr==oid:return pack,pos,raw
   off=pos+stored
 raise AssertionError(oid.hex())
def leaves(objs,tree):
 r=audit.Reader(objs[tree]);out={}
 for _ in range(r.n32()):
  name=r.text(4096);mode=r.take(1)[0];assert mode<2;out[name]=r.link(3)
 r.end();return out
def chunks(objs,manifest):
 r=audit.Reader(objs[manifest]);r.n64();r.take(32);pages=[]
 for _ in range(r.n32()):pages.append(r.link(2));r.n64()
 r.end();out=set()
 for pg in pages:
  q=audit.Reader(objs[pg])
  for _ in range(q.n32()):out.add(q.link(1));q.n64()
  q.end()
 return out
with tempfile.TemporaryDirectory(prefix='pebble-status-summary-policy-') as td:
 w=P(td);env=fixture.environment(w/'home',w/'tmp');seed=w/'seed';seed.write_bytes(random.Random(fixture.SEED).randbytes(1<<20));repo=w/'repo';fixture.prepare_tree(repo,seed)
 def intent(n):d=w/n;d.mkdir(mode=0o700);return d
 run([base,'fast-init-branches'],repo,env,True);files=fixture.select_initial()
 run([base,'add',repo,intent('add0'),*[v for f in files for v in ('--file',f)]],repo,env,True)
 run([base,'commit',repo,intent('commit0'),*fixture.identity(0,'initial')],repo,env,True)
 fixture.change(repo,1,1<<20);run([base,'add',repo,intent('add1'),'--file','assets/scene.bin','--file','src/file000.py'],repo,env,True)
 run([base,'fsck',repo],repo,env,True)
 normal,lab=status(repo,env,True,True);assert normal.stdout==lab.stdout;expected=lab.stdout;mark('healthy-staged-exact',status=expected.decode(),warning=True,no_writes=True)
 time.sleep(2.2);cache=w/'summary-cache.bin';normalcache=w/'normal-cache.bin'
 for cli,verb,path in [(cand,'fast-status-summary-cache-lab',cache),(base,'status',normalcache)]:
  q=run([cli,verb,repo,'--export-cache-v1'],repo,env,True);raw=q.stdout;assert raw[:8]==b'PBSTATC1' and hashlib.sha256(raw[:-32]).digest()==raw[-32:]
  assert int.from_bytes(raw[48:52],'big')>=66
  path.write_bytes(raw);path.chmod(0o600)
 normal,lab=status(repo,env,True,True);assert normal.stdout==lab.stdout==expected;mark('external-cache-healthy-exact',exact=True)
 asset=repo/'assets/scene.bin';raw=asset.read_bytes();st=asset.stat()
 bad=bytearray(raw);bad[0]^=1;asset.write_bytes(bad);os.utime(asset,ns=(st.st_atime_ns,st.st_mtime_ns));assert asset.stat().st_ctime_ns!=st.st_ctime_ns
 normal,lab=status(repo,env,True,True);assert b'MM assets/scene.bin' in lab.stdout and normal.stdout==lab.stdout
 asset.write_bytes(raw);mark('same-size-mtime-preserved-edit-detected',exact=True)
 original=cache.read_bytes();cache.write_bytes(original[:45]);normal,lab=status(repo,env,True,True);assert normal.stdout==lab.stdout==expected;cache.write_bytes(original);mark('truncated-cache-fallback',exact=True)
 objs,_,_=audit.raw_objects(repo);ix=(repo/'.pebble/index').read_bytes();magic=b'pebble-index 1\n';r=audit.Reader(ix[len(magic):-32]);r.take(r.n32());old=r.link(5);staged=r.link(4);r.take(33);r.end()
 oldtree=audit.Reader(objs[old]).link(4);oldmid=leaves(objs,oldtree)['assets/scene.bin'];newmid=leaves(objs,staged)['assets/scene.bin'];child=min(chunks(objs,newmid)-chunks(objs,oldmid))
 for title,oid,summary_ok in [('staged-child-corrupt',child,True),('staged-manifest-corrupt',newmid,False),('staged-tree-corrupt',staged,False)]:
  pack,pos,raw=locate(repo,oid);bad=bytearray(raw);bad[pos+16]^=1;pack.write_bytes(bad)
  _,q=status(repo,env,False,summary_ok)
  if summary_ok:assert q.stdout==expected
  run([cand,'fsck',repo],repo,env,False);pack.write_bytes(raw);run([base,'fsck',repo],repo,env,True)
  normal,lab=status(repo,env,True,True);assert normal.stdout==lab.stdout==expected
  mark(title,normal_refuses=True,summary_succeeds=summary_ok,fsck_refuses=True,restored_fixture=True)
 # A loose duplicate remains prohibited by the inventory guard even in summary mode.
 pack,pos,raw=locate(repo,newmid);n=struct.unpack_from('>Q',raw,pos-50+34)[0];leaf=repo/'.pebble/objects'/f'03-{newmid[1:].hex()}.obj'
 leaf.write_bytes(raw[pos:pos+n]);status(repo,env,False,False);leaf.unlink();mark('loose-duplicate',both_refuse=True)
 marker=repo/'.pebble/format';original=marker.read_bytes();marker.write_bytes(b'pebble-format 2\nrequires incremental-integrity-v1\nrequires staging-v1\n')
 run([cand,'fast-status-summary-lab',repo],repo,env,False);run([cand,'fast-status-summary-cache-lab',repo,'--cache-v1',cache],repo,env,False);run([cand,'fast-status-summary-cache-lab',repo,'--export-cache-v1'],repo,env,False);marker.write_bytes(original);mark('v1-marker-refuses',summary_refuses=True,combined_cache_refuses=True,combined_export_refuses=True)
 run([cand,'fsck',repo],repo,env,True)
print('PASS',len(rows),'explicit combined summary-cache policy groups')
