#!/usr/bin/env python3
"""Actual native five-revision 16 MiB retained-space qualification. Untimed, disposable."""
import argparse, hashlib, json, os, pathlib, random, re, stat, struct, subprocess, tempfile
from verify_compact import sha,meta_snap,reconstruct,pack_objects
P=pathlib.Path(__file__).resolve().parent;ROOT=P.parent
p=argparse.ArgumentParser(description=__doc__)
for flag,default in [('init',ROOT/'repo-foundation/pebble-repo'),('add',ROOT/'add-workflow/pebble-native-add'),('seal',ROOT/'retention-receipt/pebble-retentionreceipt'),('commit',ROOT/'commit-workflow/pebble-native-commit'),('compact',P/'pebble-retentioncompact')]:p.add_argument('--'+flag,type=pathlib.Path,default=default)
p.add_argument('--report',type=pathlib.Path)
a=p.parse_args();INIT,ADD,SEAL,COMMIT,COMPACT=[getattr(a,k).resolve(strict=True) for k in ('init','add','seal','commit','compact')]
def usage(paths):
 apparent=allocated=0;seen=set();directories=0;files=0
 for base in paths:
  for root,dirs,leaves in os.walk(base,followlinks=False):
   s=pathlib.Path(root).lstat();directories+=s.st_blocks*512
   for leaf in leaves:
    x=pathlib.Path(root)/leaf;s=x.lstat();assert stat.S_ISREG(s.st_mode)
    apparent+=s.st_size;files+=1
    if (s.st_dev,s.st_ino) not in seen:allocated+=s.st_blocks*512;seen.add((s.st_dev,s.st_ino))
 return {'apparent_file_bytes':apparent,'allocated_file_bytes':allocated,'directory_allocated_bytes':directories,'files':files}
def one_size(paths):
 return {'apparent_file_bytes':sum(x.stat().st_size for x in paths),'allocated_file_bytes':sum(x.stat().st_blocks*512 for x in paths),'files':len(paths)}
def current_ref(repo):
 head=(repo/'.pebble/HEAD').read_bytes();assert head.startswith(b'ref: heads/')
 name=head[5:-1];r=(repo/'.pebble/refs'/(sha(name).hex()+'.ref')).read_bytes();n=struct.unpack_from('>I',r)[0]
 assert r[4:4+n]==name and len(r)==4+n+33 and r[-33]==5
 return r[-33:]
def verify_history(repo,commits,expected,objects):
 seen=set()
 def body(id,kind):
  assert id[0]==kind and id in objects;seen.add(id);return objects[id][13:]
 def links(data,kind):
  n=struct.unpack_from('>I',data)[0];assert len(data)==4+41*n
  for j in range(n):
   pos=4+41*j;id=data[pos:pos+33];size=struct.unpack_from('>Q',data,pos+33)[0]
   assert id[0]==kind and size>0;yield id,size
 def image(id):
  raw=body(id,3);size=struct.unpack_from('>Q',raw)[0];digest=raw[8:40];out=bytearray()
  for page,expected in links(raw[40:],2):
   start=len(out)
   for chunk,n in links(body(page,2),1):
    chunk=body(chunk,1);assert len(chunk)==n;out+=chunk
   assert len(out)-start==expected
  assert len(out)==size and sha(out)==digest
  return sha(out).hex()
 for rev,commit in enumerate(commits):
  b=body(commit,5);tree=b[:33];n=struct.unpack_from('>I',b,33)[0]
  assert n==int(rev>0) and (not rev or b[37:70]==commits[rev-1])
  raw=body(tree,4);n=struct.unpack_from('>I',raw)[0];pos=4;images={};prev=''
  for _ in range(n):
   l=struct.unpack_from('>I',raw,pos)[0];pos+=4;name=raw[pos:pos+l].decode();pos+=l
   mode=raw[pos];pos+=1;id=raw[pos:pos+33];pos+=33
   assert name>prev and mode==0;prev=name;images[name]=image(id)
  assert pos==len(raw) and images==expected[rev],('historical bytes mismatch',rev)
 assert current_ref(repo)==commits[-1]
 assert seen==set(objects),('unexpected unreachable inventory',len(set(objects)-seen))
 return {'commits':len(commits),'historical_complete_file_hashes':sum(map(len,expected)),'distinct_canonical_objects':len(objects),'exact_physical_pack_index_catalog':True}
