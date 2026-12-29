#!/usr/bin/env python3
"""Differential append-only IV04 prototype, actual historical fixture plus adversarial synthetic tests."""
import pathlib as pl,sys,subprocess,tempfile,shutil,json,hashlib,struct,random,time,statistics,os
P=pl.Path;exe=P(sys.argv[1]).resolve();bench=P(sys.argv[2]).resolve();output=P(sys.argv[3]);sys.path.insert(0,sys.argv[4])
from packset_oracle import *
from iv01_oracle import astr, proof, proofwire
cases=[]
def packnames(d):return [p.stem[5:] for p in sorted(d.glob('*.pack'))]
def native_set(d):
 r=subprocess.run([exe,'packset',d,'both',*packnames(d)],capture_output=True,timeout=160)
 assert r.returncode==0,r.stderr
 verify_output(d,r,'both');return r
def frame_save(meta,w):
 a=address(w);p=meta/f'ic-{a[0]}-{a[1:].hex()}.bin'
 if p.exists():assert p.read_bytes()==w
 else:p.write_bytes(w)
 return p
def prepare(base,metadata,old):
 metadata.mkdir();old.mkdir();base_result=native_set(base);oroot,sroot=roots(base_result)
 for line in base_result.stdout.decode().splitlines()[1:]:
  typ,*args=line.split()
  if typ in ('node','segment','receipt'):frame_save(metadata,bytes.fromhex(args[0]))
 for f in sorted(base.glob('*.pack')):
  data=f.read_bytes();r=subprocess.run([exe,f,f.stem[5:]],capture_output=True,timeout=90);assert r.returncode==0,r.stderr
  for line in r.stdout.decode().splitlines():
   k,h=line.split();frame_save(metadata,bytes.fromhex(h))
  shutil.copyfile(f,old/f'pack-{sha(data).hex()}.pack')
 return oroot,sroot,base_result
def build_archive(meta,dest):
 frames=[]
 for p in meta.glob('ic-*.bin'):
  _,kind,digest=p.stem.split('-');a=bytes([int(kind)])+bytes.fromhex(digest);w=p.read_bytes();assert address(w)==a
  frames.append((a,w))
 frames.sort();assert frames
 idx=[];payload=[];offsets={};at=12+45*len(frames)
 for a,w in frames:
  idx.append(a+u64(at)+u32(len(w)));payload.append(w);offsets[a]=at;at+=len(w)
 dest.write_bytes(b'PBIV04I1'+u32(len(frames))+b''.join(idx)+b''.join(payload));return offsets
def roots(r):
 h=r.stdout.decode().splitlines()[0].split();return bytes([int(h[-3])])+bytes.fromhex(h[-4]),bytes([int(h[-1])])+bytes.fromhex(h[-2])
def extend(old_roots,meta,old,new,valid=True,name='extension',mode='extend'):
 o,s=old_roots;r=subprocess.run([exe,mode,astr(o),astr(s),meta,old,new,'both',*packnames(new)],capture_output=True,timeout=160)
 if valid:assert r.returncode==0,(name,r.returncode,r.stderr[:500])
 else:assert r.returncode!=0 and not r.stdout,(name,r.returncode,r.stdout[:300],r.stderr)
 cases.append({'case':name,'status':'pass','diagnostic':r.stderr.decode().strip()})
 return r
