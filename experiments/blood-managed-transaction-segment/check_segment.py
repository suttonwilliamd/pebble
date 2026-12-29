#!/usr/bin/env python3
"""Isolated multi-file managed snapshot oracle, exact roots, failed recovery.
No live repository or protected authority."""
import argparse,hashlib,json,os,pathlib as P,random,select,shutil,struct,subprocess as S,tempfile
p=argparse.ArgumentParser();p.add_argument('binary',type=P.Path);p.add_argument('--seed',type=P.Path,required=True);p.add_argument('--report',type=P.Path,required=True);a=p.parse_args()
exe=a.binary.resolve();from segment_oracle import *
def corrupt_initial(d,xs,h):
 raw,ix,loc=base_pack(xs);f=d/('base-pack-'+sha(raw).hex());o,n,_=loc[h];assert n>0
 with f.open('r+b') as g:g.seek(o+n-1);b=g.read(1);g.seek(o+n-1);g.write(bytes([b[0]^1]))
def run(*args,ok=True):
 q=S.run([exe,*map(str,args)],capture_output=True,timeout=120)
 assert (q.returncode==0)==ok,(q.args,q.returncode,q.stdout[:100],q.stderr)
 return q.stdout
def fixture(d,id):
 d.mkdir(mode=0o700);(d/'EXPERIMENT').write_bytes(b'PBMF-FIXTURE-v5\0'+id);(d/'guard').touch()