with tempfile.TemporaryDirectory(prefix='pebble-retention-five-') as tmp:
 t=pathlib.Path(tmp);r=t/'repo';r.mkdir();external=t/'external';external.mkdir(mode=0o700)
 def run(bin,*argv):
  q=subprocess.run([str(bin),*map(str,argv)],cwd=r,capture_output=True,timeout=180)
  assert q.returncode==0,(q.returncode,argv,q.stdout,q.stderr)
  return q
 run(INIT,'init')
 (r/'assets').mkdir();(r/'src').mkdir();size=16<<20
 (r/'assets/scene.bin').write_bytes(random.Random(20261228).randbytes(size))
 (r/'.pebbleignore').write_bytes(b'# Git-compatible ignore patterns; loaded after .gitignore in this directory\n.pebble/\n.git/\n*.log\n')
 paths=['.pebbleignore','assets/scene.bin']+[f'src/file{i:03}.py' for i in range(64)]
 for i in range(64):(r/f'src/file{i:03}.py').write_text('# generated source-like fixture\n'+'\n'.join(f'def fn_{i}_{j}(): return {i*j}' for j in range(20))+'\n')
 revisions=[];commits=[];expected=[];receipts=[]
 for rev in range(5):
  if rev:
   off=(size//5*rev+4096)%(size-4096)
   with (r/'assets/scene.bin').open('r+b') as f:f.seek(off);b=f.read(4096);f.seek(off);f.write(bytes(x^0xA5 for x in b))
   with (r/'src/file000.py').open('ab') as f:f.write(f'# revision {rev}\n'.encode())
  selection=paths if not rev else ['assets/scene.bin','src/file000.py']
  i=external/f'add-{rev}';i.mkdir(mode=0o700)
  ci=external/f'commit-{rev}';ci.mkdir(mode=0o700)
  flags=[arg for name in selection for arg in ('--file',name)]
  run(ADD,'add',r,i,*flags)
  orig=i/'intent.bin';s=orig.stat();raw=orig.read_bytes();digest=sha(raw);source=(s.st_dev,s.st_ino)
  sl,bl=struct.unpack_from('>QQ',raw,40);count=struct.unpack_from('>I',raw,56+sl+8)[0]
  run(SEAL,'seal',r,i);meta_before=meta_snap(r)
  expected.append({name:sha((r/name).read_bytes()).hex() for name in paths})
  compact_result=run(COMPACT,'compact',r,i,'--retain-pins-no-gc')
  assert b'retired_bytes='+str(s.st_size).encode() in compact_result.stdout
  assert reconstruct(r,i,digest,len(raw),source)==raw and meta_snap(r)==meta_before
  assert {name:sha((r/name).read_bytes()).hex() for name in paths}==expected[-1]
  assert sorted(x.name for x in i.iterdir())==['completion.receipt','intent.bin']
  compact_inode=orig.stat().st_ino;compact_bytes=orig.read_bytes()
  out=run(COMPACT,'resume',r,i,'--retain-pins-no-gc')
  assert b'reaffirmed=true' in out.stdout and orig.stat().st_ino==compact_inode and orig.read_bytes()==compact_bytes and meta_snap(r)==meta_before
  pin=r/'.pebble'/('retention-pin-'+digest.hex());receipt=i/'completion.receipt'
  revisions.append({'revision':rev,'batch_count':count,'original_apparent_bytes':s.st_size,'original_allocated_bytes':s.st_blocks*512,'compact_apparent_bytes':orig.stat().st_size,'compact_allocated_bytes':orig.stat().st_blocks*512,'pin_apparent_bytes':pin.stat().st_size,'pin_allocated_bytes':pin.stat().st_blocks*512,'receipt_apparent_bytes':receipt.stat().st_size,'receipt_allocated_bytes':receipt.stat().st_blocks*512})
  receipts.append((i,digest,len(raw),source));del raw
  run(COMMIT,'commit',r,ci,'Benchmark','benchmark@example.invalid','Benchmark','benchmark@example.invalid',str(1798416000+rev),'0','+0000',f'revision {rev}')
  commits.append(current_ref(r));print('PASS revision',rev,'original',s.st_size,'compact',orig.stat().st_size,'pin',pin.stat().st_size,'receipt',receipt.stat().st_size,flush=True)
 objects=pack_objects(r);history=verify_history(r,commits,expected,objects)
 for i,digest,n,source in receipts:
  full=reconstruct(r,i,digest,n,source,objects);assert sha(full)==digest
 repo=usage([r/'.pebble']);ext=usage([external]);original=sum(x['original_apparent_bytes'] for x in revisions);original_alloc=sum(x['original_allocated_bytes'] for x in revisions)
 compact=sum(x['compact_apparent_bytes'] for x in revisions);compact_alloc=sum(x['compact_allocated_bytes'] for x in revisions)
 pin=sum(x['pin_apparent_bytes'] for x in revisions);pin_alloc=sum(x['pin_allocated_bytes'] for x in revisions)
 rc=sum(x['receipt_apparent_bytes'] for x in revisions);rc_alloc=sum(x['receipt_allocated_bytes'] for x in revisions)
 retained=repo['apparent_file_bytes']+ext['apparent_file_bytes'];retained_alloc=repo['allocated_file_bytes']+ext['allocated_file_bytes']
 hypothetical_full=retained-pin-rc-compact+original;hypothetical_alloc=retained_alloc-pin_alloc-rc_alloc-compact_alloc+original_alloc
 report={'scope':'actual untimed disposable native 16MiB asset +64 generated source + explicit ignore, initial plus four localized edits, compaction completed before every commit; no restore journals; no actual user data or GC','seed':20261228,'asset_bytes':size,'revisions':revisions,'history':history,'all_historical_compact_recipes_exactly_reconstructed':True,'actual_repo_metadata_including_pins':repo,'actual_external_intents_including_receipts_and_commit_bundles':ext,'actual_total_retained_apparent_file_bytes':retained,'actual_total_retained_allocated_file_bytes':retained_alloc,'actual_total_retained_allocated_with_dirs_bytes':retained_alloc+repo['directory_allocated_bytes']+ext['directory_allocated_bytes'],'observed_full_add_intents_apparent_bytes_sum':original,'observed_full_add_intents_allocated_bytes_sum':original_alloc,'actual_compact_add_intents_apparent_bytes':compact,'actual_compact_add_intents_allocated_bytes':compact_alloc,'actual_pin_and_receipt_apparent_bytes':pin+rc,'actual_pin_and_receipt_allocated_bytes':pin_alloc+rc_alloc,'actual_retired_payload_net_apparent_bytes':original-compact,'actual_retired_payload_net_allocated_bytes':original_alloc-compact_alloc,'counterfactual_same_history_with_old_full_intents_no_pin_receipt_apparent_bytes':hypothetical_full,'counterfactual_same_history_with_old_full_intents_no_pin_receipt_allocated_file_bytes':hypothetical_alloc,'net_apparent_reduction_vs_observed_full_intent_sizes':hypothetical_full-retained,'net_allocated_file_reduction_vs_observed_full_intent_sizes':hypothetical_alloc-retained_alloc}
 print(json.dumps(report,indent=2),flush=True)
 if a.report:a.report.write_text(json.dumps(report,indent=2)+'\n')
