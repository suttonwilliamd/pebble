#!/usr/bin/env python3
"""Matched exact status of verified synthetic 16MiB, five-revision histories.
Both Blood variants receive identical packed histories. Go receives corresponding
verified loose history, Git receives equivalent logical history. No real repos.
"""
import argparse,hashlib,json,os,pathlib,random,shutil,stat,statistics,subprocess,sys,time
P=pathlib.Path
p=argparse.ArgumentParser()
for k in ('baseline-bundle','candidate-bundle','go','git','benchmark','policy-fixture','out','patch'):
    p.add_argument('--'+k,type=P,required=True)
p.add_argument('--original-policy',action='store_true',help='Use separate original 4295-object cohort instead of opt-in 437')
p.add_argument('--approved-timing',action='store_true')
a=p.parse_args();assert a.approved_timing
base,new,go,git,bench,policy,out,patch=[getattr(a,k).resolve() for k in ('baseline_bundle','candidate_bundle','go','git','benchmark','policy_fixture','out','patch')]
sys.path.insert(0,str(bench));import fixture,verify_raw_history as audit
dig=fixture.digest
root=bench/'run-native-16m' if a.original_policy else policy
prefix='blood' if a.original_policy else 'new'
count=4295 if a.original_policy else 437
source_report=root/('report.json' if a.original_policy else 'report-public.json')
d=json.loads(source_report.read_text());assert d['verified']
assert dig(go)=='436fe2bc2593242fcc23900170c9e8acbc86dee25ba534a3b90ef181e0b8d0bb'
assert dig(git)=='97544cf49c1d8cd7e4963e396bea2b7a54c408992c7afbea6ecee013fe51a755'
binaries={'old':base/'pebble-blood','new':new/'pebble-blood','go':go,'git':git}
oldhash={f.name:dig(f) for f in base.iterdir() if f.is_file()};newhash={f.name:dig(f) for f in new.iterdir() if f.is_file()}
assert oldhash.keys()==newhash.keys()
assert [k for k in oldhash if oldhash[k]!=newhash[k]]==['pebble-inspect']
out.mkdir(parents=True,exist_ok=False);env=fixture.environment(out/'home',out/'tmp')
r={'cohort':('original-ROCK-4295' if a.original_policy else 'experimental-large-ROCK-437'),
   'fixture_report_sha256':dig(source_report),'fixture':{'bytes':16<<20,'selected_files':66,'revisions':5,'typed_objects':count},
   'condition':{'n':3,'cache':'fresh processes; filesystem warm; no eviction/pinning','order':'fixed-seed randomized interleaved tools, both clean and dirty separately; exclusive resource window',
               'timing':'actual public status including process dispatch; fresh verified disposable clone prep, dirty edit, output verification excluded',
               'blood_source':'2d8f18d5 source-equivalent exact verified code tree 1c0b272d07d89941d212b77f6379d29def0a701c',
               'scope':'native old/new byte-identical physical pack copies, same 66 file worktree images and exact synthetic local modification; exact Go source uses corresponding verified loose history; Git equivalent logical history, own porcelain and status semantics. No across-command reuse or mtime-only status change.',
               'baseline_bundle_sha256':oldhash,'candidate_bundle_sha256':newhash,'candidate_patch_sha256':dig(patch),
               'go_source':'23f47b5f6d09a8f87269a2e0e76fe79ccc5b32a0','go_sha256':dig(go),
               'git_sha256':dig(git),'git_version':subprocess.check_output([git,'--version'],text=True).strip()},
   'samples':[],'preflight':[],'verified':False,'timing_complete':False}
def save():(out/'report.json').write_text(json.dumps(r,indent=2)+'\n')
def filemap(repo):return {name:dig(repo/name) for name in fixture.select_initial()}
def tree_digest(repo):
    parts=[]
    for parent,dirs,files in os.walk(repo,followlinks=False):
        for name in dirs+files:
            f=P(parent)/name;s=f.lstat();v=dig(f) if stat.S_ISREG(s.st_mode) else os.readlink(f) if stat.S_ISLNK(s.st_mode) else None
            parts.append((str(f.relative_to(repo)),s.st_mode,v))
    return hashlib.sha256(json.dumps(sorted(parts),separators=(',',':')).encode()).hexdigest()