def check_head(d,t):assert (d/'HEAD').read_bytes()==t
def check(d,xs,id,prev,req,t):
 h=check_physical(d,xs,id,prev,req,t)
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
 for seam in ('request','partial-tree','between-assets','map','segment-before','segment-staged','segment-installed','segment-verified','nodes','manifest','objects-sync','head-stage','head-rename','head-sync'):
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
 first=enroll(BASE);req.write_bytes(first);ds=BASE;dt=parse(run('enroll',deep,req));check(deep,ds,id,Z,first,dt);history=[(dt,ds,bytes(32),first)];raw,ix,loc=base_pack(BASE)
 depths=[]
 for i in range(1,11):
  rows=[('a',100+i,bytes([i])*17),('z',i,bytes([i]))];pr=patch(rows);q.write_bytes(pr);parent=dt;dt=parse(run('patch',deep,dt.hex(),q,''));ds=apply(ds,rows);check(deep,ds,id,parent,pr,dt)
  history.append((dt,ds,parent,pr));leaf=tree(ds['a'][:B])[0];w,depth=resolve_node(deep,raw,loc,leaf);depths.append(depth)
 assert depths==[1,2,3,4,0,1,2,3,4,0],depths
 result['checks'].append('bounded four-delta chain materializes fifth leaf, all history raw')
 # Keep one delta descendant after materialization for malformed physical tests.
 row=[('a',112,b'W'*17)];pr=patch(row);q.write_bytes(pr);parent=dt;dt=parse(run('patch',deep,dt.hex(),q,''));ds=apply(ds,row);check(deep,ds,id,parent,pr,dt);history.append((dt,ds,parent,pr))
 target=tree(ds['a'][:B])[0];cat,_=physical_catalog(deep,dt);record=cat[target][1];assert record[:8]==b'PBMDEL1\0'
 base=record[8:40];rq=record[40:72]
 for label,change in [
  ('self-cycle',lambda w:w.__setitem__(slice(8,40),target)),('missing-base',lambda w:w.__setitem__(slice(8,40),b'Z'*32)),
  ('bad-request',lambda w:w.__setitem__(slice(40,72),b'Z'*32)),('leaf-position',lambda w:w.__setitem__(slice(72,80),u64(1))),
  ('overflow-position',lambda w:w.__setitem__(slice(72,80),u64(2**64-1))),('wrong-total',lambda w:w.__setitem__(slice(80,88),u64(0))),
  ('declared-zero',lambda w:w.__setitem__(slice(88,96),u64(0))),('declared-five',lambda w:w.__setitem__(slice(88,96),u64(5))),
  ('wrong-depth',lambda w:w.__setitem__(slice(88,96),u64(2))),('wrong-path',lambda w:w.__setitem__(slice(100,None),b'b')),
  ('trailing',lambda w:w.extend(b'X')),('truncated',lambda w:w.__delitem__(slice(99,None)))]:
  cp=root/('delta-'+label);shutil.copytree(deep,cp);bad=bytearray(record);change(bad);same_len=len(bad)==len(record);mutate_record(cp,dt,target,change)
  for cmd in [('export-pinned',cp,dt.hex(),'a'),('scrub',cp,dt.hex()),('diff-pinned',cp,parent.hex(),dt.hex())]:assert not run(*cmd,ok=False)
  if same_len:assert run('export-pinned',cp,dt.hex(),'b')==ds['b']
  check_head(cp,dt);result['checks'].append('delta-'+label);shutil.rmtree(cp)
 # Request/data now live in a segment. Missing/linked segment blocks
 # that catalog; historical pin before it remains readable. Corrupt only
 # request payload: cold unrelated reads can continue, scrub refuses.
 for label in ('missing-segment','symlink-segment','hardlink-segment','mutated-request','missing-materialized-base-segment','two-node-cycle','valid-other-request'):
  cp=root/('delta-'+label);shutil.copytree(deep,cp);cat,segs=physical_catalog(cp,dt);rp,w,m,q0,recs=segs[-1];bp=cat[base][4]
  if label=='missing-segment':rp.unlink()
  elif label=='symlink-segment':rp.unlink();rp.symlink_to(deep/rp.name)
  elif label=='hardlink-segment':os.link(rp,cp/'segment-alias')
  elif label=='mutated-request':
   count,ml,rl=struct.unpack_from('>III',w,8);off=20+40*count+ml;bad=bytearray(w);bad[off+rl-1]^=1;rp.write_bytes(bad)
  elif label=='missing-materialized-base-segment':bp.unlink()
  elif label=='two-node-cycle':
   # Older node points to later address. Earlier-only dependency rule refuses.
   mutate_record(cp,dt,base,lambda w:w.__setitem__(slice(None),record[:8]+target+record[40:]+bytes(len(w)-len(record))))
  elif label=='valid-other-request':mutate_record(cp,dt,target,lambda w:w.__setitem__(slice(40,72),sha(patch([('a',B+10,b'x')]))))
  assert not run('export-pinned',cp,dt.hex(),'a',ok=False);assert not run('scrub',cp,dt.hex(),ok=False)
  if label in ('mutated-request','valid-other-request','two-node-cycle'):
   assert run('export-pinned',cp,dt.hex(),'b')==ds['b']
  if label=='mutated-request':
   one=root/'one-cold';one.write_bytes(patch([('b',0,b'R')]))
   new=parse(run('patch',cp,dt.hex(),one,''));assert run('export-pinned',cp,new.hex(),'b')==b'R'+ds['b'][1:]
   assert not run('scrub',cp,new.hex(),ok=False)
  if label in ('missing-segment','symlink-segment','hardlink-segment'):
   assert run('export-pinned',cp,parent.hex(),'b')==ds['b']
  result['checks'].append('delta-'+label);shutil.rmtree(cp)
 # Rehash a valid alternate request, descriptor and segment/gen together.
 # Final canonical leaf address must still refuse wrong bytes.
 cp=root/'delta-other-payload';shutil.copytree(deep,cp);bad=patch([('a',112,b'Z'*17)]);rh=sha(bad)
 def other_request(records):
  k,w=records[target];w=bytearray(w);w[40:72]=rh;records[target]=(k,bytes(w))
 forged=forge_latest(cp,dt,mut_records=other_request,mut_req=lambda _:bad)
 assert not run('export-pinned',cp,forged.hex(),'a',ok=False);result['checks'].append('delta-alternate-authenticated-request-wrong-content');shutil.rmtree(cp)
 # Rehashed malformed authenticated directories and map/request bindings.
 for label,mut in [('count',lambda w:w.__setitem__(slice(8,12),u32(8193))),('kind',lambda w:w.__setitem__(slice(52,56),u32(3))),('zero-length',lambda w:w.__setitem__(slice(56,60),u32(0))),('oversize',lambda w:w.__setitem__(slice(56,60),u32(2**32-1))),('duplicate',lambda w:w.__setitem__(slice(60,92),w[20:52])),('trailing',lambda w:w.extend(b'X'))]:
  cp=root/('seg-'+label);shutil.copytree(deep,cp);u=forge_latest(cp,dt,mut_index=mut)
  assert not run('export-pinned',cp,u.hex(),'a',ok=False);assert not run('scrub',cp,u.hex(),ok=False)
  assert run('export-pinned',cp,parent.hex(),'b')==ds['b'];result['checks'].append('segment-index-'+label);shutil.rmtree(cp)
 # Duplicate canonical node from an ancestor in a newly rehashed segment.
 cp=root/'seg-duplicate-ancestor';shutil.copytree(deep,cp);cat,_=physical_catalog(cp,dt)
 kind,wire,_,_,_,_,_=cat[base];u=forge_latest(cp,dt,mut_records=lambda rr:rr.update({base:(kind,wire)}))
 assert not run('export-pinned',cp,u.hex(),'a',ok=False);result['checks'].append('segment-duplicate-ancestor');shutil.rmtree(cp)
 # Same-generation base/future dependency is impossible in an actual patch.
 cp=root/'seg-same-generation';shutil.copytree(deep,cp)
 # Make the alternate base genuinely address-valid and change only bytes
 # overwritten by the selected request, so final SHA alone cannot catch it.
 raw_leaf=bytearray(tree(ds['a'][:B])[1][target]);raw_leaf[28+112]^=1;raw_leaf=bytes(raw_leaf);fake=sha(raw_leaf)
 assert fake not in cat
 def same_generation(rr):
  k,w=rr[target];w=bytearray(w);w[8:40]=fake;rr[target]=(k,bytes(w));rr[fake]=(1,raw_leaf)
 u=forge_latest(cp,dt,mut_records=same_generation)
 rr=S.run([exe,'export-pinned',str(cp),u.hex(),'a'],capture_output=True,timeout=30)
 assert rr.returncode and not rr.stdout and b'future-node' in rr.stderr,rr.stderr
 result['checks'].append('segment-same-generation-dependency');shutil.rmtree(cp)
 # Caller may not use an orphan/future generation absent from published ancestry.
 cp=root/'seg-orphan-pin';shutil.copytree(deep,cp);(cp/'HEAD').write_bytes(parent)
 assert not run('export-pinned',cp,dt.hex(),'a',ok=False);assert not run('diff-pinned',cp,parent.hex(),dt.hex(),ok=False)
 assert run('export-pinned',cp,parent.hex(),'b')==ds['b'];result['checks'].append('not-ancestor-pin');shutil.rmtree(cp)
 # Forged older map points at a real newer canonical leaf. The head chain
 # has correct new hashes; old pinned export must refuse absent older node,
 # and cross-pin diff must reject the newer slot for the older endpoint.
 cp=root/'future-pin';fixture(cp,id);xs0={'a':b'a'*B};req0=root/'fp0';req0.write_bytes(enroll(xs0));t0f=parse(run('enroll',cp,req0));check(cp,xs0,id,Z,req0.read_bytes(),t0f)
 q1=root/'fp1';q1.write_bytes(patch([('a',0,b'b')]));t1f=parse(run('patch',cp,t0f.hex(),q1,''));xs1=apply(xs0,[('a',0,b'b')]);check(cp,xs1,id,t0f,q1.read_bytes(),t1f)
 q2=root/'fp2';q2.write_bytes(patch([('a',0,b'c')]));t2f=parse(run('patch',cp,t1f.hex(),q2,''));xs2=apply(xs1,[('a',0,b'c')]);check(cp,xs2,id,t1f,q2.read_bytes(),t2f)
 # Reuse valid second segment, alter first map to second leaf, and rewire tip.
 (cp/'HEAD').write_bytes(t1f);u=forge_latest(cp,t1f,mut_map=lambda _:map_wire(xs2))
 oldg=(cp/('gen-'+t2f.hex())).read_bytes();ng=oldg[:40]+u+oldg[72:];v=sha(ng);(cp/('gen-'+v.hex())).write_bytes(ng);(cp/'HEAD').write_bytes(v)
 assert not run('export-pinned',cp,u.hex(),'a',ok=False);assert run('export-pinned',cp,v.hex(),'a')==xs2['a']
 # Compare against a distinct real root; equal subtree hashes intentionally
 # skip demand, so choose genesis vs forged old pin plus full scrub.
 assert not run('diff-pinned',cp,t0f.hex(),u.hex(),ok=False);assert not run('scrub',cp,v.hex(),ok=False)
 result['checks'].append('older-pin-future-node-refused');shutil.rmtree(cp)
 # Bounded ancestry: exact no-op patch request creates a new generation,
 # reuses the single deterministic empty-node segment. 128 gens allowed,
 # 129th refused without publication; pinned genesis still accessible.
 cp=root/'ancestry-cap';fixture(cp,id);smallcap={'a':b'x'};rq0=root/'cap-enroll';rq0.write_bytes(enroll(smallcap));ct=parse(run('enroll',cp,rq0));genesis=ct
 rq1=root/'cap-patch';rq1.write_bytes(patch([('a',0,b'x')]))
 for j in range(127):ct=parse(run('patch',cp,ct.hex(),rq1,''))
 assert len(list(cp.glob('gen-*')))==128 and len(list(cp.glob('segment-*')))==1
 run('patch',cp,ct.hex(),rq1,'',ok=False);check_head(cp,ct);assert run('export-pinned',cp,genesis.hex(),'a')==b'x'
 assert run('export-pinned',cp,ct.hex(),'a')==b'x';result['checks'].append('128-generation-bound-refuses-129th');shutil.rmtree(cp)
 # No-op retains the tree and writes no new node; cross-leaf overlapping
 # edits and exact reversion reuse existing authenticated representations.
 for label,rows in [('noop',[('a',112,ds['a'][112:129])]),('cross',[('a',B-3,b'K'*11)]),('overlap',[('a',B+2,b'Q'*7)]),('revert',[('a',0,BASE['a'])])]:
  pr=patch(rows);q.write_bytes(pr);parent=dt;before_nodes=set(physical_catalog(deep,dt)[0]);dt=parse(run('patch',deep,dt.hex(),q,''));ds=apply(ds,rows)
  check(deep,ds,id,parent,pr,dt);history.append((dt,ds,parent,pr))
  if label=='noop':assert before_nodes==set(physical_catalog(deep,dt)[0])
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