def compare(base,new,r):
 bo,bf,bc,bd,bl,bphys,binf=parse_packs(base);no,nf,nc,nd,nl,nphys,ninf=parse_packs(new)
 full={**bo,**no};assert all(bo[x]==no[x] for x in bo.keys()&no.keys());parsed,total=graph(full,'both')
 # Baseline old receipt primary preserved even if new body hash sorts first.
 full_rec=[];new_rec=[];old_rec=[]
 for id,w in sorted(full.items()):
  sa,ra,off,stored,raw,codec=(bf[id] if id in bo else nf[id]);rr=receipt(id,sa,ra,off,stored,raw,codec,1,sha(b'PBIV03-semantic-envelope-v1\0'+w),parsed[id][1]);full_rec.append((id,rr))
  if id in bo:old_rec.append(rr)
  else:new_rec.append(rr)
 oroot,on=rebuild([leaf(1,k,1,2,address(w)[1:]) for k,w in full_rec]);sroot,sn=rebuild(bl+nl)
 actual=roots(r);assert actual==(oroot,sroot),(actual,(oroot,sroot))
 lines=r.stdout.decode().splitlines();h=lines[0].split();metrics=list(map(int,h[1:-4]));assert len(metrics)==13
 new_count,dup_count,copies,segments,physical,inflated,reconstructed,old_objects,old_packs,old_bytes,old_raw,metadata_count,metadata_bytes=metrics
 assert (new_count,copies,segments,physical,inflated)==(len(no.keys()-bo.keys()),len(nc),len(nd),nphys,ninf)
 assert dup_count==sum(id in bo for id,_,_ in nc)
 assert [bytes.fromhex(x.split()[1]) for x in lines if x.startswith('receipt ')]==new_rec
 assert [bytes.fromhex(x.split()[1]) for x in lines if x.startswith('segment ')]==nd
 actual_copies=[(bytes([int(t[1])])+bytes.fromhex(t[2]),b'\1'+bytes.fromhex(t[3]),b'\7'+bytes.fromhex(t[4])) for t in [x.split() for x in lines if x.startswith('copy ')]]
 assert actual_copies==nc
 # All final reachable updated map nodes have exact canonical bytes.
 nodes={address(w):w for w in [bytes.fromhex(x.split()[1]) for x in lines if x.startswith('node ')]}
 prior_o,prior_on=rebuild([leaf(1,id,1,2,address(w)[1:]) for id,w in full_rec if id in bo])
 prior_s,prior_sn=rebuild(bl)
 allnodes={**prior_on,**prior_sn,**nodes}
 assert all(allnodes[k]==w for k,w in {**on,**sn}.items())
 assert old_objects<=len(bo)+dup_count and old_packs<=len(bd)
 v={'new_objects':new_count,'old_duplicate_copies':dup_count,'new_copies':copies,'new_segments':segments,'new_physical_bytes':physical,'new_raw_bytes':inflated,'new_manifest_reconstruction_bytes':reconstructed,'old_objects_demanded':old_objects,'old_segments_read':old_packs,'old_physical_bytes_read':old_bytes,'old_raw_bytes_demanded':old_raw,'metadata_frames_read':metadata_count,'metadata_bytes_read':metadata_bytes,'total_old_segments':len(bd),'total_old_physical_bytes':bphys,'total_old_objects':len(bo),'strict_all_manifest_bytes':total,'complete_objects':len(full),'object_root':oroot.hex(),'segment_root':sroot.hex(),'output_sha256':sha(r.stdout).hex()}
 cases[-1].update(v);return v
def same_outputs(a,b):
 la=a.stdout.splitlines();lb=b.stdout.splitlines()
 ha=la[0].split();hb=lb[0].split()
 # old physical bytes read is intentionally different. Everything else,
 # including output roots and each emitted frame, must match exactly.
 assert len(ha)==len(hb)==18 and ha[:10]==hb[:10] and ha[11:]==hb[11:] and la[1:]==lb[1:]
def record_at(pack,id):
 raw=pack.read_bytes();n=int.from_bytes(raw[8:12],'big');at=12
 for _ in range(n):
  stored=int.from_bytes(raw[at+42:at+50],'big')
  if raw[at:at+33]==id:return at,at+50,stored
  at+=50+stored
 return None
def actual_check(base,new,meta,old,roots0,case,archive):
 a=extend(roots0,'@'+str(archive),old,new,name=case+'-whole');whole=compare(base,new,a)
 b=extend(roots0,'@'+str(archive),old,new,name=case+'-range',mode='extend-range');selective=compare(base,new,b);same_outputs(a,b)
 expected_bytes_whole=whole['old_physical_bytes_read'];expected_bytes_range=selective['old_physical_bytes_read']
 assert expected_bytes_range>0 and whole['old_objects_demanded']==selective['old_objects_demanded']
 # Strict full native baseline independent from extension, full physical copies
 # and semantic graph. No old/new duplicates for the actual workloads.
 combined=base.parent/(case+'-combined');combined.mkdir()
 for f in list(base.glob('*.pack'))+list(new.glob('*.pack')):shutil.copyfile(f,combined/f.name)
 strict=native_set(combined);assert roots(strict)==roots(a)==roots(b)
 # Strict independent parser already compared exact full receipt roots in
 # compare(), and native full set here gives separate physical qualification.
 shutil.rmtree(combined)
 cases[-1]['strict_whole_roots_equal']=True;cases[-1]['whole_old_physical_bytes']=expected_bytes_whole;cases[-1]['range_old_physical_bytes']=expected_bytes_range
 return a,b,whole,selective
