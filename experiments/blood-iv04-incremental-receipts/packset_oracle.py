import hashlib,json,pathlib,random,shutil,struct,subprocess,sys,tempfile,zlib
from iv01_oracle import sha,u32,u64,frame,address,leaf,rng,seg,receipt,rebuild
P=pathlib.Path
import verify_raw_history as vh
def typed(kind,payload):
 w=b'PB2\0'+bytes([kind])+u64(len(payload))+payload
 return w[4:5]+sha(w),w
def encode_pack(entries):
 rs=[]
 for id,w,codec in sorted(entries):
  stored=w if codec==0 else zlib.compress(w)
  rs.append(id+bytes([codec])+u64(len(w))+u64(len(stored))+stored)
 body=b'PBPACK\0\1'+u32(len(rs))+b''.join(rs)
 return body+sha(body)
def add_pack(d,entries):
 w=encode_pack(entries);p=d/f'pack-{w[-32:].hex()}.pack';p.write_bytes(w);return p
def parse_packs(d):
 copies=[];objs={};descs=[];first={};seg_leaves=[]
 physical=inflated=0
 for f in sorted(d.glob('pack-*.pack')):
  data=f.read_bytes();physical+=len(data);assert sha(data[:-32])==data[-32:]==bytes.fromhex(f.stem[5:]);n=int.from_bytes(data[8:12],'big');off=12
  local=[];rs=[];last=b''
  for i in range(n):
   id=data[off:off+33];codec=data[off+33];raw,stored=struct.unpack_from('>QQ',data,off+34);off+=50;bs=data[off:off+stored]
   if codec:
    de=zlib.decompressobj();w=de.decompress(bs)+de.flush();assert de.eof and not de.unused_data and not de.unconsumed_tail
   else:w=bs
   assert len(w)==raw and id==w[4:5]+sha(w) and id>last;last=id;inflated+=raw
   assert id not in objs or objs[id]==w;objs[id]=w
   r=rng(id,off,stored,raw,codec,sha(bs));ra=address(r);rs.append(leaf(5,id,1,7,ra[1:]))
   local.append((id,ra,off,stored,raw,codec));off+=stored
  assert off==len(data)-32
  rt,_=rebuild(rs);s=seg(sha(data),len(data),n,rt);sa=address(s);descs.append(s);seg_leaves.append(leaf(2,sha(data),1,1,sa[1:]))
  for id,ra,off,stored,raw,codec in local:
   copies.append((id,sa,ra));first.setdefault(id,(sa,ra,off,stored,raw,codec))
 return objs,first,copies,descs,seg_leaves,physical,inflated
def graph(objs,policy):
 parsed={};active=set();reconstructed=0
 def visit(id):
  nonlocal reconstructed
  if id in parsed:return parsed[id]
  assert id not in active and id in objs;active.add(id);w=objs[id];assert w[:4]==b'PB2\0' and int.from_bytes(w[5:13],'big')==len(w)-13
  r=vh.Reader(w[13:]);k=id[0];deps=[];data=None
  if k==1:data=r.take(len(w)-13);assert data
  elif k==2:
   data=[]
   for _ in range(r.n32()):
    c=r.link(1);length=r.n64();p,_=visit(c);assert len(p)==length;deps.append(c);data.append(p)
   assert data and len(data)<=1024
  elif k==3:
   total=r.n64();checksum=r.take(32);n=r.n32();h=hashlib.sha256();size=0;cs=[]
   for i in range(n):
    q=r.link(2);length=r.n64();page,_=visit(q);assert i+1==n or len(page)==1024;assert sum(map(len,page))==length;deps.append(q)
    for c in page:h.update(c);size+=len(c);cs.append(c)
   assert size==total and h.digest()==checksum;reconstructed+=size;data=cs
  elif k==4:
   data={}
   for _ in range(r.n32()):
    name=r.text();mode=r.take(1)[0];q=r.link(3);chunks,_=visit(q);assert name not in data and mode<=3
    if mode>=2:assert policy in ('filesystem','both') and 0<sum(map(len,chunks))<=65535 and all(b'\0' not in c for c in chunks)
    data[name]=q;deps.append(q)
  elif k==5:
   tree=r.link(4);visit(tree);deps=[tree]
   for _ in range(r.n32()):
    q=r.link(5);visit(q);deps.append(q)
   r.text();r.text();r.take(8+4+5);r.text()
   if r.pos<len(r.data):assert policy in ('staging','both') and r.take(1)==b'\1';r.text();r.text()
  elif k==6:
   r.text();q=r.take(33);visit(q);deps=[q];r.text();r.text();r.take(8+4+5);r.text()
  else:raise AssertionError(k)
  r.end();active.remove(id);parsed[id]=(data,sorted(set(deps)));return parsed[id]
 for id in sorted(objs):visit(id)
 return parsed,reconstructed
