#!/usr/bin/env python3
"""Resume the interrupted exclusive benchmark without discarding completed timing.
Re-check all executable hashes and the seed, complete only the missing Git
audit, then continue the same deterministic interleave. The pause is recorded.
"""
import benchmark_final as b
import json,random,shutil,statistics,sys,time
from pathlib import Path
a=Path(sys.argv[1]).resolve()
out=a/'pebble-final-e2e-timed'
report=json.load(open(out/'report.json'))
if report.get('verified'):
 print('already verified');sys.exit(0)
bins={'blood-default':a/'pebble-final-combined-results/bundle/pebble-blood','blood-large':a/'pebble-final-e2e/large-bundle/pebble-blood','go':a/'pebble-final-e2e/go-pebble','git':Path(shutil.which('git')).resolve()}
for k,v in bins.items():
 b.require(b.fixture.digest(v)==report['conditions']['binary_sha256'][k],f'binary changed {k}')
 if k.startswith('blood-'):
  b.require({f.name:b.fixture.digest(f) for f in sorted(v.parent.iterdir()) if f.is_file()}==report['conditions']['bundle_sha256'][k],f'bundle changed {k}')
seed=out/'seed.bin'
b.require(b.fixture.digest(seed)==report['dataset']['initial_asset_sha256'],'seed changed')
env=b.fixture.environment(out/'home',out/'tmp')
report['conditions']['resume_note']='Original exclusive timing worker was interrupted after all four trial-1 timed phases, before Git history audit. Same exact binaries, dataset, persisted first three fully verified rows, completed Git audit before remaining trials. Pause between serialized groups; no changed timing boundary or workload.'
b.bench.save(out,report)
rows={(r['tool'],r['trial']):r for r in report['trials']}
rng=random.Random(b.fixture.SEED)
parity={};keepers=set()
for i in range(1,b.TRIALS+1):
 order=list(b.TOOLS);rng.shuffle(order);print('ORDER',i,order,flush=True)
 for variant in order:
  key=(variant,i);root=out/f'{variant}-{i}'
  if key in rows:
   row=rows[key]
   b.require(row['history_complete'] and row['restore_verified'],'incomplete previous result; no automatic salvage')
   if not row.get('verification',{}).get('verified'):
    b.require(variant=='git' and i==1,'only original interrupted Git audit can resume')
    row['verification']=b.verify_row(row,root,seed,bins,env,180)
    row['template_retained']=True
   if row.get('template_retained'):keepers.add(variant)
  else:
   b.require(shutil.disk_usage(out).free>=350<<20,'insufficient bounded disposable fixture space')
   b.require(not root.exists(),'unexpected prior incomplete fixture')
   row=b.bench.timed_trial(variant,i,root,seed,env,bins,out,report,180,600)
   row['verification']=b.verify_row(row,root,seed,bins,env,180)
   row['template_retained']=variant not in keepers;keepers.add(variant)
  v=row['verification']
  b.require(v['verified'] and v['historical_file_hash_checks']==330,'qualification failed')
  if variant in ('blood-large','go'):
   b.require(v['noncommit_records']==432,'noncommit record count')
   old=parity.setdefault(i,{});old[variant]=v['noncommit_address_payload_sha256']
   if len(old)==2:b.require(len(set(old.values()))==1,'canonical parity mismatch')
  b.bench.save(out,report)
  print('VERIFIED',variant,i,v['historical_file_hash_checks'],v.get('typed_records'),flush=True)
  if not row['template_retained'] and root.exists():
   b.require(root.parent==out and not root.is_symlink() and root.name==f'{variant}-{i}','unsafe cleanup')
   shutil.rmtree(root)
report['timing_complete']=True
report['verified']=len(report['trials'])==b.TRIALS*len(b.TOOLS) and all(r.get('verification',{}).get('verified') for r in report['trials']) and len(parity)==b.TRIALS and all(len(v)==2 and len(set(v.values()))==1 for v in parity.values())
report['canonical_noncommit_parity_by_trial']=parity;report['summaries']=b.summaries(report['trials']);report=b.normalized(report,out);b.bench.save(out,report)
print('QUALIFIED',report['verified'],flush=True)
sys.exit(0 if report['verified'] else 1)
