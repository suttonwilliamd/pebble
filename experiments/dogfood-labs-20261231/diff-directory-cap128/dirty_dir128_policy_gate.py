"""Differential actual fast-format DIFF, disposable namespace and payload fixtures."""
import argparse,hashlib,json,os,pathlib,random,shutil,struct,subprocess,sys,tempfile,stat
P=pathlib.Path
p=argparse.ArgumentParser();p.add_argument('--base',type=P,required=True);p.add_argument('--candidate',type=P,required=True);p.add_argument('--audit-dir',type=P,required=True);p.add_argument('--report',type=P,required=True);p.add_argument('--interposer',type=P,required=True)
a=p.parse_args();assert not a.report.exists()
base=a.base.resolve();candidate=a.candidate.resolve();interposer=a.interposer.resolve()
sys.path.insert(0,str(a.audit_dir.resolve()));import fixture,verify_raw_history as audit
rows=[]
def run(bin,repo,*args,env):
 return subprocess.run([str(bin),str(args[0]),str(repo),*map(str,args[1:])],cwd=repo,env=env,capture_output=True,timeout=90)
def must(q):assert q.returncode==0,(q.args,q.stderr[-500:]);return q.stdout
def snap(repo):
 rows={}
 for root,dirs,files in os.walk(repo,followlinks=False):
  for name in dirs+files:
   p=P(root)/name;k=os.fsencode(p.relative_to(repo));st=p.lstat();t=stat.S_IFMT(st.st_mode)
   rows[k]=(t,st.st_mode&0o777,os.readlink(os.fsencode(p)) if t==stat.S_IFLNK else fixture.digest(p) if t==stat.S_IFREG else None)
 return rows
def mark(name,**kw):
 rows.append(dict(case=name,**kw));a.report.write_text(json.dumps({'rows':rows},indent=2)+'\n');print(rows[-1],flush=True)
def copied(source,w,name):
 d=w/name;shutil.copytree(source,d);return d
def case(source,w,name,mut,args,expected,env):
 repo=copied(source,w,name);mut(repo);before=snap(repo)
 q=run(base,repo,'diff',*args,env=env);c=run(candidate,repo,'diff',*args,env=env)
 assert (q.returncode==0)==(c.returncode==0)==expected,(name,q.returncode,q.stderr,c.returncode,c.stderr)
 assert q.stdout==c.stdout and (expected or not c.stdout),(name,q.stdout[:300],c.stdout[:300])
 assert snap(repo)==before
 mark(name,success=expected,stdout_sha256=hashlib.sha256(c.stdout).hexdigest(),base_stderr=q.stderr.decode(errors='replace'),candidate_stderr=c.stderr.decode(errors='replace'))
 shutil.rmtree(repo)
def find_selected_manifest(repo):
 objects,_,_=audit.raw_objects(repo);meta=repo/'.pebble';ref=next((meta/'refs').glob('*.ref'));r=audit.Reader(ref.read_bytes());r.take(r.n32());commit=r.link(5);r.end()
 tree=audit.Reader(objects[commit]).link(4);r=audit.Reader(objects[tree]);manifest=None
 for _ in range(r.n32()):
  path=r.text(4096);r.take(1);mid=r.link(3)
  if path=='src/f0000.py':manifest=mid
 assert manifest
 for pack in meta.glob('pack-*.pack'):
  raw=pack.read_bytes();off=12
  for _ in range(struct.unpack_from('>I',raw,8)[0]):
   addr=raw[off:off+33];size,stored=struct.unpack_from('>QQ',raw,off+34);assert size==stored;pos=off+50
   if addr==manifest:
    return pack,pos+16
   off=pos+stored
 raise AssertionError('selected record absent')
def corrupt_selected_manifest(repo):
 pack,pos=find_selected_manifest(repo);bad=bytearray(pack.read_bytes());bad[pos]^=1;pack.write_bytes(bad)
