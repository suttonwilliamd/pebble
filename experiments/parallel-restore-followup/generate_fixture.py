#!/usr/bin/env python3
"""End-to-end CLI comparison; all inputs are deterministic synthetic data.
Run in a fresh directory. No existing repositories are modified."""
from pathlib import Path
import argparse, hashlib, json, os, random, shutil, statistics, subprocess, time

def run(cmd, cwd, env, check=True):
    start = time.perf_counter_ns()
    p = subprocess.run([str(c) for c in cmd], cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    elapsed = (time.perf_counter_ns()-start)/1e9
    if check and p.returncode:
        raise RuntimeError(f"{cmd!r} failed with {p.returncode}: {p.stderr.decode(errors='replace')} {p.stdout.decode(errors='replace')[:1000]}")
    return elapsed, p.stdout

def bytes_used(p):
    apparent=0
    allocated=0
    n=0
    for root, dirs, files in os.walk(p):
        for name in files:
            st=os.stat(Path(root)/name, follow_symlinks=False)
            apparent+=st.st_size
            allocated+=st.st_blocks*512
            n+=1
        for name in dirs:
            allocated+=os.stat(Path(root)/name, follow_symlinks=False).st_blocks*512
    allocated+=os.stat(p).st_blocks*512
    return {"apparent_bytes":apparent,"allocated_bytes":allocated,"files":n}

def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024), b''): h.update(b)
    return h.hexdigest()

def prepare_tree(root,initial):
    root.mkdir(parents=True)
    (root/'assets').mkdir()
    (root/'src').mkdir()
    shutil.copyfile(initial, root/'assets/scene.bin')
    for i in range(64):
        (root/f'src/file{i:03}.py').write_text("# generated source-like fixture\n"+"\n".join(f"def fn_{i}_{j}(): return {i*j}" for j in range(20))+"\n")

