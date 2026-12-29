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
result={'checks':[],'verified':False}
with tempfile.TemporaryDirectory(prefix='pb-managed-multi-') as temp:
 root=P.Path(temp);id=sha(b'fixture-identity');d=root/'repo';fixture(d,id)
 small={'assets/a.bin':random.Random(1).randbytes(B*2+7),'assets/b.bin':random.Random(2).randbytes(B+15),'src/main.txt':b'abcde','empty':b''}
 BASE=small;req=root/'enroll';req.write_bytes(enroll(small));t0=parse(run('enroll',d,req));check(d,small,id,bytes(32),req.read_bytes(),t0);check_head(d,t0);result['checks'].append('initial multi map and all exports')
 # Enrollment has a distinct initial segment and canonical index. Crash before
 # publication or lose the acknowledgement after HEAD; exact retry, no second genesis.
 for seam in ('base-before-pack','base-pack','base-index','base-verified','nodes','manifest','objects-sync','head-stage','head-rename','head-sync'):
  for kill in (False,True):
   cp=root/f'enroll-{seam}-{kill}';fixture(cp,id)
   if kill:
    proc=S.Popen([exe,'enroll',str(cp),str(req),'pause-'+seam],stdin=S.PIPE,stdout=S.PIPE,stderr=S.PIPE)
    try:
     assert select.select([proc.stdout],[],[],10)[0],seam
     assert proc.stdout.readline()==f'PAUSED {seam}\n'.encode();proc.kill();proc.communicate(timeout=5)
    finally:
     if proc.poll() is None:proc.kill();proc.communicate()
   else:run('enroll',cp,req,seam,ok=False)
   if seam in ('head-rename','head-sync'):check_head(cp,t0);check(cp,small,id,bytes(32),req.read_bytes(),t0)
   else:assert not (cp/'HEAD').exists()
   assert parse(run('enroll',cp,req))==t0;check(cp,small,id,bytes(32),req.read_bytes(),t0);check_head(cp,t0)
   assert parse(run('enroll',cp,req))==t0
   different=root/'different';different.write_bytes(enroll({**small,'src/main.txt':b'other'}))
   run('enroll',cp,different,ok=False);check_head(cp,t0);shutil.rmtree(cp)
   result['checks'].append(f'enrollment-{seam}-{kill}: exact old/new and idempotent retry')
 # Negative structural tests use attacker-chosen *internally rehashed* index
 # and generation, exercising canonical range checks rather than just hash mismatch.
 raw,ix,loc=base_pack(small)
 g=(d/('gen-'+t0.hex())).read_bytes();assert g[136:168]==sha(raw) and g[168:200]==sha(ix)
 # First path starts at byte 52, length prefix + path + size then leaf rows.
 first=52+4+len('assets/a.bin')+8;second=first+36
 for label,mut in [
  ('duplicate',lambda w:w.__setitem__(slice(second,second+36),w[first:first+36])),
  ('overlap',lambda w:w.__setitem__(slice(second+32,second+36),w[first+32:first+36])),
  ('overflow',lambda w:w.__setitem__(slice(first+32,first+36),u32(2**32-1))),
  ('zero-offset',lambda w:w.__setitem__(slice(first+32,first+36),u32(0))),
  ('gap',lambda w:w.__setitem__(slice(first+32,first+36),u32(int.from_bytes(w[first+32:first+36],'big')+1))),
  ('leaf-hash',lambda w:w.__setitem__(slice(first,first+32),b'Z'*32)),
  ('guide-path',lambda w:w.__setitem__(slice(56,56+len('assets/a.bin')),b'assets/0.bin')),
  ('zero-size',lambda w:w.__setitem__(slice(first-8,first),u64(0))),
  ('trailing',lambda w:w.extend(b'X')),
  ('bad-count',lambda w:w.__setitem__(slice(48,52),u32(129)))]:
  cp=root/label;shutil.copytree(d,cp);bad=bytearray(ix);mut(bad);bad=bytes(bad);(cp/('base-index-'+sha(bad).hex())).write_bytes(bad)
  ng=g[:168]+sha(bad)+g[200:];new=sha(ng);(cp/('gen-'+new.hex())).write_bytes(ng);(cp/'HEAD').write_bytes(new)
  run('export-pinned',cp,new.hex(),'src/main.txt',ok=False);run('scrub',cp,new.hex(),ok=False)
  result['checks'].append('invalid-index-'+label);shutil.rmtree(cp)
 for label in ('missing-index','bad-index-digest','missing-pack','truncated-pack','bad-header','symlink-pack','hardlink-pack'):
  cp=root/label;shutil.copytree(d,cp);pk=cp/('base-pack-'+sha(raw).hex());ik=cp/('base-index-'+sha(ix).hex())
  if label=='missing-index':ik.unlink()
  elif label=='bad-index-digest':ik.write_bytes(ix[:-1]+bytes([ix[-1]^1]))
  elif label=='missing-pack':pk.unlink()
  elif label=='truncated-pack':pk.write_bytes(raw[:-1])
  elif label=='bad-header':pk.write_bytes(bytes([raw[0]^1])+raw[1:])
  elif label=='symlink-pack':pk.unlink();pk.symlink_to(d/pk.name)
  elif label=='hardlink-pack':os.link(pk,cp/'alias')
  run('export-pinned',cp,t0.hex(),'src/main.txt',ok=False);run('scrub',cp,t0.hex(),ok=False)
  result['checks'].append(label);shutil.rmtree(cp)
 # Actual duplicate initial data is stored once; empty-only fixtures have
 # header-only pack, zero-entry index, and canonical empty tree.
 for label,assets in [('duplicate-assets',{'a':b'A'*B,'b':b'A'*B,'c':b''}),('empty-assets',{'a':b'','b':b''})]:
  cp=root/label;fixture(cp,id);r=root/'small-extra';r.write_bytes(enroll(assets));t=parse(run('enroll',cp,r));check(cp,assets,id,bytes(32),r.read_bytes(),t)
  assert len(base_pack(assets)[2])==(1 if label=='duplicate-assets' else 0)
  result['checks'].append(label);shutil.rmtree(cp)
 shared=root/'shared-leaf';fixture(shared,id);x=b'A'*B+b'B'*B;y=b'A'*B+b'C'*B;assets={'a':x,'b':y};r=root/'shared-req';r.write_bytes(enroll(assets));t=parse(run('enroll',shared,r));check(shared,assets,id,bytes(32),r.read_bytes(),t)
 raw,guide,loc=base_pack(assets);assert len(raw)==8+3*B and sum(n>0 for _,n,_ in loc.values())==3
 result['checks'].append('shared initial leaf deduplicates across different assets');shutil.rmtree(shared)
 rows=[('assets/a.bin',B-5,b'Z'*11),('assets/b.bin',B-2,b'Y'*7),('src/main.txt',0,b'Q')];pr=patch(rows);q=root/'patch';q.write_bytes(pr);after=apply(small,rows)
 for seam in ('request','partial-tree','between-assets','map','nodes','manifest','objects-sync','head-stage','head-rename','head-sync'):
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
  target='assets/b.bin' if cold else 'src/main.txt';_,nodes=tree(small[target]);h=next(iter(nodes));corrupt_initial(cp,small,h)
  if not cold:(cp/('node-'+h.hex())).write_bytes(nodes[h])
  one=root/'one';one.write_bytes(patch([('src/main.txt',0,b'X')]))
  if cold:
   new=parse(run('patch',cp,t0.hex(),one,''));run('scrub',cp,new.hex(),ok=False)
   assert run('export',cp,new.hex(),'src/main.txt')==b'Xbcde'
  else:run('patch',cp,t0.hex(),one,'',ok=False);check_head(cp,t0)
  result['checks'].append(f'corrupt-cold={cold}');shutil.rmtree(cp)
 # Repeated overlapping shifts within one leaf, deep chain reset, no-op,
 # reversion to initial packed storage, and alternate path dedup.
 deep=root/'deep';fixture(deep,id);BASE={'a':random.Random(31).randbytes(B*2+7),'b':random.Random(32).randbytes(B+3),'z':b'x'*4096}
 first=enroll(BASE);req.write_bytes(first);ds=BASE;dt=parse(run('enroll',deep,req));history=[(dt,ds,bytes(32),first)];raw,ix,loc=base_pack(BASE)
 depths=[]
 for i in range(1,11):
  rows=[('a',100+i,bytes([i])*17),('z',i,bytes([i]))];pr=patch(rows);q.write_bytes(pr);parent=dt;dt=parse(run('patch',deep,dt.hex(),q,''));ds=apply(ds,rows);check(deep,ds,id,parent,pr,dt)
  history.append((dt,ds,parent,pr));leaf=tree(ds['a'][:B])[0];w,depth=resolve_node(deep,raw,loc,leaf);depths.append(depth)
 assert depths==[1,2,3,4,0,1,2,3,4,0],depths
 result['checks'].append('bounded four-delta chain materializes fifth leaf, all history raw')
 # Keep one delta descendant after materialization for malformed physical tests.
 row=[('a',112,b'W'*17)];pr=patch(row);q.write_bytes(pr);parent=dt;dt=parse(run('patch',deep,dt.hex(),q,''));ds=apply(ds,row);check(deep,ds,id,parent,pr,dt);history.append((dt,ds,parent,pr))
 target=tree(ds['a'][:B])[0];record=(deep/('node-'+target.hex())).read_bytes();assert record[:8]==b'PBMDEL1\0'
 base=record[8:40];rq=record[40:72]
 for label,change in [
  ('self-cycle',lambda w:w.__setitem__(slice(8,40),target)),('missing-base',lambda w:w.__setitem__(slice(8,40),b'Z'*32)),
  ('bad-request',lambda w:w.__setitem__(slice(40,72),b'Z'*32)),('leaf-position',lambda w:w.__setitem__(slice(72,80),u64(1))),
  ('overflow-position',lambda w:w.__setitem__(slice(72,80),u64(2**64-1))),('wrong-total',lambda w:w.__setitem__(slice(80,88),u64(0))),
  ('declared-zero',lambda w:w.__setitem__(slice(88,96),u64(0))),('declared-five',lambda w:w.__setitem__(slice(88,96),u64(5))),
  ('wrong-depth',lambda w:w.__setitem__(slice(88,96),u64(2))),('wrong-path',lambda w:w.__setitem__(slice(100,None),b'b')),
  ('trailing',lambda w:w.extend(b'X')),('truncated',lambda w:w.__delitem__(slice(99,None)))]:
  cp=root/('delta-'+label);shutil.copytree(deep,cp);bad=bytearray(record);change(bad);(cp/('node-'+target.hex())).write_bytes(bad)
  for cmd in [('export-pinned',cp,dt.hex(),'a'),('scrub',cp,dt.hex()),('diff-pinned',cp,parent.hex(),dt.hex())]:assert not run(*cmd,ok=False)
  assert run('export-pinned',cp,dt.hex(),'b')==ds['b'];check_head(cp,dt);result['checks'].append('delta-'+label);shutil.rmtree(cp)
 for label in ('missing-request','mutated-request','symlink-request','hardlink-request','missing-materialized-base','two-node-cycle','valid-other-request'):
  cp=root/('delta-'+label);shutil.copytree(deep,cp);rp=cp/('request-'+rq.hex());bp=cp/('node-'+base.hex())
  if label=='missing-request':rp.unlink()
  elif label=='mutated-request':w=rp.read_bytes();rp.write_bytes(w[:-1]+bytes([w[-1]^1]))
  elif label=='symlink-request':rp.unlink();rp.symlink_to(deep/rp.name)
  elif label=='hardlink-request':os.link(rp,cp/'request-alias')
  elif label=='missing-materialized-base':bp.unlink()
  elif label=='two-node-cycle':
   assert not bp.read_bytes().startswith(b'PBMDEL1\0')
   w=bytearray(record);w[8:40]=target;bp.write_bytes(w)
  elif label=='valid-other-request':
   bad=patch([('a',B+10,b'x')]);rh=sha(bad);(cp/('request-'+rh.hex())).write_bytes(bad);w=bytearray(record);w[40:72]=rh;(cp/('node-'+target.hex())).write_bytes(w)
  assert not run('export-pinned',cp,dt.hex(),'a',ok=False);assert not run('scrub',cp,dt.hex(),ok=False)
  assert run('export-pinned',cp,dt.hex(),'b')==ds['b']
  # For the missing request, independently update cold b while retaining
  # the damaged a tree. The subsequent full scrub must still refuse.
  if label=='missing-request':
   one=root/'one-cold';one.write_bytes(patch([('b',0,b'R')]))
   new=parse(run('patch',cp,dt.hex(),one,''));assert run('export-pinned',cp,new.hex(),'b')==b'R'+ds['b'][1:]
   assert not run('scrub',cp,new.hex(),ok=False)
  result['checks'].append('delta-'+label);shutil.rmtree(cp)
 # A syntactically canonical request with altered bytes but a recomputed
 # address must fail final canonical leaf authentication.
 cp=root/'delta-other-payload';shutil.copytree(deep,cp);bad=patch([('a',112,b'Z'*17)]);rh=sha(bad);(cp/('request-'+rh.hex())).write_bytes(bad);w=bytearray(record);w[40:72]=rh;(cp/('node-'+target.hex())).write_bytes(w)
 assert not run('export-pinned',cp,dt.hex(),'a',ok=False);result['checks'].append('delta-alternate-authenticated-request-wrong-content');shutil.rmtree(cp)
 # No-op retains the tree and writes no new node; cross-leaf overlapping
 # edits and exact reversion reuse existing authenticated representations.
 for label,rows in [('noop',[('a',112,ds['a'][112:129])]),('cross',[('a',B-3,b'K'*11)]),('overlap',[('a',B+2,b'Q'*7)]),('revert',[('a',0,BASE['a'])])]:
  pr=patch(rows);q.write_bytes(pr);parent=dt;before_nodes={x.name for x in deep.glob('node-*')};dt=parse(run('patch',deep,dt.hex(),q,''));ds=apply(ds,rows)
  check(deep,ds,id,parent,pr,dt);history.append((dt,ds,parent,pr))
  if label=='noop':assert before_nodes=={x.name for x in deep.glob('node-*')}
  if label=='revert':assert tree(ds['a'])[0]==tree(BASE['a'])[0]
  result['checks'].append('delta-'+label)
 for t,x,prev,r in history:check(deep,x,id,prev,r,t)
 result['checks'].append('deep overlapping no-op/cross-leaf/reverted all generations')
 # Actual two-source fixture, each asset 16MiB and one source record; exact
 # historical map/tree and every historical raw export independently checked.
 big=root/'big';fixture(big,id);seed=a.seed.read_bytes();assert len(seed)==16<<20
 xs={'assets/a.bin':seed,'assets/b.bin':bytes(x^0x5a for x in seed),'src/code.txt':b'x'*4096}
 BASE=xs;first=enroll(xs);req.write_bytes(first);t=parse(run('enroll',big,req));check(big,xs,id,bytes(32),first,t);initial=size(big);history=[(t,xs,bytes(32),first)];measured=[]
 for i in range(1,6):
  off=(len(seed)//5*i+4096)%(len(seed)-4096)
  rows=[('assets/a.bin',off,bytes(x^0xa5 for x in xs['assets/a.bin'][off:off+4096])),('assets/b.bin',off,bytes(x^0xa5 for x in xs['assets/b.bin'][off:off+4096])),('src/code.txt',i,b'y')]
  pr=patch(rows);q.write_bytes(pr);old=t;out=run('patch',big,old.hex(),q,'');t=parse(out);xs=apply(xs,rows);check(big,xs,id,old,pr,t);history.append((t,xs,old,pr));measured.append({'generation':t.hex(),'old_node_bytes':int(out.split()[2]),'retained_bytes':size(big)})
 for t,x,prev,r in history:check(big,x,id,prev,r,t)
 result['multi_asset_actual']={'initial_bytes':initial,'final_bytes':size(big),'generations':len(history),'all_file_hash_checks':len(history)*len(xs),'edits':measured}
 result['checks'].append('two actual 16MiB assets and source, 6 generations')
result['verified']=True;a.report.write_text(json.dumps(result,indent=2)+'\n');print(len(result['checks']),'checks verified',result['multi_asset_actual'])
