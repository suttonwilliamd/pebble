#!/usr/bin/env python3
"""Publish only a path-scrubbed copy and derived accounting; retain original evidence."""
import argparse, hashlib, json, pathlib, statistics
p=argparse.ArgumentParser()
p.add_argument('--raw',type=pathlib.Path,required=True)
p.add_argument('--out',type=pathlib.Path,required=True)
p.add_argument('--parity',type=pathlib.Path,required=True)
a=p.parse_args()
raw=a.raw.read_bytes()
r=json.loads(raw)
assert r['verified'] and r['timing_complete'] and not r['skipped']
source_path=str(a.raw.resolve().parent)
def scrub(x):
    if isinstance(x,str): return x.replace(source_path,'<synthetic-run>')
    if isinstance(x,list): return [scrub(v) for v in x]
    if isinstance(x,dict): return {k:scrub(v) for k,v in x.items()}
    return x
r=scrub(r)
r['publication']={'raw_report_sha256':hashlib.sha256(raw).hexdigest(),
                  'redaction':'Only absolute generated fixture root strings replaced by <synthetic-run>. Measurements and verification evidence unchanged; added accounting fields derived from raw trials.'}
ops=[o for t in r['trials'] for o in t['phases']]
r['timed_operations']={'attempted':len(ops),'successful':sum(o['ok'] and o.get('semantic_ok',True) for o in ops)}
r['retained_storage_median_bytes']={}
for name in ('git','go','blood'):
    trials=[t for t in r['trials'] if t['tool']==name]
    r['retained_storage_median_bytes'][name]={}
    for when in ('before','after'):
        m=[]
        for t in trials:
            d=t['metadata_'+when+'_restore']
            m.append({k:d['repository'][k]+d['external_intents'][k] for k in ['apparent_bytes','allocated_bytes']})
        r['retained_storage_median_bytes'][name][when+'_restore_total']={k:int(statistics.median(v[k] for v in m)) for k in m[0]}
r['retained_storage_median_bytes']['git']['after_untimed_default_gc']={k:int(statistics.median(v['git_gc_metadata_after_untimed'][k] for v in r['verification'] if v['tool']=='git')) for k in ('apparent_bytes','allocated_bytes')}
r['stock_go_noncommit_parity']=json.loads(a.parity.read_bytes())
a.out.parent.mkdir(parents=True,exist_ok=True)
a.out.write_text(json.dumps(r,indent=2)+'\n')
