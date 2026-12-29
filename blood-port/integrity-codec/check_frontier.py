#!/usr/bin/env python3
"""PCS01A independent full Patricia rebuild + actual v2 chunk/page wire fixtures.
Default --blood required and runs native data-only CLI. --vectors-only never
runs native code: test generator/expected wire invariants with small cases.
No real repository, physical seal, trusted authority, or timing claim.
"""
import argparse,copy,hashlib,json,pathlib,random,struct,subprocess,tempfile
from check_oracle import sha,u32,u64,z,frame,address,astr,val,seg,receipt,leaf,rng,rebuild,proof,proofwire
P=pathlib.Path
VALIDATOR=0x50435301
POLICY=sha(b'PCS01a-chunk-page-raw-v1')
SEED=0x5043530102026129
MAX_CHUNK=8388608
MAX_BATCH=16<<20
def wire(kind,payload):return b'PB2\0'+bytes([kind])+u64(len(payload))+payload
def chunk(data):return wire(1,data)
def typed_id(raw):return raw[4:5]+sha(raw)
def page(edges):return wire(2,u32(len(edges))+b''.join(i+u64(n) for i,n in edges))
def summary(obj,total,edges):
 return sha(b'PCS01a-semantic-v1\0'+obj+u64(total)+u32(len(edges))+b''.join(i+u64(n)for i,n in edges))
def framed(magic,domain,body):p=magic+b'\x01'+body;return p+sha(domain+b'\0'+p)
def batch(old_o,old_s,entries,policy=POLICY,extra=b'',count=None):
 body=policy+old_o+old_s+u32(len(entries) if count is None else count)+b''.join(serialize(e) for e in entries)+extra
 return framed(b'PBFA',b'PBFA-frame-v1',body)
def serialize(e):
 return b''.join(val(e[k]) for k in ('raw','segment','range','receipt','inventory_proof','segment_proof','object_proof'))+u32(len(e['children']))+b''.join(val(c)+val(p)for c,p in e['children'])
def decode_result(b):
 assert len(b)>=139 and b[:5]==b'PBFO\x01' and b[5:37]==POLICY
 assert sha(b'PBFO-frame-v1\0'+b[:-32])==b[-32:]
 o,s=b[37:70],b[70:103];n=int.from_bytes(b[103:107],'big');at=107;out=[]
 for _ in range(n):
  assert at+4<=len(b)-32
  k=int.from_bytes(b[at:at+4],'big');at+=4
  assert 42<=k<=len(b)-32-at
  w=b[at:at+k];at+=k
  assert w[:4]==b'PBIC' and sha(b'PBIC-check-v1\0'+w[:-32])==w[-32:]
  out.append(w)
 assert at==len(b)-32
 return o,s,out

class State:
 def __init__(self):
  self.objects={};self.segments={};self.receipts={};self.data={};self.edges={};self.nodes={}
 def maps(self):
  a,an=rebuild(self.objects.values());b,bn=rebuild(self.segments.values());return a,an,b,bn
 def roots(self):
  a,_,b,_=self.maps();return a,b
 def describe(self,raw,edges=(),*,receipt_override=None,segment_override=None,range_override=None,child_ids=None):
  i=typed_id(raw);size=len(raw);digest=sha(raw)
  ri=range_override or rng(i,0,size,size,0,digest)
  il=leaf(5,i,1,7,address(ri)[1:]);inv,ins=rebuild([il])
  se=segment_override or seg(digest,size,1,inv,validator=VALIDATOR)
  total=size-13 if i[0]==1 else sum(n for _,n in edges)
  deps=sorted(set(k for k,_ in edges))
  rc=receipt_override or receipt(i,address(se),address(ri),0,size,size,0,VALIDATOR,summary(i,total,edges),deps)
  ol=leaf(1,i,1,2,address(rc)[1:]);sl=leaf(2,digest,1,1,address(se)[1:])
  old_o,on,old_s,sn=self.maps()
  cps=[]
  for k in deps if child_ids is None else child_ids:
   c=self.receipts[k];cl=leaf(1,k,1,2,address(c)[1:])
   cps.append((c,proofwire(proof(old_o,on,cl))))
  e={'raw':raw,'segment':se,'range':ri,'receipt':rc,'inventory_proof':proofwire(proof(inv,ins,il)),'segment_proof':proofwire(proof(old_s,sn,sl)),'object_proof':proofwire(proof(old_o,on,ol)),'children':cps}
  return e,(i,digest,ol,sl,il,rc)
 def admit(self,raw,edges=()):
  old_o,on,old_s,sn=self.maps();e,(i,digest,ol,sl,il,rc)=self.describe(raw,edges)
  if i in self.objects:
   assert self.objects[i]==ol and self.segments[digest]==sl
   return e,[],self.roots()
  # Independent full semantic check every occurrence, not trust caller summary.
  assert i[0] in (1,2)
  if i[0]==1:assert not edges and len(raw)>=13 and len(raw)-13<=MAX_CHUNK
  else:
   assert edges and 0<len(edges)<=1024 and raw==page(edges)
   assert all(k in self.data and k[0]==1 and 0<n<=MAX_CHUNK and n==len(self.data[k])-13 for k,n in edges)
  self.objects[i]=ol;self.segments[digest]=sl;self.receipts[i]=rc;self.data[i]=raw;self.edges[i]=tuple(edges)
  no,non,ns,nsn=self.maps()
  required=[il]+[w for k,w in nsn.items() if k not in sn]+[w for k,w in non.items() if k not in on]
  # Record all canonical nodes of full recomputation for exact output checks.
  self.nodes.update(non);self.nodes.update(nsn);self.nodes[address(il)]=il
  return e,required,(no,ns)
 def full_check(self):
  for i,raw in self.data.items():
   assert typed_id(raw)==i
   if i[0]==2:
    assert raw==page(self.edges[i])
    for c,n in self.edges[i]:assert c in self.data and self.data[c][4]==1 and len(self.data[c])-13==n
  return self.roots()

