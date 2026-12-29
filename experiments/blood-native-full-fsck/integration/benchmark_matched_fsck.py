#!/usr/bin/env python3
"""Matched full fsck, physical store controlled for Pebble Go/Blood.
All histories are previously verified synthetic five-revision 16MiB fixtures.
Run only in an exclusive measurement window, fresh disposable copies."""
import argparse,hashlib,json,os,pathlib,random,shutil,stat,statistics,subprocess,sys,time
P=pathlib.Path
p=argparse.ArgumentParser()
for k in ('blood-bundle','go','git','benchmark','out','patch'):p.add_argument('--'+k,type=P,required=True)
p.add_argument('--policy-fixture',type=P,help='Optional separate already verified large-file policy candidate (437-record raw packed histories)')
p.add_argument('--approved-timing',action='store_true')
p.add_argument('--discard-clones',action='store_true',help='After complete verification, remove ONLY generated disposable repo copies from this fresh output directory; retain report and original fixture histories')
a=p.parse_args();assert a.approved_timing
bundle,go,git,bench,out,patch=[getattr(a,k).resolve() for k in ('blood_bundle','go','git','benchmark','out','patch')]
sys.path.insert(0,str(bench));import fixture,verify_raw_history as audit
blood=bundle/'pebble-blood';helper=bundle/'pv2-codec'
GO_SOURCE='23f47b5f6d09a8f87269a2e0e76fe79ccc5b32a0';GO_SHA='436fe2bc2593242fcc23900170c9e8acbc86dee25ba534a3b90ef181e0b8d0bb';GIT_SHA='97544cf49c1d8cd7e4963e396bea2b7a54c408992c7afbea6ecee013fe51a755'
assert fixture.digest(go)==GO_SHA and fixture.digest(git)==GIT_SHA
old_root=bench/'run-native-16m';original=old_root/'report.json';old=json.loads(original.read_bytes());assert old['verified']
raw_original=json.loads((old_root/'native-raw-audit.json').read_text());assert raw_original['verified']
cohorts=[('original-rock-4295',old_root,'blood',4295,fixture.digest(original))]
if a.policy_fixture:
    q=a.policy_fixture.resolve();doc=q/'report-public.json';report=json.loads(doc.read_bytes())
    assert report['verified'] and report['candidate_go_noncommit_payload_identity_all_trials']
    assert all(x['typed_records']==437 and x['raw_verified'] for x in report['verification'] if x['variant']=='new')
    cohorts.append(('experimental-large-rock-437',q,'new',437,fixture.digest(doc)))
out.mkdir(parents=True,exist_ok=False)
env=fixture.environment(out/'home',out/'tmp')
r={'conditions':{'trials':3,'order':'fixed-seed randomized serialized interleaved three tool trials within each cohort','cache':'warm filesystem, no cache eviction or CPU pinning','timing':'actual complete full CLI fsck including process launch; cloning, SHA/digest verification, inventory proof excluded',
                 'native_base':'f0560f189c93876256f3fd608f11a82c601b1056','native_base_tree':'6ac079e262185ee5a6fa77e5ed6ffb3547c4c954','native_full_fsck_patch_sha256':fixture.digest(patch),
                 'native_bundle_sha256':{f.name:fixture.digest(f) for f in bundle.iterdir() if f.is_file()},'go_source':GO_SOURCE,'go_sha256':GO_SHA,'git_sha256':GIT_SHA,'git_version':subprocess.check_output([str(git),'--version'],text=True).strip(),
                 'scope':'Blood and Go verify byte-identical raw packed Pebble physical store copies in each paired trial; Git verifies equivalent logical five-revision history in its own default-GC packed format. Git object/connectivity integrity and Pebble typed physical copies/manifest raw hashes/refs/index differ in semantics. No arbitrary dirty file verification, no actual user repositories. Experimental large-Rock policy history is separate from original policy.'},
   'cohorts':{},'samples':[],'verified':False,'timing_complete':False}
def save():(out/'report.json').write_text(json.dumps(r,indent=2)+'\n')
def tree_digest(repo):
    parts=[]
    for parent,dirs,files in os.walk(repo,followlinks=False):
        for name in dirs+files:
            f=P(parent)/name;st=f.lstat();mode=st.st_mode
            val=fixture.digest(f) if stat.S_ISREG(mode) else os.readlink(f) if stat.S_ISLNK(mode) else None
            parts.append((str(f.relative_to(repo)),mode,st.st_size if val is not None else 0,val))
    return hashlib.sha256(json.dumps(sorted(parts),separators=(',',':')).encode()).hexdigest()
def run_untimed(exe,repo,*args):
    p=subprocess.run(list(map(str,[exe,*args])),cwd=repo,env=env,capture_output=True,timeout=120)
    assert p.returncode==0,(args[0],p.returncode,p.stderr[-400:])
    return p.stdout
