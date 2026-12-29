#!/usr/bin/env python3
"""Instrument exact frozen native add/commit on synthetic five-commit 16 MiB history.
No timing claims: libc interposition overhead is not release benchmark.
The cloned source remains untouched; exact sixth commit independently verified.
"""
import argparse,hashlib,json,os,pathlib,resource,shutil,subprocess,sys,time
P=pathlib.Path
p=argparse.ArgumentParser()
p.add_argument('--benchmark',type=P,required=True)
p.add_argument('--out',type=P,required=True)
p.add_argument('--interposer',type=P,required=True)
p.add_argument('--approved-window',action='store_true')
a=p.parse_args(); assert a.approved_window
bench=a.benchmark.resolve(); out=a.out.resolve(); interposer=a.interposer.resolve()
sys.path.insert(0,str(bench))
import fixture,verify_raw_history as audit
old=json.loads((bench/'run-native-16m/report.json').read_text())
assert old['verified'] and old['conditions']['blood_source_commit']=='f1683f448a642800d12c340a6eb839ec503ac3a8'
bundle=bench/'bundle'; launcher=bundle/'pebble-blood'
names=['pebble-blood','pebble-native-add','pebble-native-commit']
for name in names: assert fixture.digest(bundle/name)==old['conditions']['bundle_sha256'][name]
out.mkdir(parents=True,exist_ok=False)
repo=out/'repo'; shutil.copytree(bench/'run-native-16m/blood-1/repo',repo)
fixture.change(repo,5,1<<24)
env=fixture.environment(out/'home',out/'tmp')
env['LD_PRELOAD']=str(interposer)
r={'source_commit':old['conditions']['blood_source_commit'],'binary_sha256':{n:fixture.digest(bundle/n) for n in names},
   'interposer_sha256':fixture.digest(interposer),'scope':'one instrumented sixth revision of clone of fully verified five-revision 16 MiB fixture; output is diagnostic, not release timing; original fixture unchanged',
   'operations':{},'verified':False}
def run(phase,argv):
    e=env.copy(); report=out/(phase+'.json');e['PEBBLE_IO_PROFILE']=str(report)
    start=time.monotonic(); u0=resource.getrusage(resource.RUSAGE_CHILDREN)
    task=subprocess.run(list(map(str,[launcher,*argv])),cwd=repo,env=e,capture_output=True,timeout=120)
    u1=resource.getrusage(resource.RUSAGE_CHILDREN)
    assert task.returncode==0,task.stderr[-500:]
    counters=json.loads(report.read_text())
    r['operations'][phase]={'wall_s_instrumented':time.monotonic()-start,'user_cpu_s':u1.ru_utime-u0.ru_utime,'system_cpu_s':u1.ru_stime-u0.ru_stime,
      'calls':counters,'stdout':task.stdout.decode(),'stderr':task.stderr.decode(),
      'pack_read_bytes':sum(v['bytes'] for k,v in counters.items() if k in ('read/pack_data','pread/pack_data')),
      'pack_data_opens':sum(v['calls'] for k,v in counters.items() if k in ('open/pack_data','openat/pack_data')),
      'fsync_calls':sum(v['calls'] for k,v in counters.items() if k.startswith('fsync/')),
      'fsync_s':sum(v['ns'] for k,v in counters.items() if k.startswith('fsync/'))/1e9}
    (out/'report.json').write_text(json.dumps(r,indent=2)+'\n')
    print(phase,{k:v for k,v in r['operations'][phase].items() if k!='calls'},flush=True)
for phase in ('add','commit'):
    d=out/('intent-'+phase);d.mkdir()
    args=['add',repo,d,'--file','assets/scene.bin','--file','src/file000.py'] if phase=='add' else ['commit',repo,d,*fixture.identity(5,'edit 5')]
    run(phase,args)
r['verification']=audit.verify(repo,bench/'run-native-16m/seed.bin',5)
r['verified']=True
(out/'report.json').write_text(json.dumps(r,indent=2)+'\n')
print('independent six-revision proof:',r['verification']['typed_records'],r['verification']['historical_file_hash_checks'],flush=True)
