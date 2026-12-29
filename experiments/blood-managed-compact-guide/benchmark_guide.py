#!/usr/bin/env python3
"""Matched before/after actual enrollment + edits, with all canonical raw histories verified."""
import argparse,hashlib,json,os,pathlib as P,random,select,shutil,struct,subprocess as S,tempfile,time,statistics,platform
p=argparse.ArgumentParser()
p.add_argument('--before',required=True,type=P.Path);p.add_argument('--after',required=True,type=P.Path);p.add_argument('--seed',required=True,type=P.Path);p.add_argument('--report',required=True,type=P.Path);p.add_argument('--work',required=True,type=P.Path);p.add_argument('--groups',type=int,default=3);p.add_argument('--order-seed',type=int,default=1229);a=p.parse_args()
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
def oracle(xs,id,prev,req):
 nodes={};entries=[]
 for p,b in sorted(xs.items()):
  h,nn=tree(b);nodes.update(nn);entries.append(pathwire(p)+u64(len(b))+h)
 raw,ix,loc=base_pack(xs if prev==bytes(32) else BASE)
 m=b'PBMTREE1'+u32(len(entries))+b''.join(entries);mh=sha(m)
 g=b'PBMGEN4\0'+id+prev+mh+sha(req)+sha(raw)+sha(ix)+u64(len(raw))
 return sha(g),mh,nodes,m,g
def corrupt_initial(d,xs,h):
 raw,ix,loc=base_pack(xs);f=d/('base-pack-'+sha(raw).hex())
 o,n,_=loc[h];assert n>0
 with f.open('r+b') as g:g.seek(o+n-1);b=g.read(1);g.seek(o+n-1);g.write(bytes([b[0]^1]))
def run(*args,ok=True):
 q=S.run([exe,*map(str,args)],capture_output=True,timeout=90)
 assert (q.returncode==0)==ok,(q.args,q.returncode,q.stdout[:100],q.stderr)
 return q.stdout
def fixture(d,id):
 d.mkdir(mode=0o700);(d/'EXPERIMENT').write_bytes(b'PBMF-FIXTURE-v4\0'+id);(d/'guard').touch()
def check_head(d,t):assert (d/'HEAD').read_bytes()==t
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
def resolve_node(d,raw,loc,k,budget=4,visited=frozenset()):
 assert k not in visited
 if k in loc:
  o,n,w=loc[k];assert sha(w)==k and (n==0 or raw[o:o+n]==w[28:]);return w,0
 w=(d/('node-'+k.hex())).read_bytes()
 if not w.startswith(b'PBMDEL1\0'):
  assert sha(w)==k;return w,0
 assert budget>0 and 100<=len(w)<=340
 base=w[8:40];rq=w[40:72];i,total,depth,pn=struct.unpack_from('>QQQI',w,72)
 assert 0<depth<=budget and 0<total<=134217728 and i<(total+B-1)//B and 0<pn<=240 and len(w)==100+pn
 path=w[100:].decode();assert base!=k
 q=(d/('request-'+rq.hex())).read_bytes();assert sha(q)==rq
 off,data=decode_request(q)[path];start=i*B;end=min(start+B,total)
 assert off<total and off+len(data)<=total and off+len(data)>start and off<end
 old,prior=resolve_node(d,raw,loc,base,budget-1,visited|{k});assert prior+1==depth
 assert old[:12]==b'PBEXT1-leaf\0' and struct.unpack_from('>QQ',old,12)==(i,end-start) and len(old)==28+end-start
 a,z=max(start,off),min(end,off+len(data));data_new=old[28:28+a-start]+data[a-off:z-off]+old[28+z-start:]
 canonical=b'PBEXT1-leaf\0'+u64(i)+u64(len(data_new))+data_new;assert sha(canonical)==k
 return canonical,depth
def check(d,xs,id,prev,req,t):
 want,h,nodes,m,g=oracle(xs,id,prev,req);assert t==want
 assert (d/('gen-'+t.hex())).read_bytes()==g and (d/('map-'+h.hex())).read_bytes()==m
 raw,ix,loc=base_pack(xs if prev==bytes(32) else BASE)
 assert (d/('base-pack-'+sha(raw).hex())).read_bytes()==raw
 assert (d/('base-index-'+sha(ix).hex())).read_bytes()==ix
 for k,v in nodes.items():
  if k in loc:
   o,n,w=loc[k];assert w==v and (n==0 or raw[o:o+n]==v[28:]) and not (d/('node-'+k.hex())).exists()
  else:assert resolve_node(d,raw,loc,k)[0]==v
 for path,b in xs.items():assert run('export-pinned',d,t.hex(),path)==b
 assert run('scrub',d,t.hex()).decode().splitlines()==[f'{p} {sha(b).hex()}' for p,b in sorted(xs.items())]
 return h
def parse(out):return bytes.fromhex(out.decode().split()[0])
def apply(xs,rows):
 out=dict(xs)
 for p,o,b in rows:out[p]=out[p][:o]+b+out[p][o+len(b):]
 return out
