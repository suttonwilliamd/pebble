#!/usr/bin/env python3
"""Linux read-only retention preview. Explicit caller-selected repo/intent dirs only."""
from __future__ import annotations
import argparse, contextlib, fcntl, hashlib, json, os, re, stat, struct, sys
MAX_STORE=64<<20; MAX_BATCH=64<<20; MAX_PLAN=4<<20; MAX_N=8192
NOFOLLOW=os.O_NOFOLLOW|os.O_CLOEXEC; DIR=os.O_RDONLY|os.O_DIRECTORY|NOFOLLOW
FILE=os.O_RDONLY|os.O_NONBLOCK|NOFOLLOW
sha=lambda b:hashlib.sha256(b).digest()
ZERO=bytes(33)
class Refused(Exception):pass
def need(ok,what):
 if not ok:raise Refused(what)
def stamp(s):return(s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_nlink)
def ident(s):return(s.st_dev,s.st_ino)
def named(fd,name):return os.stat(name,dir_fd=fd,follow_symlinks=False)
def open_dir(path):
 # Do not resolve symlinks, normalize .. or allow parent traversal.
 p=os.fspath(path);parts=p.split('/');fd=os.open('/' if p.startswith('/') else '.',DIR)
 try:
  for part in parts:
   if part in ('','.'):continue
   need(part!='..','unsafe path parent component')
   q=os.open(part,DIR,dir_fd=fd);os.close(fd);fd=q
  return fd
 except BaseException:os.close(fd);raise
def absent(fd,n):
 try:named(fd,n);return False
 except FileNotFoundError:return True
def read(fd,n,limit):
 # nonblocking before fstat so a substituted FIFO cannot hang.
 f=os.open(n,FILE,dir_fd=fd)
 try:
  before=os.fstat(f)
  need(stat.S_ISREG(before.st_mode) and 0<=before.st_size<=limit,'unsafe or oversized file')
  data=bytearray()
  while len(data)<=before.st_size:
   part=os.read(f,min(1<<20,before.st_size+1-len(data)))
   if not part:break
   data.extend(part)
  need(len(data)==before.st_size and stamp(before)==stamp(os.fstat(f))==stamp(named(fd,n)),'file changed during read')
  return bytes(data),before
 finally:os.close(f)
def pin(fd,leaf,s):need(stamp(named(fd,leaf))==stamp(s),'file changed after read')
def listing(fd,maximum=100000):
 n=os.listdir(fd);need(len(n)<=maximum,'namespace limit');return sorted(n)
def outside(fd,binding):
 q=os.open('.',DIR,dir_fd=fd)
 try:
  for _ in range(4096):
   i=ident(os.fstat(q));need(i not in (binding[:2],binding[2:]),'external intent inside repository')
   nxt=os.open('..',DIR,dir_fd=q);j=ident(os.fstat(nxt))
   os.close(q);q=nxt
   if i==j:return
  raise Refused('ancestor depth limit')
 finally:os.close(q)
def checked(data):need(len(data)>=32 and sha(data[:-32])==data[-32:],'checksum mismatch');return data[:-32]
def exact_wire(id,wire):
 need(len(id)==33 and 1<=id[0]<=6 and len(wire)>=13 and wire[:4]==b'PB2\0' and wire[4:5]+sha(wire)==id and int.from_bytes(wire[5:13],'big')==len(wire)-13,'typed immutable address mismatch')
