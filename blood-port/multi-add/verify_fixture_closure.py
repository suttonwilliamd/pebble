#!/usr/bin/env python3
"""Independent bounded raw-pack audit for exact synthetic regular-file stage/commit fixture.
Not a general fsck: supports no compressed packs, symlinks, merge parents, unreachable
history, or arbitrary repositories. Run only on generated disposable test data.
"""
import argparse, hashlib, pathlib, struct
sha=lambda data:hashlib.sha256(data).digest()
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--repo',type=pathlib.Path,required=True)
p.add_argument('--expected',type=pathlib.Path,required=True,help='disposable original fixture leaves (no later working edits)')
p.add_argument('--mode',choices=['staged','commit'],required=True)
a=p.parse_args();meta=a.repo/'.pebble'
assert not list((meta/'objects').iterdir())
objs={};names=[]
for pack in sorted(meta.glob('pack-*.pack')):
 raw=pack.read_bytes()
 assert len(raw)<=64*1024*1024 and raw[:8]==b'PBPACK\0\1' and sha(raw[:-32])==raw[-32:]
 digest=raw[-32:];assert pack.name==f'pack-{digest.hex()}.pack';names.append(digest)
 n=struct.unpack_from('>I',raw,8)[0];assert 0<n<=4096
 offset=12;index_records=[];prior=b''
 for i in range(n):
  header=raw[offset:offset+50];address=header[:33];codec=header[33];size,stored=struct.unpack_from('>QQ',header,34);offset+=50
  assert address>prior and codec==0 and stored==size and offset+size<=len(raw)-32
  wire=raw[offset:offset+size]
  assert wire[:4]==b'PB2\0' and wire[4:5]+sha(wire)==address and int.from_bytes(wire[5:13],'big')==len(wire)-13
  assert address not in objs;objs[address]=wire[13:];prior=address
  index_records.append(header+struct.pack('>Q',offset));offset+=size
 assert offset==len(raw)-32
 idx=b'PBINDX\0\1'+struct.pack('>I',n)+digest+b''.join(index_records)
 assert pack.with_suffix('.idx').read_bytes()==idx+sha(idx)
cat=b'PBCATL\0\1'+struct.pack('>I',len(names))+b''.join(sorted(names))
assert (meta/'pack-catalog').read_bytes()==cat+sha(cat)
seen=set()
def body(address,kind):
 assert address[0]==kind and address in objs;seen.add(address);return objs[address]
def links(data,kind):
 n=struct.unpack_from('>I',data,0)[0];assert len(data)==4+41*n
 for i in range(n):
  pos=4+41*i;address=data[pos:pos+33];size=struct.unpack_from('>Q',data,pos+33)[0]
  assert address[0]==kind and size>0
  yield address,size
def manifest(address):
 data=body(address,3);total=struct.unpack_from('>Q',data,0)[0];digest=data[8:40];output=bytearray()
 for page,size in links(data[40:],2):
  start=len(output)
  for chunk,chunklen in links(body(page,2),1):
   raw=body(chunk,1);assert len(raw)==chunklen;output+=raw
  assert len(output)-start==size
 assert len(output)==total and sha(output)==digest
 return bytes(output)
if a.mode=='commit':
 refs=list((meta/'refs').glob('*.ref'));assert len(refs)==1
 ref=refs[0].read_bytes();n=struct.unpack_from('>I',ref)[0]
 name=ref[4:4+n];address=ref[4+n:];assert len(address)==33 and (meta/'HEAD').read_bytes()==b'ref: '+name+b'\n'
 assert refs[0].name==sha(name).hex()+'.ref'
 data=body(address,5);tree=data[:33];assert struct.unpack_from('>I',data,33)[0]==0
 assert (meta/'index').read_bytes()==b'pebble-index 1\nempty\n'
else:
 index=(meta/'index').read_bytes();assert index.startswith(b'pebble-index 1\n') and sha(index[:-32])==index[-32:]
 payload=index[len(b'pebble-index 1\n'):-32];n=struct.unpack_from('>I',payload,0)[0]
 assert len(payload)==4+n+99 and payload[4+n:4+n+33]==bytes(33) and payload[-33:]==bytes(33)
 tree=payload[4+n+33:4+n+66]
data=body(tree,4);n=struct.unpack_from('>I',data,0)[0];off=4;files=[]
for i in range(n):
 length=struct.unpack_from('>I',data,off)[0];off+=4
 path=data[off:off+length].decode();off+=length
 mode=data[off];off+=1;address=data[off:off+33];off+=33
 assert mode==0 and path not in files and pathlib.PurePosixPath(path).is_relative_to('.') and '..' not in pathlib.PurePosixPath(path).parts
 assert manifest(address)==(a.expected/path).read_bytes();files.append(path)
assert off==len(data) and files==sorted(files) and len(files)==66
assert seen==set(objs),('unreachable or unverified objects',len(set(objs)-seen))
print(f'PASS independent {a.mode} closure: {len(objs)} typed envelopes, {len(files)} complete file images, all exact physical index/catalog and raw checksums')
