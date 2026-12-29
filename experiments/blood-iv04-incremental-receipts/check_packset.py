#!/usr/bin/env python3
"""Independent exact receipts, closure, and physical copy inventory against fixture packs."""
import hashlib,json,pathlib,random,shutil,struct,subprocess,sys,tempfile,zlib
from iv01_oracle import sha,u32,u64,frame,address,leaf,rng,seg,receipt,rebuild
P=pathlib.Path
exe=P(sys.argv[1]).resolve();bench=P(sys.argv[2]).resolve();out=P(sys.argv[3])
sys.path.insert(0,sys.argv[4])
import verify_raw_history as vh
checks=[]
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
with tempfile.TemporaryDirectory(prefix='iv03b-') as td:
 td=P(td)
 def fresh(label):
  d=td/label;d.mkdir();return d
 a=typed(1,b'a');b=typed(1,b'xyz'*100);p=page([(a[0],1),(b[0],300),(a[0],1)]);m=manifest([(p[0],302)],302,sha(b'a'+b'xyz'*100+b'a'));t=tree([(b'file',0,m[0])]);c=typed(5,t[0]+u32(0)+ident(True));tag=typed(6,txt(b'release')+c[0]+ident())
 d=fresh('all');add_pack(d,[e(a),e(p),e(t),e(tag)]);add_pack(d,[e(a,1),e(b,1),e(m),e(c)]);v=check('all-six-types-cross-segment-with-duplicate',d);assert v['physical_copies']==8 and v['unique']==7
 check('missing-declared-pack',d,False,digests=[x.stem[5:] for x in sorted(d.glob('*.pack'))][:-1])
 check('reordered-declared-pack',d,False,digests=[x.stem[5:] for x in reversed(sorted(d.glob('*.pack')))])
 check('wrong-capability',d,False,policy='bare')
 (d/'foreign').write_bytes(b'x');check('foreign-namespace',d,False);(d/'foreign').unlink()
 # Corrupt redundant copy, but recompute enclosing checksum and update file name.
 bad=fresh('duplicate-corrupt');add_pack(bad,[e(a),e(p),e(t),e(tag)]);badraw=a[1][:-1]+b'z';add_pack(bad,[(a[0],badraw,1),e(b),e(m),e(c)]);check('corrupt-redundant-copy',bad,False)
 for label,items in [('missing-child',[e(p)]),('unreachable-bad-page',[e(a),e(page([(a[0],2)]))]),('manifest-wrong-checksum',[e(a),e(b),e(p),e(manifest([(p[0],302)],302,bytes(32)))]),('manifest-wrong-page-length',[e(a),e(b),e(p),e(manifest([(p[0],303)],303,sha(b'x')))]),('manifest-nonfinal-page-partition',[e(a),e(b),e(p),e(manifest([(p[0],302),(p[0],302)],604,sha((b'a'+b'xyz'*100+b'a')*2)))]),('missing-tag-target',[e(tag)]),('missing-commit-tree',[e(c)])]:
  q=fresh(label);add_pack(q,items);check(label,q,False)
 q=fresh('symlink');src=next(d.glob('*.pack'));(q/src.name).symlink_to(src);check('symlink-pack',q,False)
 q=fresh('hardlink');(q/src.name).hardlink_to(src);check('hardlinked-pack',q,False);(q/src.name).unlink()
 q=fresh('links');mt=manifest([(p[0],302)],302,sha(b'a'+b'xyz'*100+b'a'));lt=tree([(b'link',2,mt[0])]);add_pack(q,[e(a),e(b),e(p),e(mt),e(lt)]);check('valid-link',q,policy='filesystem');check('link-capability-refused',q,False,policy='bare')
 z=typed(1,b'x\0y');zp=page([(z[0],3)]);zm=manifest([(zp[0],3)],3,sha(b'x\0y'));zt=tree([(b'link',2,zm[0])]);q=fresh('nul');add_pack(q,[e(z),e(zp),e(zm),e(zt)]);check('nul-link-target',q,False,policy='filesystem')
 # Randomized pack order, cross-pack semantic dependencies, repeated raw
 # chunk identities, alternate compression for copies, and deterministic roots.
 gen=random.Random(991073)
 for case in range(20):
  q=fresh(f'random-{case}');chunks=[typed(1,gen.randbytes(gen.randrange(1,150))) for _ in range(5)]
  order=[gen.choice(chunks) for _ in range(13)]
  lengths=[len(x[1])-13 for x in order];payload=b''.join(x[1][13:] for x in order)
  pg=page([(x[0],l) for x,l in zip(order,lengths)]);mf=manifest([(pg[0],len(payload))],len(payload),sha(payload));tr=tree([(b'f',0,mf[0])]);co=typed(5,tr[0]+u32(0)+ident())
  parts=[[],[],[]];ls=chunks+[pg,mf,tr,co];gen.shuffle(ls)
  for j,x in enumerate(ls):parts[j%3].append(e(x,gen.randrange(2)))
  for j in range(3):
   candidates=[x for x in chunks if x[0] not in {y[0] for y in parts[j]}]
   if candidates:parts[j].append(e(gen.choice(candidates),gen.randrange(2)))
   add_pack(q,parts[j])
  actual=check(f'randomized-{case}',q,policy='bare');assert actual['physical_copies']>actual['unique']
 for variant in ['large','default']:
  orig=bench/f'blood-{variant}-1/repo';q=fresh(variant)
  for f in (orig/'.pebble').glob('pack-*.pack'):shutil.copyfile(f,q/f.name)
  v=check('actual-'+variant,q)
  h=vh.verify(orig,bench/'seed.bin');assert h['verified'] and h['historical_file_hash_checks']==330 and h['typed_records']==v['unique']==v['physical_copies']
  checks[-1]['independent_history']=h
  shutil.rmtree(q)
out.write_text(json.dumps({'scope':'fixture-only explicit pack namespace; all physical copies, exact IV01 receipt roots, typed graph, independent history; no authority or speed claim','checks':checks},indent=2)+'\n')
print(json.dumps({'passed':len(checks),'actual':[{k:v for k,v in r.items() if k!='independent_history'} for r in checks if r['case'].startswith('actual-')]},indent=2))