class Runner:
 def __init__(self,blood,temp):self.blood=blood;self.temp=temp;self.ok=0;self.neg=0;self.noop=0;self.full=0;self.groups={}
 def execute(self,o,s,w):
  p=self.temp/'witness.bin';p.write_bytes(w)
  return subprocess.run([str(self.blood),'frontier-relative',astr(o),astr(s),str(p)],capture_output=True,timeout=90)
 def good(self,o,s,entries,expected,required,nodes,group='random'):
  w=batch(o,s,entries);assert len(w)<=MAX_BATCH
  # Independent generator validates frame checksum and expected roots from
  # full rebuild, even in vectors-only mode. Native differential deferred.
  assert sha(b'PBFA-frame-v1\0'+w[:-32])==w[-32:]
  if self.blood:
   q=self.execute(o,s,w);assert q.returncode==0,(group,q.returncode,q.stderr,q.stdout[:160])
   x,y,actual=decode_result(q.stdout)
   assert (x,y)==expected,(group,'roots differ',astr(x),astr(y))
   actual_set=set(actual);required_set=set(required)
   assert required_set<=actual_set,(group,'missing emitted nodes',len(required_set-actual_set))
   assert actual_set<=required_set,(group,'unexpected emitted nodes',len(actual_set-required_set))
   assert len(actual)==len(required),(group,'emission multiplicity differs')
   assert all(nodes.get(address(n))==n for n in actual),(group,'noncanonical node')
  self.ok+=1;self.groups[group]=self.groups.get(group,0)+1
  if not required:self.noop+=1
 def bad(self,o,s,w,group):
  if self.blood:
   q=self.execute(o,s,w)
   assert q.returncode==1 and not q.stdout,(group,q.returncode,q.stdout[:160],q.stderr[:160])
  self.neg+=1;self.groups[group]=self.groups.get(group,0)+1

def one_runner(R,S,raw,edges=(),group='random'):
 old=S.roots();e,new,root=S.admit(raw,edges);assert S.full_check()==root;R.full+=1
 R.good(*old,[e],root,new,S.nodes,group)
 return e

