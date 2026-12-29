#!/usr/bin/env python3
"""Differential append-only IV04 prototype, actual historical fixture plus adversarial synthetic tests."""
import pathlib as pl,sys,subprocess,tempfile,shutil,json,hashlib,struct,random,time,statistics,os
P=pl.Path;exe=P(sys.argv[1]).resolve();bench=P(sys.argv[2]).resolve();output=P(sys.argv[3]);sys.path.insert(0,sys.argv[4])
from packset_oracle import *
from iv01_oracle import astr, proof, proofwire
cases=[]
selected_cpu=min(os.sched_getaffinity(0));os.sched_setaffinity(0,{selected_cpu})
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
def extend(old_roots,meta,old,new,valid=True,name='extension'):
 o,s=old_roots;r=subprocess.run([exe,'extend',astr(o),astr(s),meta,old,new,'both',*packnames(new)],capture_output=True,timeout=160)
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
 assert old_bytes<=bphys and old_objects<=len(bo)+dup_count and old_packs<=len(bd)
 v={'new_objects':new_count,'old_duplicate_copies':dup_count,'new_copies':copies,'new_segments':segments,'new_physical_bytes':physical,'new_raw_bytes':inflated,'new_manifest_reconstruction_bytes':reconstructed,'old_objects_demanded':old_objects,'old_segments_read':old_packs,'old_physical_bytes_read':old_bytes,'old_raw_bytes_demanded':old_raw,'metadata_frames_read':metadata_count,'metadata_bytes_read':metadata_bytes,'total_old_segments':len(bd),'total_old_physical_bytes':bphys,'total_old_objects':len(bo),'strict_all_manifest_bytes':total,'complete_objects':len(full),'object_root':oroot.hex(),'segment_root':sroot.hex(),'output_sha256':sha(r.stdout).hex()}
 cases[-1].update(v);return v
