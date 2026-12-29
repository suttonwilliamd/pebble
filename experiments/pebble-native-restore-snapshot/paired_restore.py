#!/usr/bin/env python3
"""Fresh paired native public HEAD restore only; synthetic history, no timing without approval."""
import argparse,hashlib,json,os,pathlib,random,shutil,statistics,subprocess,time
P=pathlib.Path
p=argparse.ArgumentParser();p.add_argument('--old',type=P,required=True);p.add_argument('--new',type=P,required=True);p.add_argument('--history',type=P,required=True);p.add_argument('--out',type=P,required=True);p.add_argument('--approved-timing',action='store_true');a=p.parse_args();assert a.approved_timing
a.out.mkdir(parents=True,exist_ok=False)
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def metadata(r):
 m=r/'.pebble';return {p.relative_to(m).as_posix():digest(p) for p in m.rglob('*') if p.is_file() and not p.is_symlink() and not p.name.endswith('.guard') and not p.relative_to(m).as_posix().startswith('worktree-')}
variants={'old':a.old.resolve(),'new':a.new.resolve()};hashes={k:{p.name:digest(p) for p in v.parent.iterdir() if p.is_file()}for k,v in variants.items()}
assert set(hashes['old'])==set(hashes['new']);assert [k for k in hashes['old'] if hashes['old'][k]!=hashes['new'][k]]==['pebble-nestedrestore']
report={'scope':'paired HEAD restore only, same source large-file policy plus prior same-root select baseline versus exact single-root neutral packed snapshot patch; fresh clone per run, uninstrumented public command wall latency, all required work included; verification and clone preparation outside time, no other control tools or operations timed','binary_sha256':hashes,'trials':[],'verified':False}
rng=random.Random(20261228);expected=digest(a.history/'assets/scene.bin');expected_meta=metadata(a.history)
for trial in range(1,4):
 order=list(variants);rng.shuffle(order)
 for variant in order:
  root=a.out/f'{variant}-{trial}';shutil.copytree(a.history,root);asset=root/'assets/scene.bin';assert digest(asset)==expected and metadata(root)==expected_meta
  with asset.open('r+b') as f:f.seek(123);f.write(b'corruption to restore')
  dirty=digest(asset);assert dirty!=expected
  start=time.monotonic();rc=subprocess.run([variants[variant],'restore',root,'HEAD','assets/scene.bin'],cwd=root,capture_output=True,timeout=120);elapsed=time.monotonic()-start
  ok=rc.returncode==0 and rc.stdout==b'OK\n' and digest(asset)==expected and metadata(root)==expected_meta and not (root/'.pebble/worktree-journal').exists()
  report['trials'].append({'variant':variant,'trial':trial,'elapsed_s':elapsed,'exit':rc.returncode,'verified':ok,'sha256':digest(asset),'stdout':rc.stdout.decode(),'stderr':rc.stderr.decode()});(a.out/'report.json').write_text(json.dumps(report,indent=2)+'\n');assert ok,report['trials'][-1]
report['verified']=True;report['summaries']={v:{'samples_s':values,'median_s':statistics.median(values),'min_s':min(values),'max_s':max(values)} for v in variants for values in [[x['elapsed_s'] for x in report['trials'] if x['variant']==v]]};(a.out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report['summaries'],indent=2))
