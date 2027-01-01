"""Actual bulk-only ADD framing/refusal and recovery tests on a dense disposable pack."""
import argparse,hashlib,json,os,pathlib,shutil,stat,struct,subprocess,sys,tempfile
P=pathlib.Path
p=argparse.ArgumentParser();p.add_argument('--base',type=P,required=True);p.add_argument('--candidate',type=P,required=True);p.add_argument('--audit-dir',type=P,required=True);p.add_argument('--interposer',type=P,required=True);p.add_argument('--report',type=P,required=True);a=p.parse_args()
assert not a.report.exists();base=a.base.resolve();candidate=a.candidate.resolve();interposer=a.interposer.resolve()
sys.path.insert(0,str(a.audit_dir.resolve()));import fixture
rows=[]
def sha(b):return hashlib.sha256(b).hexdigest()
def snap(repo):
 return {x.relative_to(repo).as_posix():sha(x.read_bytes()) for x in sorted(repo.rglob('*')) if x.is_file()}
def mark(name,**kw):
 rows.append({'case':name,**kw});a.report.write_text(json.dumps({'rows':rows},indent=2)+'\n');print(rows[-1],flush=True)
def run(cmd,repo,env):return subprocess.run(list(map(str,cmd)),cwd=repo,env=env,capture_output=True,timeout=90)
def must(q):assert q.returncode==0,(q.args,q.returncode,q.stderr[-500:]);return q.stdout
def intent(root,name):p=root/name;p.mkdir(mode=0o700);return p
def command(repo,d,cli,op):
 return [cli,'add',repo,intent(d,'intent'),*[v for f in (paths[:-1] if op=='bulk-add' else paths[:1]) for v in ('--file',f)]]
def oldpack(repo):
 return max((repo/'.pebble').glob('pack-*.pack'),key=lambda x:x.stat().st_size)
def offsets(repo):
 b=oldpack(repo).read_bytes();assert b[:8]==b'PBPACK\0\1'
 n=struct.unpack_from('>I',b,8)[0];assert n>=128
 off=12;rows=[]
 for _ in range(n):
  assert off+50<=len(b)-32
  size=struct.unpack_from('>Q',b,off+42)[0];rows.append((off,size,b[off]))
  off+=50+size
 assert off==len(b)-32
 return rows
def window_target(repo):
 # The first two dense records are small; header 3 lies in the first
 # bounded read-ahead seeded by header 2 (zero-based).
 r=offsets(repo);assert all(x[1]<=512 for x in r[:3]) and r[3][0]+50-r[2][0]<=4096
 return r[3][0]
def untouched_payload(repo):
 p=oldpack(repo);b=p.read_bytes();needle=(b'initial 159\n'*30)
 for off,n,k in offsets(repo):
  if k==1 and b[off+50+13:off+50+n]==needle:return p,off+50+13
 raise AssertionError('untouched fixture payload not found')
def alter(repo,kind):
 p=oldpack(repo);b=bytearray(p.read_bytes());assert b[:8]==b'PBPACK\0\1' and struct.unpack_from('>I',b,8)[0]>=3
 if kind=='kind':b[12]=0
 elif kind=='codec':b[45]=1
 elif kind=='window-kind':b[window_target(repo)]=0
 elif kind=='window-codec':b[window_target(repo)+33]=1
 elif kind=='window-raw-size':struct.pack_into('>Q',b,window_target(repo)+34,2**63)
 elif kind=='window-stored-size':struct.pack_into('>Q',b,window_target(repo)+42,0)
 elif kind=='raw-size':struct.pack_into('>Q',b,46,2**63)
 elif kind=='stored-size':struct.pack_into('>Q',b,54,0)
 elif kind=='footer':b[-1]^=1
 elif kind=='truncated':b=b[:-1]
 elif kind=='index-checksum':
  p=p.with_suffix('.idx');b=bytearray(p.read_bytes());b[-1]^=1
 else:raise AssertionError(kind)
 p.write_bytes(b)