def read_store(meta,objects):
 need(not listing(objects),'loose or mixed store unsupported')
 names=listing(meta);packs=[];ids={};pins={};total=0
 physical=[n for n in names if n.startswith('pack-')]
 for leaf in physical:
  if leaf=='pack-catalog' or re.fullmatch(r'pack-[0-9a-f]{64}\.idx',leaf):continue
  need(re.fullmatch(r'pack-[0-9a-f]{64}\.pack',leaf),'unknown pack artifact')
  data,s=read(meta,leaf,MAX_STORE-total);pins[leaf]=s;total+=len(data)
  body=checked(data);digest=data[-32:]
  need(leaf=='pack-'+digest.hex()+'.pack' and body[:8]==b'PBPACK\0\1' and len(body)>=12,'pack address/framing')
  count=struct.unpack_from('>I',body,8)[0];need(0<count<=100000 and len(ids)+count<=100000,'pack count')
  pos=12;all_index=[];prev=b''
  for _ in range(count):
   need(pos+50<=len(body),'truncated pack record')
   h=body[pos:pos+50];address=h[:33];codec=h[33];size,stored=struct.unpack_from('>QQ',h,34);pos+=50
   need(address>prev and codec==0 and size==stored and size<=len(body)-pos,'unsupported pack framing/order')
   wire=body[pos:pos+size];exact_wire(address,wire)
   need(address not in ids or ids[address]==wire,'conflicting immutable copy')
   ids[address]=wire;all_index.append(h+struct.pack('>Q',pos));pos+=size;prev=address
  need(pos==len(body),'pack trailing data')
  idx0=b'PBINDX\0\1'+struct.pack('>I',count)+digest+b''.join(all_index)
  inode=leaf[:-5]+'.idx';idx,si=read(meta,inode,6<<20)
  need(idx==idx0+sha(idx0),'incorrect derived index');pins[inode]=si;packs.append(digest)
 need(len(packs)<=128,'pack count limit')
 if packs:
  expect=b'PBCATL\0\1'+struct.pack('>I',len(packs))+b''.join(sorted(packs));cat,s=read(meta,'pack-catalog',8192);need(cat==expect+sha(expect),'incorrect catalog');pins['pack-catalog']=s
 else:need(absent(meta,'pack-catalog'),'empty catalog unsupported')
 need(set(physical)==set(pins),'orphan pack index or unknown artifact')
 return ids,pins,names,total
def typed(t):
 if t=='none':return ZERO
 m=re.fullmatch(r'pv2:(chunk|manifest-page|manifest|tree|commit|tag):sha256:([0-9a-f]{64})',t)
 need(m is not None,'sidecar typed ID')
 return bytes([['chunk','manifest-page','manifest','tree','commit','tag'].index(m[1])+1])+bytes.fromhex(m[2])
def decode_index(index):
 if index==b'pebble-index 1\nempty\n':return None
 b=checked(index);magic=b'pebble-index 1\n';need(b.startswith(magic) and len(b)>=len(magic)+4+99,'index framing')
 p=b[len(magic):];n=struct.unpack_from('>I',p)[0];need(0<n<=4096 and len(p)==4+n+99,'index size')
 h=p[4:4+n].decode();q=p[4+n:];need(valid_head(h) and q[33]==4 and (q[:33]==ZERO or q[0]==5) and (q[-33:]==ZERO or q[-33]==5),'index fields')
 return h,q[:33],q[33:66],q[-33:]
def valid_path(path):
 return bool(path) and len(path.encode())<=4096 and '\\' not in path and ':' not in path and not any(ord(c)<32 or 127<=ord(c)<=159 for c in path) and all(p and p not in ('.','..') and p.lower() not in ('.pebble','.git') for p in path.split('/'))
def valid_head(h):
 return h.startswith('heads/') and valid_path(h) and all(re.fullmatch(r'[A-Za-z0-9._-]+',x) and not x.startswith('.') and not x.endswith(('.', '.lock')) for x in h.split('/')[1:])
