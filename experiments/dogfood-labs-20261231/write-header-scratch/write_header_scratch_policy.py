"""Actual isolated ADD/COMMIT framing/refusal tests in disposable copies."""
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
 return [cli,'add',repo,intent(d,'intent'),'--file','src/main.py'] if op=='add' else [cli,'commit',repo,intent(d,'intent'),*fixture.identity(1,'edit 1')]
def oldpack(repo):
 return max((repo/'.pebble').glob('pack-*.pack'),key=lambda x:x.stat().st_size)
def alter(repo,kind):
 p=oldpack(repo);b=bytearray(p.read_bytes());assert b[:8]==b'PBPACK\0\1' and struct.unpack_from('>I',b,8)[0]>=3
 if kind=='kind':b[12]=0
 elif kind=='codec':b[45]=1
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
 paths=['src/main.py','src/other.py','src/third.py']
 for i,n in enumerate(paths):(src/n).write_bytes((f'initial {i}\n'*30).encode())
 must(run([base,'fast-init-branches'],src,env));must(run([base,'add',src,intent(w,'first-add'),*[v for f in paths for v in ('--file',f)]],src,env));must(run([base,'commit',src,intent(w,'first-commit'),*fixture.identity(0,'initial')],src,env));must(run([base,'fsck',src],src,env))
 (src/'src/main.py').write_bytes(b'new content\n'*25)
 staged=w/'staged';shutil.copytree(src,staged);must(run([base,'add',staged,intent(w,'edit-add'),'--file','src/main.py'],staged,env));must(run([base,'fsck',staged],staged,env))
 for op,source in [('add',src),('commit',staged)]:
  for kind in ('kind','codec','raw-size','stored-size','footer','truncated','index-checksum'):
   decisions={}
   for lane,cli in [('base',base),('candidate',candidate)]:
    d=w/f'{op}-{kind}-{lane}';d.mkdir();repo=d/'repo';shutil.copytree(source,repo);alter(repo,kind);before=snap(repo)
    q=run(command(repo,d,cli,op),repo,env);assert q.returncode!=0,(op,kind,lane,q.stdout,q.stderr)
    assert snap(repo)==before,(op,kind,lane,'unexpected mutation')
    decisions[lane]={'returncode':q.returncode,'stdout':q.stdout.decode(errors='replace'),'stderr':q.stderr.decode(errors='replace')}
    shutil.rmtree(d)
   assert decisions['base']==decisions['candidate'],(op,kind,decisions)
   mark(f'{op}-{kind}',refused=True,unchanged=True,decisions=decisions)
  for lane,cli in [('base',base),('candidate',candidate)]:
   d=w/f'{op}-mid-header-{lane}';d.mkdir();repo=d/'repo';shutil.copytree(source,repo);p=oldpack(repo);original=p.read_bytes();before=snap(repo)
   # Test-only wrapper alters header kind right after returning original pread bytes.
   q=run(command(repo,d,cli,op),repo,{**env,'LD_PRELOAD':str(interposer),'PEBBLE_PACK_MUTATE':str(p.resolve()),'PEBBLE_PACK_MUTATE_OFFSET':'12'})
   expected=bytearray(original);expected[12]^=1;assert p.read_bytes()==expected,(op,lane,'actual header intervention not triggered',q.stderr)
   assert q.returncode!=0,(op,lane,q.stdout,q.stderr)
   after=snap(repo);assert {k for k in before.keys()|after.keys() if before.get(k)!=after.get(k)}=={p.relative_to(repo).as_posix()},(op,lane,'unexpected mutation')
   p.write_bytes(original);must(run([base,'fsck',repo],repo,env))
   mark(f'{op}-mid-header-{lane}',refused=True,actual_mutation=True,only_injected_pack_changed=True)
   shutil.rmtree(d)
assert len(rows)==18
print('PASS',len(rows),'actual framing corruption and mutation cases')