with tempfile.TemporaryDirectory(prefix='pebble-diff-dir-policy-') as td:
 w=P(td);env=fixture.environment(w/'home',w/'tmp');src=w/'source';src.mkdir();(src/'src').mkdir();(src/'nest'/'sub').mkdir(parents=True)
 paths=[f'src/f{i:04}.py' for i in range(160)]+['nest/sub/leaf.txt','root.txt','unicode-ü.txt']
 for name in paths:(src/name).write_bytes((f'old {name}\n').encode())
 d=w/'a';d.mkdir(mode=0o700);c=w/'c';c.mkdir(mode=0o700)
 must(subprocess.run([base,'fast-init-branches'],cwd=src,env=env,capture_output=True,timeout=90))
 must(run(base,src,'add',d,*[v for name in paths for v in ('--file',name)],env=env))
 must(run(base,src,'commit',c,*fixture.identity(0,'initial'),env=env));must(run(base,src,'fsck',env=env))
 case(src,w,'clean-all',lambda r:None,[],True,env)
 def dirty_all(r):
  for name in paths:(r/name).write_bytes((f'new {name}\n').encode())
 case(src,w,'all-dirty',dirty_all,[],True,env)
 case(src,w,'all-dirty-nonascii-fallback',lambda r:(dirty_all(r),(r/'src/é-extra').write_bytes(b'extra')),[],True,env)
 case(src,w,'dirty-first',lambda r:(r/'src/f0000.py').write_bytes(b'new\n'),[],True,env)
 case(src,w,'dirty-selected',lambda r:(r/'src/f0000.py').write_bytes(b'new\n'),['--','src/f0000.py'],True,env)
 case(src,w,'missing-leaf',lambda r:(r/'src/f0000.py').unlink(),[],True,env)
 case(src,w,'missing-parent',lambda r:shutil.rmtree(r/'nest'),[],True,env)
 case(src,w,'blocked-parent',lambda r:(shutil.rmtree(r/'nest'),(r/'nest').write_bytes(b'blocked')),[],True,env)
 case(src,w,'executable-change',lambda r:(r/'src/f0000.py').chmod(0o755),[],True,env)
 case(src,w,'nonascii-sibling-fallback',lambda r:(r/'src/é-untracked.txt').write_bytes(b'not selected'),[],True,env)
 case(src,w,'case-alias-sibling',lambda r:(r/'src/F0000.PY').write_bytes(b'alias'),[],False,env)
 case(src,w,'case-rename-leaf',lambda r:(r/'src/f0000.py').rename(r/'src/F0000.PY'),[],False,env)
 case(src,w,'unrelated-alias-not-selected',lambda r:(r/'src/F0079.PY').write_bytes(b'alias'),['--','src/f0000.py'],True,env)
 case(src,w,'invalid-utf8-sibling',lambda r:os.close(os.open(os.fsencode(r/'src')+b'/bad-\xff',os.O_CREAT|os.O_WRONLY,0o600)),[],False,env)
 case(src,w,'untracked-fifo',lambda r:os.mkfifo(r/'src/untracked_fifo'),[],True,env)
 case(src,w,'tracked-fifo-refuses',lambda r:((r/'src/f0000.py').unlink(),os.mkfifo(r/'src/f0000.py')),[],False,env)
 case(src,w,'symlink-parent',lambda r:(shutil.rmtree(r/'nest'),(r/'nest').symlink_to(r/'src',target_is_directory=True)),[],True,env)
 def same_mtime(r):
  p=r/'src/f0000.py';s=p.stat();b=p.read_bytes();p.write_bytes(bytes([b[0]^1])+b[1:]);os.utime(p,ns=(s.st_atime_ns,s.st_mtime_ns))
 case(src,w,'same-size-preserved-mtime',same_mtime,[],True,env)
 case(src,w,'selected-manifest-corruption',corrupt_selected_manifest,['--','src/f0000.py'],False,env)
 case(src,w,'unknown-selector',lambda r:None,['--','src/none.py'],False,env)
 # First actual selected leaf stat mutates its directory from within test-only libc interposition. Both refuse.
 for lane,cli in [('base',base),('candidate',candidate)]:
  r=copied(src,w,'race-'+lane);before=snap(r/'.pebble')
  q=run(cli,r,'diff',env={**env,'LD_PRELOAD':str(interposer),'PEBBLE_DIFF_LAB_MUTATE':'f0000.py'})
  assert (r/'src/F0000.PY').is_file(),(lane,'interposer did not fire',q.stderr)
  assert q.returncode!=0 and not q.stdout,(lane,q.returncode,q.stdout,q.stderr)
  assert snap(r/'.pebble')==before
  (r/'src/F0000.PY').unlink();must(run(base,r,'fsck',env=env))
  mark('mid-proof-alias-'+lane,refused=True,actual_mutation=True,metadata_unchanged=True)
 # The second successful open of the eleventh edited leaf occurs in materialization,
 # after initial hash and before independent final proof. Inject an alias then.
 for lane,cli in [('base',base),('candidate',candidate)]:
  r=copied(src,w,'materialization-race-'+lane);dirty_all(r);before=snap(r/'.pebble')
  q=run(cli,r,'diff',env={**env,'LD_PRELOAD':str(interposer),'PEBBLE_DIFF_LAB_OPEN_MUTATE':'f0010.py'})
  assert (r/'src/F0000.PY').is_file(),(lane,'materialization interposer did not fire',q.stderr)
  assert q.returncode!=0 and not q.stdout,(lane,q.returncode,q.stdout,q.stderr)
  assert snap(r/'.pebble')==before
  (r/'src/F0000.PY').unlink();must(run(base,r,'fsck',env=env))
  mark('materialization-alias-'+lane,refused=True,actual_mutation=True,metadata_unchanged=True)
 # Physically mutate the exact selected manifest payload immediately after
 # an actual pread returned its original bytes. The ID/digest proof and
 # independent final immutable snapshot must refuse, with no output.
 for lane,cli in [('base',base),('candidate',candidate)]:
  r=copied(src,w,'manifest-race-'+lane);dirty_all(r);pack,off=find_selected_manifest(r);original=pack.read_bytes();before=snap(r/'.pebble')
  q=run(cli,r,'diff',env={**env,'LD_PRELOAD':str(interposer),'PEBBLE_PACK_MUTATE':str(pack.resolve()),'PEBBLE_PACK_MUTATE_OFFSET':str(off)})
  expected=bytearray(original);expected[off]^=1
  assert pack.read_bytes()==expected,(lane,'actual selected manifest mutation did not fire',q.stderr)
  assert q.returncode!=0 and not q.stdout,(lane,q.returncode,q.stdout,q.stderr)
  after=snap(r/'.pebble');assert {k for k in before.keys()|after.keys() if before.get(k)!=after.get(k)}=={os.fsencode(pack.relative_to(r/'.pebble'))},(lane,'unexpected metadata mutation')
  pack.write_bytes(original);must(run(base,r,'fsck',env=env))
  mark('mid-manifest-pread-'+lane,refused=True,actual_mutation=True,only_injected_pack_changed=True)
 for ndir in (80,150):
  # Check former-cap and current-cap boundaries, including actual races.
  capsrc=w/f'capsource-{ndir}';capsrc.mkdir();cap_paths=[f'src/d{i//2:03}/f{i:04}.py' for i in range(ndir*2)]
  for name in cap_paths:
   q=capsrc/name;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes((f'old {name}\n').encode())
  d=w/f'cap-add-{ndir}';d.mkdir(mode=0o700);c=w/f'cap-commit-{ndir}';c.mkdir(mode=0o700)
  must(subprocess.run([base,'fast-init-branches'],cwd=capsrc,env=env,capture_output=True,timeout=90))
  must(run(base,capsrc,'add',d,*[v for name in cap_paths for v in ('--file',name)],env=env));must(run(base,capsrc,'commit',c,*fixture.identity(0,'initial'),env=env));must(run(base,capsrc,'fsck',env=env))
  def cap_dirty(r):
   for name in cap_paths:(r/name).write_bytes((f'new {name}\n').encode())
  case(capsrc,w,f'cap-{ndir}-all-dirty',cap_dirty,[],True,env)
  case(capsrc,w,f'cap-{ndir}-static-late-alias',lambda r:(cap_dirty(r),(r/f'src/d{ndir-1:03}/F{2*ndir-2:04}.PY').write_bytes(b'alias')),[],False,env)
  for lane,cli in [('base',base),('candidate',candidate)]:
   r=copied(capsrc,w,f'cap-{ndir}-race-'+lane);cap_dirty(r);before=snap(r/'.pebble')
   q=run(cli,r,'diff',env={**env,'LD_PRELOAD':str(interposer),'PEBBLE_DIFF_LAB_OPEN_MUTATE':f'f{2*ndir-2:04}.py','PEBBLE_DIFF_LAB_ALIAS':f'F{2*ndir-2:04}.PY'})
   alias=r/f'src/d{ndir-1:03}/F{2*ndir-2:04}.PY';assert alias.is_file(),(lane,'actual over-cap alias did not fire',q.stderr)
   assert q.returncode!=0 and not q.stdout,(lane,q.returncode,q.stdout,q.stderr);assert snap(r/'.pebble')==before
   alias.unlink();must(run(base,r,'fsck',env=env));mark(f'cap-{ndir}-mid-materialization-alias-'+lane,refused=True,actual_mutation=True,metadata_unchanged=True)

assert len(rows)==34 and len({r['case'] for r in rows})==34
print('PASS',len(rows),'actual differential capped materialization policy cases')
