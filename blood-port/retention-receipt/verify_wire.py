"""Independent exact raw-pack receipt reconstruction oracle for synthetic fixtures."""
import hashlib, struct
sha=lambda b:hashlib.sha256(b).digest()
def onepin(repo,bundle):
 return repo/'.pebble'/('retention-pin-'+sha(bundle.read_bytes()).hex())
def pins(repo):return list((repo/'.pebble').glob('retention-pin-*'))
def snap(repo):
 # Existing metadata contents + inodes (except pin and owned temp leftovers).
 out={}
 for f in (repo/'.pebble').rglob('*'):
  if f.is_file() and not f.name.startswith(('retention-pin-','.pebble-tmp-')):
   out[str(f.relative_to(repo))]=(f.stat().st_ino,sha(f.read_bytes()))
 return out
def reconstruct(repo,intent):
 orig=(intent/'intent.bin').read_bytes();pin=onepin(repo,intent/'intent.bin').read_bytes();receipt=(intent/'completion.receipt').read_bytes()
 assert sha(orig[:-32])==orig[-32:] and sha(pin[:-32])==pin[-32:] and sha(receipt[:-32])==receipt[-32:]
 assert pin[:12]==b'PBRETPIN'+struct.pack('>I',1) and receipt[:12]==b'PBRETRCP'+struct.pack('>I',1)
 binding=orig[8:40]
 assert pin[12:44]==receipt[12:44]==binding
 origlen=struct.pack('>Q',len(orig))
 assert pin[44:52]==receipt[44:52]==origlen
 assert pin[52:84]==receipt[52:84]==sha(orig) and pin[84:116]==orig[-32:]
 assert receipt[84:116]==sha(pin)
 side_len,batch_len=struct.unpack_from('>QQ',orig,40)
 side=orig[56:56+side_len];batch=orig[56+side_len:-32]
 assert receipt[116:124]==struct.pack('>Q',side_len) and receipt[124:-32]==side
 fields=dict(x.split(b'\t',1) for x in side.splitlines()[1:] if b'\t' in x)
 assert pin[116:148]==sha(side) and pin[148:180]==sha(bytes.fromhex(fields[b'index-wire'].decode())) and pin[180:212]==sha(batch)
 assert pin[212:213]==b'\x04' and pin[213:245]==bytes.fromhex(fields[b'tree'].decode().split(':')[-1])
 recipe_len=struct.unpack_from('>Q',pin,245)[0];recipe=pin[253:-32]
 assert recipe_len==len(recipe) and recipe[:12]==batch[:12]
 c=struct.unpack_from('>I',batch,8)[0];assert recipe_len==12+c*41
 records={}
 for pack in (repo/'.pebble').glob('*.pack'):
  raw=pack.read_bytes();assert sha(raw[:-32])==raw[-32:]
  n=struct.unpack_from('>I',raw,8)[0];pos=12
  for _ in range(n):
   address=raw[pos:pos+33];codec=raw[pos+33];length,stored=struct.unpack_from('>QQ',raw,pos+34);pos+=50
   assert codec==0 and length==stored;wire=raw[pos:pos+length];pos+=length
   assert address==wire[4:5]+sha(wire);records[address]=wire
  assert pos==len(raw)-32
 new=bytearray(recipe[:12]);pos=12;previous=b''
 for _ in range(c):
  h=recipe[pos:pos+41];pos+=41;address=h[:33];size=struct.unpack_from('>Q',h,33)[0]
  assert address>previous and len(records[address])==size;previous=address
  new+=h+records[address]
 assert pos==len(recipe) and bytes(new)==batch
 rebuilt=orig[:56]+side+new
 assert rebuilt+sha(rebuilt)==orig
 return len(pin),len(receipt),c