def size(d):return sum(p.stat().st_size for p in d.iterdir() if p.is_file())

def prior_pack(xs):
 nodes={}
 for p,b in sorted(xs.items()):
  _,nn=tree(b)
  for h,w in nn.items():
   if h in nodes:assert nodes[h]==w
   else:nodes[h]=w
 parts=[b'PBMSPK1\0'];loc={};offset=8
 for h,w in nodes.items():loc[h]=(offset,len(w));parts.append(w);offset+=len(w)
 raw=b''.join(parts);ph=sha(raw);ix=b'PBMSIX1\0'+ph+u64(len(raw))+u32(len(loc))+b''.join(h+u64(o)+u64(n) for h,(o,n) in sorted(loc.items()))
 return raw,ix,loc
def prior_resolve(d,raw,loc,k,budget=4,visited=frozenset()):
 assert k not in visited
 if k in loc:
  o,n=loc[k];w=raw[o:o+n];assert sha(w)==k;return w,0
 w=(d/('node-'+k.hex())).read_bytes()
 if not w.startswith(b'PBMDEL1\0'):
  assert sha(w)==k;return w,0
 assert budget>0 and 100<=len(w)<=340
 base=w[8:40];rq=w[40:72];i,total,depth,pn=struct.unpack_from('>QQQI',w,72)
 assert 0<depth<=budget and 0<total<=134217728 and i<(total+B-1)//B and 0<pn<=240 and len(w)==100+pn
 path=w[100:].decode();assert base!=k
 q=(d/('request-'+rq.hex())).read_bytes();assert sha(q)==rq
 off,data=decode_request(q)[path];start=i*B;end=min(start+B,total)
 assert off<total and off+len(data)<=total and off+len(data)>start and off<end
 old,prior=prior_resolve(d,raw,loc,base,budget-1,visited|{k});assert prior+1==depth
 assert old[:12]==b'PBEXT1-leaf\0' and struct.unpack_from('>QQ',old,12)==(i,end-start) and len(old)==28+end-start
 a,z=max(start,off),min(end,off+len(data));data_new=old[28:28+a-start]+data[a-off:z-off]+old[28+z-start:]
 canonical=b'PBEXT1-leaf\0'+u64(i)+u64(len(data_new))+data_new;assert sha(canonical)==k
 return canonical,depth
def prior_oracle(xs,id,prev,req):
 nodes={};entries=[]
 for p,b in sorted(xs.items()):
  h,nn=tree(b);nodes.update(nn);entries.append(pathwire(p)+u64(len(b))+h)
 raw,ix,loc=prior_pack(xs if prev==bytes(32) else BASE)
 m=b'PBMTREE1'+u32(len(entries))+b''.join(entries);mh=sha(m)
 g=b'PBMGEN3\0'+id+prev+mh+sha(req)+sha(raw)+sha(ix)+u64(len(raw))
 return sha(g),mh,nodes,m,g
def oldcheck(d,xs,id,prev,req,t):
 want,h,nodes,m,g=prior_oracle(xs,id,prev,req);assert t==want
 assert (d/('gen-'+t.hex())).read_bytes()==g and (d/('map-'+h.hex())).read_bytes()==m
 raw,ix,loc=prior_pack(xs if prev==bytes(32) else BASE)
 assert (d/('base-pack-'+sha(raw).hex())).read_bytes()==raw
 assert (d/('base-index-'+sha(ix).hex())).read_bytes()==ix
 for k,v in nodes.items():
  if k in loc:
   o,n=loc[k];assert raw[o:o+n]==v and not (d/('node-'+k.hex())).exists()
  else:assert prior_resolve(d,raw,loc,k)[0]==v
 for path,b in xs.items():assert run('export-pinned',d,t.hex(),path)==b
 assert run('scrub',d,t.hex()).decode().splitlines()==[f'{p} {sha(b).hex()}' for p,b in sorted(xs.items())]
 return h
