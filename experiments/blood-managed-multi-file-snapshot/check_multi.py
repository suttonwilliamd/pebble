#!/usr/bin/env python3
"""Isolated multi-file managed snapshot oracle, exact roots, failed recovery.
No live repository or protected authority."""
import argparse,hashlib,json,os,pathlib as P,random,select,shutil,struct,subprocess as S,tempfile
p=argparse.ArgumentParser();p.add_argument('binary',type=P.Path);p.add_argument('--seed',type=P.Path,required=True);p.add_argument('--report',type=P.Path,required=True);a=p.parse_args()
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
 d.mkdir(mode=0o700);(d/'EXPERIMENT').write_bytes(b'PBMF-FIXTURE-v1\0'+id);(d/'guard').touch()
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
result={'checks':[],'verified':False}
with tempfile.TemporaryDirectory(prefix='pb-managed-multi-') as temp:
 root=P.Path(temp);id=sha(b'fixture-identity');d=root/'repo';fixture(d,id)
 small={'assets/a.bin':random.Random(1).randbytes(B*2+7),'assets/b.bin':random.Random(2).randbytes(B+15),'src/main.txt':b'abcde','empty':b''}
 req=root/'enroll';req.write_bytes(enroll(small));t0=parse(run('enroll',d,req));check(d,small,id,bytes(32),req.read_bytes(),t0);check_head(d,t0);result['checks'].append('initial multi map and all exports')
 rows=[('assets/a.bin',B-5,b'Z'*11),('assets/b.bin',B-2,b'Y'*7),('src/main.txt',0,b'Q')];pr=patch(rows);q=root/'patch';q.write_bytes(pr);after=apply(small,rows)
 for seam in ('partial-tree','between-assets','map','nodes','manifest','objects-sync','head-stage','head-rename','head-sync'):
  for kill in (False,True):
   cp=root/f'{seam}-{kill}';shutil.copytree(d,cp)
   if kill:
    proc=S.Popen([exe,'patch',str(cp),t0.hex(),str(q),'pause-'+seam],stdin=S.PIPE,stdout=S.PIPE,stderr=S.PIPE)
    try:
     assert select.select([proc.stdout],[],[],10)[0],seam
     assert proc.stdout.readline()==f'PAUSED {seam}\n'.encode();proc.kill();proc.communicate(timeout=5)
    finally:
     if proc.poll() is None:proc.kill();proc.communicate()
   else:run('patch',cp,t0.hex(),q,seam,ok=False)
   new=oracle(after,id,t0,pr)[0];got=(cp/'HEAD').read_bytes()
   assert got==(new if seam in ('head-rename','head-sync') else t0)
   if got==new:check(cp,after,id,t0,pr,new)
   else:check(cp,small,id,bytes(32),req.read_bytes(),t0)
   got=parse(run('patch',cp,t0.hex(),q,''));assert got==new;check(cp,after,id,t0,pr,new)
   assert parse(run('patch',cp,t0.hex(),q,''))==new
   check(cp,small,id,bytes(32),req.read_bytes(),t0)
   bad=root/'bad';bad.write_bytes(patch([('src/main.txt',0,b'W')]))
   run('patch',cp,t0.hex(),bad,'',ok=False);check_head(cp,new);shutil.rmtree(cp)
   result['checks'].append(f'{seam}-{kill}: old/new atomic, retry, history, stale conflict')
 # Malformed input, duplicate and alias/collision label rules. No head changes.
 for label,raw in [('out-of-bounds',patch([('assets/a.bin',len(small['assets/a.bin']),b'x')])),('unknown-file',patch([('missing',0,b'x')])),('duplicate-path',patch([('src/main.txt',0,b'x'),('src/main.txt',1,b'y')])),('unsorted',patch([('src/main.txt',0,b'x'),('assets/a.bin',1,b'y')])),('trailing',pr+b'\x00'),('truncate',pr[:-1]),('invalid-path',patch([('../a',0,b'x')]))]:
  bad=root/'bad';bad.write_bytes(raw);run('patch',d,t0.hex(),bad,'',ok=False);check_head(d,t0);result['checks'].append(label)
 for label,xs in [('case-alias',{'a':b'1','A':b'2'}),('ancestor-case-alias',{'a/b':b'1','A/c':b'2'}),('prefix',{'a':b'1','a/b':b'2'}),('traversal',{'../x':b'1'})]:
  cp=root/label;fixture(cp,id);bad=root/'bad';bad.write_bytes(enroll(xs));run('enroll',cp,bad,ok=False);assert not (cp/'HEAD').exists();result['checks'].append(label)
 # Test demanded vs cold corruption explicitly.
 for cold in (False,True):
  cp=root/f'corrupt-{cold}';shutil.copytree(d,cp)
  target='assets/b.bin' if cold else 'src/main.txt';_,nodes=tree(small[target]);h=next(iter(nodes));f=cp/('node-'+h.hex());raw=bytearray(f.read_bytes());raw[-1]^=1;f.write_bytes(raw)
  one=root/'one';one.write_bytes(patch([('src/main.txt',0,b'X')]))
  if cold:
   new=parse(run('patch',cp,t0.hex(),one,''));run('scrub',cp,new.hex(),ok=False)
   assert run('export',cp,new.hex(),'src/main.txt')==b'Xbcde'
  else:run('patch',cp,t0.hex(),one,'',ok=False);check_head(cp,t0)
  result['checks'].append(f'corrupt-cold={cold}');shutil.rmtree(cp)
 # Actual two-source fixture, each asset 16MiB and one source record; exact
 # historical map/tree and every historical raw export independently checked.
 big=root/'big';fixture(big,id);seed=a.seed.read_bytes();assert len(seed)==16<<20
 xs={'assets/a.bin':seed,'assets/b.bin':bytes(x^0x5a for x in seed),'src/code.txt':b'x'*4096}
 first=enroll(xs);req.write_bytes(first);t=parse(run('enroll',big,req));check(big,xs,id,bytes(32),first,t);initial=size(big);history=[(t,xs,bytes(32),first)];measured=[]
 for i in range(1,6):
  off=(len(seed)//5*i+4096)%(len(seed)-4096)
  rows=[('assets/a.bin',off,bytes(x^0xa5 for x in xs['assets/a.bin'][off:off+4096])),('assets/b.bin',off,bytes(x^0xa5 for x in xs['assets/b.bin'][off:off+4096])),('src/code.txt',i,b'y')]
  pr=patch(rows);q.write_bytes(pr);old=t;out=run('patch',big,old.hex(),q,'');t=parse(out);xs=apply(xs,rows);check(big,xs,id,old,pr,t);history.append((t,xs,old,pr));measured.append({'generation':t.hex(),'old_node_bytes':int(out.split()[2]),'retained_bytes':size(big)})
 for t,x,prev,r in history:check(big,x,id,prev,r,t)
 result['multi_asset_actual']={'initial_bytes':initial,'final_bytes':size(big),'generations':len(history),'all_file_hash_checks':len(history)*len(xs),'edits':measured}
 result['checks'].append('two actual 16MiB assets and source, 6 generations')
result['verified']=True;a.report.write_text(json.dumps(result,indent=2)+'\n');print(len(result['checks']),'checks verified',result['multi_asset_actual'])