with tempfile.TemporaryDirectory(prefix='pebble-header-scratch-') as td:
 w=P(td);env=fixture.environment(w/'home',w/'tmp');src=w/'base';src.mkdir();(src/'src').mkdir()
 paths=['src/main.py']+[f'src/f{i:04}.py' for i in range(1,160)]
 for i,n in enumerate(paths):(src/n).write_bytes((f'initial {i}\n'*30).encode())
 must(run([base,'fast-init-branches'],src,env));must(run([base,'add',src,intent(w,'first-add'),*[v for f in paths for v in ('--file',f)]],src,env));must(run([base,'commit',src,intent(w,'first-commit'),*fixture.identity(0,'initial')],src,env));must(run([base,'fsck',src],src,env))
 for i,n in enumerate(paths[:-1]):(src/n).write_bytes((f'new content {i}\n'*25).encode())
 staged=w/'staged';shutil.copytree(src,staged);must(run([base,'add',staged,intent(w,'edit-add'),'--file','src/main.py'],staged,env));must(run([base,'fsck',staged],staged,env))
 for op,source in [('sparse-add',src),('bulk-add',src)]:
  for kind in ('kind','codec','raw-size','stored-size','window-kind','window-codec','window-raw-size','window-stored-size','footer','truncated','index-checksum'):
   decisions={}
   for lane,cli in [('base',base),('candidate',candidate)]:
    d=w/f'{op}-{kind}-{lane}';d.mkdir();repo=d/'repo';shutil.copytree(source,repo);alter(repo,kind);before=snap(repo)
    q=run(command(repo,d,cli,op),repo,env);assert q.returncode!=0,(op,kind,lane,q.stdout,q.stderr)
    assert snap(repo)==before,(op,kind,lane,'unexpected mutation')
    decisions[lane]={'returncode':q.returncode,'stdout':q.stdout.decode(errors='replace'),'stderr':q.stderr.decode(errors='replace')}
    shutil.rmtree(d)
   assert decisions['base']==decisions['candidate'],(op,kind,decisions)
   mark(f'{op}-{kind}',refused=True,unchanged=True,decisions=decisions)
  for target in ('first','window'):
   for lane,cli in [('base',base),('candidate',candidate)]:
    d=w/f'{op}-mid-{target}-header-{lane}';d.mkdir();repo=d/'repo';shutil.copytree(source,repo);p=oldpack(repo);original=p.read_bytes();before=snap(repo)
    off=12 if target=='first' else window_target(repo)
    q=run(command(repo,d,cli,op),repo,{**env,'LD_PRELOAD':str(interposer),'PEBBLE_PACK_MUTATE':str(p.resolve()),'PEBBLE_PACK_MUTATE_OFFSET':str(off)})
    expected=bytearray(original);expected[off]^=1;assert p.read_bytes()==expected,(op,lane,target,'actual header intervention not triggered',q.stderr)
    assert q.returncode!=0,(op,lane,target,q.stdout,q.stderr)
    after=snap(repo);assert {k for k in before.keys()|after.keys() if before.get(k)!=after.get(k)}=={p.relative_to(repo).as_posix()},(op,lane,'unexpected mutation')
    p.write_bytes(original);must(run([base,'fsck',repo],repo,env))
    mark(f'{op}-mid-{target}-header-{lane}',refused=True,actual_mutation=True,only_injected_pack_changed=True)
    shutil.rmtree(d)
  outcomes={}
  for lane,cli in [('base',base),('candidate',candidate)]:
   d=w/f'{op}-unselected-payload-{lane}';d.mkdir();repo=d/'repo';shutil.copytree(source,repo);p,off=untouched_payload(repo);original=p.read_bytes();changed=bytearray(original);changed[off]^=1;p.write_bytes(changed);before=snap(repo)
   q=run(command(repo,d,cli,op),repo,env)
   accepted=q.returncode==0
   if not accepted:assert snap(repo)==before,(op,lane,'refused with mutation')
   assert p.read_bytes()==changed
   p.write_bytes(original);must(run([base,'fsck',repo],repo,env))
   outcomes[lane]={'accepted':accepted,'state':snap(repo)}
  assert outcomes['base']==outcomes['candidate'],(op,'unselected payload policy changed')
  mark(f'{op}-unselected-payload',equivalent=True,accepted=outcomes['base']['accepted'])

 for fault in ("--fail=before-pack","--pack-fail=pack-visible","--fail=after-pack","--fail=after-stage"):
  outcomes={}
  for lane,cli in [('base',base),('candidate',candidate)]:
   d=w/f'recovery-{fault}-{lane}';d.mkdir();repo=d/'repo';shutil.copytree(src,repo)
   cmd=command(repo,d,cli,'bulk-add');q=run([*cmd,fault],repo,env);assert q.returncode!=0,(fault,lane,q.stdout,q.stderr)
   recovered=run([cli,'resume-add',repo,d/'intent'],repo,env);must(recovered);must(run([base,'fsck',repo],repo,env))
   after=snap(repo);i_after=snap(d/'intent');must(run([cli,'resume-add',repo,d/'intent'],repo,env));assert snap(repo)==after and snap(d/'intent')==i_after,(fault,lane)
   outcomes[lane]=after
  assert outcomes['base']==outcomes['candidate'],(fault,'recovered repo differs')
  mark(f'bulk-recovery-{fault}',equivalent=True,reaffirmed=True)
 # Before-pack pause allows an actual selected file mutation; both lanes must
 # refuse publication, preserving the committed repo and requiring exact input.
 for lane,cli in [('base',base),('candidate',candidate)]:
  d=w/f'selected-mutation-{lane}';d.mkdir();repo=d/'repo';shutil.copytree(src,repo);cmd=command(repo,d,cli,'bulk-add');before=snap(repo)
  proc=subprocess.Popen(list(map(str,[*cmd,'--pause=before-pack'])),cwd=repo,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
  try:
   line=proc.stdout.readline();assert b'PAUSED before-pack' in line,(lane,line,proc.poll())
   path=repo/paths[127];path.write_bytes(b'changed selected bytes during held ADD')
   out,err=proc.communicate(b'\n',timeout=30);assert proc.returncode!=0,(lane,out,err)
   after=snap(repo);assert {k for k in before.keys()|after.keys() if before.get(k)!=after.get(k)}=={paths[127]},(lane,'unexpected repo mutation')
   mark(f'bulk-selected-mutation-{lane}',refused=True,only_selected_file_changed=True)
  finally:
   if proc.poll() is None:proc.kill();proc.wait()

assert len(rows)==38
print('PASS',len(rows),'actual dense framing, mutation and untouched-payload cases')
