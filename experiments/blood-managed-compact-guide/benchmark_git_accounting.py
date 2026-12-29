#!/usr/bin/env python3
"""Actual native managed patch vs Git live worktree, serial fresh fixtures.
Different update/integrity/durability contracts; not a general VCS comparison."""
import argparse,hashlib,json,os,pathlib as P,random,shutil,struct,subprocess as S,tempfile,time,statistics,platform
p=argparse.ArgumentParser();p.add_argument('binary',type=P.Path);p.add_argument('--seed',type=P.Path,required=True);p.add_argument('--report',type=P.Path,required=True);p.add_argument('--work',type=P.Path,required=True);p.add_argument('--groups',type=int,default=3);p.add_argument('--order-seed',type=int,default=912);a=p.parse_args()
exe=a.binary.resolve()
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

git=shutil.which('git')
env={k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
env.update(GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL='/dev/null',GIT_TERMINAL_PROMPT='0',GIT_AUTHOR_NAME='Fixture',GIT_AUTHOR_EMAIL='fixture@example.invalid',GIT_COMMITTER_NAME='Fixture',GIT_COMMITTER_EMAIL='fixture@example.invalid',GIT_AUTHOR_DATE='2026-01-01T00:00:00Z',GIT_COMMITTER_DATE='2026-01-01T00:00:00Z',LC_ALL='C')
def g(d,*args):
 q=S.run([git,'-C',str(d),*args],env=env,capture_output=True,timeout=120)
 assert q.returncode==0,(q.args,q.returncode,q.stderr[:1000]);return q.stdout
def logical(d):return sum(x.stat().st_size for x in d.rglob('*') if x.is_file())
seed=a.seed.read_bytes();assert len(seed)==16<<20
initial={'assets/a.bin':seed,'assets/b.bin':bytes(x^0x5a for x in seed),'src/code.txt':b'x'*4096}
BASE=initial;states=[initial];rowslist=[];requests=[];raw_enroll=enroll(initial)
for i in range(1,6):
 xs=states[-1];off=(len(seed)//5*i+4096)%(len(seed)-4096)
 rows=[(path,off,bytes(x^0xa5 for x in xs[path][off:off+4096])) for path in ('assets/a.bin','assets/b.bin')]+[('src/code.txt',i,b'y')]
 rowslist.append(rows);requests.append(patch(rows));states.append(apply(xs,rows))
identity=sha(b'benchmark-fixture-identity')
lanes=['managed','git-stock']
def blocks(path):return sum(x.stat().st_blocks*512 for x in path.rglob('*') if x.is_file())
def files(path):return sum(x.is_file() for x in path.rglob('*'))
def trial(root,lane):
 d=root/'repo'; timings=[];commits=[];config={}
 if lane=='managed':
  fixture(d,identity);q=root/'enrollment';q.write_bytes(raw_enroll)
  start=time.perf_counter_ns();t=parse(run('enroll',d,q));elapsed=(time.perf_counter_ns()-start)/1e9;commits.append(t)
  initial_bytes=logical(d)
  for i,raw in enumerate(requests):
   q=root/f'patch-{i}';q.write_bytes(raw)
   start=time.perf_counter_ns();out=run('patch',d,t.hex(),q,'');timings.append((time.perf_counter_ns()-start)/1e9)
   t=parse(out);commits.append(t)
  final_bytes=logical(d);allocated=blocks(d);count=files(d);check_head(d,t)
  prev=bytes(32)
  for i,(t,xs,req) in enumerate(zip(commits,states,[raw_enroll]+requests)):
   check(d,xs,identity,prev,req,t)
   if i:assert (d/('request-'+sha(req).hex())).read_bytes()==req
   prev=t
  packed=None;packed_allocated=None;packed_count=None;object_bytes=None;sample_hook_bytes=None;metadata_without_sample_hooks=None
 else:
  d.mkdir();g(d,'init','-q','-b','main')
  g(d,'config','gc.auto','0');g(d,'config','maintenance.auto','false')
  if lane=='git-fsync-all':
   g(d,'config','core.fsync','all');g(d,'config','core.fsyncMethod','fsync')
  config=g(d,'config','--local','--list').decode()
  for path,data in initial.items():
   f=d/path;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(data)
  start=time.perf_counter_ns();g(d,'add','--','assets','src');g(d,'commit','-qm','initial');elapsed=(time.perf_counter_ns()-start)/1e9
  commits.append(g(d,'rev-parse','HEAD').decode().strip());initial_bytes=logical(d/'.git')
  for i,rows in enumerate(rowslist):
   start=time.perf_counter_ns()
   for path,offset,data in rows:
    with (d/path).open('r+b') as f:f.seek(offset);assert f.write(data)==len(data)
   g(d,'add','--','assets','src');g(d,'commit','-qm',f'edit {i+1}')
   timings.append((time.perf_counter_ns()-start)/1e9);commits.append(g(d,'rev-parse','HEAD').decode().strip())
  final_bytes=logical(d/'.git');allocated=blocks(d/'.git');count=files(d/'.git')
  def verify():
   g(d,'fsck','--full','--strict','--no-reflogs')
   assert g(d,'rev-list','--reverse','HEAD').decode().splitlines()==commits
   for rev,xs in zip(commits,states):
    assert g(d,'ls-tree','-r','--name-only',rev).decode().splitlines()==sorted(xs)
    for path,data in xs.items():assert g(d,'show',rev+':'+path)==data
   assert not g(d,'status','--porcelain')
  verify()
  # Standard post-benchmark Git packing, separately measured; timing excludes verification.
  start=time.perf_counter_ns();g(d,'gc','--quiet');gc_seconds=(time.perf_counter_ns()-start)/1e9
  packed=logical(d/'.git');packed_allocated=blocks(d/'.git');packed_count=files(d/'.git');object_bytes=logical(d/'.git/objects');sample_hook_bytes=sum(x.stat().st_size for x in (d/'.git/hooks').glob('*.sample') if x.is_file());metadata_without_sample_hooks=packed-sample_hook_bytes;verify()
 result={'lane':lane,'initial_seconds':elapsed,'edits_seconds':timings,'total_edit_seconds':sum(timings),'initial_logical_bytes':initial_bytes,'final_logical_bytes':final_bytes,'packed_git_logical_bytes':packed,'final_allocated_bytes':allocated,'file_count':count,'packed_git_allocated_bytes':packed_allocated,'packed_git_file_count':packed_count,'packed_git_objects_bytes':object_bytes,'packed_git_sample_hooks_bytes':sample_hook_bytes,'packed_git_metadata_without_sample_hooks':metadata_without_sample_hooks,'git_gc_seconds':None if lane=='managed' else gc_seconds,'git_local_config':config,'historical_file_checks':18,'verified':True}
 return result
rng=random.Random(a.order_seed);results=[]
report={'verified':False,'git_version':S.check_output([git,'--version']).decode().strip(),'binary_sha256':sha(exe.read_bytes()).hex(),'seed_sha256':sha(seed).hex(),'system':platform.platform(),'cpu_count':os.cpu_count(),'order_seed':a.order_seed,'trial_groups':results,'historical_sha256':[{k:sha(v).hex() for k,v in sorted(x.items())} for x in states]}
a.work.mkdir(parents=True,exist_ok=True)
for n in range(a.groups):
 order=lanes.copy();rng.shuffle(order);result={'group':n+1,'order':order,'trials':[]}
 for lane in order:
  with tempfile.TemporaryDirectory(dir=a.work,prefix='trial-') as tmp:
   r=trial(P.Path(tmp),lane);result['trials'].append(r);print(n+1,lane,round(r['total_edit_seconds'],4),r['final_logical_bytes'],r['packed_git_logical_bytes'],flush=True)
 results.append(result);a.report.write_text(json.dumps(report,indent=2)+'\n')
report['verified']=True
report['summary']={}
for lane in lanes:
 rr=[next(t for t in j['trials'] if t['lane']==lane) for j in results]
 report['summary'][lane]={'median_total_edit_seconds':statistics.median(t['total_edit_seconds'] for t in rr),'range_total_edit_seconds':[min(t['total_edit_seconds'] for t in rr),max(t['total_edit_seconds'] for t in rr)],'median_initial_seconds':statistics.median(t['initial_seconds'] for t in rr),'median_final_logical_bytes':statistics.median(t['final_logical_bytes'] for t in rr),'median_packed_git_logical_bytes':None if lane=='managed' else statistics.median(t['packed_git_logical_bytes'] for t in rr),'median_final_allocated_bytes':statistics.median(t['final_allocated_bytes'] for t in rr),'median_file_count':statistics.median(t['file_count'] for t in rr),'median_packed_git_allocated_bytes':None if lane=='managed' else statistics.median(t['packed_git_allocated_bytes'] for t in rr),'median_packed_git_file_count':None if lane=='managed' else statistics.median(t['packed_git_file_count'] for t in rr),'median_gc_seconds':None if lane=='managed' else statistics.median(t['git_gc_seconds'] for t in rr)}
for lane in lanes[1:]:
 ratios=[next(t['total_edit_seconds'] for t in j['trials'] if t['lane']==lane)/next(t['total_edit_seconds'] for t in j['trials'] if t['lane']=='managed') for j in results]
 report['summary'][lane]['paired_git_over_managed']=ratios;report['summary'][lane]['median_paired_ratio']=statistics.median(ratios)
a.report.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report['summary'],indent=2),flush=True)