seed=a.seed.read_bytes();assert len(seed)==16<<20
BASE={'assets/a.bin':seed,'assets/b.bin':bytes(v^0x5a for v in seed),'src/code.txt':b'x'*4096}
states=[BASE];requests=[enroll(BASE)]
for i in range(1,6):
 xs=states[-1];off=(len(seed)//5*i+4096)%(len(seed)-4096);rows=[(p,off,bytes(v^0xa5 for v in xs[p][off:off+4096])) for p in ('assets/a.bin','assets/b.bin')]+[('src/code.txt',i,b'y')]
 states.append(apply(xs,rows));requests.append(patch(rows))
id=sha(b'compact-guide-benchmark')
bins={'before':a.before.resolve(),'after':a.after.resolve()}
def trial(root,lane):
 global exe
 exe=bins[lane];d=root/'repo';fixture(d,id)
 if lane=='before':(d/'EXPERIMENT').write_bytes(b'PBMF-FIXTURE-v3\0'+id)
 times=[];ts=[];sizes=[];allocated=[];counter=[]
 for i,req in enumerate(requests):
  q=root/f'request-{i}';q.write_bytes(req)
  start=time.perf_counter_ns();out=run('enroll',d,q) if i==0 else run('patch',d,ts[-1].hex(),q,'')
  times.append((time.perf_counter_ns()-start)/1e9);ts.append(parse(out));sizes.append(size(d));allocated.append(sum(x.stat().st_blocks*512 for x in d.iterdir() if x.is_file()));counter.append(int(out.split()[2]))
 # Actual selected read latency runs before full independent history traversal.
 read_times={}
 for metric,cmd in [('export_seconds',('export-pinned',d,ts[-1].hex(),'assets/a.bin')),('diff_seconds',('diff-pinned',d,ts[0].hex(),ts[-1].hex())),('scrub_seconds',('scrub',d,ts[-1].hex()))]:
  t=time.perf_counter_ns();out=run(*cmd);read_times[metric]=(time.perf_counter_ns()-t)/1e9
  if metric=='export_seconds':assert out==states[-1]['assets/a.bin']
  elif metric=='scrub_seconds':assert out.decode().splitlines()==[f'{p} {sha(v).hex()}' for p,v in sorted(states[-1].items())]
  else:
   def ranges(x,y):
    result=[]
    for pos in range(0,len(x),4096):
     aa,bb=x[pos:pos+4096],y[pos:pos+4096]
     if aa==bb:continue
     for i,(u,v) in enumerate(zip(aa,bb)):
      if u==v:continue
      off=pos+i
      if result and result[-1][0]+result[-1][1]==off:result[-1][1]+=1
      else:result.append([off,1])
    return result
   expected=[f'{p} {o} {n}' for p in sorted(states[0]) for o,n in ranges(states[0][p],states[-1][p])]
   assert out.decode().splitlines()[1:]==expected
 check_head(d,ts[-1]);prev=bytes(32)
 for i,(x,t,req) in enumerate(zip(states,ts,requests)):
  if lane=='before':oldcheck(d,x,id,prev,req,t)
  else:check(d,x,id,prev,req,t)
  if i:assert (d/('request-'+sha(req).hex())).read_bytes()==req
  prev=t
 # historical diff exact expected ranges.
 for i in range(1,6):
  out=run('diff-pinned',d,ts[i-1].hex(),ts[i].hex()).decode().splitlines()
  off=(len(seed)//5*i+4096)%(len(seed)-4096)
  assert out[1:]==[f'assets/a.bin {off} 4096',f'assets/b.bin {off} 4096',f'src/code.txt {i} 1']
 return {'lane':lane,'initial_seconds':times[0],'edits_seconds':times[1:],'total_edit_seconds':sum(times[1:]),'logical_bytes':sizes,'allocated_bytes':allocated,'file_count':len([x for x in d.iterdir() if x.is_file()]),**read_times,'node_bytes':counter,'verified':True,'historical_file_checks':18,'exact_diff_checks':5}
rng=random.Random(a.order_seed);report={'verified':False,'order_seed':a.order_seed,'seed_sha256':sha(seed).hex(),'binary_sha256':{k:sha(v.read_bytes()).hex() for k,v in bins.items()},'system':platform.platform(),'trial_groups':[]}
a.work.mkdir(parents=True,exist_ok=True)
for n in range(a.groups):
 order=['before','after'];rng.shuffle(order);group={'group':n+1,'order':order,'trials':[]}
 for lane in order:
  with tempfile.TemporaryDirectory(dir=a.work,prefix='bench-') as tmp:
   r=trial(P.Path(tmp),lane);group['trials'].append(r);print(n+1,lane,r['initial_seconds'],r['total_edit_seconds'],r['logical_bytes'][-1],flush=True)
 report['trial_groups'].append(group);a.report.write_text(json.dumps(report,indent=2)+'\n')
report['verified']=True;report['summary']={}
for lane in bins:
 v=[next(t for t in j['trials'] if t['lane']==lane) for j in report['trial_groups']]
 report['summary'][lane]={k:{'median':statistics.median(t[k] for t in v),'range':[min(t[k] for t in v),max(t[k] for t in v)]} for k in ('initial_seconds','total_edit_seconds','export_seconds','diff_seconds','scrub_seconds')}
 report['summary'][lane]['final_logical_bytes']=v[0]['logical_bytes'][-1];report['summary'][lane]['final_allocated_bytes']=v[0]['allocated_bytes'][-1];report['summary'][lane]['file_count']=v[0]['file_count']
for key in ('initial_seconds','total_edit_seconds','export_seconds','diff_seconds','scrub_seconds'):
 ratios=[next(t[key] for t in j['trials'] if t['lane']=='after')/next(t[key] for t in j['trials'] if t['lane']=='before') for j in report['trial_groups']]
 report['summary'][key+'_paired_after_over_before']=ratios
 report['summary'][key+'_median_paired_ratio']=statistics.median(ratios)
a.report.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report['summary'],indent=2),flush=True)
