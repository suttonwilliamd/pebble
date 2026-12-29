#!/usr/bin/env python3
"""Actual public status parity, corruption and observed races. Disposable fixtures only."""
import argparse,hashlib,json,os,pathlib,select,shutil,stat,struct,subprocess,tempfile
P=pathlib.Path
def sha(b): return hashlib.sha256(b).digest()
def snap(r):
    d={}
    for base,dirs,files in os.walk(r,followlinks=False):
        for name in dirs+files:
            p=P(base)/name;s=p.lstat()
            d[str(p.relative_to(r))]=(s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns,sha(p.read_bytes()).hex() if stat.S_ISREG(s.st_mode) else os.readlink(p) if stat.S_ISLNK(s.st_mode) else None)
    return d
def call(b,r,*args,env=None):return subprocess.run([str(b),*map(str,args)],cwd=r,env=env,capture_output=True,timeout=60)
def must(x):assert x.returncode==0,(x.args,x.returncode,x.stdout,x.stderr);return x.stdout
def ref(r):return r/'.pebble/refs'/(sha(b'heads/main').hex()+'.ref')
def flip(p):
    raw=p.read_bytes();p.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
def packed_duplicate(r,bad=False):
    for p in (r/'.pebble').glob('pack-*.pack'):
        d=p.read_bytes();ident=d[12:45];size=int.from_bytes(d[54:62],'big');wire=d[62:62+size]
        if len(wire)==size and sha(wire)==ident[1:]:
            out=r/'.pebble/objects'/(f'{ident[0]:02x}-'+ident[1:].hex()+'.obj')
            out.write_bytes(wire)
            if bad:flip(out)
            return
    raise AssertionError('no raw packed object')
