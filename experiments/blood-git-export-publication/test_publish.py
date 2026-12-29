#!/usr/bin/env python3
"""Independent test-only decoder/writer + original Go and stock Git oracles.
Native planner never executes Git or writes repository objects/ref/worktree.
"""
import argparse,hashlib,json,os,pathlib,select,shutil,stat,struct,subprocess,tempfile
P=pathlib.Path
K={1:'blob',2:'tree',3:'commit'}
def sha(x):return hashlib.sha256(x).digest()
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def encode_text(s):
    v=s.encode();return struct.pack('>I',len(v))+v
def snapshot(root):
    items=[]
    for parent,dirs,files in os.walk(root,followlinks=False):
        for name in dirs+files:
            p=P(parent)/name;s=p.lstat();val=digest(p) if stat.S_ISREG(s.st_mode) else os.readlink(p) if stat.S_ISLNK(s.st_mode) else None
            items.append((str(p.relative_to(root)),s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns,val))
    return sorted(items)
def decode(raw):
    assert len(raw)>=46 and sha(raw[:-32])==raw[-32:]
    data=memoryview(raw[:-32]);off=0
    def get(n):
        nonlocal off
        assert 0<=n<=len(data)-off
        x=bytes(data[off:off+n]);off+=n;return x
    def u32():return int.from_bytes(get(4),'big')
    def text():return get(u32()).decode()
    assert get(10)==b'PBGITPLAN\0' and u32()==1
    loss=u32();head=text();refs={}
    for _ in range(u32()):
        name=text();assert name not in refs;refs[name]=get(20).hex()
    assert list(refs)==sorted(refs) and head in refs
    mapping={}
    for _ in range(u32()):
        name=text();assert name.startswith('pv2:commit:sha256:') and name not in mapping
        mapping[name]=get(20).hex()
    assert list(mapping)==sorted(mapping)
    objects={}
    for _ in range(u32()):
        kind=K[get(1)[0]];oid=get(20).hex();n=int.from_bytes(get(8),'big');body=get(n)
        assert hashlib.sha1(f'{kind} {n}\0'.encode()+body).hexdigest()==oid and oid not in objects
        objects[oid]=(kind,body)
    assert off==len(data) and list(objects)==sorted(objects)
    assert all(objects[x][0]=='commit' for x in refs.values())
    assert all(objects[x][0]=='commit' for x in mapping.values())
    return dict(loss=loss,head=head,refs=refs,mapping=mapping,objects=objects)
