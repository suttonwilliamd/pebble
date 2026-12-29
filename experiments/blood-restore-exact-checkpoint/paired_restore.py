#!/usr/bin/env python3
"""Fresh matched public HEAD restore; retain proofs, delete only own verified clones."""
import argparse,hashlib,json,os,pathlib,random,shutil,statistics,subprocess,time,sys,tempfile
P=pathlib.Path
p=argparse.ArgumentParser()
for k in ('old','new','history','seed','oracle','harness','out'):p.add_argument('--'+k,type=P,required=True)
p.add_argument('--approved-timing',action='store_true');a=p.parse_args();assert a.approved_timing
sys.path.insert(0,str(a.harness));import verify_raw_history as audit
a.out.mkdir(parents=True,exist_ok=False)
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def metadata(r):
 m=r/'.pebble';return {p.relative_to(m).as_posix():digest(p) for p in m.rglob('*') if p.is_file() and not p.is_symlink() and not p.name.endswith('.guard') and not p.relative_to(m).as_posix().startswith('worktree-')}
def work(r):
 return {p.relative_to(r).as_posix():digest(p) for p in r.rglob('*') if p.is_file() and not p.is_symlink() and '.pebble' not in p.relative_to(r).parts}
def archives(r):
 return {p.relative_to(r/'.pebble').as_posix():digest(p) for p in (r/'.pebble').glob('worktree-completed-*/*') if p.is_file() and not p.is_symlink()}
def run(argv,cwd):
 q=subprocess.run(list(map(str,argv)),cwd=cwd,capture_output=True,timeout=120);assert q.returncode==0,(q.args,q.returncode,q.stderr[:300]);return q.stdout.decode()
variants={'old':a.old.resolve(),'new':a.new.resolve()};hashes={k:{p.name:digest(p) for p in v.parent.iterdir() if p.is_file()}for k,v in variants.items()}
assert set(hashes['old'])==set(hashes['new']);assert [k for k in hashes['old'] if hashes['old'][k]!=hashes['new'][k]]==['pebble-nestedrestore']
report={'scope':'paired HEAD restore only current opt-in packed 16MiB 5-revision history; baseline vs exact raw packed checkpoint candidate; only native nested helper differs. Full public command timer, clone/preparation and independent verification excluded. All original and new retired archive images verified, Go and native full fsck, 330 historical hashes. No Git timing.','binary_sha256':hashes,'trials':[],'verified':False}
rng=random.Random(20261228);expected=digest(a.history/'assets/scene.bin');expected_meta=metadata(a.history);expected_work=work(a.history);expected_arch=archives(a.history)
for trial in range(1,4):
 order=list(variants);rng.shuffle(order)
 for variant in order:
  root=a.out/f'{variant}-{trial}';shutil.copytree(a.history,root);asset=root/'assets/scene.bin';assert digest(asset)==expected and metadata(root)==expected_meta and work(root)==expected_work and archives(root)==expected_arch
  with asset.open('r+b') as f:f.seek(123);f.write(b'corruption to restore')
  dirty=digest(asset);assert dirty!=expected
  with tempfile.TemporaryFile() as stdout,tempfile.TemporaryFile() as stderr:
   start=time.monotonic();child=subprocess.Popen([variants[variant],'restore',root,'HEAD','assets/scene.bin'],cwd=root,stdout=stdout,stderr=stderr)
   while True:
    pid,st,u=os.wait4(child.pid,os.WNOHANG)
    if pid:break
    if time.monotonic()-start>120:child.kill();os.wait4(child.pid,0);raise RuntimeError('restore timeout')
    time.sleep(.005)
   elapsed=time.monotonic()-start;child.returncode=os.waitstatus_to_exitcode(st);stdout.seek(0);stderr.seek(0);out=stdout.read();err=stderr.read()
  assert child.returncode==0 and out==b'OK\n' and digest(asset)==expected and metadata(root)==expected_meta and work(root)==expected_work and not (root/'.pebble/worktree-journal').exists(),(child.returncode,out,err)
  ar=archives(root);assert all(ar[k]==v for k,v in expected_arch.items());new={k:v for k,v in ar.items() if k not in expected_arch};assert len({k.split('/')[0] for k in new})==1
  for leaf in ('before-000000','old-000000'):assert [v for k,v in new.items() if k.endswith('/'+leaf)]==[dirty]
  v=audit.verify(root,a.seed,4);assert v['historical_file_hash_checks']==330 and v['typed_records']==437
  go=run([a.oracle,'fsck'],root);native=run([variants[variant],'fsck',root],root)
  assert 'Verified 437 stored objects and all references' in go and 'Verified 437 stored objects and all references' in native
  row={'variant':variant,'trial':trial,'elapsed_s':elapsed,'rss_kib':u.ru_maxrss,'user_cpu_s':u.ru_utime,'system_cpu_s':u.ru_stime,'exit':0,'verified':True,'sha256':digest(asset),'dirty_sha256':dirty,'retired_new_images':{k.split('/')[-1]:v for k,v in new.items() if k.endswith('/before-000000') or k.endswith('/old-000000')},'go_fsck':go,'native_fsck':native,'raw_history':v}
  report['trials'].append(row);(a.out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(variant,trial,elapsed,row['rss_kib'],'verified',flush=True)
  assert root.parent==a.out and not root.is_symlink();shutil.rmtree(root)
report['verified']=True;report['summaries']={v:{k:{'samples':[r[k] for r in report['trials'] if r['variant']==v],'median':statistics.median(r[k] for r in report['trials'] if r['variant']==v)} for k in ('elapsed_s','rss_kib','user_cpu_s','system_cpu_s')}for v in variants};(a.out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report['summaries'],indent=2))