def fixed(R):
 s=State();old=s.roots();R.good(*old,[],old,[],s.nodes,'empty-batch')
 first=chunk(b'\x00\xffabc');second=chunk(b'other');one_runner(R,s,first,group='exact-chunk');one_runner(R,s,second,group='exact-chunk')
 one_runner(R,s,chunk(b''),group='empty-chunk')
 e1=[(typed_id(first),5),(typed_id(first),5),(typed_id(second),5)]
 one_runner(R,s,page(e1),e1,'repeated-ordered-edges')
 one_runner(R,s,first,group='exact-noop');one_runner(R,s,page(e1),e1,'exact-noop')
 # multi-entry same-batch evolving root via independent full recomputation.
 o,sg=s.roots();entries=[];required=[]
 third=chunk(b'new-third');es=[(typed_id(third),9),(typed_id(first),5)]
 for raw,ed in ((third,()),(page(es),es)):
  e,ws,target=s.admit(raw,ed);entries.append(e);required+=ws;assert s.full_check()==target;R.full+=1
 R.good(o,sg,entries,target,required,s.nodes,'same-batch-new-child')
 root=s.roots();bad_raw=chunk(b'negative-new');a,_=s.describe(bad_raw);base=batch(*root,[a])
 R.bad(*root,base[:-1]+bytes([base[-1]^1]),'checksum')
 R.bad(*root,base+b'x','trailing-checksum')
 R.bad(*root,batch(*root,[a],extra=b'x'),'trailing-canonical')
 R.bad(*root,batch(*root,[a],count=129),'count-limit')
 R.bad(*root,batch(*root,[a],policy=b'x'*32),'unknown-policy')
 R.bad(z,root[1],base,'prior-CLI-binding')
 R.bad(*root,batch(*root,[a,a]),'duplicate-in-frame')
 # Stale proofs and out-of-order child that is not admitted in supplied roots.
 R.bad(o,sg,batch(o,sg,list(reversed(entries))),'out-of-order-batch')
 for key,value in [('raw',bad_raw[:-1]+b'X'),('range',rng(typed_id(bad_raw),1,len(bad_raw),len(bad_raw),0,sha(bad_raw))),('segment',seg(sha(bad_raw),len(bad_raw),2,address(leaf(5,typed_id(bad_raw),1,7,address(a['range'])[1:])),validator=VALIDATOR)),('receipt',receipt(typed_id(bad_raw),address(a['segment']),address(a['range']),0,len(bad_raw),len(bad_raw),0,VALIDATOR,b'x'*32)),('inventory_proof',proofwire([])),('segment_proof',proofwire([])),('object_proof',proofwire([]))]:
  b=copy.deepcopy(a);b[key]=value;R.bad(*root,batch(*root,[b]),'tamper-'+key)
 # Wrong raw page semantics even when descriptor+receipt recomputed correctly.
 ids=(typed_id(first),typed_id(second))
 for name,ed in [('wrong-child-length',[(ids[0],4)]),('zero-edge-length',[(ids[0],0)]),('chunk-kind-as-page-edge',[(typed_id(page(e1)),15)])]:
  b,_=s.describe(page(ed),ed);R.bad(*root,batch(*root,[b]),name)
 edges=[(ids[0],5),(ids[1],5),(ids[0],5),(ids[1],5)]
 a2,_=s.describe(page(edges),edges)
 for name,cs in [('missing-child',a2['children'][:-1]),('duplicate-child',[a2['children'][0],a2['children'][0]]),('reordered-child',list(reversed(a2['children']))),('extra-child',a2['children']+[a2['children'][0]])]:
  b=copy.deepcopy(a2);b['children']=cs;R.bad(*root,batch(*root,[b]),name)
 # Wrong semantic receipt under a syntactically valid supplied object root.
 # Validator independently checks summary, not just membership.
 fake=copy.deepcopy(s);kid=ids[0];old=fake.receipts[kid];raw=fake.data[kid];se=old[43:76];rr=old[76:109]
 replacement=receipt(kid,se,rr,0,len(raw),len(raw),0,VALIDATOR,b'j'*32)
 fake.receipts[kid]=replacement;fake.objects[kid]=leaf(1,kid,1,2,address(replacement)[1:])
 # Fake root intentionally not semantically admitted. Proof does not rescue wrong summary.
 fr=fake.roots();bad,_=fake.describe(page(edges),edges);R.bad(*fr,batch(*fr,[bad]),'authenticated-wrong-child-summary')
 # Same object/segment mismatch under malformed preexisting map, exact no-op disallowed.
 half=copy.deepcopy(s);half.segments={};hr=half.roots();bad,_=half.describe(first);R.bad(*hr,batch(*hr,[bad]),'half-prior-binding')
 # Well-formed but unsupported tree, manifest, commit/tag not claimed.
 for kind,payload in [(3,u64(0)+sha(b'')+u32(0)),(4,u32(0))]:
  raw=wire(kind,payload);b,_=s.describe(raw);R.bad(*root,batch(*root,[b]),'unsupported-kind-'+str(kind))

def randomized(R,cases):
 r=random.Random(SEED);active=None
 for step in range(cases):
  if step%20==0:active=State();chunks=[]
  if not chunks or r.randrange(3)!=0:
   raw=chunk(r.randbytes(r.randrange(1,128))+u32(step));chunks.append(raw);one_runner(R,active,raw)
  else:
   selected=[r.choice(chunks) for _ in range(r.randrange(1,9))]
   edges=[(typed_id(c),len(c)-13)for c in selected]
   one_runner(R,active,page(edges),edges)

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--blood',type=P);ap.add_argument('--vectors-only',action='store_true');ap.add_argument('--cases',type=int,default=1000);ap.add_argument('--include-boundary',action='store_true');ap.add_argument('--report',type=P,required=True);args=ap.parse_args()
 assert (args.blood is not None)!=args.vectors_only
 assert 0<=args.cases<=1000
 if args.vectors_only:assert args.cases<=32 and not args.include_boundary,'light source-only generator limit'
 b=args.blood.resolve(strict=True) if args.blood else None
 with tempfile.TemporaryDirectory(prefix='pcs01a-fixtures-') as td:
  R=Runner(b,P(td));fixed(R);randomized(R,args.cases)
  if args.include_boundary:
   s=State();raw=chunk(random.Random(SEED).randbytes(MAX_CHUNK));one_runner(R,s,raw,group='max-chunk')
   invalid=chunk(b'x'*(MAX_CHUNK+1));e,_=s.describe(invalid);R.bad(*s.roots(),batch(*s.roots(),[e]),'max-chunk-plus-one')
  report={'scope':'PCS01A data-only conditional frontier, actual v2 raw chunk/page frames and independent full IV01 Patricia rebuild. No real repository, physical authority, durability or timing.','seed':SEED,'native_executed':bool(b),'verified':bool(b),'positive_cases':R.ok,'negative_cases':R.neg,'exact_noops':R.noop,'full_rebuilds':R.full,'groups':R.groups,'random_cases':args.cases,'boundary_case_included':args.include_boundary}
  if b:report['binary_sha256']=sha(b.read_bytes()).hex()
  args.report.write_text(json.dumps(report,indent=2)+'\n')
  print(json.dumps(report,indent=2))
if __name__=='__main__':main()
