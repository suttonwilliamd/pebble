#!/usr/bin/env python3
"""Final combined actual native public 16MiB five-revision four-way benchmark.

Serialized randomized pairs, verify every completed trial immediately outside
its measured CLI operations; retain first verified template of each variant,
delete only this harness's additional disposable copies after recording hashes.
Never use with a real repository. Explicit exclusive timing authorization.
"""
from __future__ import annotations
import argparse,hashlib,io,json,os,pathlib,platform,random,re,shutil,statistics,subprocess,tarfile
import fixture,verify_raw_history as audit,benchmark_native_16m as bench
P=pathlib.Path
BLOOD_COMMIT='unpublished commit-restore candidate based on df8c20bff56cb1bdd34734c4570323f0fbd38cba'
BLOOD_REMOTE_TREE='not yet published; exact candidate source tree recorded'
BLOOD_SOURCE_TREE='855437ad552da2d7eb92bd5ead3e7250d525b907'
LARGE_TREE='3b7e0acd018d21d09165c21c7e862cb338a8e41e'
GO_COMMIT='5e32fde099115f7ed3b3e0471e2812c6f0ead01b'
GO_TREE='bcdaa2e12c9516200b206deedb612fe75dfd2979'
TOOLS=('blood-default','blood-large','go','git')
EXPECTED_COUNTS={'blood-default':4295,'blood-large':437,'go':437}
SIZE=16<<20; REVS=4; TRIALS=3

def require(ok,reason):audit.require(ok,reason)
def call(argv,cwd,env,timeout):
 r=subprocess.run(list(map(str,argv)),cwd=cwd,env=env,capture_output=True,timeout=timeout)
 require(r.returncode==0,f"verification command failed {argv[1]}: {r.stderr[-400:]!r}");return r.stdout

def canonical_hash(objects):
 h=hashlib.sha256();count=0
 for addr,payload in sorted(objects.items()):
  if addr[0]==5:continue
  h.update(addr);h.update(hashlib.sha256(payload).digest());count+=1
 return {'noncommit_records':count,'noncommit_address_payload_sha256':h.hexdigest()}

def git_history(repo,seed,exe,env,timeout):
 expected=audit.fixture_expected(seed,REVS);checks=0
 for i,wants in enumerate(expected):
  rev='HEAD' if i==REVS else f'HEAD~{REVS-i}'
  raw=call([exe,'archive',rev],repo,env,timeout)
  with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
   actual={m.name:m for m in tar.getmembers() if m.isfile()}
   require(set(actual)==set(wants),'Git historical path set')
   for name,want in wants.items():
    require(fixture.sha(tar.extractfile(actual[name]).read())==want,'Git historical raw bytes mismatch');checks+=1
 for path,want in expected[-1].items():require(fixture.digest(repo/path)==want,'Git restored working bytes')
 require(len(call([exe,'rev-list','HEAD'],repo,env,timeout).splitlines())==REVS+1,'Git revision count')
 return {'verified':True,'historical_file_hash_checks':checks,'final_worktree_verified':True,'scope':'actual Git archive, 66 file hashes for each of 5 revisions, worktree final bytes and rev-list independent of timed full fsck'}

def retired(repo,variant):
 if variant=='git':return {'archives':0,'dirty_preimage_hash_matches':0,'scope':'Git has no Pebble retired archive'}
 meta=repo/'.pebble';paths=sorted(meta.glob('worktree-completed-*'))
 require(not (meta/'worktree-journal').exists(),'active worktree journal')
 if variant.startswith('blood-'):require(len(paths)==1,'expected one native retired archive')
 dirty=bytearray((repo/'assets/scene.bin').read_bytes());dirty[0]^=255;want=fixture.sha(dirty);matches=0;images=[]
 for ar in paths:
  require(ar.is_dir() and not ar.is_symlink(),'unsafe retired fixture archive')
  for name in ('old-000000','before-000000'):
   f=ar/name
   if not f.exists():continue
   require(f.is_file() and not f.is_symlink() and f.stat().st_size==SIZE and fixture.digest(f)==want,'retired dirty image mismatch')
   images.append({'slot':name,'bytes':f.stat().st_size,'sha256':want});matches+=1
 if variant.startswith('blood-'):require(matches==2,'expected original and duplicate retained dirty images')
 return {'archives':len(paths),'dirty_preimage_hash_matches':matches,'images':images,'scope':'actual retained dirty bytes; archive counted already inside repository metadata; zero archives is not a claim of equivalent recovery semantics'}

