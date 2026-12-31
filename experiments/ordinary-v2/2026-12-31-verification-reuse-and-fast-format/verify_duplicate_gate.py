"""Valid duplicate record and coherent corrupt duplicate copy, strict candidate vs old strict."""
import pathlib as P,sys,os,subprocess,struct,tempfile,json,hashlib,shutil
r=P.Path(__file__).resolve().parent;t=r.parent/'pebble-toolchain-dec30';sys.path.insert(0,str(t/'add-audit'));import fixture
src=t/'add-audit/result-long1-reader-verified';source=src/'source';seed=src/'seed.bin';base=r.parent/'pebble-add-next-dec30/actual-full-bundle'/'pebble-native-add';candidate=r/'verify-actual-full-bundle/pebble-native-add';out=r/'verify-duplicate-results.json';assert not out.exists()
def sha(b):return hashlib.sha256(b).digest()
def u32(x):return struct.pack('>I',x)
def u64(x):return struct.pack('>Q',x)
def snapshot(repo):return {x.relative_to(repo).as_posix():fixture.digest(x) for x in repo.rglob('*') if x.is_file() and not x.name.endswith('.guard')}
def dup(repo,corrupt):
 meta=repo/'.pebble';packs=list(meta.glob('pack-*.pack'));header=wire=None
 for p in packs:
  raw=p.read_bytes();n=struct.unpack_from('>I',raw,8)[0];off=12
  if n<2:continue
  for i in range(n):
   h=raw[off:off+50];fmt,l=struct.unpack_from('>QQ',h,34);w=raw[off+50:off+50+l];off+=50+l
   if h[0]==1 and h[33]==0 and len(w)>13:
    header=h;wire=w;break
  if header:break
 assert header and wire
 if corrupt:
  x=bytearray(wire);x[-1]^=1;wire=bytes(x)
 body=b'PBPACK\0\1'+u32(1)+header+wire;name=sha(body);dest=meta/f'pack-{name.hex()}.pack';assert not dest.exists();dest.write_bytes(body+name)
 index=b'PBINDX\0\1'+u32(1)+name+header+u64(62);(meta/f'pack-{name.hex()}.idx').write_bytes(index+sha(index))
 names=sorted(bytes.fromhex(p.name[5:-5]) for p in meta.glob('pack-*.pack'));cat=b'PBCATL\0\1'+u32(len(names))+b''.join(names);(meta/'pack-catalog').write_bytes(cat+sha(cat))
rows=[]
with tempfile.TemporaryDirectory(prefix='pebble-strict-duplicate-') as td:
 w=P.Path(td);env=fixture.environment(w/'home',w/'tmp')
 for corrupt in (False,True):
  codes=[]
  for label,cmd in [('control',base),('candidate',candidate)]:
   where=w/(label+str(corrupt));where.mkdir();repo=where/'repo';shutil.copytree(source,repo);fixture.change(repo,20,seed.stat().st_size);dup(repo,corrupt)
   before=snapshot(repo);i=where/'intent';i.mkdir(mode=0o700);q=subprocess.run([cmd,'add',repo,i,'--file','assets/scene.bin','--file','src/file000.py'],cwd=repo,env=env,capture_output=True,timeout=120);codes.append(q.returncode)
   if corrupt or q.returncode!=0:assert q.returncode!=0 and snapshot(repo)==before and not list(i.iterdir()),(label,corrupt,q.stdout,q.stderr)
   rows.append({'lane':label,'corrupt_duplicate':corrupt,'rc':q.returncode,'refused_before_intent':q.returncode!=0})
  assert codes[0]==codes[1],(corrupt,codes)
out.write_text(json.dumps({'rows':rows},indent=2)+'\n');print(rows)