def native_stamps(repo):
    a=[]
    for p in repo.rglob('*'):
        s=p.lstat();a.append((str(p.relative_to(repo)),s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns))
    return a
rng=random.Random(20261229)
for trial in range(1,4):
    packed=root/f'{prefix}-{trial}'/'repo';go_src=root/f'go-{trial}'/'repo';git_src=root/f'git-{trial}'/'repo'
    assert len(audit.raw_objects(packed)[0])==count
    assert len(list((go_src/'.pebble/objects').glob('*.obj')))==count
    expected=filemap(packed);assert filemap(go_src)==filemap(git_src)==expected
    physical=tree_digest(packed)
    for condition in ('clean','dirty'):
        group={}
        # Prepare clones before timing; each tool has same physical native input
        # or logical control input. Clone count bounded; only remove owned copies.
        for tool,src in [('old',packed),('new',packed),('go',go_src),('git',git_src)]:
            dest=out/f'{trial}-{condition}-{tool}';shutil.copytree(src,dest)
            assert filemap(dest)==expected
            if tool in ('old','new'):assert tree_digest(dest)==physical
            if condition=='dirty':fixture.change(dest,5,16<<20)
            group[tool]=dest
        image=filemap(group['old']);assert all(filemap(x)==image for x in group.values())
        if condition=='dirty':
            assert {k for k in expected if expected[k]!=image[k]}=={'assets/scene.bin','src/file000.py'}
        else:assert image==expected
        before={k:tree_digest(v)for k,v in group.items()}
        stamps={k:native_stamps(group[k]) for k in ('old','new')}
        assert before['old']==before['new']
        r['preflight'].append({'trial':trial,'condition':condition,'all_66_working_bytes_equal':True,'native_identical_physical_digest':before['old'],'expected_modified_files':sorted(k for k in expected if expected[k]!=image[k])})
        order=list(group);rng.shuffle(order);rows={}
        for tool in order:
            repo=group[tool]
            args=['status',repo] if tool in ('old','new') else ['status','--porcelain'] if tool=='git' else ['status']
            start=time.perf_counter_ns()
            q=subprocess.run([str(binaries[tool]),*map(str,args)],cwd=repo,env=env,capture_output=True,timeout=90)
            elapsed=(time.perf_counter_ns()-start)/1e9
            row={'tool':tool,'trial':trial,'condition':condition,'elapsed_s':elapsed,'returncode':q.returncode,'stdout':q.stdout.decode(),'stderr':q.stderr.decode()}
            r['samples'].append(row);rows[tool]=row;save()
            assert q.returncode==0 and not q.stderr,(tool,trial,condition,q.stderr)
            print(tool,trial,condition,elapsed,flush=True)
        expected_native='On branch main\n' + ('Working tree clean\n' if condition=='clean' else ' M assets/scene.bin\n M src/file000.py\n')
        for k in ('old','new','go'):assert rows[k]['stdout']==expected_native,(k,rows[k]['stdout'])
        assert rows['git']['stdout']==('' if condition=='clean' else ' M assets/scene.bin\n M src/file000.py\n')
        for k in ('old','new'):
            repo=group[k];assert tree_digest(repo)==before[k] and native_stamps(repo)==stamps[k]
            rows[k]['entire_native_repo_bytes_and_inode_stamps_unchanged']=True
        for k in group:
            assert filemap(group[k])==image
            rows[k]['exact_status_and_worktree_verified']=True
        # Git may refresh its own index under default status semantics.
        assert tree_digest(packed)==physical
        save()
        for dest in group.values():shutil.rmtree(dest)
r['summaries']={}
for tool in binaries:
    r['summaries'][tool]={}
    for condition in ('clean','dirty'):
        v=[x['elapsed_s']for x in r['samples'] if x['tool']==tool and x['condition']==condition]
        assert len(v)==3
        r['summaries'][tool][condition]={'n':len(v),'samples_s':v,'median_s':statistics.median(v),'min_s':min(v),'max_s':max(v)}
r['verified']=r['timing_complete']=True;r['discarded_verified_disposable_clones']=True;save()
print(json.dumps(r['summaries'],indent=2))