def paired(name,prior,old,new,archive,expected,seed,n):
 commands={mode:[exe,mode,astr(prior[0]),astr(prior[1]),'@'+str(archive),old,new,'both',*packnames(new)] for mode in ['extend','extend-range']}
 want={'extend':expected[0].stdout,'extend-range':expected[1].stdout}
 def once(m):
  start=time.perf_counter_ns();p=subprocess.run(commands[m],capture_output=True,timeout=160);elapsed=time.perf_counter_ns()-start
  assert p.returncode==0 and p.stdout==want[m],(m,p.stderr[:100]);return elapsed/1e9
 warm={m:once(m) for m in commands};rand=random.Random(seed);pairs=[]
 for i in range(n):
  order=list(commands);rand.shuffle(order);values={m:once(m) for m in order};pairs.append({'trial':i+1,'order':order,**values})
 stats={m:{'median_s':statistics.median(p[m] for p in pairs),'min_s':min(p[m] for p in pairs),'max_s':max(p[m] for p in pairs)} for m in commands}
 stats['median_paired_reduction']=statistics.median(1-p['extend-range']/p['extend'] for p in pairs)
 stats['range_wins']=sum(p['extend-range']<p['extend'] for p in pairs);stats['median_ratio']=stats['extend']['median_s']/stats['extend-range']['median_s']
 return {'name':name,'scope':'same compiled native fixture-only incremental extension; whole old segments vs authenticated record range only. Different cold checking contract; no Git or production claim. Identical verified roots/receipt bytes, timing excludes prep and strict whole-audit, includes startup/output/verification of demanded data. Warm fixture, single-CPU affinity, serial randomized.','warmups':warm,'pairs':pairs,'stats':stats,'verified':True}