def worktree(repo):return {p:fixture.digest(repo/p) for p in fixture.select_initial()}
# Preclone and independently hash each input before exclusive measurements.
for cohort,root,prefix,expected_count,reportsha in cohorts:
    r['cohorts'][cohort]={'expected_pebble_typed_objects':expected_count,'source_fixture_report_sha256':reportsha,'git_source_fixture_report_sha256':fixture.digest(original),'preflight':[],'verification':[]}
    for i in range(1,4):
        packed=root/f'{prefix}-{i}'/'repo';git_source=old_root/f'git-{i}'/'repo'
        assert list((git_source/'.git/objects/pack').glob('*.pack')),'expected prior Git GC'
        original_digest=tree_digest(packed);git_digest=tree_digest(git_source)
        assert worktree(packed)==worktree(git_source),'logical working images mismatch'
        objs=audit.raw_objects(packed)[0];assert len(objs)==expected_count
        exact={audit.typed(k):'reachable' for k in objs}
        for kind,src,want in [('git',git_source,git_digest),('go',packed,original_digest),('blood',packed,original_digest)]:
            dest=out/cohort/f'{kind}-{i}'/'repo';dest.parent.mkdir(parents=True);shutil.copytree(src,dest)
            assert tree_digest(dest)==want and worktree(dest)==worktree(packed)
        r['cohorts'][cohort]['preflight'].append({'trial':i,'pebble_clone_digest':original_digest,'git_clone_digest':git_digest,'selected_66_file_images_equal':True,'expected_inventory_count':len(exact),'exact_native_go_physical_copy':True})
        save()
rng=random.Random(20261228)
for cohort,root,prefix,expected_count,reportsha in cohorts:
    for i in range(1,4):
        order=['git','go','blood'];rng.shuffle(order)
        for kind in order:
            repo=out/cohort/f'{kind}-{i}'/'repo'
            exe=git if kind=='git' else go if kind=='go' else blood
            args=['fsck','--full'] if kind=='git' else ['fsck'] if kind=='go' else ['fsck',repo]
            start=time.perf_counter_ns()
            proc=subprocess.run(list(map(str,[exe,*args])),cwd=repo,env=env,capture_output=True,timeout=120)
            elapsed=(time.perf_counter_ns()-start)/1e9
            row={'cohort':cohort,'trial':i,'tool':kind,'elapsed_s':elapsed,'returncode':proc.returncode,'stdout':proc.stdout.decode(errors='replace'),'stderr':proc.stderr.decode(errors='replace')}
            r['samples'].append(row);save()
            assert proc.returncode==0,(kind,i,proc.stderr[-400:])
            if kind!='git':assert proc.stdout==f'Verified {expected_count} stored objects and all references\n'.encode()
            print(cohort,i,kind,round(elapsed,6),flush=True)
r['timing_complete']=True;save()
# Post-timing exact clones and independent complete typed inventory. The
# measured default command is not the additional inventory command.
for cohort,root,prefix,expected_count,_ in cohorts:
    for i in range(1,4):
        source=root/f'{prefix}-{i}'/'repo'
        m=r['cohorts'][cohort]['preflight'][i-1]
        reps={k:out/cohort/f'{k}-{i}'/'repo' for k in ('git','go','blood')}
        assert tree_digest(reps['git'])==m['git_clone_digest']
        for kind in ('go','blood'):assert tree_digest(reps[kind])==m['pebble_clone_digest']
        assert worktree(reps['git'])==worktree(reps['go'])==worktree(reps['blood'])
        ids=audit.raw_objects(source)[0];expect={audit.typed(k):'reachable' for k in ids}
        detail=run_untimed(blood,reps['blood'],'fsck-inventory',reps['blood'])
        given={};metrics={}
        for line in detail.decode().splitlines():
            x=line.split('\t')
            if x[0]=='object':assert x[1] not in given;given[x[1]]=x[2]
            else:metrics[x[0]]=x[1]
        assert given==expect and metrics['reachable']==str(expected_count) and metrics['unreachable']=='0'
        git_count=len(run_untimed(git,reps['git'],'cat-file','--batch-all-objects','--batch-check').splitlines())
        assert git_count==94 and len(run_untimed(git,reps['git'],'rev-list','HEAD').splitlines())==5
        # Postverification inventory doesn't change anything either.
        assert tree_digest(reps['blood'])==m['pebble_clone_digest']
        r['cohorts'][cohort]['verification'].append({'trial':i,'clone_metadata_worktree_unchanged':True,'same_66_selected_file_images':True,'exact_native_typed_inventory_oracle':True,'typed_records':expected_count,'git_objects':git_count,'git_commits':5})
        save()
    for kind in ('git','go','blood'):
        val=[x['elapsed_s'] for x in r['samples'] if x['cohort']==cohort and x['tool']==kind]
        assert len(val)==3
        r['cohorts'][cohort].setdefault('summary',{})[kind]={'n':3,'samples_s':val,'median_s':statistics.median(val),'min_s':min(val),'max_s':max(val)}
r['verified']=True;save()
if a.discard_clones:
    for cohort,_,_,_,_ in cohorts:
        for i in range(1,4):
            for kind in ('git','go','blood'):
                repo=out/cohort/f'{kind}-{i}'/'repo'
                assert repo.parent.parent.parent==out and repo.is_dir() and not repo.is_symlink()
                shutil.rmtree(repo)
    r['discarded_verified_disposable_clones']=True;save()
print(json.dumps({k:v['summary'] for k,v in r['cohorts'].items()},indent=2),flush=True)
