"""Independent compact envelope and raw physical recipe oracle (synthetic only)."""
import hashlib,struct
sha=lambda x:hashlib.sha256(x).digest()
def meta_snap(repo):
 return {str(x.relative_to(repo)):(x.stat().st_ino,sha(x.read_bytes())) for x in (repo/'.pebble').rglob('*') if x.is_file() and not x.name.startswith('.pebble-tmp-')}
def pack_objects(repo):
 objects={}
 for p in (repo/'.pebble').glob('*.pack'):
  b=p.read_bytes();assert b[:8]==b'PBPACK\0\1' and sha(b[:-32])==b[-32:] and p.stem=='pack-'+b[-32:].hex()
  n=struct.unpack_from('>I',b,8)[0];off=12;idx=[]
  for _ in range(n):
   h=b[off:off+50];address=h[:33];codec=h[33];size,stored=struct.unpack_from('>QQ',h,34);off+=50
   assert codec==0 and size==stored and off+size<=len(b)-32;idx.append(h+struct.pack('>Q',off))
   wire=b[off:off+size];off+=size
   assert wire[:4]==b'PB2\0' and address==wire[4:5]+sha(wire) and int.from_bytes(wire[5:13],'big')==len(wire)-13
   assert address not in objects or objects[address]==wire;objects[address]=wire
  assert off==len(b)-32
  index=b'PBINDX\0\1'+struct.pack('>I',n)+b[-32:]+b''.join(idx)
  assert p.with_suffix('.idx').read_bytes()==index+sha(index)
 names=sorted(bytes.fromhex(p.stem[5:]) for p in (repo/'.pebble').glob('*.pack'))
 cat=b'PBCATL\0\1'+struct.pack('>I',len(names))+b''.join(names)
 assert (repo/'.pebble/pack-catalog').read_bytes()==cat+sha(cat)
 return objects
def reconstruct(repo,intent,expected_digest,expected_len,source=None,objects=None):
 compact=(intent/'intent.bin').read_bytes();rc=(intent/'completion.receipt').read_bytes()
 assert len(compact)==244 and compact[:12]==b'PBCMADD\0'+struct.pack('>I',1) and sha(compact[:-32])==compact[-32:]
 binding=compact[12:44];fullid=struct.unpack_from('>QQ',compact,44);dirid=struct.unpack_from('>QQ',compact,60)
 if source is not None:assert fullid==source
 assert dirid==(intent.stat().st_dev,intent.stat().st_ino)
 assert struct.unpack_from('>Q',compact,76)[0]==expected_len and compact[84:116]==expected_digest
 pin=(repo/'.pebble'/('retention-pin-'+expected_digest.hex())).read_bytes()
 assert compact[116:148]==sha(pin) and compact[148:180]==sha(rc)
 assert pin[:12]==b'PBRETPIN'+struct.pack('>I',1) and rc[:12]==b'PBRETRCP'+struct.pack('>I',1)
 assert sha(pin[:-32])==pin[-32:] and sha(rc[:-32])==rc[-32:]
 assert pin[12:44]==rc[12:44]==binding and pin[44:52]==rc[44:52]==struct.pack('>Q',expected_len)
 assert pin[52:84]==rc[52:84]==expected_digest and rc[84:116]==sha(pin)
 side=rc[124:-32];assert len(side)==struct.unpack_from('>Q',rc,116)[0] and sha(side)==compact[180:212]==pin[116:148]
 recipe=pin[253:-32];n=struct.unpack_from('>I',recipe,8)[0]
 assert recipe[:8]==b'PBBATCH\0' and len(recipe)==12+n*41==struct.unpack_from('>Q',pin,245)[0]
 objects=pack_objects(repo) if objects is None else objects
 batch=bytearray(recipe[:12]);prev=b''
 for j in range(n):
  h=recipe[12+41*j:12+41*(j+1)];address=h[:33];size=struct.unpack_from('>Q',h,33)[0]
  assert address>prev and len(objects[address])==size;prev=address
  batch+=h+objects[address]
 assert sha(batch)==pin[180:212]
 body=b'PBADD\0\0\1'+binding+struct.pack('>QQ',len(side),len(batch))+side+batch
 assert sha(body)==pin[84:116]
 full=body+sha(body);assert sha(full)==expected_digest and len(full)==expected_len
 return full