def fields(b):
 rows=b.decode().split('\n');need(len(rows)>=15 and rows[0]=='PBSTAGE-PLAN 1' and rows[-1]=='','sidecar framing')
 keys=['head','base','tree','prior-index','requires-staging','filesystem','marker-wire','records','bytes','batch-sha256','index-wire','captures','deletions']
 out={}
 for i,k in enumerate(keys,1):
  name,sep,value=rows[i].partition('\t');need(sep and name==k and '\t' not in value,'sidecar field');out[k]=value
 def num(k):
  v=out[k];need(re.fullmatch(r'0|[1-9][0-9]*',v) and len(v)<=12,'sidecar number');return int(v)
 n,d=num('captures'),num('deletions');need(0<n+d<=10000 and len(rows)==15+n+d,'selection count')
 captures=[];capture_proofs={};deletes=[];seen=set()
 for i in range(n):
  r=rows[14+i].split('\t');need(len(r)==4 and r[0]=='capture' and r[2] in ('0','1','2') and typed(r[3])[0]==3,'capture proof')
  need(valid_path(r[1]) and r[1] not in seen and (not captures or captures[-1]<r[1]),'duplicate/order capture');seen.add(r[1]);captures.append(r[1]);capture_proofs[r[1]]=(int(r[2]),typed(r[3]))
 for i in range(d):
  r=rows[14+n+i].split('\t');need(len(r)==2 and r[0]=='delete' and valid_path(r[1]) and r[1] not in seen and (not deletes or deletes[-1]<r[1]),'deletion proof');seen.add(r[1]);deletes.append(r[1])
 need(out['requires-staging']=='false' and re.fullmatch('[0-9a-f]{64}',out['prior-index']) and re.fullmatch('[0-9a-f]{64}',out['batch-sha256']),'sidecar flags')
 for k in ('index-wire','marker-wire'):need(re.fullmatch('[0-9a-f]+',out[k]) and len(out[k])%2==0,'sidecar wire')
 idx=bytes.fromhex(out['index-wire']);marker=bytes.fromhex(out['marker-wire'])
 need(decode_index(idx)==(out['head'],typed(out['base']),typed(out['tree']),ZERO),'sidecar index')
 need(marker in (b'pebble-format 2\nrequires staging-v1\n',b'pebble-format 2\nrequires filesystem-v1\nrequires staging-v1\n') and out['filesystem']==str(b'filesystem-v1' in marker).lower(),'sidecar marker')
 return out,idx,marker,num('records'),num('bytes'),capture_proofs,deletes
def parse_add(data,binding,store,current):
 b=checked(data);need(len(b)>=56 and b[:8]==b'PBADD\0\0\1','bundle magic')
 rootdev,rootino,metadev,metaino,a,z=struct.unpack_from('>6Q',b,8)
 need((rootdev,rootino,metadev,metaino)==binding,'wrong repository binding')
 need(a<=MAX_PLAN and z<=MAX_BATCH and 56+a+z==len(b),'bundle size')
 side=b[56:56+a];batch=b[56+a:];s,idx,mark,count,size,captures,deletes=fields(side)
 need(len(batch)==size and sha(batch).hex()==s['batch-sha256'] and batch[:8]==b'PBBATCH\0' and len(batch)>=12 and 0<count<=MAX_N and struct.unpack_from('>I',batch,8)[0]==count,'batch binding')
 pos=12;prev=b'';missing=0;recipe=bytearray(batch[:12]);selected={}
 for _ in range(count):
  need(pos+41<=len(batch),'truncated record');h=batch[pos:pos+41];address=h[:33];n=struct.unpack_from('>Q',h,33)[0];pos+=41
  need(address>prev and address[0]<=4 and n<=len(batch)-pos,'batch order/extent')
  wire=batch[pos:pos+n];exact_wire(address,wire);selected[address]=wire
  if address not in store:missing+=1
  else:need(store[address]==wire,'immutable conflict')
  recipe+=h;pos+=n;prev=address
 need(pos==len(batch),'batch trailing')
 # Exact selection membership in staged tree, independent typed closure
 # of the captured entries. For current-stage review no live files read.
 tree=typed(s['tree']);need(tree in selected and tree[0]==4,'selected tree missing')
 body=selected[tree][13:];need(len(body)>=4,'tree framing');n=struct.unpack_from('>I',body)[0];need(n<=10000,'tree count')
 off=4;previous='';entries={}
 for _ in range(n):
  need(off+4<=len(body),'tree path length');sz=struct.unpack_from('>I',body,off)[0];off+=4
  need(sz<=4096 and off+sz+34<=len(body),'tree entry extent')
  path=body[off:off+sz].decode();off+=sz;mode=body[off];off+=1;id=body[off:off+33];off+=33
  need(valid_path(path) and path>previous and mode<=3 and id[0]==3,'tree order/mode');previous=path;entries[path]=(mode,id)
 need(off==len(body) and all(entries.get(k)==v for k,v in captures.items()) and not any(k in entries for k in deletes),'tree selection mismatch')
 expected={tree};pending=[id for mode,id in captures.values()]
 while pending:
  id=pending.pop()
  if id in expected:continue
  need(id in selected and id[0]<=3,'selection dependency missing');expected.add(id);payload=selected[id][13:]
  if id[0]==1:continue
  part=payload[40:] if id[0]==3 else payload
  need(len(part)>=4,'manifest shape');n=struct.unpack_from('>I',part)[0]
  need(len(part)==4+41*n and n<=100000,'manifest framing')
  for j in range(n):
   edge=part[4+41*j:4+41*j+33];ln=struct.unpack_from('>Q',part,4+41*j+33)[0]
   need(edge[0]==id[0]-1 and ln>0,'manifest edge');pending.append(edge)
 need(expected==set(selected),'selection batch closure mismatch')
 samehead=(current[0]==s['head'] and current[1]==typed(s['base']) and current[2]==mark)
 if samehead and current[3]==idx:
  state='exact-installed-observed'
 elif samehead and sha(current[3]).hex()==s['prior-index']:
  state='prior-state-observed'
 else:state='stale-or-superseded'
 # receipt overhead deliberately excluded; explicit arithmetic only
 return {'observed_state':state,'record_count':count,'missing_store_records':missing,'bundle_bytes':len(data),'payload_bytes':len(batch)-len(recipe),'recipe_bytes':len(recipe),'sidecar_bytes':len(side),'potential_payload_bytes':len(batch)-len(recipe) if state=='exact-installed-observed' and not missing else 0,'review_candidate':state=='exact-installed-observed' and not missing,'cleanup_authorized':False}