def patch(root,rev,size):
    p=root/'assets/scene.bin'
    offset=(size//5*rev+4096)%(size-4096)
    with p.open('r+b') as f:
        f.seek(offset)
        old=f.read(4096)
        f.seek(offset)
        f.write(bytes(x^0xa5 for x in old))
    with (root/'src/file000.py').open('a') as f:
        f.write(f"# revision {rev}\n")

def one(kind,root,initial,size,revs,cli,env):
    prepare_tree(root,initial)
    result={"tool":kind,"metadata_history":[]}
    exe="git" if kind=='git' else cli
    cd=lambda *a:run([exe,*a],root,env)
    result['init_s'],_=cd("init","--initial-branch=main") if kind=='git' else cd("init")
    result['initial_add_s'],_=cd("add",".")
    result['initial_commit_s'],_=cd("commit","-m","initial")
    result['metadata_history'].append(bytes_used(root/('.git' if kind=='git' else '.pebble')))
    expected=[]
    expected.append(digest(root/'assets/scene.bin'))
    expected_src=[digest(root/'src/file000.py')]
    result['edits']=[]
    for rev in range(1,revs+1):
        patch(root,rev,size)
        expected.append(digest(root/'assets/scene.bin'))
        expected_src.append(digest(root/'src/file000.py'))
        status_dirty,_=cd("status","--porcelain") if kind=='git' else cd("status")
        add,_=cd("add","assets/scene.bin","src/file000.py")
        commit,_=cd("commit","-m",f"edit {rev}")
        result['edits'].append({"status_dirty_s":status_dirty,"add_s":add,"commit_s":commit,"add_commit_s":add+commit})
        result['metadata_history'].append(bytes_used(root/('.git' if kind=='git' else '.pebble')))
    result['status_clean_s'], cleanout=cd("status","--porcelain") if kind=='git' else cd("status")
    result['status_clean_output']=cleanout.decode(errors='replace')[:400]
    # Verify bytes from each historical revision before measuring restore.
    for i,sha in enumerate(expected):
        revspec='HEAD' if i==revs else f'HEAD~{revs-i}'
        for path, wanted in [('assets/scene.bin',sha),('src/file000.py',expected_src[i])]:
            _,contents=cd("show",f"{revspec}:{path}") if kind=='git' else cd("show",revspec,"--",path)
            assert hashlib.sha256(contents).hexdigest()==wanted,(kind,i,path,'show bytes mismatch')
    result['all_revision_bytes_verified']=True
    # Introduce a disposable dirty edit, then restore the current tracked asset.
    asset=root/'assets/scene.bin'
    with asset.open('r+b') as f:
        v=f.read(1)
        f.seek(0)
        f.write(bytes([v[0]^0xff]))
    assert digest(asset)!=expected[-1]
    result['restore_s'],_=cd("restore","--","assets/scene.bin") if kind=='git' else cd("restore","assets/scene.bin")
    assert digest(asset)==expected[-1],(kind,'restore mismatch')
    result['restored_bytes_verified']=True
    result['fsck_s'],_=cd("fsck","--full") if kind=='git' else cd("fsck")
    result['metadata_final']=bytes_used(root/('.git' if kind=='git' else '.pebble'))
    if kind=='git':
        result['git_gc_s'],_=cd("gc")
        result['git_gc_metadata']=bytes_used(root/'.git')
        # Ensure packed Git still retrieves all revision bytes.
        for i,sha in enumerate(expected):
            revspec='HEAD' if i==revs else f'HEAD~{revs-i}'
            _,contents=cd("show",f"{revspec}:assets/scene.bin")
            assert hashlib.sha256(contents).hexdigest()==sha
    return result

def median(xs): return statistics.median(xs)
def summaries(samples):
    out={}
    for kind in ('git','pebble'):
        a=[s for s in samples if s['tool']==kind]
        if not a: continue
        out[kind]={k:median([s[k] for s in a]) for k in ('init_s','initial_add_s','initial_commit_s','status_clean_s','restore_s','fsck_s')}
        out[kind]['initial_add_commit_s']=median([s['initial_add_s']+s['initial_commit_s'] for s in a])
        out[kind]['median_edit_add_commit_s']=median([e['add_commit_s'] for s in a for e in s['edits']])
        out[kind]['median_edit_add_s']=median([e['add_s'] for s in a for e in s['edits']])
        out[kind]['median_edit_commit_s']=median([e['commit_s'] for s in a for e in s['edits']])
        out[kind]['metadata_apparent_bytes']=median([s['metadata_final']['apparent_bytes'] for s in a])
        out[kind]['metadata_allocated_bytes']=median([s['metadata_final']['allocated_bytes'] for s in a])
        out[kind]['median_edit_status_s']=median([e['status_dirty_s'] for s in a for e in s['edits']])
        if kind=='git':
            out[kind]['metadata_after_gc_apparent_bytes']=median([s['git_gc_metadata']['apparent_bytes'] for s in a])
            out[kind]['metadata_after_gc_allocated_bytes']=median([s['git_gc_metadata']['allocated_bytes'] for s in a])
            out[kind]['git_gc_median_s']=median([s['git_gc_s'] for s in a])
    return out
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--pebble',required=True,type=Path)
    ap.add_argument('--out',required=True,type=Path)
    ap.add_argument('--size-mib',type=int,default=16)
    ap.add_argument('--revisions',type=int,default=4)
    ap.add_argument('--trials',type=int,default=3)
    a=ap.parse_args()
    out=a.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    cli=a.pebble.resolve()
    env=os.environ.copy()
    for k in list(env):
        if k.startswith('GIT_') or k.startswith('PEBBLE_'): env.pop(k)
    env.update({"GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":"/dev/null","GIT_AUTHOR_NAME":"Benchmark","GIT_AUTHOR_EMAIL":"benchmark@example.invalid","GIT_COMMITTER_NAME":"Benchmark","GIT_COMMITTER_EMAIL":"benchmark@example.invalid","PEBBLE_AUTHOR":"Benchmark","PEBBLE_EMAIL":"benchmark@example.invalid","LANG":"C","LC_ALL":"C","TZ":"UTC"})
    size=a.size_mib*1024*1024
    assert a.revisions<=4 and a.revisions>=1 and a.trials>=1 and a.size_mib>=1
    (out/'home').mkdir()
    env['HOME']=str(out/'home')
    initial=out/'seed.bin'
    with initial.open('wb') as f: f.write(random.Random(20261228).randbytes(size))
    report={"dataset":{"binary_bytes":size,"asset_count":1,"source_files":64,"binary_random_seed":20261228,"localized_edit_bytes":4096,"revisions_after_initial":a.revisions,"source_changes":"one appended line per revision","initial_asset_sha256":digest(initial)},"conditions":{"trials_per_tool":a.trials,"order":"alternating tool across trials; fresh disposable repositories; generated/copied input before timer; no page-cache eviction","git_version":subprocess.check_output(['git','--version'],text=True).strip(),"pebble_source_commit":"b27e8fbd38d37e4f79c57dc45133321165f36f6e","git_config":"global and system config excluded; stock defaults incl compression and auto-gc; explicit main branch, matching identity via environment; no hooks","pebble_config":"isolated combination of large-file policy (>=1MiB min64KiB max256KiB window48, old small/symlink policy) and candidate2 Linux same-inode verified durable reaffirm for duplicate Put/cold closure; no persistent cache, same format, no CLI packing/gc. Git stock baseline paired. Also qualified candidate3 command-local verified status/forest traversal and candidate4 retained anchored empty-pack proof; candidate6 graph-local zero-pack first chunk read fused with ordered raw manifest digest, no persistent validation cache; optional restore-pin candidate5 excluded.","storage":"metadata directory logical file bytes and allocated filesystem blocks, excludes working tree; separate git gc after measurements","time":"process startup included, stdout/err captured, median; no CPU pinning/isolated hardware guarantee","machine":os.uname().machine,"kernel":os.uname().release},"samples":[]}
    for i in range(a.trials):
        for kind in (('git','pebble') if i%2==0 else ('pebble','git')):
            root=out/f'{kind}-{i+1}'
            print('start',kind,i+1,flush=True)
            r=one(kind,root,initial,size,a.revisions,cli,env)
            report['samples'].append(r)
            report['summaries']=summaries(report['samples'])
            (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
            print(kind,i+1,json.dumps({k:r[k] for k in ('initial_add_s','initial_commit_s','metadata_final')}),flush=True)
    report['summaries']=summaries(report['samples'])
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report['summaries'],indent=2))
if __name__=='__main__':main()

