#!/usr/bin/env python3
"""Independent exact changed-byte-range oracle for pinned snapshots."""
import argparse,hashlib,json,os,pathlib as P,random,select,shutil,struct,subprocess as S,tempfile
p=argparse.ArgumentParser();p.add_argument('binary',type=P.Path);p.add_argument('--seed',type=P.Path,required=True);p.add_argument('--report',type=P.Path,required=True);p.add_argument('--work',type=P.Path,required=True);a=p.parse_args()
exe=a.binary.resolve();sha=lambda x:hashlib.sha256(x).digest();u32=lambda x:struct.pack('>I',x);u64=lambda x:struct.pack('>Q',x);B=65536
def pathwire(p):b=p.encode();return u32(len(b))+b
def enroll(xs):return b'PBMEN1\0\0'+u32(len(xs))+b''.join(pathwire(p)+u64(len(b))+b for p,b in sorted(xs.items()))
def patch(rows):return b'PBMUP1\0\0'+u32(len(rows))+b''.join(pathwire(p)+u64(o)+u64(len(b))+b for p,o,b in rows)
def tree(b,i=0):
 n=(len(b)+B-1)//B
 if not n:return sha(b'PBEXT1-empty\0'),{}
 if n==1:
  w=b'PBEXT1-leaf\0'+u64(i)+u64(len(b))+b;h=sha(w);return h,{h:w}
 k=n//2;l,lm=tree(b[:k*B],i);r,rm=tree(b[k*B:],i+k);w=b'PBEXT1-branch\0'+u64(i)+u64(n)+l+r;h=sha(w);return h,{**lm,**rm,h:w}
def oracle(xs,id,prev,req):
 nodes={};entries=[]
 for p,b in sorted(xs.items()):
  h,nn=tree(b);nodes.update(nn);entries.append(pathwire(p)+u64(len(b))+h)
 m=b'PBMTREE1'+u32(len(entries))+b''.join(entries);mh=sha(m);g=b'PBMGEN1\0'+id+prev+mh+sha(req);return sha(g),mh,nodes,m,g
def run(*args,ok=True):
 q=S.run([exe,*map(str,args)],capture_output=True,timeout=90)
 assert (q.returncode==0)==ok,(q.args,q.returncode,q.stdout[:100],q.stderr)
 return q.stdout
def fixture(d,id):
 d.mkdir(mode=0o700);(d/'EXPERIMENT').write_bytes(b'PBMF-FIXTURE-v4\0'+id);(d/'guard').touch()
def check_head(d,t):assert (d/'HEAD').read_bytes()==t
def check(d,xs,id,prev,req,t):
 want,h,nodes,m,g=oracle(xs,id,prev,req);assert t==want
 assert (d/('gen-'+t.hex())).read_bytes()==g and (d/('map-'+h.hex())).read_bytes()==m
 for k,v in nodes.items():assert (d/('node-'+k.hex())).read_bytes()==v
 for path,b in xs.items():assert run('export-pinned',d,t.hex(),path)==b
 assert run('scrub',d,t.hex()).decode().splitlines()==[f'{p} {sha(b).hex()}' for p,b in sorted(xs.items())]
 return h
def parse(out):return bytes.fromhex(out.decode().split()[0])
def apply(xs,rows):
 out=dict(xs)
 for p,o,b in rows:out[p]=out[p][:o]+b+out[p][o+len(b):]
 return out
def size(d):return sum(p.stat().st_size for p in d.iterdir() if p.is_file())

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
def corrupt_initial(d,xs,h):
 raw,ix,loc=base_pack(xs);f=d/('base-pack-'+sha(raw).hex())
 o,n,_=loc[h];assert n>0
 with f.open('r+b') as g:g.seek(o+n-1);b=g.read(1);g.seek(o+n-1);g.write(bytes([b[0]^1]))
def expected(x,y):
 out=[]
 for path in sorted(x):
  a,b=x[path],y[path];assert len(a)==len(b)
  ranges=[]
  for start in range(0,len(a),4096):
   aa,bb=a[start:start+4096],b[start:start+4096]
   if aa==bb:continue
   for i,(l,r) in enumerate(zip(aa,bb)):
    if l==r:continue
    off=start+i
    if ranges and ranges[-1][0]+ranges[-1][1]==off:
     ranges[-1][1]+=1
    else:ranges.append([off,1])
  out.extend((path,o,n) for o,n in ranges)
 return out