def main():
    p=argparse.ArgumentParser()
    for key in ('planner','go','git','native-bundle','report','preload'):p.add_argument('--'+key,type=P,required=True)
    p.add_argument("--fixtures-out",type=P,help="Optional fresh directory for generated synthetic example plan bytes.")
    a=p.parse_args();planner,go,git,bundle,report,shim=[getattr(a,k).resolve() for k in ('planner','go','git','native_bundle','report','preload')]
    native=bundle/'pebble-blood';results=[]
    if a.fixtures_out:a.fixtures_out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(prefix='native-export-plan-')as tmp:
        t=P(tmp);home=t/'home';home.mkdir()
        env={k:v for k,v in os.environ.items() if not k.startswith(('GIT_','PEBBLE_'))}
        env.update(HOME=str(home),XDG_CONFIG_HOME=str(home),GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL='/dev/null',GIT_AUTHOR_NAME='Author A',GIT_AUTHOR_EMAIL='a@example.invalid',GIT_COMMITTER_NAME='Committer C',GIT_COMMITTER_EMAIL='c@example.invalid',PEBBLE_AUTHOR='Go Author',PEBBLE_EMAIL='go@example.invalid',LANG='C',LC_ALL='C',TZ='UTC')
        def call(exe,r,*args,extra=None,inp=None):
            q=subprocess.run([str(exe),*map(str,args)],cwd=r,env={**env,**(extra or {})},input=inp,capture_output=True,timeout=120)
            return q
        def must(q):
            assert q.returncode==0,(q.args,q.returncode,q.stdout[:500],q.stderr[:500]);return q.stdout
        def g(r,*args,inp=None,extra=None):return must(call(git,r,*args,inp=inp,extra=extra))
        def pg(r,*args):return must(call(go,r,*args))
        def b(r,*args):return must(call(native,r,*args))
        def record(case,**kw):
            results.append({'case':case,'pass':True,**kw})
            print('PASS',case,flush=True)
        def object_inventory(repo):
            rows=g(repo,'cat-file','--batch-all-objects','--batch-check=%(objectname) %(objecttype) %(objectsize)').splitlines()
            d={}
            for row in rows:
                oid,kind,n=row.decode().split();raw=g(repo,'cat-file',kind,oid)
                assert len(raw)==int(n);d[oid]=(kind,raw)
            return d
        def refs(repo):
            return {name:oid for name,oid in [row.decode().split() for row in g(repo,'for-each-ref','--format=%(refname) %(objectname)').splitlines()]}
        def gitcheck(repo,plan):
            assert object_inventory(repo)==plan['objects']
            assert refs(repo)==plan['refs']
            assert g(repo,'symbolic-ref','HEAD').decode().strip()==plan['head']
            g(repo,'fsck','--full','--strict','--no-reflogs')
        def build_test_only(plan,dest):
            dest.mkdir();g(dest,'init','-q','--bare','--object-format=sha1')
            # Independently ask stock Git to normalize and hash every raw body.
            for oid,(kind,body) in plan['objects'].items():
                actual=g(dest,'hash-object','-w','-t',kind,'--stdin',inp=body).decode().strip()
                assert actual==oid,(kind,oid,actual)
            for name,oid in plan['refs'].items():g(dest,'update-ref',name,oid)
            g(dest,'symbolic-ref','HEAD',plan['head'])
            gitcheck(dest,plan)
        def read_plan(r):
            before=snapshot(r);one=must(call(planner,r,'plan',r));two=must(call(planner,r,'plan',r))
            assert one==two and snapshot(r)==before
            return one,decode(one)
        def parity(label,r,expected_git=None,loss=0):
            raw,plan=read_plan(r);assert plan['loss']==loss
            actual=t/(label+'-go-export');before=snapshot(r)
            out=pg(r,'git','export',actual)
            assert snapshot(r)==before
            if loss:assert b'sub-second' in out
            gitcheck(actual,plan)
            publication=t/(label+'-native-publication.git')
            source_before=snapshot(r);assert must(call(planner,r,'export',r,t,publication.name))==b'OK Git bare export\n'
            assert snapshot(r)==source_before
            gitcheck(publication,plan)
            assert g(publication,'rev-parse','--is-bare-repository').strip()==b'true'
            lines=(publication/'pebble-export-map').read_text().splitlines()
            assert lines[:3]==['PBGITEXPORT 1','plan-sha256\t'+raw[-32:].hex(),'nanosecond-losses\t'+str(loss)]
            assert dict(x.split('\t') for x in lines[3:])==plan['mapping']
            old=snapshot(publication);refused=call(planner,r,'export',r,t,publication.name)
            assert refused.returncode!=0 and not refused.stdout and snapshot(publication)==old and snapshot(r)==source_before
            record(label+'-native-published',exact_stock_git_objects=True,exact_refs=True,exact_map=True,source_unchanged=True,nonclobber=True)
            built=t/(label+'-test-only-git');build_test_only(plan,built)
            if expected_git is not None:
                gitcheck(expected_git,plan)
            if a.fixtures_out and label in ('native-packed-branch-tag-nanos','actual-stock-git-packed-import-merge-roundtrip','import-normalized-losses-go-export'):
                (a.fixtures_out/(label+'.pbgitplan')).write_bytes(raw)
            record(label,commits=len(plan['mapping']),objects=len(plan['objects']),refs=len(plan['refs']),exact_go_export=True,stock_git_reconstructed=True,exact_original_git_ids=expected_git is not None,lossy_nanos=loss,raw_plan_sha256=sha(raw).hex(),read_only=True)
            return raw,plan
        def write(r,name,body,mode=None):
            f=r/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(body)
            if mode:f.chmod(mode)
        def native_commit(r,names,label,n,nanos=0,author='Native Author'):
            i=t/(label+'-add');i.mkdir();b(r,'add',r,i,*sum((['--file',name] for name in names),[]))
            j=t/(label+'-commit');j.mkdir();out=b(r,'commit',r,j,author,'native@example.invalid','Native Committer','commit@example.invalid',1700000000+n,nanos,'+0130',label+'\n\nraw message')
            return b(r,'resolve',r,'HEAD').strip().decode()
        # Actual native packed history, exact Go compatible signatures/timestamp
        # normalization; repeated file bytes share a Git blob.
        r=t/'native';r.mkdir();b(r,'init')
        names=['a.x','a/nested/leaf','a0','bin/data.bin','empty','run','link','dir/ünïcode name.txt','duplicate','.pebbleignore']
        for name,body in [('a.x',b'A'),('a/nested/leaf',b'deep'),('a0',b'B'),('bin/data.bin',bytes(range(256))*100),('empty',b''),('run',b'#!/bin/sh\ntrue\n'),('dir/ünïcode name.txt',b'UTF8\n'),('duplicate',b'deep')]:
            write(r,name,body,0o755 if name=='run' else None)
        (r/'link').symlink_to('a.x')
        first=native_commit(r,names,'native-one',1,123456789)
        b(r,'ref',r,'heads/side','-',first);b(r,'ref',r,'tags/v1','-',first)
        write(r,'a.x',b'new\x00\xff');second=native_commit(r,['a.x'],'native-two',2)
        assert first!=second
        raw,plan=parity('native-packed-branch-tag-nanos',r,loss=1)
        assert len(plan['mapping'])==2 and plan['mapping'][first]==plan['refs']['refs/heads/side']
        pre=snapshot(r);target='refused-inside.git';x=call(planner,r,'export',r,r,target)
        assert x.returncode!=0 and not (r/target).exists() and snapshot(r)==pre
        other=t/'other-parent';other.mkdir();alias=t/'parent-link';alias.symlink_to(other)
        x=call(planner,r,'export',r,alias,'refused.git')
        assert x.returncode!=0 and not list(other.iterdir()) and snapshot(r)==pre
        x=call(planner,r,'export',r,other,'.git')
        assert x.returncode!=0 and not list(other.iterdir()) and snapshot(r)==pre
        record('source-descendant-symlink-and-dotgit-refused',source_unchanged=True)

        # Worktree edits and a valid staged index do not enter the committed
        # history export; full strict verification of stage still required.
        write(r,'a.x',b'working changed');write(r,'untracked',b'new')
        intent=t/'stage-extra';intent.mkdir();b(r,'add',r,intent,'--file','a.x')
        raw2,p2=read_plan(r);assert raw2==raw
        record('committed-export-ignores-working-and-staged-bytes',exact_plan=True,read_only=True)
        # Actual original Go loose history.
        q=t/'go';q.mkdir();pg(q,'init');pg(q,'enable-filesystem')
        write(q,'file',b'go\x00\xff');write(q,'a/z',b'nested');write(q,'a.x',b'ordering');write(q,'run',b'run',0o755);(q/'link').symlink_to('file')
        pg(q,'add','.');pg(q,'commit','-m','Go first');pg(q,'branch','old');write(q,'file',b'changed');pg(q,'add','file');pg(q,'commit','-m','Go next')
        # Go commits record nanoseconds; inspect exact count from Go result.
        source_raw,source=read_plan(q)
        parity('go-loose-authored-history',q,loss=source['loss'])
        # Genuine unsigned stock Git history with nested canonical order,
        # binary, executable, symlink, non-ASCII, merge parent order, branches,
        # lightweight tags. Force original Git packed storage before import.
        src=t/'git-original';src.mkdir();g(src,'init','-q','--initial-branch=main','--object-format=sha1')
        for n,body in [('a.x',b'before'),('a/z',b'one'),('a0',b'after'),('empty',b''),('bin/data',bytes(range(256))*300),('nested/ünïcode space',b'text'),('run',b'#!/bin/sh\n')]:write(src,n,body,0o755 if n=='run' else None)
        (src/'link').symlink_to('a.x')
        def gitcommit(msg,time):
            when=f'{1701000000+time} +0530'
            g(src,'add','-A');g(src,'-c','commit.gpgSign=false','commit','-q','-m',msg,extra={'GIT_AUTHOR_DATE':when,'GIT_COMMITTER_DATE':when})
            return g(src,'rev-parse','HEAD').strip().decode()
        rootid=gitcommit('initial',1);g(src,'tag','v1');g(src,'checkout','-q','-b','feature');write(src,'feature',b'f');feature=gitcommit('feature',2)
        g(src,'checkout','-q','main');write(src,'a.x',b'updated\x00');mainid=gitcommit('main',3)
        when='1701000004 +0530';g(src,'-c','commit.gpgSign=false','merge','--no-ff','-m','Merge feature','feature',extra={'GIT_AUTHOR_DATE':when,'GIT_COMMITTER_DATE':when})
        tip=g(src,'rev-parse','HEAD').strip().decode();assert g(src,'rev-list','-1','--parents',tip).decode().split()==[tip,mainid,feature]
        g(src,'gc','--prune=now');assert list((src/'.git/objects/pack').glob('*.pack'))
        imported=t/'imported';pg(t,'git','import',src,imported)
        raw,pp=parity('actual-stock-git-packed-import-merge-roundtrip',imported,expected_git=src)
        assert set(pp['mapping'].values())=={rootid,feature,mainid,tip}
        assert pp['objects'][tip][1].splitlines()[1:3]==[f'parent {mainid}'.encode(),f'parent {feature}'.encode()]
        record('merge-parent-order-and-original-commit-identities',exact=True)
        # Upstream import drops annotated tag metadata and independent
        # committer time. Demonstrate normalized Go export equivalence, NOT
        # original Git identity, and require importer explicitly reported loss.
        lost=t/'git-loss';shutil.copytree(src,lost)
        g(lost,'tag','-a','annotated','-m','annotated message',extra={'GIT_COMMITTER_DATE':'1701000005 +0530'})
        write(lost,'extra',b'changed');g(lost,'add','extra')
        g(lost,'commit','-q','-m','different dates',extra={'GIT_AUTHOR_DATE':'1701000010 +0530','GIT_COMMITTER_DATE':'1701000011 +0530'})
        extra_oid=g(lost,'rev-parse','HEAD').strip().decode()
        rawcommit=g(lost,'cat-file','commit',extra_oid)
        header,message=rawcommit.split(b'\n\n',1)
        encoded=g(lost,'hash-object','-w','-t','commit','--stdin',inp=header+b'\nencoding UTF-8\n\n'+message).strip().decode()
        g(lost,'update-ref','refs/heads/main',encoded)
        lossrepo=t/'loss-imported';notice=pg(t,'git','import',lost,lossrepo)
        assert b'annotated tags were imported as plain tags' in notice and b'committer time different' in notice and b'signatures or other extra headers' in notice
        _,lossplan=parity('import-normalized-losses-go-export',lossrepo)
        assert lossplan['refs']['refs/heads/main']!=g(lost,'rev-parse','HEAD').decode().strip()
        record('original-import-loss-disclosed-not-original-identity',exact_normalized=True)
        # Negative cases: valid Pebble objects with unsupported Git semantics,
        # unsafe/corrupt physical stores, no plan stdout, no mutation.
        def clone(source,label):
            dest=t/label;shutil.copytree(source,dest,symlinks=True);return dest
        def refuse(label,dest,reason=None):
            before=snapshot(dest);x=call(planner,dest,'plan',dest)
            assert x.returncode!=0 and not x.stdout and snapshot(dest)==before,(label,x.returncode,x.stdout[:500],x.stderr)
            if reason:assert reason.encode() in x.stderr,(label,x.stderr)
            draft_before={p.name for p in t.glob('.pebble-export-*')}
            pub='refused-'+label+'.git';e=call(planner,dest,'export',dest,t,pub)
            assert e.returncode!=0 and not e.stdout and not (t/pub).exists() and snapshot(dest)==before and {p.name for p in t.glob('.pebble-export-*')}==draft_before,(label,e.returncode,e.stderr)
            record(label,reason=x.stderr.decode().strip(),refused=True,read_only=True,publication_refused=True)
        empty=t/'empty';empty.mkdir();b(empty,'init');refuse('unborn-refused',empty,'git-unborn-unsupported')
        d=clone(q,'bad-git-ref');name='heads/a..b'
        # Flat canonical V2 ref files are directly constructed only in tests.
        def refpath(r,name):return r/'.pebble/refs'/(sha(name.encode()).hex()+'.ref')
        def rawref(r,name,typed):refpath(r,name).write_bytes(encode_text(name)+typed)
        mainref=refpath(q,'heads/main').read_bytes()[-33:]
        rawref(d,name,mainref);refuse('git-invalid-double-dot-ref',d,'git-ref-grammar')
        d=clone(q,'alias-ref');rawref(d,'heads/Foo/one',mainref);rawref(d,'heads/foo/two',mainref);refuse('git-case-alias-ref-prefix',d,'git-ref-alias')
        def obj(r,kind,payload):
            wire=b'PB2\0'+bytes([kind])+len(payload).to_bytes(8,'big')+payload
            typed=bytes([kind])+sha(wire);(r/'.pebble/objects'/(f'{kind:02x}-'+typed[1:].hex()+'.obj')).write_bytes(wire);return typed
        def identity(nanos=0,seconds=1700000000,name='Synthetic'):
            return encode_text(name)+encode_text('test@example.invalid')+struct.pack('>qI',seconds,nanos)+b'+0000'+encode_text('message')
        d=clone(q,'annotated-v2-ref');tag=obj(d,6,encode_text('ann')+mainref+identity());rawref(d,'tags/ann',tag);refuse('native-annotated-tag-refused',d,'git-annotated-or-noncommit-tag-unsupported')
        # Craft canonical portable-but-Git-incompatible flat path or mode.
        def repeated_manifest(r,chunk_data,count):
            # One real canonical manifest page; repeated typed chunk permits
            # testing 33MiB logical bound with 1MiB physical data.
            assert 1<=count<=1024
            chunk=obj(r,1,chunk_data)
            page=obj(r,2,struct.pack('>I',count)+(chunk+struct.pack('>Q',len(chunk_data)))*count)
            h=hashlib.sha256()
            for _ in range(count):h.update(chunk_data)
            size=len(chunk_data)*count
            return obj(r,3,struct.pack('>Q',size)+h.digest()+struct.pack('>I',1)+page+struct.pack('>Q',size))
        # Obtain a genuine Go manifest whose stored raw bytes are a link.
        def objectwire(r,typed):return (r/'.pebble/objects'/(f'{typed[0]:02x}-'+typed[1:].hex()+'.obj')).read_bytes()
        commit=objectwire(q,mainref);tree=objectwire(q,commit[13:46])
        pos=17;manifest={}
        for j in range(int.from_bytes(tree[13:17],'big')):
            n=int.from_bytes(tree[pos:pos+4],'big');pos+=4;name=tree[pos:pos+n].decode();pos+=n;mode=tree[pos];pos+=1;mid=tree[pos:pos+33];pos+=33;manifest[name]=(mode,mid)
        assert 'link' in manifest and manifest['link'][0]==2
        def replace_commit(r,edges,ident):
            payload=struct.pack('>I',len(edges))+b''.join(encode_text(path)+bytes([mode])+mid for path,mode,mid in sorted(edges))
            tid=obj(r,4,payload);cid=obj(r,5,tid+struct.pack('>I',0)+ident);rawref(r,'heads/main',cid);return cid
        d=clone(q,'dirlink');replace_commit(d,[('link',3,manifest['link'][1])],identity());refuse('directory-link-hint-refused',d,'git-directory-link-hint-unsupported')
        d=clone(q,'bad-path');replace_commit(d,[('NUL',0,manifest['file'][1])],identity());refuse('nonportable-path-refused',d,'fsck-nonportable-effective-tree')
        d=clone(q,'bad-signature');replace_commit(d,[('file',0,manifest['file'][1])],identity(name='A < B'));refuse('ambiguous-identity-refused',d,'git-signature-ambiguous')
        d=clone(q,'negative-time');replace_commit(d,[('file',0,manifest['file'][1])],identity(seconds=-1));refuse('negative-git-time-refused',d,'git-negative-time-unsupported')
        d=clone(q,'invisible-path');replace_commit(d,[('.g\u200dit',0,manifest['file'][1])],identity());refuse('invisible-special-git-path-refused',d)
        d=clone(q,'collision-path');replace_commit(d,[('A/x',0,manifest['file'][1]),('a/y',0,manifest['file'][1])],identity());refuse('path-prefix-alias-refused',d)
        d=clone(q,'normalized-dedup');cid1=replace_commit(d,[('file',0,manifest['file'][1])],identity(nanos=1));cid2=replace_commit(d,[('file',0,manifest['file'][1])],identity(nanos=2));rawref(d,'heads/same-normalized',cid1)
        pre_raw,pre=read_plan(d);assert pre['loss']>=2
        _,dedup=parity('two-v2-identities-one-normalized-git-object',d,loss=pre['loss'])
        keys=['pv2:commit:sha256:'+x[1:].hex() for x in (cid1,cid2)]
        assert keys[0]!=keys[1] and dedup['mapping'][keys[0]]==dedup['mapping'][keys[1]]
        record('normalization-dedup-retains-both-source-id-mappings',exact=True)
        d=clone(q,'oversize-blob');mid=repeated_manifest(d,b'A'*(1<<20),33);replace_commit(d,[('file',0,mid)],identity());refuse('bounded-oversize-blob-refused',d,'manifest-limit')
        d=clone(q,'aggregate-limit');edges=[(str(j),0,repeated_manifest(d,bytes([j])*(1<<20),24)) for j in range(1,4)];replace_commit(d,edges,identity());refuse('bounded-aggregate-plan-refused',d,'git-plan-limit')
        d=clone(r,'corrupt-pack');pack=next((d/'.pebble').glob('pack-*.pack'));v=pack.read_bytes();pack.write_bytes(v[:-1]+bytes([v[-1]^1]));refuse('corrupt-packed-data-refused',d)
        d=clone(q,'corrupt-loose');loose=next((d/'.pebble/objects').glob('*.obj'));v=loose.read_bytes();loose.write_bytes(v[:-1]+bytes([v[-1]^1]));refuse('corrupt-loose-object-refused',d)
        # Race at start of second fsck (third worktree.guard open): exact
        # observation after first pins/semantic export; mutate external fixture.
        def race(label,change):
            dest=clone(r,label)
            proc=subprocess.Popen([str(planner),'plan',str(dest)],cwd=dest,env={**env,'LD_PRELOAD':str(shim),'PB_STATUS_TEST_PAUSE_NAME':'worktree.guard','PB_STATUS_TEST_PAUSE_COUNT':'3'},stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            try:
                assert select.select([proc.stderr],[],[],15)[0],(label,proc.poll())
                assert proc.stderr.readline()==b'STATUS-PAUSED\n'
                change(dest);after=snapshot(dest);out,err=proc.communicate(b'x',timeout=120)
                assert proc.returncode!=0 and not out and snapshot(dest)==after,(label,proc.returncode,out[:500],err)
                record(label,observed=True,refused=True,external_change_preserved=True,reason=err.decode().strip())
            finally:
                if proc.poll() is None:proc.kill();proc.communicate()
        def rebind(dest):
            f=refpath(dest,'heads/main');x=f.with_name('new-ref');x.write_bytes(f.read_bytes());os.replace(x,f)
        race('late-ref-same-bytes-rebind',rebind)
        def index_rebind(dest):
            f=dest/'.pebble/index';x=f.with_name('index-copy');x.write_bytes(f.read_bytes());os.replace(x,f)
        race('late-index-same-bytes-rebind',index_rebind)
        race('late-ref-target-changed',lambda d:rawref(d,'heads/main',refpath(d,'heads/side').read_bytes()[-33:]))
        def badpack(d):
            f=next((d/'.pebble').glob('pack-*.pack'));x=f.read_bytes();f.write_bytes(x[:-1]+bytes([x[-1]^1]))
        race('late-pack-corruption',badpack)
        race('late-journal-created',lambda d:(d/'.pebble/worktree-journal').mkdir())
    re={'passed':len(results),'cases':results,'planner_sha256':digest(planner),'go_sha256':digest(go),'git_sha256':digest(git),'native_bundle_sha256':{f.name:digest(f)for f in bundle.iterdir() if f.is_file()}}
    report.write_text(json.dumps(re,indent=2)+'\n');print('PASS',len(results),'actual native Git export plan cases')
if __name__=='__main__':main()
