#!/usr/bin/env python3
"""Paired real public native add, exact copied packed histories and intent/metadata parity."""
import argparse,hashlib,json,os,pathlib,random,shutil,statistics,subprocess,time
P=pathlib.Path
p=argparse.ArgumentParser();p.add_argument('--baseline',type=P,required=True);p.add_argument('--candidate',type=P,required=True);p.add_argument('--bundle',type=P,required=True);p.add_argument('--history',type=P,required=True);p.add_argument('--oracle',type=P,required=True);p.add_argument('--out',type=P,required=True);p.add_argument('--profile',type=P);p.add_argument('--approved-timing',action='store_true');a=p.parse_args();assert a.profile or a.approved_timing
out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
def sha(b):return hashlib.sha256(b).hexdigest()
def digest(f):
 with f.open('rb') as s:return hashlib.file_digest(s,'sha256').hexdigest()
def meta(r):return {p.relative_to(r/'.pebble').as_posix():digest(p) for p in (r/'.pebble').rglob('*') if p.is_file() and not p.name.endswith('.guard')}
def work(r):return {p.relative_to(r).as_posix():digest(p) for p in r.rglob('*') if p.is_file() and '.pebble' not in p.relative_to(r).parts}
def parse_intent(f):
 b=f.read_bytes();assert b[:8]==b'PBADD\0\0\1' and hashlib.sha256(b[:-32]).digest()==b[-32:]; n=int.from_bytes(b[40:48],'big');m=int.from_bytes(b[48:56],'big');assert 56+n+m+32==len(b);return sha(b[56:56+n]),sha(b[56+n:-32]),n,m
bins={}
for mode,exe in [('baseline',a.baseline),('candidate',a.candidate)]:
 b=out/(mode+'-bundle');shutil.copytree(a.bundle,b);shutil.copy2(exe,b/'pebble-native-add');bins[mode]=b/'pebble-blood'
report={'source':'18ad5ed03ff5f03c05616fa8c82a793a9e8bdc08','scope':'same exact opt-in large policy both; actual public add sixth revision on copies of previously independently qualified native packed five-revision fixture; no commit/restore timed; hash checks outside timing, profile separate','binary_sha256':{k:{f.name:digest(f) for f in v.parent.iterdir() if f.is_file()} for k,v in bins.items()},'trials':[],'verified':False}
assert [k for k,v in report['binary_sha256']['baseline'].items() if report['binary_sha256']['candidate'][k]!=v]==['pebble-native-add']
expected=meta(a.history);w=work(a.history);rng=random.Random(20261229)
for i in range(1,2 if a.profile else 4):
 modes=list(bins);rng.shuffle(modes);results={}
 for mode in modes:
  r=out/f'{mode}-{i}';shutil.copytree(a.history,r);assert meta(r)==expected and work(r)==w
  asset=r/'assets/scene.bin';with_data=bytearray(asset.read_bytes());with_data[5242880:5246976]=bytes(x^0x5a for x in with_data[5242880:5246976]);asset.write_bytes(with_data); edited=work(r)
  intent=out/f'{mode}-{i}-intent';intent.mkdir()
  env=os.environ.copy();env.pop('PEBBLE_IO_PROFILE',None);env.pop('LD_PRELOAD',None)
  if a.profile:env.update(LD_PRELOAD=str(a.profile.resolve()),PEBBLE_IO_PROFILE=str(out/f'{mode}.json'))
  t=time.monotonic();q=subprocess.run([bins[mode],'add',r,intent,'--file','assets/scene.bin'],cwd=r,capture_output=True,env=env,timeout=120);elapsed=time.monotonic()-t
  assert q.returncode==0,(q.stdout,q.stderr);assert work(r)==edited
  # Native helper's packed graph and index exact proof; independent Go fsck
  # validates all objects outside timed phase. Use adopted accelerated Go read
  # verifier only as compatibility oracle, never Go writer/performance work.
  qv=subprocess.run([a.oracle.resolve(),'fsck'],cwd=r,capture_output=True,timeout=120);assert qv.returncode==0,qv.stderr
  iv=parse_intent(intent/'intent.bin');results[mode]=(meta(r),iv,edited)
  record={'mode':mode,'trial':i,'elapsed_s':elapsed if not a.profile else None,'status':q.returncode,'stdout':q.stdout.decode(),'stderr':q.stderr.decode(),'verified_fsck':qv.stdout.decode().strip(),'intent_sidecar_sha256':iv[0],'intent_batch_sha256':iv[1],'sidecar_bytes':iv[2],'batch_bytes':iv[3],'worktree_asset_sha256':edited['assets/scene.bin'],'metadata_sha256':sha(json.dumps(meta(r),sort_keys=True).encode())}
  report['trials'].append(record);(out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(record),flush=True)
 assert results['baseline']==results['candidate'],'new raw pack/index or captured payload differs'
report['verified']=True
if not a.profile:
 report['summaries']={k:{'samples_s':vals,'median_s':statistics.median(vals),'min_s':min(vals),'max_s':max(vals)} for k in bins for vals in [[x['elapsed_s'] for x in report['trials'] if x['mode']==k]]}
(out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report.get('summaries',{}),indent=2))
