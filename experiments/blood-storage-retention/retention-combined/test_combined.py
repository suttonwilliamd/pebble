#!/usr/bin/env python3
"""Combined explicit native new-policy/compact add + completed-restore duplicate archive. Untimed disposable only."""
import argparse, hashlib, importlib.util, json, os, pathlib, random, re, stat, struct, subprocess, tempfile, sys
P=pathlib.Path(__file__).resolve().parent;ROOT=P.parent
sys.path.insert(0,str(ROOT/'retention-compact'))
from verify_compact import sha,meta_snap,reconstruct,pack_objects
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--bundle',type=pathlib.Path,required=True,help='exact qualified new policy native public bundle')
p.add_argument('--retirement',type=pathlib.Path,required=True,help='frozen compact_retired.py prototype')
p.add_argument('--seal',type=pathlib.Path,default=ROOT/'retention-receipt/pebble-retentionreceipt')
p.add_argument('--compact',type=pathlib.Path,default=ROOT/'retention-compact/pebble-retentioncompact')
p.add_argument('--report',type=pathlib.Path)
a=p.parse_args()
bundle=a.bundle.resolve(strict=True);script=a.retirement.resolve(strict=True)
INIT=bundle/'pebble-repo';ADD=bundle/'pebble-native-add';COMMIT=bundle/'pebble-native-commit';RESTORE=bundle/'pebble-nestedrestore';CLI=bundle/'pebble-blood'
SEAL=a.seal.resolve(strict=True);COMPACT=a.compact.resolve(strict=True)
expected_binary={
 'pebble-repo':'33cc7061a64092dcca08f6758c2e14cb8aa4eb4da93e011f3ef29f56093d8b60',
 'pebble-native-add':'e2ab2df7db3b41824335918459ffc366272f804d5ca5185499289702e17b4541',
 'pebble-native-commit':'7f7d11a1ab51e4f652135713ac3e3e67d750880d8158becef3cb06a92ba52612',
 'pebble-nestedrestore':'a2ffc7a87e4df67a82dff514a1ee72b21c69a6a11bb77da3b507189a83f85abc',
 'pebble-blood':'3b056b4bbd3f532466a8bce33f2599c5bb3543b92972ab3d4aaa147a349f542a',
 'pebble-retentionreceipt':'4079582f08bb69d034e303ac4a321eafb287040fa6e95b5ee63176ffb41cd916',
 'pebble-retentioncompact':'18a58b36de01dd44670e903739c3c9cbf07a0022e0a2f41cdcfee4843463069c',
 'compact_retired.py':'92a6ee20ec53027dcf5fd00560bdf511f3d789d2e020cf46856e1e82f9e6243c',
}
for x in (INIT,ADD,COMMIT,RESTORE,CLI,SEAL,COMPACT,script):assert sha(x.read_bytes()).hex()==expected_binary[x.name],('unexpected helper hash',x.name)
spec=importlib.util.spec_from_file_location('retirement_prototype',script);retirement=importlib.util.module_from_spec(spec);spec.loader.exec_module(retirement)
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
with tempfile.TemporaryDirectory(prefix='pebble-retention-combined-') as tmp:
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
 assert history['distinct_canonical_objects']==437 and history['historical_complete_file_hashes']==330
 # Mutate exactly a unique dirty preimage, then actual qualified native
 # nested HEAD restore (not fake archive construction). All compact add
 # receipts and pins are already retained before mutation.
 report['scope']='actual untimed disposable new opt-in writer policy (>=1MiB 64KiB-256KiB ROCK), compact add plus duplicate retired restore sidecar; no default adoption or production data'
 report['source_commit']='5a1ecb5797f3b996aab6f6788a6b4bb9f5e7bb74'
 report['source_tree']='aa6bf77ec5e880b368a6968db3a14380b70cacd4'
 report['large_policy_patch_sha256']='fc0ea393095812f281660f0e907d530e47899d6e6feac61490ccc0d933a8c328'
 report['verified_binary_sha256']=expected_binary
 report['before_restore']={'repo':repo,'external':ext,'total_apparent_file_bytes':retained,'total_allocated_file_bytes':retained_alloc}
 prior_meta=meta_snap(r);stored_ids=tuple(objects);external_prior={str(f.relative_to(external)):(f.stat().st_ino,sha(f.read_bytes())) for f in external.rglob('*') if f.is_file()}
 asset=r/'assets/scene.bin';final_bytes=asset.read_bytes();dirty=bytearray(final_bytes);dirty[0]^=255;asset.write_bytes(dirty)
 dirty_hash=sha(dirty).hex();dirty_stat=asset.stat()
 assert all(dirty_hash!=e['assets/scene.bin'] for e in expected)
 run(RESTORE,'restore',r,'HEAD','assets/scene.bin')
 assert asset.read_bytes()==final_bytes
 archives=list((r/'.pebble').glob('worktree-completed-*'));assert len(archives)==1 and not (r/'.pebble/worktree-journal').exists()
 ar=archives[0];old=ar/'old-000000';backup=ar/'before-000000';old_stat=old.stat()
 assert old.read_bytes()==bytes(dirty)==backup.read_bytes() and (old_stat.st_dev,old_stat.st_ino)==(dirty_stat.st_dev,dirty_stat.st_ino)
 assert old_stat.st_mode==dirty_stat.st_mode and old_stat.st_mtime_ns==dirty_stat.st_mtime_ns
 assert (backup.stat().st_dev,backup.stat().st_ino)!=(old_stat.st_dev,old_stat.st_ino)
 def current_sizes():
  m=usage([r/'.pebble']);e=usage([external]);z=usage([ar])
  return {'repo':m,'external':e,'archive':z,'total_apparent_file_bytes':m['apparent_file_bytes']+e['apparent_file_bytes'],'total_allocated_file_bytes':m['allocated_file_bytes']+e['allocated_file_bytes']}
 report['after_restore_before_duplicate_retirement']=current_sizes()
 before_dedup_meta={k:v for k,v in meta_snap(r).items() if not k.startswith('.pebble/'+ar.name+'/')}
 assert before_dedup_meta==prior_meta
 before_dedup_worktree={name:sha((r/name).read_bytes()).hex() for name in paths}
 assert before_dedup_worktree==expected[-1]
 # Explicit sidecar research invocation in this one generated disposable
 # archive only, which retains unique dirty original and removes duplicate.
 result=retirement.compact(r,ar.name);assert not backup.exists() and old.read_bytes()==bytes(dirty)
 ost=old.stat();assert (ost.st_dev,ost.st_ino,ost.st_mode,ost.st_mtime_ns)==(old_stat.st_dev,old_stat.st_ino,old_stat.st_mode,old_stat.st_mtime_ns)
 receipt=retirement.envelope((ar/retirement.RECEIPT).read_bytes(),1)
 rebuilt=t/'independent-rebuilt-backup';rebuilt.write_bytes(old.read_bytes());os.chmod(rebuilt,receipt['backup']['mode']);os.utime(rebuilt,ns=(receipt['backup']['mtime_ns'],receipt['backup']['mtime_ns']))
 assert rebuilt.read_bytes()==bytes(dirty) and rebuilt.stat().st_mtime_ns==receipt['backup']['mtime_ns'] and stat.S_IMODE(rebuilt.stat().st_mode)==receipt['backup']['mode']
 assert {k:v for k,v in meta_snap(r).items() if not k.startswith('.pebble/'+ar.name+'/')}==before_dedup_meta
 assert {name:sha((r/name).read_bytes()).hex() for name in paths}==before_dedup_worktree
 assert {str(f.relative_to(external)):(f.stat().st_ino,sha(f.read_bytes())) for f in external.rglob('*') if f.is_file()}==external_prior
 after=pack_objects(r);assert tuple(after)==stored_ids and after==objects
 report['post_dedup_history']=verify_history(r,commits,expected,after)
 for i,digest,n,source in receipts:assert sha(reconstruct(r,i,digest,n,source,after))==digest
 report['post_dedup_all_historical_compact_recipes_exactly_reconstructed']=True
 native_id='pv2:commit:sha256:'+commits[-1][1:].hex()
 run(CLI,'verify-graph',r,native_id)
 assert run(CLI,'show',r,'HEAD','--','assets/scene.bin').stdout==final_bytes
 report['native_head_closure_and_asset_show_passed']=True
 report['after_duplicate_retirement']=current_sizes()
 report['duplicate_retirement']=result
 report['unique_dirty_preimage']={'size':len(dirty),'sha256':dirty_hash,'distinct_from_all_historical_asset_versions':True,'original_inode_mode_mtime_preserved':True,'duplicate_rebuilt_exact_bytes_mode_mtime':True}
 report['nonarchive_metadata_worktree_external_unchanged_after_dedup']=True
 report['actual_total_retained_after_restore_and_safe_duplicate_retirement']=report['after_duplicate_retirement']
 print(json.dumps(report,indent=2),flush=True)
 if a.report:a.report.write_text(json.dumps(report,indent=2)+'\n')