# Same single CPU both modes, avoids uncontrolled migration; raw all trials saved.
cpu=min(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpu})
seed=int(sys.argv[5]) if len(sys.argv)>5 else 318
timing=[]
with tempfile.TemporaryDirectory(prefix='iv04-range-') as td:
 td=P(td)
 def d(name):p=td/name;p.mkdir();return p
 # Unrequested old chunk in same segment as demanded old chunk/commit.
 base=d('base');new=d('new');a=typed(1,b'demanded');cold=typed(1,b'cold-in-touched-pack');b=typed(1,b'edit')
 p=page([(a[0],8)]);m=manifest([(p[0],8)],8,sha(b'demanded'));t=tree([(b'f',0,m[0])]);c=typed(5,t[0]+u32(0)+ident())
 f=add_pack(base,[e(a),e(cold),e(p),e(m),e(t),e(c)])
 p2=page([(a[0],8),(b[0],4)]);m2=manifest([(p2[0],12)],12,sha(b'demandededit'));t2=tree([(b'f',0,m2[0])]);c2=typed(5,t2[0]+u32(1)+c[0]+ident());add_pack(new,[e(b),e(p2),e(m2),e(t2),e(c2)])
 meta=td/'meta';old=td/'old';o,s,_=prepare(base,meta,old);arch=td/'archive';build_archive(meta,arch)
 whole=extend((o,s),'@'+str(arch),old,new,name='same-segment-baseline');compare(base,new,whole)
 select=extend((o,s),'@'+str(arch),old,new,name='same-segment-selective',mode='extend-range');compare(base,new,select);same_outputs(whole,select)
 packfile=next(old.glob('*.pack'));original=packfile.read_bytes()
 at,off,stored=record_at(f,cold[0]);buf=bytearray(original);buf[off]^=1;packfile.write_bytes(buf)
 corrupt=extend((o,s),'@'+str(arch),old,new,name='cold-in-touched-pack-explicit-contract',mode='extend-range');assert corrupt.stdout==select.stdout
 extend((o,s),'@'+str(arch),old,new,False,'whole-rejects-cold-in-touched-pack');f.write_bytes(buf)
 strict=subprocess.run([exe,'packset',base,'both',*packnames(base)],capture_output=True,timeout=30);assert strict.returncode!=0 and not strict.stdout
 try:parse_packs(base)
 except AssertionError:pass
 else:raise AssertionError('independent strict parser accepted corrupted pack')
 cases[-1]['independent_full_scrub_rejects']=True;f.write_bytes(original);packfile.write_bytes(original)
 at,off,stored=record_at(f,a[0])
 for label,offset in [('selected-payload',off),('selected-record-header',at+1),('pack-header-magic',0),('pack-header-count',11)]:
  buf=bytearray(original);buf[offset]^=1;packfile.write_bytes(buf);extend((o,s),'@'+str(arch),old,new,False,label,mode='extend-range');packfile.write_bytes(original)
 packfile.write_bytes(original[:-1]);extend((o,s),'@'+str(arch),old,new,False,'truncated-pack',mode='extend-range');packfile.write_bytes(original)
 moved=td/'moved';packfile.rename(moved);extend((o,s),'@'+str(arch),old,new,False,'missing-segment-name',mode='extend-range');moved.rename(packfile)
 foreign=old/'foreign';foreign.write_bytes(b'!');extend((o,s),'@'+str(arch),old,new,False,'foreign-segment-name',mode='extend-range');foreign.unlink()
 # Actual opted-in 16 MiB benchmark base: exact first 4 revisions,
 # actual final binary edit, and alternate source-only fifth edit.
 orig=bench/'blood-large-1/repo';allp=d('all-actual');forig=orig/'.pebble'
 for f in forig.glob('pack-*.pack'):shutil.copyfile(f,allp/f.name)
 objects,_,_,_,_,_,_=parse_packs(allp);parsed,_=graph(objects,'both')
 history=vh.verify(orig,bench/'seed.bin');assert history['historical_file_hash_checks']==330
 fourth=bytes([5])+bytes.fromhex(history['native_commit_ids_newest_first'][1].split(':')[-1])
 closure=set();todo=[fourth]
 while todo:
  x=todo.pop()
  if x in closure:continue
  closure.add(x);todo.extend(parsed[x][1])
 ab=d('actual-base');an=d('actual-new')
 for f in allp.glob('*.pack'):
  raw=f.read_bytes();n=int.from_bytes(raw[8:12],'big');at=12;ids=set()
  for _ in range(n):
   ids.add(raw[at:at+33]);stored=int.from_bytes(raw[at+42:at+50],'big');at+=50+stored
  assert ids<=closure or not ids&closure
  f.rename((ab if ids<=closure else an)/f.name)
 assert len(list(ab.glob('*.pack')))==8 and len(list(an.glob('*.pack')))==2
 am=td/'actual-meta';ao=td/'actual-old';ar,asr,_=prepare(ab,am,ao);arch=td/'actual-archive';offsets=build_archive(am,arch)
 a1,b1,w1,v1=actual_check(ab,an,am,ao,(ar,asr),'actual-binary-edit',arch)
 cases[-1]['independent_history']=history
 timing.append(paired('actual-binary-edit',(ar,asr),ao,an,arch,(a1,b1),seed,15))
 # Source-only synthetic next revision on same authentic actual 4-revision
 # fixture; independently decode tree/manifest and check exact all 66 files.
 sn=d('source-only-new');old_tree=objects[fourth][13:46];old_paths=parsed[old_tree][0];assert len(old_paths)==66
 new_payload=b'# IV04 source-only workload\nprint("hello Pebble")\n'
 cc=typed(1,new_payload);pp=page([(cc[0],len(new_payload))]);mm=manifest([(pp[0],len(new_payload))],len(new_payload),sha(new_payload))
 paths=dict(old_paths);paths['src/file000.py']=mm[0];tt=tree([(path.encode(),0,mid) for path,mid in sorted(paths.items())]);commit=typed(5,tt[0]+u32(1)+fourth+ident())
 add_pack(sn,[e(cc),e(pp),e(mm),e(tt),e(commit)])
 a2,b2,w2,v2=actual_check(ab,sn,am,ao,(ar,asr),'actual-base-source-only-edit',arch)
 new_objects,_,_,_,_,_,_=parse_packs(sn);base_objects,_,_,_,_,_,_=parse_packs(ab)
 new_graph,_=graph({**base_objects,**new_objects},'both')
 after=new_graph[tt[0]][0]
 assert set(after)==set(old_paths)
 checks=[]
 for name in sorted(after):
  old_bytes=b''.join(parsed[old_paths[name]][0]);now_bytes=b''.join(new_graph[after[name]][0])
  assert now_bytes==(new_payload if name=='src/file000.py' else old_bytes)
  checks.append({'path':name,'bytes':len(now_bytes),'sha256':sha(now_bytes).hex(),'changed':name=='src/file000.py'})
 cases[-1]['independent_source_only_tree_hashes']=checks
 cases[-1]['changed_paths']=1;cases[-1]['asset_unchanged_sha256']=next(x['sha256'] for x in checks if x['path']=='assets/scene.bin')
 timing.append(paired('actual-base-source-only-edit',(ar,asr),ao,sn,arch,(a2,b2),seed+1,15))
out={'scope':'explicit caller qualified old roots; authenticated selective ranges, cold corruption within touched segment distinct contract; no authority or production speed claim','cases':cases,'timing':timing,'cpu_affinity':[cpu],'source_binary_sha256':sha(exe.read_bytes()).hex(),'verified':True}
output.write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps({'passed':len(cases),'actual':[{k:v for k,v in c.items() if k not in ['independent_history','independent_source_only_tree_hashes']} for c in cases if c.get('case','').startswith('actual')],'timing':[{x['name']:x['stats']} for x in timing]},indent=2))
