import hashlib,struct,pathlib as P
sha=lambda x:hashlib.sha256(x).digest();u32=lambda x:struct.pack('>I',x);u64=lambda x:struct.pack('>Q',x);B=65536
def pathwire(p):b=p.encode();return u32(len(b))+b
def enroll(xs):return b'PBMEN1\0\0'+u32(len(xs))+b''.join(pathwire(p)+u64(len(b))+b for p,b in sorted(xs.items()))
def patch(rows):return b'PBMUP1\0\0'+u32(len(rows))+b''.join(pathwire(p)+u64(o)+u64(len(b))+b for p,o,b in rows)
def tree(b,i=0):
 n=(len(b)+B-1)//B
 if not n:return sha(b'PBEXT1-empty\0'),{}
 if n==1:
  w=b'PBEXT1-leaf\0'+u64(i)+u64(len(b))+b;h=sha(w);return h,{h:w}
 k=n//2;l,lm=tree(b[:k*B],i);r,rm=tree(b[k*B:],i+k);w=b'PBEXT1-branch\0'+u64(i)+u64(n)+l+r;h=sha(w);return h,{**lm,**rm,h:w}
def base_pack(xs):
 # Independent compact guide oracle: ordered asset leaf digests with
 # canonical first-occurrence raw payload offset; branch wire is derived.
 parts=[b'PBMRAW1\0'];offset=8;loc={};body=[u32(len(xs))]
 for p,b in sorted(xs.items()):
  body.extend([pathwire(p),u64(len(b))])
  for i in range((len(b)+B-1)//B):
   data=b[i*B:(i+1)*B];w=b'PBEXT1-leaf\0'+u64(i)+u64(len(data))+data;h=sha(w)
   if h in loc:
    o,n,v=loc[h];assert v==w and n==len(data)
   else:o=offset;loc[h]=(o,len(data),w);parts.append(data);offset+=len(data)
   body.extend([h,u32(o)])
  _,nodes=tree(b)
  for h,w in nodes.items():
   if h in loc:assert loc[h][2]==w
   else:assert w.startswith(b'PBEXT1-branch\0');loc[h]=(0,0,w)
 raw=b''.join(parts);ix=b'PBMSGD1\0'+sha(raw)+u64(len(raw))+b''.join(body)
 return raw,ix,loc
def decode_request(q):
 assert q[:8]==b'PBMUP1\0\0' and len(q)<=4194304
 n=struct.unpack_from('>I',q,8)[0];assert 0<n<=128
 pos=12;out={};previous=''
 for _ in range(n):
  pn=struct.unpack_from('>I',q,pos)[0];pos+=4;assert 0<pn<=240
  path=q[pos:pos+pn].decode();pos+=pn
  assert previous<path and all(v and not v.startswith('.') and not v.endswith('.') for v in path.split('/'));previous=path
  off,size=struct.unpack_from('>QQ',q,pos);pos+=16;assert 0<size<=B*8 and off+size<=134217728
  assert pos+size<=len(q);out[path]=(off,q[pos:pos+size]);pos+=size
 assert pos==len(q);return out
# Independent deterministic segment oracle: expected physical bytes generated
# from historical logical snapshots and previous canonical node addresses.
STATES={}
Z=bytes(32)
def map_wire(xs):
 return b'PBMTREE1'+u32(len(xs))+b''.join(pathwire(p)+u64(len(b))+tree(b)[0] for p,b in sorted(xs.items()))
def seg_wire(m,req,records):
 header=b'PBMSEG1\0'+struct.pack('>III',len(records),len(m),len(req))
 directory=header+b''.join(h+struct.pack('>II',kind,len(w)) for h,(kind,w) in sorted(records.items()))
 return directory+m+req+b''.join(w for h,(kind,w) in sorted(records.items())),sha(directory)
def oracle(xs,id,prev,req):
 nodes={};m=map_wire(xs);mh=sha(m)
 if prev==Z:raw,ix,loc=base_pack(xs);prior={};segs=[];new={};seg=b'';idx=Z;ordinal=0
 else:
  old=STATES[prev];raw,ix,loc=old['base'];prior=old['records'];segs=old['segments'];ordinal=old['ordinal']+1
  new={}
  for p,b in sorted(xs.items()):
   _,nn=tree(b)
   for h,w in nn.items():
    if h in loc or h in prior or h in new:continue
    if w.startswith(b'PBEXT1-leaf\0'):
     i,n=struct.unpack_from('>QQ',w,12)
     ob=old['xs'][p][i*B:i*B+n];base=sha(b'PBEXT1-leaf\0'+u64(i)+u64(len(ob))+ob)
     assert base in loc or base in prior
     d=0 if base in loc or prior[base][0]==1 else struct.unpack_from('>Q',prior[base][1],88)[0]
     delta=b'PBMDEL1\0'+base+sha(req)+u64(i)+u64(len(b))+u64(d+1)+pathwire(p)
     new[h]=(2,delta) if d<4 and len(delta)<len(w) else (1,w)
    else:new[h]=(1,w)
  seg,idx=seg_wire(m,req,new)
 for p,b in sorted(xs.items()):nodes.update(tree(b)[1])
 g=b'PBMGEN5\0'+id+prev+mh+sha(req)+sha(raw)+sha(ix)+u64(len(raw))+(sha(seg) if seg else Z)+idx+u64(len(seg))
 token=sha(g)
 state={'xs':dict(xs),'base':(raw,ix,loc),'records':{**prior,**new},'segments':segs+([(sha(seg),seg)] if seg else []),'ordinal':ordinal,'g':g,'map':m,'req':req}
 if token in STATES:assert STATES[token]['g']==g and STATES[token]['segments']==state['segments']
 STATES[token]=state;return token,mh,nodes,m,g
def parse_segment(w):
 assert w[:8]==b'PBMSEG1\0' and len(w)>=20
 count,ml,rl=struct.unpack_from('>III',w,8);assert count<=8192 and ml>=12 and rl>=12
 end=20+40*count;assert end+ml+rl<=len(w)
 m=w[end:end+ml];q=w[end+ml:end+ml+rl];pos=end+ml+rl;records={};last=None
 for j in range(count):
  off=20+40*j;h=w[off:off+32];kind,n=struct.unpack_from('>II',w,off+32)
  assert (last is None or last<h) and ((kind==1 and 28<=n<=B+28) or (kind==2 and 101<=n<=340)) and pos+n<=len(w)
  records[h]=(kind,w[pos:pos+n],pos,n);pos+=n;last=h
 assert pos==len(w);return sha(w[:end]),m,q,records
def physical_catalog(d,t,strict=True):
 chain=[];seen=set()
 while t!=Z:
  assert len(chain)<128 and t not in seen;seen.add(t);g=(d/('gen-'+t.hex())).read_bytes()
  assert len(g)==280 and g[:8]==b'PBMGEN5\0' and sha(g)==t
  chain.append((t,g));t=g[40:72]
 out={};segments=[]
 for ord,(t,g) in enumerate(reversed(chain)):
  h,idx,n=g[208:240],g[240:272],struct.unpack_from('>Q',g,272)[0]
  if ord==0:assert h==idx==Z and n==0;continue
  f=d/('segment-'+h.hex());w=f.read_bytes();assert len(w)==n and (not strict or sha(w)==h)
  ix,m,q,records=parse_segment(w);assert ix==idx and (not strict or sha(m)==g[72:104] and sha(q)==g[104:136])
  for k,(kind,wire,off,len_) in records.items():
   assert k not in out;out[k]=(kind,wire,q,ord,f,off,len_)
  segments.append((f,w,m,q,records))
 return out,segments
def resolve_node(d,raw,loc,k,t=None,budget=4,visited=frozenset(),catalog=None,maxord=128):
 if catalog is None:catalog=physical_catalog(d,t or (d/'HEAD').read_bytes())[0]
 assert k not in visited
 if k in loc:
  o,n,w=loc[k];assert sha(w)==k and (n==0 or raw[o:o+n]==w[28:]);return w,0
 kind,w,q,ord,f,off,len_=catalog[k];assert ord<=maxord
 if kind==1:assert sha(w)==k;return w,0
 assert kind==2 and w.startswith(b'PBMDEL1\0') and budget>0 and 100<=len(w)<=340
 base=w[8:40];rq=w[40:72];i,total,depth,pn=struct.unpack_from('>QQQI',w,72)
 assert 0<depth<=budget and 0<total<=134217728 and i<(total+B-1)//B and 0<pn<=240 and len(w)==100+pn
 path=w[100:].decode();assert base!=k and sha(q)==rq
 off,data=decode_request(q)[path];start=i*B;end=min(start+B,total)
 assert off<total and off+len(data)<=total and off+len(data)>start and off<end
 old,prior=resolve_node(d,raw,loc,base,t,budget-1,visited|{k},catalog,ord-1);assert prior+1==depth
 assert old[:12]==b'PBEXT1-leaf\0' and struct.unpack_from('>QQ',old,12)==(i,end-start) and len(old)==28+end-start
 a,z=max(start,off),min(end,off+len(data));data_new=old[28:28+a-start]+data[a-off:z-off]+old[28+z-start:]
 canonical=b'PBEXT1-leaf\0'+u64(i)+u64(len(data_new))+data_new;assert sha(canonical)==k
 return canonical,depth
def check_physical(d,xs,id,prev,req,t):
 want,h,nodes,m,g=oracle(xs,id,prev,req);assert t==want
 st=STATES[t];raw,ix,loc=st['base']
 assert (d/('gen-'+t.hex())).read_bytes()==g
 if prev==Z:assert (d/('map-'+h.hex())).read_bytes()==m
 assert (d/('base-pack-'+sha(raw).hex())).read_bytes()==raw and (d/('base-index-'+sha(ix).hex())).read_bytes()==ix
 for sh,seg in st['segments']:assert (d/('segment-'+sh.hex())).read_bytes()==seg
 cat,_=physical_catalog(d,t)
 assert set(cat)==set(st['records'])
 for k,v in nodes.items():assert resolve_node(d,raw,loc,k,t,catalog=cat)[0]==v
 # No loose fallbacks in candidate-created repositories.
 assert not list(d.glob('node-*')) and not list(d.glob('request-*'))
 return h
def mutate_record(d,t,k,fn):
 cat,_=physical_catalog(d,t);kind,w,q,ord,f,offset,n=cat[k]
 v=bytearray(w);fn(v)
 data=bytearray(f.read_bytes());data[offset:offset+n]=v;f.write_bytes(data)
def forge_latest(d,t,mut_records=None,mut_req=None,mut_map=None,mut_index=None):
 # Construct internally rehashed adversarial latest generation, so parser
 # and semantic verification are exercised rather than mere digest mismatch.
 g=(d/('gen-'+t.hex())).read_bytes();f=d/('segment-'+g[208:240].hex())
 ix,m,q,records=parse_segment(f.read_bytes());records={h:(k,w) for h,(k,w,off,n) in records.items()}
 if mut_records:mut_records(records)
 if mut_req:q=mut_req(q)
 if mut_map:m=mut_map(m)
 w,idx=seg_wire(m,q,records)
 if mut_index:
  w=bytearray(w);mut_index(w);w=bytes(w);count=struct.unpack_from('>I',w,8)[0];idx=sha(w[:20+count*40])
 z=g[:72]+sha(m)+sha(q)+g[136:208]+sha(w)+idx+u64(len(w));u=sha(z)
 (d/('segment-'+sha(w).hex())).write_bytes(w);(d/('gen-'+u.hex())).write_bytes(z);(d/'HEAD').write_bytes(u)
 return u