def parse_commit(data,binding,store,current):
 b=checked(data);need(len(b)>=120 and b[:8]==b'PBCOMMIT','commit bundle magic')
 rd,ri,md,mi,n=struct.unpack_from('>5Q',b,8)
 need((rd,ri,md,mi)==binding,'wrong repository binding')
 need(n<=4096 and 48+n+64+8<=len(b),'commit bundle fields')
 name=b[48:48+n].decode();fp=b[48+n:48+n+64].decode();pos=48+n+64
 sz=struct.unpack_from('>Q',b,pos)[0];wire=b[pos+8:]
 need(valid_head(name) and re.fullmatch('[0-9a-f]{64}',fp) and sz==len(wire) and sz<=1048600,'commit bundle fields')
 id=bytes([5])+sha(wire);exact_wire(id,wire)
 if id in store:need(store[id]==wire,'commit object conflict')
 return {'observed_state':'commit-intent-retain','record_count':1,'missing_store_records':int(id not in store),'bundle_bytes':len(data),'potential_payload_bytes':0,'review_candidate':False,'cleanup_authorized':False}
def inventory_archive(meta):
 out=[]
 for name in listing(meta):
  if not re.fullmatch(r'worktree-completed-[0-9a-f]{32}',name):continue
  fd=os.open(name,DIR,dir_fd=meta)
  try:
   before=stamp(os.fstat(fd));members=listing(fd,10000);apparent=allocated=0;seen=set();pins={}
   for leaf in members:
    s=named(fd,leaf);need(stat.S_ISREG(s.st_mode) or stat.S_ISLNK(s.st_mode),'unsupported retired archive member')
    pins[leaf]=s;apparent+=s.st_size
    if ident(s) not in seen:allocated+=s.st_blocks*512;seen.add(ident(s))
   need(listing(fd,10000)==members and stamp(os.fstat(fd))==before==stamp(named(meta,name)),'archive changed')
   for leaf,s in pins.items():pin(fd,leaf,s)
   out.append({'archive':name,'apparent_bytes':apparent,'allocated_bytes':allocated,'members':len(members),'cleanup_authorized':False})
  finally:os.close(fd)
 return out