def main():
    p=argparse.ArgumentParser()
    for x in ('baseline','candidate','go','preload','report'):p.add_argument('--'+x,type=P,required=True)
    a=p.parse_args();base,new,go,shim,report=[getattr(a,x).resolve() for x in ('baseline','candidate','go','preload','report')]
    results=[]
    def record(name,**kw):
        results.append({'case':name,'pass':True,**kw});print('PASS',name,flush=True)
    with tempfile.TemporaryDirectory(prefix='status-facts-') as tmp:
        t=P(tmp);r=t/'repository';r.mkdir()
        home=t/'home';home.mkdir()
        env={**os.environ,'HOME':str(home),'XDG_CONFIG_HOME':str(home),'PEBBLE_AUTHOR':'Fixture','PEBBLE_EMAIL':'fixture@example.invalid'}
        def native(*args):return must(call(base,r,*args,env=env))
        def stage(label,files):
            d=t/label;d.mkdir();native('add',r,d,*sum((['--file',f] for f in files),[]))
        def commit(label,n):
            d=t/label;d.mkdir();native('commit',r,d,'A','a@invalid.example','A','a@invalid.example',n,0,'+0000',label)
        def parity(name,r,oracle=True):
            for flag in ('','--staged','--unstaged'):
                before=snap(r)
                argv=['status',r]+([flag] if flag else [])
                old=call(base,r,*argv,env=env);fresh=call(new,r,*argv,env=env)
                assert old.returncode==fresh.returncode==0 and old.stdout==fresh.stdout and not fresh.stderr,(name,flag,old,fresh)
                assert snap(r)==before,(name,'native mutated state')
                if oracle:
                    g=call(go,r,'status',*([flag] if flag else []),env=env)
                    assert g.returncode==0 and g.stdout==fresh.stdout,(name,flag,g.stdout,fresh.stdout,g.stderr)
            record(name,filters=3,go_parity=oracle)
        def clone(name):
            q=t/name;shutil.copytree(r,q,symlinks=True);return q
        native('init');parity('empty-unborn',r)
        (r/'asset.bin').write_bytes(b'\x00\xffA'*4000)
        (r/'copy.bin').write_bytes((r/'asset.bin').read_bytes())
        (r/'script').write_text('echo a\n');(r/'script').chmod(0o755)
        (r/'link').symlink_to('asset.bin')
        stage('add-one',['asset.bin','copy.bin','script','link','.pebbleignore']);parity('unborn-staged-shared-manifest',r)
        commit('commit-one',1);oldref=ref(r).read_bytes();parity('neutral-first',r)
        (r/'asset.bin').write_bytes(b'\x00\xffB'*4000)
        stage('add-two',['asset.bin']);staged=(r/'.pebble/index').read_bytes();parity('staged-distinct-head-and-tree',r)
        old=(r/'asset.bin').stat();(r/'asset.bin').write_bytes(b'\x00\xffC'*4000);os.utime(r/'asset.bin',ns=(old.st_atime_ns,old.st_mtime_ns));(r/'script').chmod(0o644);(r/'untracked').write_bytes(b'A');parity('stage-A-live-B-same-size-mtime-mode-untracked',r)
        commit('commit-two',2);newref=ref(r).read_bytes();neutral=(r/'.pebble/index').read_bytes()
        pre=staged[:-65]+newref[-33:];prepared=pre+sha(pre)
        (r/'.pebble/index').write_bytes(prepared);parity('prepared-consumed',r)
        ref(r).write_bytes(oldref);parity('prepared-pending',r)
        ref(r).write_bytes(newref);(r/'.pebble/index').write_bytes(neutral)
        parity('neutral-dirty-second',r)
        valid=clone('mixed-valid');packed_duplicate(valid);parity('mixed-valid-fallback',valid)
        # Corrupt actual data and metadata. Both binaries must refuse, preserve exact bytes.
        def reject(name,change):
            q=clone(name);change(q);before=snap(q)
            for b in (base,new):
                x=call(b,q,'status',q,env=env)
                assert x.returncode!=0 and not x.stdout and snap(q)==before,(name,b,x)
            record(name,baseline_and_candidate_refused=True)
        reject('corrupt-pack',lambda q:flip(next((q/'.pebble').glob('pack-*.pack'))))
        reject('corrupt-mixed-duplicate',lambda q:packed_duplicate(q,True))
        reject('corrupt-index',lambda q:(q/'.pebble/index').write_bytes(b'wrong'))
        reject('invalid-head',lambda q:(q/'.pebble/HEAD').write_bytes(b'bad'))
        reject('hidden-pack-namespace',lambda q:os.close(os.open(os.fsencode(q/'.pebble')+b'/pack-\xff',os.O_CREAT|os.O_WRONLY,0o600)))
        reject('active-journal',lambda q:(q/'.pebble/worktree-journal').mkdir())
        def race(label,name,count,change):
            # Both baseline and candidate must reject observed changes at same
            # named seam. Noncooperating mutations performed only by test.
            for k,b in enumerate((base,new)):
                q=clone(label+'-'+str(k))
                x=subprocess.Popen([str(b),'status',str(q)],cwd=q,env={**env,'LD_PRELOAD':str(shim),'PB_STATUS_TEST_PAUSE_NAME':name,'PB_STATUS_TEST_PAUSE_COUNT':str(count)},stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
                try:
                    assert select.select([x.stderr],[],[],10)[0],(label,k,x.poll())
                    line=x.stderr.readline();assert line==b'STATUS-PAUSED\n',(label,k,line,x.poll())
                    change(q);after=snap(q);out,err=x.communicate(b'x',timeout=30)
                    assert x.returncode!=0 and not out and snap(q)==after,(label,k,x.returncode,out,err)
                finally:
                    if x.poll() is None:x.kill();x.communicate()
            record(label,observed=True,baseline_and_candidate_refused=True)
        # Fourth meta open is first full session's reanchor (outer guard +
        # canonical index + session start + reanchor). Mutation caught before
        # any worktree scan, including facts derived from verified graph.
        race('first-proof-anchor-pack-change','.pebble',4,lambda q:flip(next((q/'.pebble').glob('pack-*.pack'))))
        race('first-proof-anchor-index-change','.pebble',4,lambda q:(q/'.pebble/index').write_bytes(prepared))
        race('after-first-proof-pack-change','asset.bin',1,lambda q:flip(next((q/'.pebble').glob('pack-*.pack'))))
        race('after-first-proof-ref-change','asset.bin',1,lambda q:ref(q).write_bytes(oldref))
        race('after-first-proof-index-change','asset.bin',1,lambda q:(q/'.pebble/index').write_bytes(prepared))
        race('after-first-proof-journal','asset.bin',1,lambda q:(q/'.pebble/worktree-journal').mkdir())
        race('working-leaf-edited-after-open','asset.bin',1,lambda q:(q/'asset.bin').write_bytes(b'late-edit'))
        race('after-first-proof-guard-rebound','asset.bin',1,lambda q:(q/'.pebble/worktree.guard').unlink())
    report.write_text(json.dumps({'passed':len(results),'cases':results},indent=2)+'\n')
    print('PASS',len(results),'direct status session cases')
if __name__=='__main__':main()
