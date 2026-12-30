#!/usr/bin/env python3
"""Paired read-only native graph benchmark. Fixture intentionally synthetic, never user history."""
import argparse, hashlib, json, os, pathlib, random, resource, statistics, subprocess, sys, time
P=pathlib.Path
sha=lambda b: hashlib.sha256(b).digest()
u32=lambda n:n.to_bytes(4,'big')
u64=lambda n:n.to_bytes(8,'big')
txt=lambda b:u32(len(b))+b
kinds={1:'chunk',2:'manifest-page',3:'manifest',4:'tree',5:'commit',6:'tag'}
def create(root):
 root.mkdir(); meta=root/'.pebble'; (meta/'objects').mkdir(parents=True); (meta/'refs').mkdir(); (meta/'format').write_bytes(b'pebble-format 2\nrequires filesystem-v1\nrequires staging-v1\n')
 rng=random.Random(20261230); seen={}; pending={}; packs=[]
 def add(k,p):
  wire=b'PB2\0'+bytes([k])+u64(len(p))+p; ident=bytes([k])+sha(wire)
  if ident not in seen: seen[ident]=wire;pending[ident]=wire
  return ident
 def manifest(chunks):
  page_ids=[]; lens=[]
  for j in range(0,len(chunks),1024):
   group=chunks[j:j+1024]; lengths=[len(x[1]) for x in group]; payload=u32(len(group))+b''.join(t+u64(n) for (t,_),n in zip(group,lengths)); page_ids.append(add(2,payload));lens.append(sum(lengths))
  total=sum(lens);digest=hashlib.sha256(); [digest.update(b) for _,b in chunks]
  return add(3,u64(total)+digest.digest()+u32(len(page_ids))+b''.join(t+u64(n) for t,n in zip(page_ids,lens)))
 def publish():
  items=sorted(pending.items()); pending.clear()
  for start in range(0,len(items),4096):
   group=items[start:start+4096];records=[ident+b'\0'+u64(len(w))+u64(len(w))+w for ident,w in group]; body=b'PBPACK\0\1'+u32(len(records))+b''.join(records); digest=sha(body);name=digest.hex();(meta/f'pack-{name}.pack').write_bytes(body+digest); idx=b'PBINDX\0\1'+u32(len(records))+digest;offset=12
   for rec in records:idx+=rec[:50]+u64(offset+50);offset+=len(rec)
   (meta/f'pack-{name}.idx').write_bytes(idx+sha(idx)); packs.append(digest)
  catalog=b'PBCATL\0\1'+u32(len(packs))+b''.join(sorted(packs));(meta/'pack-catalog').write_bytes(catalog+sha(catalog))
 def chunk(b):return (add(1,b),b)
 files={f'src/f{i:03}.txt'.encode():manifest([chunk(rng.randbytes(512))]) for i in range(64)}
 asset=[chunk(rng.randbytes(4096)) for _ in range(4096)]; tip=None; revisions=[]
 for rev in range(6):
  if rev:
   for i in range(8):asset[(rev*577+i*41)%len(asset)]=chunk(rng.randbytes(4096))
   files[f'src/f{rev:03}.txt'.encode()]=manifest([chunk(rng.randbytes(512))])
  files[b'asset.bin']=manifest(asset); tree=add(4,u32(len(files))+b''.join(txt(p)+b'\0'+v for p,v in sorted(files.items())))
  identity=txt(b'Synthetic')+txt(b'fixture@example.invalid')+u64(rev)+u32(0)+b'+0000'+txt(f'revision {rev}'.encode())
  tip=add(5,tree+u32(bool(tip))+(tip or b'')+identity); revisions.append('pv2:commit:sha256:'+tip[1:].hex()); publish()
  # independently encoded all wire identities, including previous revisions
 assert not pending
 snapshot={str(p.relative_to(root)):sha(p.read_bytes()).hex() for p in root.rglob('*') if p.is_file()}
 return revisions,snapshot,len(seen)
def run(binary,root,oid):
 before=resource.getrusage(resource.RUSAGE_CHILDREN);start=time.perf_counter_ns();p=subprocess.run([str(binary),'verify-graph',str(root),oid],capture_output=True,timeout=120);wall=(time.perf_counter_ns()-start)/1e9;after=resource.getrusage(resource.RUSAGE_CHILDREN)
 return {'code':p.returncode,'stdout':p.stdout.decode(),'stderr':p.stderr.decode(),'wall_s':wall,'cpu_s':after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime}
def main():
 a=argparse.ArgumentParser();a.add_argument('--base',type=P,required=True);a.add_argument('--candidate',type=P,required=True);a.add_argument('--root',type=P,required=True);a.add_argument('--report',type=P,required=True);a.add_argument('--pairs',type=int,default=8);x=a.parse_args(); base=x.base.resolve(strict=True);cand=x.candidate.resolve(strict=True);root=x.root.resolve();assert not root.exists();ids,snapshot,count=create(root);rows=[]
 # Test every historical graph before the benchmark, requiring exact full command outputs.
 for oid in ids:
  b,c=run(base,root,oid),run(cand,root,oid);assert b['code']==c['code']==0 and b['stdout']==c['stdout'] and b['stderr']==c['stderr']==''
 # Warm filesystem intentionally; balanced order and fresh CLI each time.
 for i in range(x.pairs):
  pair={}
  for name,binary in ([('base',base),('candidate',cand)] if i%2==0 else [('candidate',cand),('base',base)]):pair[name]=run(binary,root,ids[-1]);assert pair[name]['code']==0 and not pair[name]['stderr']
  assert pair['base']['stdout']==pair['candidate']['stdout'];rows.append(pair);print('pair',i+1,pair['base']['cpu_s'],pair['candidate']['cpu_s'],flush=True)
 actual={str(p.relative_to(root)):sha(p.read_bytes()).hex() for p in root.rglob('*') if p.is_file()};assert actual==snapshot
 result={'scope':'native read-only packed graph, synthetic 16MiB asset + 64 source files, six revisions; not end-to-end ADD/commit','base_sha256':sha(base.read_bytes()).hex(),'candidate_sha256':sha(cand.read_bytes()).hex(),'fixture_snapshot':snapshot,'unique_objects':count,'history':ids,'rows':rows,'paired_median_cpu_ratio':statistics.median(r['candidate']['cpu_s']/r['base']['cpu_s'] for r in rows),'paired_median_wall_ratio':statistics.median(r['candidate']['wall_s']/r['base']['wall_s'] for r in rows)};x.report.write_text(json.dumps(result,indent=2)+'\n');print('ratios',result['paired_median_cpu_ratio'],result['paired_median_wall_ratio'])
if __name__=='__main__':main()
