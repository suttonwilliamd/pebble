#!/usr/bin/env python3
"""Independent IV01 binary vector + full Patricia reconstruction oracle.
No Pebble repository I/O or authority simulation. Native executable only reads
small deterministic temporary record/proof files and emits bytes/diagnostics.
"""
import argparse,hashlib,json,pathlib,random,struct,subprocess,tempfile
P=pathlib.Path
sha=lambda x:hashlib.sha256(x).digest();u32=lambda x:struct.pack('>I',x);u64=lambda x:struct.pack('>Q',x);z=bytes(33);repo=bytes(range(1,17))
def frame(kind,payload,version=1):
 h=b'PBIC'+bytes([version,kind])+u32(len(payload))+payload;return h+sha(b'PBIC-check-v1\0'+h)
def address(w):return w[5:6]+sha(b'PBIC-address-v1\0'+w)
def astr(a):return 'empty' if a==z else f'ic1:{a[0]}:sha256:{a[1:].hex()}'
def digest(label):return sha(label.encode())
def typed(kind,label):return bytes([kind])+digest(label)
def val(data):return u32(len(data))+data
def seg(d,length,count,inventory,seal_kind=0,seal=bytes(32),validator=1):return frame(1,d+u64(length)+u32(count)+inventory+bytes([seal_kind])+seal+u32(validator))
def receipt(obj,segment,range_id,offset,stored,raw,codec,validator,summary,deps=()):return frame(2,obj+segment+range_id+u64(offset)+u64(stored)+u64(raw)+bytes([codec])+u32(validator)+summary+u32(len(deps))+b''.join(deps))
def leaf(scope,k,domain,kind,d):return frame(3,bytes([scope])+val(k)+bytes([domain,kind])+d)
def branch(scope,n,prefix,left,right):return frame(4,bytes([scope])+u32(n)+prefix+left+right)
def gen(epoch,prev,objects,segments,refs,head=b'heads/main',target=z,staged=z,base=z,validator=1,mode=1,uuid=repo):return frame(5,uuid+u64(epoch)+prev+u32(validator)+bytes([mode])+objects+segments+refs+val(head)+target+staged+base)
def journal(old,new,oldroot,newroot,op,intent,segments=(),uuid=repo):return frame(6,uuid+u64(old)+u64(new)+oldroot+newroot+bytes([op])+intent+u32(len(segments))+b''.join(segments))
def rng(obj,offset,stored,raw,codec,stored_sha):return frame(7,obj+u64(offset)+u64(stored)+u64(raw)+bytes([codec])+stored_sha)
def leaf_k(w):n=int.from_bytes(w[11:15],'big');return w[10],w[15:15+n]
def keyhash(w):scope,k=leaf_k(w);return sha(b'PBIC-map-key-v1\0'+bytes([scope])+val(k))
def bit(d,n):return (d[n//8]>>(7-n%8))&1
def mask(d,n):return ((int.from_bytes(d,'big')>>(256-n))<<(256-n)).to_bytes(32,'big')
def diff(a,b):return 256-(int.from_bytes(a,'big')^int.from_bytes(b,'big')).bit_length()
def parts(w):return w[10],int.from_bytes(w[11:15],'big'),w[15:47],w[47:80],w[80:113]
def rebuild(leaves):
 nodes={}
 def put(w):k=address(w);nodes[k]=w;return k
 def go(ls):
  if not ls:return z
  if len(ls)==1:return put(ls[0])
  pairs=sorted((keyhash(w),w) for w in ls);n=diff(pairs[0][0],pairs[-1][0]);assert n<256;scope=leaf_k(ls[0])[0];assert all(leaf_k(w)[0]==scope for _,w in pairs)
  left=go([w for d,w in pairs if not bit(d,n)]);right=go([w for d,w in pairs if bit(d,n)]);assert left!=z and right!=z;return put(branch(scope,n,mask(pairs[0][0],n),left,right))
 root=go(list(leaves));return root,nodes
def proof(root,nodes,query):
 out=[];kid=keyhash(query);at=root
 while at!=z:
  w=nodes[at];out.append(w)
  if w[5]==3:break
  _,n,p,l,r=parts(w)
  if mask(kid,n)!=p:break
  at=r if bit(kid,n) else l
 return out
def proofwire(nodes):return b'PBIP\x01'+u32(len(nodes))+b''.join(val(n) for n in nodes)
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--blood',type=P,required=True);ap.add_argument('--out',type=P,required=True);a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=False);report={'scope':'standalone canonical codec and supplied-root proof oracle; no authority, repo writes, or latency claim','passed':0,'groups':{},'vectors':{}}
 with tempfile.TemporaryDirectory(prefix='iv01-vectors-') as t:
  t=P(t);i=0
  def path(w):
   nonlocal i;i+=1;p=t/f'v{i:05d}.bin';p.write_bytes(w);return p
  def run(*args):return subprocess.run([a.blood,*map(str,args)],capture_output=True,timeout=15)
  def ck(group,name,ok):
   if not ok:raise AssertionError((group,name))
   report['passed']+=1;report['groups'][group]=report['groups'].get(group,0)+1
  def reject(group,name,*args):
   r=run(*args);ck(group,name,r.returncode==1 and not r.stdout)
  def valid(name,w):
   file=path(w);r=run('inspect',file);ck('canonical',name,r.returncode==0 and r.stdout==(astr(address(w))+'\n').encode());r=run('roundtrip',file);ck('canonical',name+'-roundtrip',r.returncode==0 and r.stdout==w);report['vectors'][name]={'hex':w.hex(),'address':astr(address(w))};return file
  raw=b'PB2\0\1'+u64(3)+b'abc';obj=b'\1'+sha(raw);rr=rng(obj,62,len(raw),len(raw),0,sha(raw));rr2=rng(typed(1,'chunk2'),180,20,20,0,digest('range2'))
  il=leaf(5,obj,1,7,address(rr)[1:]);il2=leaf(5,rr2[10:43],1,7,address(rr2)[1:]);inv,nodes=rebuild([il,il2]);se=seg(digest('segment'),300,2,inv);rc=receipt(obj,address(se),address(rr),62,len(raw),len(raw),0,1,digest('semantic'));ol=leaf(1,obj,1,2,address(rc)[1:]);sl=leaf(2,digest('segment'),1,1,address(se)[1:]);rl=leaf(3,b'heads/main',2,5,digest('commit1'));pl=leaf(4,b'assets/file.bin',2,3,digest('manifest'))
  ge0=gen(0,z,z,z,z);ge1=gen(1,address(ge0),address(ol),address(sl),z,staged=typed(4,'tree1'));j1=journal(0,1,address(ge0),address(ge1),1,digest('stage intent'),[address(se)]);ge2=gen(2,address(ge1),address(ol),address(sl),address(rl),target=typed(5,'commit1'));j2=journal(1,2,address(ge1),address(ge2),2,digest('commit intent'));rl2=leaf(3,b'heads/main',2,5,digest('commit2'));ge3=gen(3,address(ge2),address(ol),address(sl),address(rl2),target=typed(5,'commit2'));j3=journal(2,3,address(ge2),address(ge3),3,digest('compound intent'))
  vectors={'range':rr,'range2':rr2,'inventory-leaf':il,'inventory-branch':nodes[inv],'segment':se,'sealed-segment':seg(digest('sealed'),300,2,inv,1,digest('seal')),'receipt':rc,'object-leaf':ol,'segment-leaf':sl,'ref-leaf':rl,'path-leaf':pl,'genesis':ge0,'staged-gen':ge1,'commit-gen':ge2,'compound-gen':ge3,'stage-journal':j1,'commit-journal':j2,'compound-journal':j3}
  files={k:valid(k,w) for k,w in vectors.items()}
  # Exact binding to inventory value, not mere typed key membership.
  pr=path(proofwire(proof(inv,nodes,il)));r=run('bind',files['segment'],files['range'],files['receipt'],pr);ck('binding','exact member',r.returncode==0 and r.stdout==b'OK structural inventory binding only\n')
  wrong_il=leaf(5,obj,1,7,address(rr2)[1:]);bad_inv,bad_nodes=rebuild([wrong_il,il2]);bad_seg=seg(digest('segment'),300,2,bad_inv);bad_rc=receipt(obj,address(bad_seg),address(rr),62,len(raw),len(raw),0,1,digest('semantic'));reject('binding','right key wrong value','bind',path(bad_seg),files['range'],path(bad_rc),path(proofwire(proof(bad_inv,bad_nodes,wrong_il))))
  reject('binding','wrong receipt range','bind',files['segment'],files['range2'],files['receipt'],pr)
  reject('binding','wrong segment','bind',files['sealed-segment'],files['range'],files['receipt'],pr)
  bad_seg=seg(digest('segment'),70,2,inv);bad_rc=receipt(obj,address(bad_seg),address(rr),62,len(raw),len(raw),0,1,digest('semantic'));reject('binding','outside actual segment','bind',path(bad_seg),files['range'],path(bad_rc),pr)
  reject('binding','wrong validator','bind',files['segment'],files['range'],path(receipt(obj,address(se),address(rr),62,len(raw),len(raw),0,2,digest('semantic'))),pr)
  for x,y,j in ((ge0,ge1,j1),(ge1,ge2,j2),(ge2,ge3,j3)):
   r=run('transition',path(x),path(y),path(j));ck('transition','valid',r.returncode==0 and r.stdout==b'OK structural transition only\n')
  # Self-checksummed legal journal record but exact structural relation wrong.
  for name,x,y,j in [('wrong old root',ge0,ge1,journal(0,1,address(ge2),address(ge1),1,digest('intent'))),('wrong mode',ge1,ge2,journal(1,2,address(ge1),address(ge2),3,digest('intent'))),('wrong new generation',ge0,ge2,j1),('wrong validator',ge0,gen(1,address(ge0),address(ol),address(sl),z,staged=typed(4,'tree1'),validator=2),j1)]:reject('transition',name,'transition',path(x),path(y),path(j))
  # Every insertion compared against independent full reconstruction, and
  # emitted immutable nodes checked exactly (including sibling reuse).
  rnggen=random.Random(20261228)
  def map_cases(scope,ls):
   store={};old=z;current={};rnggen.shuffle(ls)
   for idx,w in enumerate(ls):
    q=path(w);pf=path(proofwire(proof(old,store,w)));r=run('prove',astr(old),q,pf);ck('map','prior absence',r.returncode==0 and r.stdout==b'absent\n')
    r=run('update',astr(old),q,pf);ck('map','insert exit',r.returncode==0);lines=r.stdout.decode().splitlines();current[leaf_k(w)[1]]=w;expected,next_nodes=rebuild(current.values());ck('map','root equals full rebuild',lines[0]==astr(expected))
    emitted=[bytes.fromhex(x) for x in lines[1:]];ck('map','emitted exact canonical tree nodes',all(address(x) in next_nodes and next_nodes[address(x)]==x for x in emitted) and set(next_nodes)-set(store)<=set(map(address,emitted)))
    old=expected;store.update(next_nodes);pf2=path(proofwire(proof(old,store,w)));r=run('prove-value',astr(old),q,pf2);ck('map','exact value',r.returncode==0 and r.stdout==b'exact\n');r=run('update',astr(old),q,pf2);ck('map','idempotent insertion',r.returncode==0 and r.stdout.decode().splitlines()==[astr(old)])
   # Replace existing leaf value (same key), compare root independent rebuild.
   w=ls[0];sc,k=leaf_k(w);n=len(k);domain=w[15+n];vk=w[16+n];replacement=leaf(sc,k,domain,vk,digest(f'replacement-{scope}'));q=path(replacement);pf=path(proofwire(proof(old,store,replacement)));r=run('prove',astr(old),q,pf);ck('map','key presence independent value',r.returncode==0 and r.stdout==b'present\n');r=run('prove-value',astr(old),q,pf);ck('map','non-exact prior value',r.returncode==0 and r.stdout==b'not-exact\n');r=run('update',astr(old),q,pf);current[k]=replacement;target,_=rebuild(current.values());ck('map','replace root',r.returncode==0 and r.stdout.decode().splitlines()[0]==astr(target));return old,store,ls[0]
  map_cases(1,[leaf(1,typed(1,f'o{i}'),1,2,digest(f'proof{i}'))for i in range(24)])
  map_cases(2,[leaf(2,digest(f'seg{i}'),1,1,digest(f'seg-desc{i}'))for i in range(8)])
  mr,ms,mq=map_cases(3,[leaf(3,f'heads/r{i}'.encode(),2,5,digest(f'commit{i}'))for i in range(12)])
  map_cases(4,[leaf(4,f'assets/name{i}'.encode(),2,3,digest(f'manifest{i}'))for i in range(8)])
  map_cases(5,[leaf(5,typed(1,f'inv{i}'),1,7,digest(f'range{i}'))for i in range(8)])
  pp=proof(mr,ms,mq);query=path(mq);assert len(pp)>1
  for name,root,raw in [('wrong root',address(ol),proofwire(pp)),('missing terminal',mr,proofwire(pp[:-1])),('duplicate extra',mr,proofwire(pp+[pp[-1]])),('wrong node order',mr,proofwire(list(reversed(pp)))),('trailing proof',mr,proofwire(pp)+b'x'),('over proof-count',mr,b'PBIP\x01'+u32(258)),('empty-root extra',z,proofwire(pp))]:reject('proof-invalid',name,'prove',astr(root),query,path(raw))
  # Authenticated mismatched parent/child relation, even if each frame canonical.
  other=leaf(3,b'heads/other',2,5,digest('other'));d=keyhash(mq);wrong=keyhash(other);n=diff(d,wrong);left=address(other) if bit(d,n)==0 else address(mq);right=address(mq) if bit(d,n)==0 else address(other);bad=branch(3,n,mask(d,n),left,right);reject('proof-invalid','wrong relation','prove',astr(address(bad)),query,path(proofwire([bad,other])))
  # Adversarial self-checksummed invalid frames (not just checksum failures).
  invalid={
   'version':frame(1,se[10:-32],2),'unknown-kind':frame(8,b'x'),'payload-trailing':frame(1,se[10:-32]+b'x'),'segment-zero':seg(bytes(32),300,2,inv),'segment-overflow':seg(digest('segment'),2**64-1,2,inv),'segment-empty-inventory':seg(digest('segment'),300,2,z),'segment-wrong-inventory':seg(digest('segment'),300,2,address(rr)),'segment-invalid-seal':seg(digest('segment'),300,2,inv,1,bytes(32)),'segment-too-many':seg(digest('segment'),300,100001,inv),'segment-zero-validator':seg(digest('segment'),300,2,inv,0,bytes(32),0),
   'range-offset-overflow':rng(obj,2**64-1,20,20,0,digest('stored')),'range-stored-overflow':rng(obj,62,2**64-1,20,0,digest('stored')),'range-raw-short':rng(obj,62,12,12,0,digest('stored')),'range-wrong-codec':rng(obj,62,20,20,3,digest('stored')),'range-raw-mismatch':rng(obj,62,19,20,0,digest('stored')),'range-zero-hash':rng(obj,62,20,20,0,bytes(32)),
   'receipt-wrong-range-kind':receipt(obj,address(se),address(ol),62,20,20,0,1,digest('summary')),'receipt-duplicate-dep':receipt(typed(2,'page'),address(se),address(rr),62,20,20,0,1,digest('summary'),[typed(1,'prior'),typed(1,'prior')]),'receipt-self-dep':receipt(obj,address(se),address(rr),62,20,20,0,1,digest('summary'),[obj]),'receipt-deps-reversed':receipt(obj,address(se),address(rr),62,20,20,0,1,digest('summary'),[typed(4,'a'),typed(1,'b')]),'receipt-dep-count-over':frame(2,rc[10:-32-4]+u32(4097)),'receipt-invalid-chunk-deps':receipt(obj,address(se),address(rr),62,20,20,0,1,digest('summary'),[typed(1,'other')]),'receipt-wrong-commit-tree':receipt(typed(5,'c'),address(se),address(rr),62,20,20,0,1,digest('summary'),[typed(5,'parent')]),
   'leaf-wrong-scope':leaf(6,b'x',1,2,digest('v')),'leaf-wrong-value-kind':leaf(1,obj,1,1,digest('v')),'leaf-invalid-ref':leaf(3,b'heads/bad.lock',2,5,digest('v')),'leaf-branch-to-chunk':leaf(3,b'heads/main',2,1,digest('v')),'leaf-invalid-path':leaf(4,b'../escape',2,3,digest('v')),'leaf-long-key':leaf(4,b'a'*4097,2,3,digest('v')),
   'branch-overdepth':branch(3,256,bytes(32),address(mq),address(other)),'branch-prefix-padding':branch(3,0,bytes([1])+bytes(31),address(mq),address(other)),'branch-empty-child':branch(3,0,bytes(32),address(mq),z),'branch-duplicate-children':branch(3,0,bytes(32),address(mq),address(mq)),'branch-child-kind':branch(3,0,bytes(32),address(mq),address(se)),
   'genesis-prev':gen(0,address(ge0),z,z,z),'genesis-nonneutral':gen(0,z,address(ol),z,z),'gen-epoch-overflow':gen(2**64-1,address(ge0),z,z,z),'generation-wrong-map-kind':gen(1,address(ge0),address(se),z,z),'generation-wrong-stage-kind':gen(1,address(ge0),z,z,z,staged=typed(3,'x')),'generation-wrong-stage-base':gen(1,address(ge0),z,z,z,staged=typed(4,'tree'),base=typed(5,'unexpected')),'generation-wrong-mode':gen(1,address(ge0),z,z,z,mode=2),'generation-zero-uuid':gen(1,address(ge0),z,z,z,uuid=bytes(16)),
   'journal-overflow':journal(2**63-1,2**63,address(ge0),address(ge1),1,digest('tx')),'journal-nonmonotonic':journal(0,2,address(ge0),address(ge1),1,digest('tx')),'journal-same-roots':journal(0,1,address(ge0),address(ge0),1,digest('tx')),'journal-duplicate-segments':journal(0,1,address(ge0),address(ge1),1,digest('tx'),[address(se),address(se)]),'journal-segment-wrong-kind':journal(0,1,address(ge0),address(ge1),1,digest('tx'),[address(rr)]),'journal-zero-intent':journal(0,1,address(ge0),address(ge1),1,bytes(32))}
  for name,w in invalid.items():reject('invalid-canonical',name,'inspect',path(w))
  # Crash prefix: every proper prefix of stage journal and generation, plus
  # representative boundary prefixes on all other types. No partial parse/ack.
  for name,w in [('journal',j1),('generation',ge1)]:
   for n in range(len(w)):reject('crash-prefix',f'{name}:{n}','inspect',path(w[:n]))
  for name,w in vectors.items():
   for n in sorted(set([0,1,4,5,6,10,len(w)-33,len(w)-32,len(w)-1])):
    if 0<=n<len(w):reject('crash-prefix',f'{name}:{n}','inspect',path(w[:n]))
   bad=bytearray(w);bad[-1]^=1;reject('checksum',name,'inspect',path(bad));reject('trailing',name,'inspect',path(w+b'x'))
  report['vectors']['inventory-proof']={'hex':proofwire(proof(inv,nodes,il)).hex(),'root':astr(inv)}
  report['spec']='PBIC v1 experimental; SHA256(domain\0 + canonical bytes), big-endian lengths, typed root; proof trust supplied externally; no timing'
  (a.out/'results.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
  print(json.dumps({k:v for k,v in report.items() if k!='vectors'},indent=2))
if __name__=='__main__':main()
