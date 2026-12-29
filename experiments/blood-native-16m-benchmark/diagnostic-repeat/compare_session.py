#!/usr/bin/env python3
"""Paired frozen/candidate actual public add+commit on matching 16MiB histories.
Candidate substitutes only the two rebuilt native helpers; launcher and other
helpers stay exactly frozen. Synthetic clones only, no original repo writes.
"""
import argparse,hashlib,json,os,pathlib,random,resource,shutil,statistics,subprocess,sys,time
P=pathlib.Path
p=argparse.ArgumentParser()
p.add_argument('--benchmark',required=True,type=P)
p.add_argument('--candidate-add',required=True,type=P)
p.add_argument('--candidate-commit',required=True,type=P)
p.add_argument('--out',required=True,type=P)
p.add_argument('--runs',type=int,default=3)
p.add_argument('--approved-timing',action='store_true')
a=p.parse_args()
assert a.approved_timing and 1<=a.runs<=3
bench=a.benchmark.resolve();out=a.out.resolve()
sys.path.insert(0,str(bench))
import fixture,verify_raw_history as audit
base_report=json.loads((bench/'run-native-16m/report.json').read_text())
assert base_report['verified'] and base_report['conditions']['blood_source_commit']=='f1683f448a642800d12c340a6eb839ec503ac3a8'
bundle=bench/'bundle'
for name,digest in base_report['conditions']['bundle_sha256'].items(): assert fixture.digest(bundle/name)==digest
out.mkdir(parents=True,exist_ok=False)
candidate=out/'candidate-bundle';shutil.copytree(bundle,candidate)
shutil.copyfile(a.candidate_add.resolve(),candidate/'pebble-native-add')
shutil.copyfile(a.candidate_commit.resolve(),candidate/'pebble-native-commit')
for f in candidate.iterdir():f.chmod(0o755)
r={'scope':'actual public bundle add+commit sixth revision of 16MiB native-created verified five-revision history; candidate replaces add and commit helpers only; all other binary bytes unchanged',
   'source_commit':base_report['conditions']['blood_source_commit'],
   'baseline_bundle_sha256':base_report['conditions']['bundle_sha256'],
   'candidate_bundle_sha256':{f.name:fixture.digest(f) for f in candidate.iterdir()},
   'samples':[],'verification':[],'timing_complete':False,'verified':False}
def save():(out/'report.json').write_text(json.dumps(r,indent=2)+'\n')
def run_phase(exe,repo,phase,d):
    start=time.perf_counter_ns();d.mkdir()
    args=['add',repo,d,'--file','assets/scene.bin','--file','src/file000.py'] if phase=='add' else ['commit',repo,d,*fixture.identity(5,'edit 5')]
    proc=subprocess.run(list(map(str,[exe,*args])),cwd=repo,env=env,capture_output=True,timeout=120)
    elapsed=(time.perf_counter_ns()-start)/1e9
    assert proc.returncode==0,(phase,proc.returncode,proc.stderr[-300:])
    assert proc.stdout.startswith(b'OK ')
    return {'elapsed_s':elapsed,'stdout':proc.stdout.decode(),'stderr':proc.stderr.decode()}
def run_trial(i,kind):
    d=out/f'{kind}-{i}';d.mkdir();repo=d/'repo';shutil.copytree(bench/f'run-native-16m/blood-{i}/repo',repo)
    fixture.change(repo,5,1<<24)
    exe=(bundle if kind=='baseline' else candidate)/'pebble-blood'
    add=run_phase(exe,repo,'add',d/'intent-add')
    commit=run_phase(exe,repo,'commit',d/'intent-commit')
    result={'trial':i,'kind':kind,'add':add,'commit':commit,'pair_s':add['elapsed_s']+commit['elapsed_s']}
    r['samples'].append(result);save()
    print(kind,i,add['elapsed_s'],commit['elapsed_s'],result['pair_s'],flush=True)
env=fixture.environment(out/'home',out/'tmp')
rng=random.Random(20261228)
for i in range(1,a.runs+1):
    order=['baseline','candidate'];rng.shuffle(order)
    for kind in order:run_trial(i,kind)
r['timing_complete']=True;save()
def inner_intent(path):
    raw=path.read_bytes()
    assert hashlib.sha256(raw[:-32]).digest()==raw[-32:]
    # Binding header (root dev/ino, meta dev/ino) differs across clones;
    # remaining exact sidecar, batch, commit and original fingerprint agree.
    return raw[:8]+raw[40:-32]
for i in range(1,a.runs+1):
    repos=[out/f'{kind}-{i}'/'repo' for kind in ('baseline','candidate')]
    proofs=[audit.verify(repo,bench/'run-native-16m/seed.bin',5) for repo in repos]
    objects=[audit.raw_objects(repo)[0] for repo in repos]
    assert objects[0]==objects[1]
    assert proofs[0]['native_commit_ids_newest_first']==proofs[1]['native_commit_ids_newest_first']
    for leaf in ['intent-add/intent.bin','intent-commit/commit-intent.bin']:
        assert inner_intent(out/f'baseline-{i}'/leaf)==inner_intent(out/f'candidate-{i}'/leaf)
    physical=[{p.name:fixture.digest(p) for p in (repo/'.pebble').glob('pack-*') if p.is_file()} for repo in repos]
    assert physical[0]==physical[1]
    r['verification'].append({'trial':i,'canonical_exact':True,'pack_inventory_exact':True,'external_intents_exact_except_repository_binding_and_its_checksum':True,'baseline':proofs[0],'candidate':proofs[1]})
    save()
r['summary']={}
for kind in ('baseline','candidate'):
    vals=[row for row in r['samples'] if row['kind']==kind]
    r['summary'][kind]={metric:{'median_s':statistics.median(v),'min_s':min(v),'max_s':max(v),'samples_s':v} for metric,v in [('add',[x['add']['elapsed_s'] for x in vals]),('commit',[x['commit']['elapsed_s'] for x in vals]),('pair',[x['pair_s'] for x in vals])]}
r['verified']=True;save()
print(json.dumps(r['summary'],indent=2),flush=True)