def verify_output(d,result,policy):
 objs,first,copies,descs,seg_leaves,physical,inflated=parse_packs(d);parsed,reconstructed=graph(objs,policy)
 receipts=[];object_leaves=[]
 for id,w in sorted(objs.items()):
  sa,ra,off,stored,raw,codec=first[id];r=receipt(id,sa,ra,off,stored,raw,codec,1,sha(b'PBIV03-semantic-envelope-v1\0'+w),parsed[id][1]);receipts.append(r);object_leaves.append(leaf(1,id,1,2,address(r)[1:]))
 o_root,on=rebuild(object_leaves);s_root,sn=rebuild(seg_leaves)
 lines=result.stdout.decode().splitlines();expected=f'ok {len(objs)} {len(copies)} {len(descs)} {physical} {inflated} {reconstructed} {o_root[1:].hex()} {o_root[0]} {s_root[1:].hex()} {s_root[0]}'
 assert lines[0]==expected,(lines[0],expected)
 assert [bytes.fromhex(x.split()[1]) for x in lines if x.startswith('segment ')]==descs
 assert [bytes.fromhex(x.split()[1]) for x in lines if x.startswith('receipt ')]==receipts
 assert [tuple(bytes([int(t[1])])+bytes.fromhex(t[2]) if j==0 else bytes([1 if j==1 else 7])+bytes.fromhex(t[j+2]) for j in range(3)) for t in [x.split() for x in lines if x.startswith('copy ')]]==copies
 expected_nodes=set(on.values())|set(sn.values());actual_nodes=[bytes.fromhex(x.split()[1]) for x in lines if x.startswith('node ')]
 assert len(actual_nodes)==len(expected_nodes) and set(actual_nodes)==expected_nodes
 assert len(lines)==1+len(descs)+len(receipts)+len(copies)+len(expected_nodes)
 return {'unique':len(objs),'physical_copies':len(copies),'segments':len(descs),'physical_bytes':physical,'raw_bytes':inflated,'reconstructed_bytes':reconstructed,'object_root':o_root.hex(),'segment_root':s_root.hex(),'output_sha256':sha(result.stdout).hex()}
def run(d,policy='both',digests=None):return subprocess.run([exe,'packset',d,policy,*(digests if digests is not None else [p.stem[5:] for p in sorted(d.glob('pack-*.pack'))])],capture_output=True,timeout=160)
def check(name,d,valid=True,policy='both',digests=None):
 r=run(d,policy,digests)
 if valid:assert r.returncode==0,(name,r.stderr[:1000]);v=verify_output(d,r,policy)
 else:assert r.returncode!=0 and not r.stdout,(name,r.returncode,r.stdout[:200],r.stderr);v={'rejected':r.stderr.decode().strip()}
 checks.append({'case':name,**v});return v
def txt(x):return u32(len(x))+x
def ident(extra=False):
 x=txt(b'author')+txt(b'x@y')+u64(1)+u32(0)+b'+0000'+txt(b'msg')
 return x+(b'\1'+txt(b'committer')+txt(b'c@y') if extra else b'')
def page(entries):return typed(2,u32(len(entries))+b''.join(q+u64(n) for q,n in entries))
def manifest(entries,total,checksum):return typed(3,u64(total)+checksum+u32(len(entries))+b''.join(q+u64(n) for q,n in entries))
def tree(entries):return typed(4,u32(len(entries))+b''.join(txt(n)+bytes([m])+q for n,m,q in entries))
def e(x,c=0):return (*x,c)