def verify_row(row,root,seed,bins,env,timeout):
 variant=row['tool'];repo=root/'repo';exe=bins[variant]
 require(row['history_complete'] and row['restore_verified'],'incomplete history/restore')
 expected_phases={'init':1,'add':5,'commit':5,'status_dirty':4,'status_clean':1,'restore':1,'fsck':1}
 for op,count in expected_phases.items():
  arr=[q for q in row['phases'] if q['phase']==op]
  require(len(arr)==count and all(q['ok'] and q.get('semantic_ok',True) for q in arr),f'incomplete or incorrect timed phase {op}')
 fsck=next(q for q in row['phases'] if q['phase']=='fsck')
 if variant=='git':v=git_history(repo,seed,exe,env,timeout)
 else:
  native=variant.startswith('blood-');rep='packed' if native else 'loose'
  v=audit.verify(repo,seed,REVS,row['native_commit_ids'] if native else None,representation=rep)
  count=EXPECTED_COUNTS[variant];require(v['typed_records']==count and v['historical_file_hash_checks']==330,'unexpected typed count/historical coverage')
  require(fsck['stdout_tail']==f'Verified {count} stored objects and all references\n' and not fsck['stderr_tail'],'timed full fsck output mismatch')
  objects,_,_=audit.raw_objects(repo) if native else audit.loose_objects(repo)
  v.update(canonical_hash(objects))
  if native:
   v['exact_intent_checks']=bench.audit_intents(root,v)
   require(len(v['exact_intent_checks'])==5,'all durable native add/commit intents required')
   if variant=='blood-default':require(v['exact_intent_checks'][0]['records']==4252 and v['exact_intent_checks'][0]['physical_frame_parts']==2,'original multi-part record count')
   require(call([exe,'history',repo],repo,env,timeout).decode().splitlines()==v['native_commit_ids_newest_first'],'native public history mismatch')
  else:
   # In addition to independent full raw reconstruction, exercise actual
   # ordinary reference-history show/log on changed leaves (untimed).
   v['actual_go_changed_history']=bench.verify_control('go',repo,seed,env,{'go':exe},timeout,True)
 v['timed_full_fsck_verified']=True;v['retired_dirty_verification']=retired(repo,variant)
 if variant=='git':
  v['git_objects_before_gc']=call([exe,'count-objects','-v'],repo,env,timeout).decode();call([exe,'gc'],repo,env,timeout);v['git_gc_metadata_after_untimed']=fixture.bytes_used(repo/'.git');v['git_objects_after_gc']=call([exe,'count-objects','-v'],repo,env,timeout).decode();call([exe,'fsck','--full'],repo,env,timeout)
 return v

def normalized(obj,root):
 if isinstance(obj,str):return obj.replace(str(root),'<OUTPUT>')
 if isinstance(obj,list):return [normalized(x,root) for x in obj]
 if isinstance(obj,dict):return {k:normalized(v,root) for k,v in obj.items()}
 return obj