def report(repo,intent_paths):
 with contextlib.ExitStack() as stack:
  def fdclose(fd):stack.callback(os.close,fd);return fd
  root=fdclose(open_dir(repo));meta=fdclose(os.open('.pebble',DIR,dir_fd=root));objects=fdclose(os.open('objects',DIR,dir_fd=meta));refs=fdclose(os.open('refs',DIR,dir_fd=meta))
  binding=ident(os.fstat(root))+ident(os.fstat(meta));guards=[]
  for leaf in ('worktree.guard','write.guard'):
   f=fdclose(os.open(leaf,FILE,dir_fd=meta));s=os.fstat(f)
   need(stat.S_ISREG(s.st_mode) and ident(s)==ident(named(meta,leaf)),'unsafe guard')
   fcntl.flock(f,fcntl.LOCK_SH|fcntl.LOCK_NB);guards.append((leaf,s))
  need(all(absent(meta,n) for n in ('worktree.lock','worktree-journal','write.lock')),'active recovery/legacy guard')
  marker,mst=read(meta,'format',128);head,hst=read(meta,'HEAD',4102);idx,ist=read(meta,'index',8192)
  decode_index(idx);need(head.startswith(b'ref: heads/') and head.endswith(b'\n'),'unsupported HEAD')
  h=head[5:-1].decode();need(valid_head(h),'invalid HEAD ref');leaf=sha(h.encode()).hex()+'.ref';base=ZERO;refst=None
  if not absent(refs,leaf):
   wire,refst=read(refs,leaf,4133);need(len(wire)==4+len(h.encode())+33 and wire[:4]==struct.pack('>I',len(h.encode())) and wire[4:-33]==h.encode() and wire[-33]==5,'ref framing');base=wire[-33:]
  store,pins,names,bytes_store=read_store(meta,objects)
  current=(h,base,marker,idx);previews=[];intent_pins=[]
  for path in intent_paths:
   try:
    fd=fdclose(open_dir(path));outside(fd,binding)
    leaves=listing(fd,10000)
    known=[n for n in ('intent.bin','commit-intent.bin') if n in leaves]
    need(len(known)==1,'missing or ambiguous intent leaf')
    intent_leaf=known[0]
    data,s=read(fd,intent_leaf,MAX_BATCH+MAX_PLAN+128)
    p=parse_add(data,binding,store,current) if intent_leaf=='intent.bin' else parse_commit(data,binding,store,current)
    p['extra_artifacts']=len(leaves)-1
    p.update(intent=path,allocated_bytes=s.st_blocks*512,hardlinked=s.st_nlink!=1)
    if s.st_nlink!=1:p['review_candidate']=False;p['potential_payload_bytes']=0
    intent_pins.append((fd,s,path,intent_leaf,leaves));previews.append(p)
   except (OSError,Refused,ValueError,UnicodeError,struct.error) as e:
    previews.append({'intent':path,'observed_state':'refused','reason':str(e),'review_candidate':False,'cleanup_authorized':False})
  archives=inventory_archive(meta)
  for leaf,s in guards:need(ident(s)==ident(named(meta,leaf)),'guard replaced')
  for leaf,s in pins.items():pin(meta,leaf,s)
  for leaf,s in [('format',mst),('HEAD',hst),('index',ist)]:pin(meta,leaf,s)
  if refst is None:need(absent(refs,sha(h.encode()).hex()+'.ref'),'ref appeared')
  else:pin(refs,sha(h.encode()).hex()+'.ref',refst)
  need(listing(meta)==names and not listing(objects),'namespace changed')
  need(ident(os.fstat(meta))==ident(named(root,'.pebble')) and ident(os.fstat(objects))==ident(named(meta,'objects')) and ident(os.fstat(refs))==ident(named(meta,'refs')),'repository namespace changed')
  q=open_dir(repo)
  try:need(ident(os.fstat(q))==binding[:2],'root replaced')
  finally:os.close(q)
  for fd,s,path,intent_leaf,leaves in intent_pins:
   pin(fd,intent_leaf,s);need(listing(fd,10000)==leaves,'intent namespace changed');q=open_dir(path)
   try:need(ident(os.fstat(fd))==ident(os.fstat(q)),'intent directory replaced');outside(q,binding)
   finally:os.close(q)
  unique={}
  for fd,s,path,intent_leaf,leaves in intent_pins:unique[ident(s)]=s.st_blocks*512
  return {'mode':'read-only-preview','cleanup_authorized':False,'raw_pack_bytes':bytes_store,'external_recognized_intent_apparent_bytes':sum(x.get('bundle_bytes',0) for x in previews),'external_recognized_intent_unique_allocated_bytes':sum(unique.values()),'retired_archive_apparent_bytes':sum(x['apparent_bytes'] for x in archives),'intents':previews,'retired_archives':archives}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--repo',required=True);p.add_argument('--intent',action='append',default=[])
 a=p.parse_args()
 try:print(json.dumps(report(a.repo,a.intent),indent=2,sort_keys=True))
 except (OSError,Refused,ValueError,UnicodeError,struct.error) as e:print('refused:',e,file=sys.stderr);return 1
 return 0
if __name__=='__main__':raise SystemExit(main())
