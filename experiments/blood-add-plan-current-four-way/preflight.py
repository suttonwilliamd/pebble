#!/usr/bin/env python3
"""Untimed real public workflow preflight, one MiB and two revisions."""
import argparse,json,os,pathlib,random,subprocess
import fixture,verify_raw_history as audit,benchmark_final as b,benchmark_native_16m as bench
P=pathlib.Path
p=argparse.ArgumentParser();p.add_argument('--default-bundle',required=True,type=P);p.add_argument('--large-bundle',required=True,type=P);p.add_argument('--go',required=True,type=P);p.add_argument('--out',required=True,type=P);a=p.parse_args();out=a.out.resolve();out.mkdir(exist_ok=False)
env=fixture.environment(out/'home',out/'tmp');seed=out/'seed.bin';seed.write_bytes(random.Random(fixture.SEED).randbytes(1<<20))
variants={'blood-default':a.default_bundle.resolve()/'pebble-blood','blood-large':a.large_bundle.resolve()/'pebble-blood','go':a.go.resolve()};rows=[]
for variant,exe in variants.items():
 root=out/variant;root.mkdir();repo=root/'repo';fixture.prepare_tree(repo,seed);external=root/'external-intents';external.mkdir();native=variant.startswith('blood-')
 def run(*args):return b.call([exe,*args],repo,env,120)
 run('init')
 for i in range(2):
  if i:fixture.change(repo,i,1<<20);s=run('status',repo) if native else run('status');assert b'assets/scene.bin' in s and b'src/file000.py' in s
  select=fixture.select_initial() if not i else ['assets/scene.bin','src/file000.py'];msg='initial' if not i else f'edit {i}'
  if native:
   d=external/f'add-{i}';d.mkdir();assert run('add',repo,d,*[z for f in select for z in ('--file',f)]).startswith(b'OK staged ')
   d=external/f'commit-{i}';d.mkdir();assert b'commit=pv2:commit:sha256:' in run('commit',repo,d,*fixture.identity(i,msg))
  else:run('add','--',*select);run('commit','-m',msg)
 assert b'Working tree clean' in (run('status',repo) if native else run('status'))
 asset=repo/'assets/scene.bin';before=fixture.digest(asset)
 with asset.open('r+b') as f:x=f.read(1);f.seek(0);f.write(bytes([x[0]^255]))
 if native:run('restore',repo,'HEAD','assets/scene.bin')
 else:run('restore','assets/scene.bin')
 assert fixture.digest(asset)==before
 rep='packed' if native else 'loose';v=audit.verify(repo,seed,1,representation=rep);objs,_,_=audit.raw_objects(repo) if native else audit.loose_objects(repo);v.update(b.canonical_hash(objs));s=run('fsck',repo) if native else run('fsck');assert s.decode()==f"Verified {v['typed_records']} stored objects and all references\n"
 if native:assert len(bench.audit_intents(root,v))==2
 rows.append({'variant':variant,'verified':True,'typed_records':v['typed_records'],'historical_file_hash_checks':v['historical_file_hash_checks'],'noncommit_records':v['noncommit_records'],'noncommit_address_payload_sha256':v['noncommit_address_payload_sha256'],'actual_public_full_fsck':s.decode().strip()});print(rows[-1],flush=True)
assert rows[1]['noncommit_address_payload_sha256']==rows[2]['noncommit_address_payload_sha256']
(out/'result.json').write_text(json.dumps({'verified':True,'binary_bytes':1<<20,'revisions':2,'selected_files':66,'scope':'untimed public init/add/commit/status/restore/full fsck and independent all-history raw reconstruction, exact Blood-large vs Go noncommit parity','binary_sha256':{k:fixture.digest(v) for k,v in variants.items()},'bundle_sha256':{k:{f.name:fixture.digest(f) for f in sorted(v.parent.iterdir()) if f.is_file()} for k,v in variants.items() if k.startswith('blood-')},'cases':rows},indent=2)+'\n')
