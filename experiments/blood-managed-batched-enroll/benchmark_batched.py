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
def oracle(xs,id,prev,req):
 nodes={};entries=[]
 for p,b in sorted(xs.items()):
  h,nn=tree(b);nodes.update(nn);entries.append(pathwire(p)+u64(len(b))+h)
 raw,ix,loc=base_pack(xs if prev==bytes(32) else BASE)
 m=b'PBMTREE1'+u32(len(entries))+b''.join(entries);mh=sha(m)
 g=b'PBMGEN2\0'+id+prev+mh+sha(req)+sha(raw)+sha(ix)+u64(len(raw))
 return sha(g),mh,nodes,m,g
def corrupt_initial(d,xs,h):
 raw,ix,loc=base_pack(xs);f=d/('base-pack-'+sha(raw).hex())
 o,n=loc[h]
 with f.open('r+b') as g:g.seek(o+n-1);b=g.read(1);g.seek(o+n-1);g.write(bytes([b[0]^1]))
def run(*args,ok=True):
 q=S.run([exe,*map(str,args)],capture_output=True,timeout=90)
 assert (q.returncode==0)==ok,(q.args,q.returncode,q.stdout[:100],q.stderr)
 return q.stdout
def fixture(d,id):
 d.mkdir(mode=0o700);(d/'EXPERIMENT').write_bytes(b'PBMF-FIXTURE-v2\0'+id);(d/'guard').touch()
def check_head(d,t):assert (d/'HEAD').read_bytes()==t
def check(d,xs,id,prev,req,t):
 want,h,nodes,m,g=oracle(xs,id,prev,req);assert t==want
 assert (d/('gen-'+t.hex())).read_bytes()==g and (d/('map-'+h.hex())).read_bytes()==m
 raw,ix,loc=base_pack(xs if prev==bytes(32) else BASE)
 assert (d/('base-pack-'+sha(raw).hex())).read_bytes()==raw
 assert (d/('base-index-'+sha(ix).hex())).read_bytes()==ix
 for k,v in nodes.items():
  if k in loc:
   o,n=loc[k];assert raw[o:o+n]==v and not (d/('node-'+k.hex())).exists()
  else:assert (d/('node-'+k.hex())).read_bytes()==v
 for path,b in xs.items():assert run('export-pinned',d,t.hex(),path)==b
 assert run('scrub',d,t.hex()).decode().splitlines()==[f'{p} {sha(b).hex()}' for p,b in sorted(xs.items())]
 return h
def parse(out):return bytes.fromhex(out.decode().split()[0])
def apply(xs,rows):
 out=dict(xs)
 for p,o,b in rows:out[p]=out[p][:o]+b+out[p][o+len(b):]
 return out
def size(d):return sum(p.stat().st_size for p in d.iterdir() if p.is_file())

def oldcheck(d,xs,id,prev,req,t):
 nodes={};entries=[]
 for p,b in sorted(xs.items()):
  h,nn=tree(b);nodes.update(nn);entries.append(pathwire(p)+u64(len(b))+h)
 m=b'PBMTREE1'+u32(len(entries))+b''.join(entries);mh=sha(m);g=b'PBMGEN1\0'+id+prev+mh+sha(req)
 assert sha(g)==t and (d/('gen-'+t.hex())).read_bytes()==g and (d/('map-'+mh.hex())).read_bytes()==m
 for k,v in nodes.items():assert (d/('node-'+k.hex())).read_bytes()==v
 for path,b in xs.items():assert run('export-pinned',d,t.hex(),path)==b
 assert run('scrub',d,t.hex()).decode().splitlines()==[f'{p} {sha(b).hex()}' for p,b in sorted(xs.items())]
seed=a.seed.read_bytes();assert len(seed)==16<<20
BASE={'assets/a.bin':seed,'assets/b.bin':bytes(v^0x5a for v in seed),'src/code.txt':b'x'*4096}
states=[BASE];requests=[enroll(BASE)]
for i in range(1,6):
 xs=states[-1];off=(len(seed)//5*i+4096)%(len(seed)-4096);rows=[(p,off,bytes(v^0xa5 for v in xs[p][off:off+4096])) for p in ('assets/a.bin','assets/b.bin')]+[('src/code.txt',i,b'y')]
 states.append(apply(xs,rows));requests.append(patch(rows))
id=sha(b'batched-enrollment-benchmark')
bins={'before':a.before.resolve(),'after':a.after.resolve()}
def trial(root,lane):
 global exe
 exe=bins[lane];d=root/'repo';fixture(d,id)
 if lane=='before':(d/'EXPERIMENT').write_bytes(b'PBMF-FIXTURE-v1\0'+id)
 times=[];ts=[];sizes=[];counter=[]
 for i,req in enumerate(requests):
  q=root/f'request-{i}';q.write_bytes(req)
  start=time.perf_counter_ns();out=run('enroll',d,q) if i==0 else run('patch',d,ts[-1].hex(),q,'')
  times.append((time.perf_counter_ns()-start)/1e9);ts.append(parse(out));sizes.append(size(d));counter.append(int(out.split()[2]))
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
 return {'lane':lane,'initial_seconds':times[0],'edits_seconds':times[1:],'total_edit_seconds':sum(times[1:]),'logical_bytes':sizes,'node_bytes':counter,'verified':True,'historical_file_checks':18,'exact_diff_checks':5}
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
 report['summary'][lane]={k:{'median':statistics.median(t[k] for t in v),'range':[min(t[k] for t in v),max(t[k] for t in v)]} for k in ('initial_seconds','total_edit_seconds')}
 report['summary'][lane]['final_logical_bytes']=v[0]['logical_bytes'][-1]
for key in ('initial_seconds','total_edit_seconds'):
 ratios=[next(t[key] for t in j['trials'] if t['lane']=='after')/next(t[key] for t in j['trials'] if t['lane']=='before') for j in report['trial_groups']]
 report['summary'][key+'_paired_after_over_before']=ratios
 report['summary'][key+'_median_paired_ratio']=statistics.median(ratios)
a.report.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report['summary'],indent=2),flush=True)
