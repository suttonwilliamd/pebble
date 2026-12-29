#!/usr/bin/env python3
"""Untimed baseline/current nested restore on verified original ROCK histories.
Only disposable copies: 3 native-created 4295-object five-revision histories.
Verify exact bytes and physical immutable state, archive and FSCK, not timing.
"""
import argparse,hashlib,json,os,pathlib,shutil,stat,subprocess,sys,tempfile
P=pathlib.Path
p=argparse.ArgumentParser()
for k in ('baseline-bundle','candidate-bundle','benchmark','report'):p.add_argument('--'+k,type=P,required=True)
p.add_argument("--candidate-only",action="store_true",help="Requalify newly rebuilt candidate; prior matched baseline evidence remains separate.")
a=p.parse_args();old,new,bench,report=[getattr(a,k).resolve() for k in ('baseline_bundle','candidate_bundle','benchmark','report')]
sys.path.insert(0,str(bench));import fixture,verify_raw_history as audit
root=bench/'run-native-16m';source_report=root/'report.json';data=json.loads(source_report.read_bytes());assert data['verified']
expected=fixture.expected_history(root/'seed.bin',4)
sha=lambda b:hashlib.sha256(b).hexdigest()
leaf='assets/scene.bin'
def snap(repo,exclude_target=False,stamps=True):
    rows=[]
    for parent,dirs,files in os.walk(repo,followlinks=False):
        rel=P(parent).relative_to(repo)
        if exclude_target and rel==P('.pebble'):
            dirs[:]=[d for d in dirs if not d.startswith('worktree-completed-')]
        for name in dirs+files:
            f=P(parent)/name;n=f.relative_to(repo).as_posix();s=f.lstat()
            if exclude_target and (n in (leaf,'assets','.pebble') or n.startswith('.pebble/worktree-') or n.endswith('.guard')):continue
            v=fixture.digest(f) if stat.S_ISREG(s.st_mode) else os.readlink(f) if stat.S_ISLNK(s.st_mode) else None
            row=[n,s.st_mode,v]
            if stamps: row.extend([s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns])
            rows.append(row)
    return sha(json.dumps(sorted(rows),separators=(',',':')).encode())
def archive_snapshot(repo):
    a={}
    for d in (repo/'.pebble').glob('worktree-completed-*'):
        a[d.name]=snap(d)
    return a
def run(b,repo,*args,env=None):return subprocess.run([str(b),*map(str,args)],cwd=repo,env=env,capture_output=True,timeout=180)
def good(q,want):
    assert q.returncode==0 and not q.stderr and q.stdout==want,(q.args,q.returncode,q.stdout,q.stderr)
result={'candidate_only':a.candidate_only,'timed':False,'verified':False,'typed_objects':4295,'fixture_report_sha256':fixture.digest(source_report),
        'variants':{'old':{x.name:fixture.digest(x) for x in old.iterdir() if x.is_file()},'new':{x.name:fixture.digest(x) for x in new.iterdir() if x.is_file()}},'cases':[]}
def save():report.write_text(json.dumps(result,indent=2)+'\n')
with tempfile.TemporaryDirectory(prefix='default-original-restore-')as tmp:
    t=P(tmp);env=fixture.environment(t/'home',t/'temp')
    for trial in range(1,4):
        src=root/f'blood-{trial}/repo';assert len(audit.raw_objects(src)[0])==4295
        original=snap(src);physical=snap(src,stamps=False)
        assert fixture.digest(src/leaf)==expected[4][leaf]
        assert len(list((src/'.pebble/refs').glob('*.ref')))==1
        assert (src/'.pebble/index').read_bytes()==b'pebble-index 1\nempty\n'
        for revision,index in [('HEAD',4),('HEAD~1',3)]:
            for variant,b in ([('new',new)] if a.candidate_only else [('old',old),('new',new)]):
                dest=t/f'{trial}-{index}-{variant}';shutil.copytree(src,dest)
                assert snap(dest,stamps=False)==physical
                with (dest/leaf).open('r+b')as f:f.seek(123);f.write(b'changed before exact restore')
                # Preserve independent dirty and untracked working files.
                with (dest/'src/file000.py').open('ab')as f:f.write(b'# unrelated dirty edit\n')
                (dest/'untracked-keep').write_bytes(b'foreign unrelated data')
                dirty=fixture.digest(dest/leaf);assert dirty!=expected[index][leaf]
                prior_archives=archive_snapshot(dest);fixed=snap(dest,exclude_target=True)
                mode=(dest/leaf).stat().st_mode&0o777
                good(run(b/'pebble-blood',dest,'restore',dest,revision,leaf,env=env),b'OK\n')
                assert fixture.digest(dest/leaf)==expected[index][leaf]
                assert (dest/leaf).stat().st_mode&0o777==mode
                assert snap(dest,exclude_target=True)==fixed
                assert not (dest/'.pebble/worktree-journal').exists()
                after_archives=archive_snapshot(dest)
                assert all(after_archives[k]==v for k,v in prior_archives.items())
                added=set(after_archives)-set(prior_archives);assert len(added)==1
                preserved=dest/'.pebble'/added.pop()/'before-000000'
                assert fixture.digest(preserved)==dirty
                before_fsck=snap(dest)
                good(run(b/'pebble-blood',dest,'fsck',dest,env=env),b'Verified 4295 stored objects and all references\n')
                assert snap(dest)==before_fsck and snap(src)==original
                result['cases'].append({'trial':trial,'variant':variant,'revision':revision,'target_sha256':fixture.digest(dest/leaf),'expected_sha256':expected[index][leaf],
                    'all_original_metadata_and_unrelated_working_file_bytes_stamps_preserved':True,'original_completed_archives_unchanged':True,'new_exact_dirty_preimage_retained':True,'full_fsck_4295_all_refs':True,'source_fixture_unchanged':True})
                save();print('PASS',trial,variant,revision,flush=True)
                shutil.rmtree(dest)
result['verified']=True;save();print('PASS',len(result['cases']),'original default-policy exact restore + full fsck')