with tempfile.TemporaryDirectory(prefix='iv04-') as td:
 td=P(td)
 def d(name):p=td/name;p.mkdir();return p
 # Separately qualified cold orphan, a demanded chunk and an old commit.
 base=d('base');new=d('new');a=typed(1,b'a');cold=typed(1,b'cold-not-demanded');b=typed(1,b'b');p=page([(a[0],1)]);m=manifest([(p[0],1)],1,sha(b'a'));t=tree([(b'f',0,m[0])]);c=typed(5,t[0]+u32(0)+ident())
 add_pack(base,[e(cold)]);add_pack(base,[e(a),e(p),e(m),e(t),e(c)])
 p2=page([(a[0],1),(b[0],1),(a[0],1)]);m2=manifest([(p2[0],3)],3,sha(b'aba'));t2=tree([(b'f',0,m2[0])]);c2=typed(5,t2[0]+u32(1)+c[0]+ident())
 add_pack(new,[e(b),e(a,1),e(p2),e(m2),e(t2),e(c2)])
 meta=td/'meta';old=td/'old';o,s,br=prepare(base,meta,old);r=extend((o,s),meta,old,new,name='base-extension');v=compare(base,new,r);assert v['old_segments_read']<v['total_old_segments'] and v['old_duplicate_copies']==1
 archive=td/'frame-archive';offsets=build_archive(meta,archive);original=archive.read_bytes()
 indexed=extend((o,s),'@'+str(archive),old,new,name='indexed-synthetic-equivalence')
 assert indexed.stdout==r.stdout;compare(base,new,indexed)
 # Index structure is always checked; demanded frame hash still checked.
 def malformed(label,wire):
  archive.write_bytes(wire);extend((o,s),'@'+str(archive),old,new,False,label);archive.write_bytes(original)
 malformed('bad-archive-magic',b'INVALID!'+original[8:])
 malformed('huge-archive-count',original[:8]+u32(200001)+original[12:])
 malformed('zero-archive-count',original[:8]+u32(0)+original[12:])
 malformed('duplicate-index-key',original[:57]+original[12:45]+original[90:])
 malformed('reversed-index-keys',original[:12]+original[57:90]+original[45:57]+original[12:45]+original[90:])
 off=int.from_bytes(original[45:53],'big')
 malformed('index-gap',original[:45]+u64(off+1)+original[53:])
 malformed('index-overlap',original[:45]+u64(off-1)+original[53:])
 malformed('index-length-overflow',original[:53]+u32((1<<32)-1)+original[57:])
 malformed('truncated-archive',original[:-1])
 malformed('trailing-archive',original+b'x')
 wrong=bytearray(original);wrong[offsets[o]+5]^=1;malformed('content-addressed-root-frame-corruption',bytes(wrong))
 # Unrequested metadata payload corruption is explicit sparse-demand
 # behavior; full structural index validated but cold frame not hashed.
 cold_receipt=next(bytes.fromhex(line.split()[1]) for line in br.stdout.decode().splitlines() if line.startswith('receipt ') and bytes.fromhex(line.split()[1])[10:43]==cold[0])
 coldaddr=address(cold_receipt);wrong=bytearray(original);wrong[offsets[coldaddr]+5]^=1;archive.write_bytes(wrong)
 cold_ok=extend((o,s),'@'+str(archive),old,new,name='cold-archive-frame-explicit-contract');assert cold_ok.stdout==r.stdout;archive.write_bytes(original)
 # Directory/symlink aliases refused just as per-file evidence.
 alias=td/'archive-link';alias.symlink_to(archive);extend((o,s),'@'+str(alias),old,new,False,'symlink-archive')
 alias.unlink();alias.hardlink_to(archive);extend((o,s),'@'+str(alias),old,new,False,'hardlink-archive');alias.unlink()
 # A cold same-size bit flip is intentionally not detected by incremental
 # operation, but the independent full scrub rejects it. Demanded corruption fails.
 coldname=next(f for f in base.glob('*.pack') if cold[0] in f.read_bytes());coldfile=old/f'pack-{sha(coldname.read_bytes()).hex()}.pack';data=coldfile.read_bytes();buf=bytearray(data);buf[62]^=1;coldfile.write_bytes(buf)
 r=extend((o,s),meta,old,new,name='cold-corruption-explicit-contract');compare(base,new,r)
 assert sha(coldfile.read_bytes())!=bytes.fromhex(coldfile.stem[5:])
 cold_orig=coldname.read_bytes();coldname.write_bytes(buf)
 strict=subprocess.run([exe,'packset',base,'both',*packnames(base)],capture_output=True,timeout=30)
 assert strict.returncode!=0 and not strict.stdout
 try:parse_packs(base)
 except AssertionError:pass
 else:raise AssertionError('independent scrub accepted corrupted cold pack')
 coldname.write_bytes(cold_orig)
 cases[-1]['strict_scrub_rejects_cold_bytes']=True;coldfile.write_bytes(data)
 hot=next(f for f in old.glob('*.pack') if f!=coldfile);data=hot.read_bytes();buf=bytearray(data);buf[62]^=1;hot.write_bytes(buf);extend((o,s),meta,old,new,False,'demanded-corruption');hot.write_bytes(data)
 # Missing cold name is still rejected, even though raw bytes unrequested.
 moved=td/'moved';coldfile.rename(moved);extend((o,s),meta,old,new,False,'missing-cold-name');moved.rename(coldfile)
 foreign=old/'foreign';foreign.write_bytes(b'x');extend((o,s),meta,old,new,False,'foreign-old-name');foreign.unlink()
 # Exact content-addressed metadata key cannot be forged/replaced.
 of=meta/f'ic-{o[0]}-{o[1:].hex()}.bin';data=of.read_bytes();of.write_bytes(data[:-1]+bytes([data[-1]^1]));extend((o,s),meta,old,new,False,'corrupt-root-metadata');of.write_bytes(data)
 # Membership proof alone does not validate the bytes of the selected range.
 # Corrupt demanded range frame, not just root. All exact frame addresses
 # must remain authenticated along the path; restore fixture after check.
 ar=next(bytes.fromhex(line.split()[1]) for line in br.stdout.decode().splitlines() if line.startswith('receipt ') and bytes.fromhex(line.split()[1])[10:43]==a[0])
 rangeaddr=ar[76:109];rp=meta/f'ic-{rangeaddr[0]}-{rangeaddr[1:].hex()}.bin';rd=rp.read_bytes();rp.write_bytes(rd[:-1]+bytes([rd[-1]^1]));extend((o,s),meta,old,new,False,'tampered-demand-range');rp.write_bytes(rd)
 rootbad=bytes([o[0]])+sha(b'untrusted-other-root');extend((rootbad,s),meta,old,new,False,'absent-wrong-root')
 invalid=d('invalid');bad=manifest([(p2[0],3)],3,sha(b'bad'));add_pack(invalid,[e(b),e(p2),e(bad)]);extend((o,s),meta,old,invalid,False,'new-manifest-wrong-hash')
 missing=d('missing');z=typed(1,b'missing-child');badp=page([(z[0],13)]);add_pack(missing,[e(badp)]);extend((o,s),meta,old,missing,False,'missing-old-dependency')
 # Actual opted-in 16 MiB base after revision 3, extend exactly last edit.
 orig=bench/'blood-large-1/repo';allp=d('all-actual');forig=orig/'.pebble'
 for f in forig.glob('pack-*.pack'):shutil.copyfile(f,allp/f.name)
 objects,first,copies,ds,ls,*_=parse_packs(allp);parsed,_=graph(objects,'both')
 h=vh.verify(orig,bench/'seed.bin');assert h['historical_file_hash_checks']==330
 fourth=bytes([5])+bytes.fromhex(h['native_commit_ids_newest_first'][1].split(':')[-1])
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
  assert ids<=closure or not ids&closure,(f.name,len(ids&closure),len(ids))
  f.rename((ab if ids<=closure else an)/f.name)
 assert len(list(ab.glob('*.pack')))==8 and len(list(an.glob('*.pack')))==2
 am=td/'actual-meta';ao=td/'actual-old';ar,asr,_=prepare(ab,am,ao);r=extend((ar,asr),am,ao,an,name='actual-sixteen-MiB-fifth-revision');v=compare(ab,an,r)
 assert v['complete_objects']==h['typed_records'] and v['new_objects']>0
 cases[-1]['independent_history']=h
 # Same actual complete core source, strict full packset rebuild hashes equal
 # because actual baseline and extension have disjoint canonical object IDs.
 for f in ab.glob('*.pack'):shutil.copyfile(f,allp/f.name)
 for f in an.glob('*.pack'):shutil.copyfile(f,allp/f.name)
 whole=native_set(allp);assert roots(whole)==roots(r)
 cases[-1]['strict_whole_roots_equal']=True
 # Indexed actual root and every output byte match per-file exact same binary.
 arch=td/'actual-evidence.iv04';archive_offsets=build_archive(am,arch);indexed=extend((ar,asr),'@'+str(arch),ao,an,name='actual-indexed-sixteen-MiB-fifth-revision')
 assert indexed.stdout==r.stdout;v=compare(ab,an,indexed);cases[-1]['independent_history']=h;cases[-1]['strict_whole_roots_equal']=True
 cases[-1]['archive_entries']=len(archive_offsets);cases[-1]['archive_physical_bytes']=arch.stat().st_size;cases[-1]['metadata_directory_frames']=len(list(am.glob('*.bin')))
 # Serial matched same binary, same fixture, same output, no timed preparation.
 # Capture stdout to memory in both, warmup and all trials exactly verified.
 expected=r.stdout;commands={mode:[exe,'extend',astr(ar),astr(asr),str(am) if mode=='per-file' else '@'+str(arch),ao,an,'both',*packnames(an)] for mode in ['per-file','indexed']}
 def once(mode):
  start=time.perf_counter_ns();p=subprocess.run(commands[mode],capture_output=True,timeout=160);dt=time.perf_counter_ns()-start
  assert p.returncode==0 and p.stdout==expected,(mode,p.stderr[:200]);return dt/1e9
 warm=[(m,once(m)) for m in ['indexed','per-file']]
 rand=random.Random(77015);pairs=[]
 for i in range(21):
  order=['indexed','per-file'];rand.shuffle(order);ts={m:once(m) for m in order};pairs.append({'trial':i+1,'order':order,**ts})
 med={m:statistics.median(x[m] for x in pairs) for m in commands}
 stats={m:{'median_s':med[m],'min_s':min(x[m] for x in pairs),'max_s':max(x[m] for x in pairs)} for m in commands}
 stats['paired_median_fraction_reduction']=statistics.median(1-x['indexed']/x['per-file'] for x in pairs)
 stats['median_ratio']=med['per-file']/med['indexed'];stats['indexed_wins']=sum(x['indexed']<x['per-file'] for x in pairs)
 traces={}
 for mode in commands:
  trace=td/(mode+'.strace')
  proc=subprocess.run(['strace','-qq','-e','trace=openat,openat2,read,pread64,close','-o',str(trace),*commands[mode]],capture_output=True,timeout=160)
  if proc.returncode==0:
   assert proc.stdout==expected
   lines=trace.read_text().splitlines()
   opens=[x for x in lines if x.lstrip().startswith(('openat(','openat2('))]
   traces[mode]={'total_open_calls':len(opens),'individual_frame_open_calls':sum('"ic-' in x and '.bin"' in x for x in opens),'indexed_archive_open_calls':sum('"actual-evidence.iv04"' in x for x in opens),'read_calls':sum(x.lstrip().startswith(('read(','pread64(')) for x in lines),'trace_sha256':sha(trace.read_bytes()).hex()}
  else:traces[mode]={'unavailable':proc.stderr.decode()[:300]}
 timing={'scope':'same native experimental IV04 extension command, same qualified prior root, last revision and bytes, per-frame vs indexed; no production CLI, no Git timing, no equivalent cold full scrub. Metadata preparation excluded; serial randomized single-CPU affinity warm fixture cache, subprocess startup/output included, verified identical stdout for all trials','cpu_affinity':[selected_cpu],'instrumented_separate_pairs':traces,'pairs':pairs,'warmups':warm,'stats':stats,'source_binary_sha256':sha(exe.read_bytes()).hex(),'archive_physical_bytes':arch.stat().st_size,'archive_entries':len(archive_offsets),'per_file_logical_bytes_read':v['metadata_bytes_read'],'per_file_frames_opened':v['metadata_frames_read'],'same_metadata_directory_total_bytes':sum(f.stat().st_size for f in am.glob('*.bin')),'verified':True}

output.write_text(json.dumps({'scope':'explicit prior qualified root, bounded incremental admitted packed fixture, no trusted external authority or timing claim','cases':cases,'timing':timing},indent=2)+'\n')
print(json.dumps({'passed':len(cases),'actual':{k:v for k,v in cases[-1].items() if k!='independent_history'},'timing':timing['stats']},indent=2))