def summaries(rows):
 result=bench.stats(rows)
 for variant,x in result.items():
  complete=[r for r in rows if r['tool']==variant and r.get('verification',{}).get('verified')]
  for field in ('metadata_before_restore','metadata_after_restore'):
   a=[r[field] for r in complete if field in r]
   for key in ('repository','external_intents','repository_plus_external','retired_worktree_archives'):
    if a:x['metrics'][field+'_'+key+'_medians']={n:statistics.median(v[key][n] for v in a) for n in ('apparent_bytes','allocated_bytes','files')}
  if variant=='git' and complete:
   a=[r['verification']['git_gc_metadata_after_untimed'] for r in complete];x['metrics']['git_gc_metadata_after_untimed_medians']={k:statistics.median(v[k] for v in a) for k in ('apparent_bytes','allocated_bytes','files')}
 return result

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for flag in ('default-bundle','large-bundle','go','out','preflight-report'):p.add_argument('--'+flag,type=P,required=True)
 p.add_argument('--approved-timing',action='store_true');p.add_argument('--op-timeout',type=int,default=180);p.add_argument('--trial-budget',type=int,default=600);p.add_argument('--verify-timeout',type=int,default=180)
 a=p.parse_args();require(a.approved_timing,'exclusive timing required');out=a.out.resolve();out.mkdir(exist_ok=False)
 bins={'blood-default':a.default_bundle.resolve()/'pebble-blood','blood-large':a.large_bundle.resolve()/'pebble-blood','go':a.go.resolve(),'git':P(shutil.which('git')).resolve()}
 hashes={k:{f.name:fixture.digest(f) for f in sorted(v.parent.iterdir()) if f.is_file()} for k,v in bins.items() if k.startswith('blood-')};require(all(len(h)==11 and 'pebble-native-add' in h for h in hashes.values()),'requires 11 executable bundles')
 pre=json.load(open(a.preflight_report));require(pre.get('verified') and pre.get('binary_sha256')=={k:fixture.digest(v) for k,v in bins.items() if k!='git'} and pre.get('bundle_sha256')==hashes,'preflight not verified against exact timed executables')
 env=fixture.environment(out/'home',out/'tmp');seed=out/'seed.bin';seed.write_bytes(random.Random(fixture.SEED).randbytes(SIZE));require(fixture.digest(seed)=='7308d10c21d77e99446deae2aec2b7a174b7bb38587916c0a94051a2b8c12993','exact frozen seed mismatch')
 report={'dataset':{'binary_bytes':SIZE,'seed':fixture.SEED,'source_files':64,'selected_config_files':1,'files':66,'revisions_after_initial':REVS,'localized_edit_bytes':fixture.EDIT_BYTES,'initial_asset_sha256':fixture.digest(seed),'asset':'assets/scene.bin','source_change':'one line appended per revision'},'conditions':{'blood_commit':BLOOD_COMMIT,'blood_remote_tree':BLOOD_REMOTE_TREE,'blood_exact_source_tree':BLOOD_SOURCE_TREE,'source_tree_scope':'Git SHA1 tree of all 140 blood-port *.blood source files; exact per-file SHA256 lists archived separately','blood_opt_in_large_tree':LARGE_TREE,'large_policy_original_patch_sha256':'fc0ea393095812f281660f0e907d530e47899d6e6feac61490ccc0d933a8c328','preflight_report_sha256':fixture.digest(a.preflight_report),'go_commit':GO_COMMIT,'go_tree':GO_TREE,'go_role':'frozen Go compatibility/reference benchmark; no new performance work','git_version':subprocess.check_output([bins['git'],'--version'],text=True).strip(),'toolchain':'Blood0.0.26/Clang19 Linux native; actual public launcher/helper; Go1.24.4','kernel':platform.release(),'machine':platform.machine(),'binary_sha256':{k:fixture.digest(v) for k,v in bins.items()},'bundle_sha256':hashes,'planned_trials':TRIALS,'order':'deterministic random interleaving serialized variant order per trial; verification after each run outside operation timer; no forced cold cache or CPU pinning','time':'actual CLI startup and execution; external intent mkdir included for Blood; preparation/edit/metadata/verification excluded','op_timeout_s':a.op_timeout,'trial_budget_s':a.trial_budget,'verify_timeout_s':a.verify_timeout,'native_full_fsck':'actual public fsck verifies published physical copies and semantic closure, refs and staging, including unreachable; Git full fsck has different object/connectivity semantics; no claim identical coverage; none checks arbitrary working bytes','storage':'repository metadata apparent and allocated incl retired archives, retained external intents separate and sum; no automatic or explicit compaction enabled; archived dirty bytes are already included in repository total; Git gc separately untimed after loose fsck','policies':{'blood-default':'original regular ROCK 512-8192 bytes/window48','blood-large':'separate opt-in regular >=1MiB ROCK 64-256KiB/window48 otherwise original; not default','go':'adopted optimized large regular policy','git':'stock Git loose first, separately gc'},'cleanup':'first verified complete template per variant retained; later trial copies removed only after raw output and all verification frozen; failed partials retained and remaining measurements of that variant censored'},'trials':[],'skipped':[],'timing_complete':False,'verified':False}
 bench.save(out,report);rng=random.Random(fixture.SEED);stopped=set();keepers=set();parity={}
 for i in range(1,TRIALS+1):
  order=list(TOOLS);rng.shuffle(order);print('ORDER',i,order,flush=True)
  for variant in order:
   if variant in stopped:report['skipped'].append({'tool':variant,'trial':i,'reason':'previous trial failed mandatory correctness or timed operation'});continue
   require(shutil.disk_usage(out).free>=350<<20,'insufficient bounded disposable fixture space')
   root=out/f'{variant}-{i}'
   try:
    row=bench.timed_trial(variant,i,root,seed,env,bins,out,report,a.op_timeout,a.trial_budget)
    v=verify_row(row,root,seed,bins,env,a.verify_timeout);row['verification']=v
    if variant in ('blood-large','go'):
     require(v['noncommit_records']==432,'noncommit record count')
     old=parity.setdefault(i,{});old[variant]=v['noncommit_address_payload_sha256']
     if len(old)==2:require(len(set(old.values()))==1,'optimized Go/Blood canonical noncommit payload mismatch')
    row['template_retained']=variant not in keepers;keepers.add(variant)
    bench.save(out,report)
    print('VERIFIED',variant,i,v['historical_file_hash_checks'],v.get('typed_records'),flush=True)
    if not row['template_retained']:
     # This exact path was created by this run; no shared input/user repo is removed.
     require(root.parent==out and root.name==f'{variant}-{i}' and root.is_dir() and not root.is_symlink(),'unsafe cleanup path')
     shutil.rmtree(root)
   except Exception as exc:
    stopped.add(variant);row=next((r for r in report['trials'] if r['tool']==variant and r['trial']==i),None)
    if row is not None:row['verification']={'verified':False,'failure':str(exc)[:1000]}
    print('FAILED',variant,i,str(exc),flush=True);bench.save(out,report)
  bench.save(out,report)
 report['timing_complete']=True;report['verified']=len(report['trials'])==TRIALS*len(TOOLS) and all(r.get('verification',{}).get('verified') for r in report['trials']) and not stopped and len(parity)==TRIALS and all(len(v)==2 and len(set(v.values()))==1 for v in parity.values());report['canonical_noncommit_parity_by_trial']=parity;report['summaries']=summaries(report['trials']);report=normalized(report,out);bench.save(out,report);print('QUALIFIED',report['verified'],flush=True);print(json.dumps(report['summaries'],indent=2),flush=True);return 0 if report['verified'] else 1
if __name__=='__main__':raise SystemExit(main())
