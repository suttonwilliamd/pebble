#!/usr/bin/env python3
"""Untimed default-ROCK 4295-object original native five-revision status parity.
Compare exact native output, corresponding Go loose logical status, all physical
bytes and inode/stat stamps, plus observed corruption after first proof.
Only fresh disposable copies, never change original fixture.
"""
import argparse,hashlib,json,os,pathlib,select,shutil,stat,subprocess,sys,tempfile
P=pathlib.Path
p=argparse.ArgumentParser()
for k in ('baseline-bundle','candidate-bundle','go','benchmark','preload','report'):p.add_argument('--'+k,type=P,required=True)
a=p.parse_args();old,new,go,bench,shim,report=[getattr(a,k).resolve() for k in ('baseline_bundle','candidate_bundle','go','benchmark','preload','report')]
sys.path.insert(0,str(bench));import fixture,verify_raw_history as audit
root=bench/'run-native-16m';r0=json.loads((root/'report.json').read_bytes());assert r0['verified']
sha=lambda b:hashlib.sha256(b).hexdigest()
def snap(repo,stamps=False):
    rows=[]
    for parent,dirs,files in os.walk(repo,followlinks=False):
        for name in dirs+files:
            f=P(parent)/name;s=f.lstat();v=fixture.digest(f) if stat.S_ISREG(s.st_mode) else os.readlink(f) if stat.S_ISLNK(s.st_mode) else None
            row=[str(f.relative_to(repo)),s.st_mode,v]
            if stamps:row.extend([s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns])
            rows.append(row)
    return sha(json.dumps(sorted(rows),separators=(',',':')).encode())
def images(repo):return {n:fixture.digest(repo/n) for n in fixture.select_initial()}
def run(exe,repo,*args,env=None):return subprocess.run([str(exe),*map(str,args)],cwd=repo,env=env,capture_output=True,timeout=120)
def good(x):assert x.returncode==0 and not x.stderr,(x.args,x.returncode,x.stdout,x.stderr);return x.stdout
def flip(p):
    v=p.read_bytes();p.write_bytes(v[:-1]+bytes([v[-1]^1]))
result={'fixture_report_sha256':fixture.digest(root/'report.json'),'typed_objects':4295,'trials':[],'gates':[],'timed':False,'verified':False,
        'baseline_helper_sha256':fixture.digest(old/'pebble-inspect'),'candidate_helper_sha256':fixture.digest(new/'pebble-inspect'),'go_sha256':fixture.digest(go)}
def save():report.write_text(json.dumps(result,indent=2)+'\n')
with tempfile.TemporaryDirectory(prefix='original-status-verify-')as tmp:
    t=P(tmp);env=fixture.environment(t/'home',t/'temp')
    for trial in range(1,4):
        src=root/f'blood-{trial}'/'repo';go_src=root/f'go-{trial}'/'repo';assert len(audit.raw_objects(src)[0])==4295
        before=snap(src);want=images(src);assert images(go_src)==want
        repos={}
        for k,r in [('old',src),('new',src),('go',go_src)]:
            q=t/f'{trial}-{k}';shutil.copytree(r,q);repos[k]=q
        assert snap(repos['old'])==snap(repos['new'])==before
        for condition in ('clean','dirty'):
            if condition=='dirty':
                for q in repos.values():fixture.change(q,5,16<<20)
            img=images(repos['old']);assert all(images(q)==img for q in repos.values())
            exact=snap(repos['old']);assert snap(repos['new'])==exact
            stamps={k:snap(repos[k],True) for k in ('old','new')}
            paths=['assets/scene.bin','src/file000.py'] if condition=='dirty' else []
            assert sorted(k for k in want if img[k]!=want[k])==paths
            row={'trial':trial,'state':condition,'all_selected_file_images_equal':True,'original_physical_digest':before,'input_native_digest':exact,'filters':[]}
            for flag in ('','--staged','--unstaged'):
                suffix=[flag] if flag else []
                x=good(run(old/'pebble-blood',repos['old'],'status',repos['old'],*suffix,env=env))
                y=good(run(new/'pebble-blood',repos['new'],'status',repos['new'],*suffix,env=env))
                z=good(run(go,repos['go'],'status',*suffix,env=env))
                expected=b'On branch main\n'+(b'Working tree clean\n' if condition=='clean' else b'' if flag=='--staged' else b' M assets/scene.bin\n M src/file000.py\n')
                assert x==y==z==expected,(trial,condition,flag,x,y,z)
                row['filters'].append({'flag':flag,'exact_stdout':expected.decode(),'old_new_go_equal':True})
            for k in ('old','new'):assert snap(repos[k],True)==stamps[k]
            assert all(images(q)==img for q in repos.values());assert snap(src)==before
            row['no_native_state_writes']=True;result['trials'].append(row);save();print('PASS',trial,condition,flush=True)
        # full physical verification after read-only commands; no actual
        # creation or metadata mutation in this independent qualification.
        for k,b in [('old',old),('new',new)]:
            assert good(run(b/'pebble-blood',repos[k],'fsck',repos[k],env=env))==b'Verified 4295 stored objects and all references\n'
            assert images(repos[k])==img
        for q in repos.values():shutil.rmtree(q)
    src=root/'blood-1/repo';physical=snap(src,True)
    def test_gate(name,fn,pause=None):
        for k,b in [('old',old),('new',new)]:
            q=t/(name+'-'+k);shutil.copytree(src,q)
            if pause:
                n,c=pause
                proc=subprocess.Popen([str(b/'pebble-blood'),'status',str(q)],cwd=q,env={**env,'LD_PRELOAD':str(shim),'PB_STATUS_TEST_PAUSE_NAME':n,'PB_STATUS_TEST_PAUSE_COUNT':str(c)},stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
                try:
                    assert select.select([proc.stderr],[],[],20)[0]
                    assert proc.stderr.readline()==b'STATUS-PAUSED\n'
                    fn(q);later=snap(q,True);out,err=proc.communicate(b'x',timeout=120)
                    assert proc.returncode!=0 and not out and snap(q,True)==later,(k,name,proc.returncode,out,err)
                finally:
                    if proc.poll() is None:proc.kill();proc.communicate()
            else:
                fn(q);later=snap(q,True);r=run(b/'pebble-blood',q,'status',q,env=env)
                assert r.returncode!=0 and not r.stdout and snap(q,True)==later,(k,name,r.returncode,r.stdout,r.stderr)
            shutil.rmtree(q)
        assert snap(src,True)==physical
        result['gates'].append({'case':name,'old_new_refuse_preserve_external_change':True,'observed_pause':bool(pause)});save();print('PASS',name,flush=True)
    def corrupt(q):flip(max((q/'.pebble').glob('pack-*.pack'),key=lambda p:p.stat().st_size))
    test_gate('corrupt-original-policy-pack',corrupt)
    test_gate('invalid-hidden-pack-name',lambda q:os.close(os.open(os.fsencode(q/'.pebble')+b'/pack-\xff',os.O_CREAT|os.O_WRONLY,0o600)))
    test_gate('after-first-proof-pack-corrupt',corrupt,('scene.bin',1))
    test_gate('after-first-proof-index-corrupt',lambda q:(q/'.pebble/index').write_bytes(b'bad'),('scene.bin',1))
    test_gate('after-first-proof-journal-appears',lambda q:(q/'.pebble/worktree-journal').mkdir(),('scene.bin',1))
    test_gate('working-asset-late-edited',lambda q:(q/'assets/scene.bin').write_bytes(b'late'),('scene.bin',1))
result['verified']=True;save();print('PASS original policy full status, fsck and safety gates')