def verify_diff(d,x,y,t,u):
 o=run('diff-pinned',d,t.hex(),u.hex()).decode().splitlines();tag,count,io=o[0].split()
 got=[(p,int(off),int(n)) for p,off,n in (line.split() for line in o[1:])]
 want=expected(x,y);assert tag=='DIFF' and int(count)==len(got) and got==want,(got,want)
 return int(io)
def refuse(d,t,u):
 q=S.run([exe,'diff-pinned',str(d),t.hex(),u.hex()],capture_output=True,timeout=90)
 assert q.returncode and not q.stdout,(q.returncode,q.stdout,q.stderr)
 return q.stderr.decode().strip()
def enroll_history(d,id,x,patches,root):
 fixture(d,id);q=root/'enroll';q.write_bytes(enroll(x));t=parse(run('enroll',d,q));hist=[(x,t)]
 for i,rows in enumerate(patches):
  q=root/f'patch-{i}';q.write_bytes(patch(rows));u=parse(run('patch',d,t.hex(),q,''));x=apply(x,rows);t=u;hist.append((x,t))
 return hist
result={'verified':False,'checks':[]}
a.work.mkdir(parents=True,exist_ok=True)
with tempfile.TemporaryDirectory(dir=a.work,prefix='diff-fixture-') as temp:
 root=P.Path(temp);identity=sha(b'diff-test')
 d=root/'small'
 x={'a':b'a'*(B*2+3),'b':b'b'*9,'empty':b''}
 patches=[[('a',B-3,b'z'*9),('b',1,b'X')],[('a',B-1,b'aa'),('b',1,b'X')],[('a',B-3,b'a'*9),('b',1,b'b')]]
 h=enroll_history(d,identity,x,patches,root)
 for i,(x,t) in enumerate(h):
  for j,(y,u) in enumerate(h):
   io=verify_diff(d,x,y,t,u)
   if i==j or x==y:assert io==0
   result['checks'].append(f'small-{i}-{j}')
 # The same genuinely changed ranges straddle leaf boundaries, and a later
 # restoration of original values returns zero logical ranges across history.
 x,t=h[0];y,u=h[1]
 for cold in (False,True):
  cp=root/f'corrupt-{cold}';shutil.copytree(d,cp)
  _,nodes=tree(x['a']);target=next(k for k,v in nodes.items() if v.startswith(b'PBEXT1-leaf') and int.from_bytes(v[12:20],'big')==(2 if cold else 0))
  corrupt_initial(cp,x,target)
  if cold:
   verify_diff(cp,x,y,t,u);run('scrub',cp,t.hex(),ok=False)
  else:assert refuse(cp,t,u)=='node-address'
  result['checks'].append(f'cold-corruption-{cold}');shutil.rmtree(cp)
 assert refuse(d,t,b'\0'*32)
 result['checks'].append('missing-token')
 cap=root/'cap';q={'a':b'a'*65536};hcap=enroll_history(cap,identity,q,[[('a',0,b'za'*32768)]],root)
 assert refuse(cap,hcap[0][1],hcap[1][1])=='diff-range-limit';result['checks'].append('bounded-output-no-partial')
 seed=a.seed.read_bytes();assert len(seed)==16<<20
 x={'assets/a.bin':seed,'assets/b.bin':bytes(x^0x5a for x in seed),'src/code.txt':b'x'*4096}
 edits=[];current=x
 for i in range(1,6):
  off=(len(seed)//5*i+4096)%(len(seed)-4096);rows=[(p,off,bytes(v^0xa5 for v in current[p][off:off+4096])) for p in ('assets/a.bin','assets/b.bin')]+[('src/code.txt',i,b'y')]
  edits.append(rows);current=apply(current,rows)
 d=root/'big';h=enroll_history(d,identity,x,edits,root)
 result['large_pairs']=[]
 for i,(x,t) in enumerate(h):
  for j,(y,u) in enumerate(h):
   io=verify_diff(d,x,y,t,u)
   if i==j:assert io==0
   result['large_pairs'].append({'from':i,'to':j,'node_bytes':io,'exact_ranges':len(expected(x,y))})
 for x,t in h:
  assert run('scrub',d,t.hex()).decode().splitlines()==[f'{p} {sha(b).hex()}' for p,b in sorted(x.items())]
 result['checks'].append('36 exact ordered large generation comparisons + 6 scrubs')
result['verified']=True;a.report.write_text(json.dumps(result,indent=2)+'\n');print(len(result['checks']), 'groups passed',flush=True)
