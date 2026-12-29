#!/usr/bin/env python3
"""Cross-language native full fsck on entirely disposable synthetic histories.
Independent physical inventory + reachability oracle for positive cases.
"""
import argparse,base64,fcntl,hashlib,json,os,pathlib,select,shutil,stat,struct,subprocess,tempfile,zlib
P=pathlib.Path
p=argparse.ArgumentParser()
for name in ('native','public','go','go-packer','go-fixture','goldens','native-bundle','prepared-fixture','report'):p.add_argument('--'+name,type=P,required=True)
a=p.parse_args()
native,public,go,packer,gofix,goldens,bundle,prepared,report=[getattr(a,k).resolve() for k in ('native','public','go','go_packer','go_fixture','goldens','native_bundle','prepared_fixture','report')]
rows=[];K={1:'chunk',2:'manifest-page',3:'manifest',4:'tree',5:'commit',6:'tag'}
sha=lambda b:hashlib.sha256(b).digest();u32=lambda x:struct.pack('>I',x);u64=lambda x:struct.pack('>Q',x)
both=b'pebble-format 2\nrequires filesystem-v1\nrequires staging-v1\n';neutral=b'pebble-index 1\nempty\n';magic=b'pebble-index 1\n'
def checked(b):return b+sha(b)
def wire(k,p):return b'PB2\0'+bytes([k])+u64(len(p))+p
def addr(w):return w[4:5]+sha(w)
def idtext(id):return f'pv2:{K[id[0]]}:sha256:{id[1:].hex()}'
def leaf(repo,w):return repo/'.pebble/objects'/f'{w[4]:02x}-{sha(w).hex()}.obj'
def put(repo,w):f=leaf(repo,w);f.write_bytes(w);return f
def text(b):return u32(len(b))+b
def refleaf(repo,name):return repo/'.pebble/refs'/(sha(name.encode()).hex()+'.ref')
def ref(repo,name,id):refleaf(repo,name).write_bytes(text(name.encode())+id)
def refid(repo,name='heads/main'):return refleaf(repo,name).read_bytes()[-33:]
def idx(repo,head,base,tree,next=bytes(33)):return (repo/'.pebble/index').write_bytes(checked(magic+text(head.encode())+base+tree+next))
def snapshot(repo):
    out={}
    for parent,dirs,files in os.walk(repo,followlinks=False):
        for n in dirs+files:
            f=P(parent)/n;s=f.lstat()
            value=sha(f.read_bytes()).hex() if stat.S_ISREG(s.st_mode) and s.st_size<=20<<20 else os.readlink(f) if stat.S_ISLNK(s.st_mode) else None
            out[str(f.relative_to(repo))]=(s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns,value)
    return out
def all_objects(repo):
    meta=repo/'.pebble';objects={};loose=0;packed=0
    for f in (meta/'objects').glob('*.obj'):
        w=f.read_bytes();i=addr(w);assert f.name==f'{i[0]:02x}-{i[1:].hex()}.obj'
        objects[i]=w;loose+=1
    for f in meta.glob('pack-*.pack'):
        raw=f.read_bytes();assert raw[:8]==b'PBPACK\0\1' and sha(raw[:-32])==raw[-32:]
        n=int.from_bytes(raw[8:12],'big');pos=12
        for _ in range(n):
            h=raw[pos:pos+50];i=h[:33];codec=h[33];size,stored=struct.unpack('>QQ',h[34:]);pos+=50
            data=raw[pos:pos+stored];pos+=stored
            w=data if codec==0 else zlib.decompress(data)
            assert addr(w)==i and len(w)==size and (i not in objects or objects[i]==w)
            objects[i]=w;packed+=1
        assert pos==len(raw)-32
    return objects,loose,packed
def edges(w):
    b=w[13:];k=w[4]
    if k==1:return []
    if k in (2,3):
        pos=0 if k==2 else 40;n=int.from_bytes(b[pos:pos+4],'big');pos+=4
        return [b[pos+i*41:pos+i*41+33] for i in range(n)]
    if k==4:
        n=int.from_bytes(b[:4],'big');pos=4;out=[]
        for _ in range(n):
            ln=int.from_bytes(b[pos:pos+4],'big');pos+=4+ln+1;out.append(b[pos:pos+33]);pos+=33
        return out
    if k==5:
        n=int.from_bytes(b[33:37],'big');return [b[:33]]+[b[37+i*33:70+i*33] for i in range(n)]
    n=int.from_bytes(b[:4],'big');return [b[4+n:37+n]]
def expected(repo):
    objects,loose,packed=all_objects(repo);roots=[f.read_bytes()[-33:] for f in (repo/'.pebble/refs').glob('*.ref')]
    index=repo/'.pebble/index'
    if index.exists() and index.read_bytes()!=neutral:
        b=index.read_bytes();n=int.from_bytes(b[len(magic):len(magic)+4],'big');start=len(magic)+4+n
        roots.extend(b[start+i*33:start+(i+1)*33] for i in range(3) if b[start+i*33:start+(i+1)*33]!=bytes(33))
    reach=set();todo=list(roots)
    while todo:
        i=todo.pop()
        if i in reach:continue
        assert i in objects;reach.add(i);todo.extend(edges(objects[i]))
    return objects,reach,loose,packed
def parse(raw):
    metrics={};ids={}
    for line in raw.decode().splitlines():
        fields=line.split('\t')
        if fields[0]=='object':
            assert len(fields)==3 and fields[1] not in ids
            ids[fields[1]]=fields[2]
        else:assert len(fields)==2;metrics[fields[0]]=fields[1]
    return metrics,ids
def catalog(repo,names): (repo/'.pebble/pack-catalog').write_bytes(checked(b'PBCATL\0\1'+u32(len(names))+b''.join(bytes.fromhex(n) for n in names)))
def pack_records(repo,items):
    # Independent framing: valid physical footer and derived index can still
    # hide a malformed logical record from a weak reachability-only check.
    recs=[]
    for ident,stored,codec,raw_size in items:
        recs.append(ident+bytes([codec])+u64(raw_size)+u64(len(stored))+stored)
    body=b'PBPACK\0\1'+u32(len(recs))+b''.join(recs);digest=sha(body);name=digest.hex();m=repo/'.pebble'
    (m/f'pack-{name}.pack').write_bytes(body+digest)
    index=b'PBINDX\0\1'+u32(len(recs))+digest;pos=12
    for rec in recs:index+=rec[:50]+u64(pos+50);pos+=len(rec)
    (m/f'pack-{name}.idx').write_bytes(checked(index))
    catalog(repo,sorted(f.name[5:69] for f in m.glob('pack-*.pack')))
    return name
def check(name,ok,detail=''):
    assert ok,(name,detail)
    rows.append({'name':name,'pass':True,'detail':str(detail)})
    print('PASS',name,flush=True)
with tempfile.TemporaryDirectory(prefix='pb-full-fsck-') as t:
    t=P(t);home=t/'home';home.mkdir()
    env={**os.environ,'HOME':str(home),'XDG_CONFIG_HOME':str(home),'PEBBLE_AUTHOR':'FSCK Fixture','PEBBLE_EMAIL':'fixture@example.invalid'}
    def run(exe,repo,*args,expect=0):
        r=subprocess.run([str(exe),*map(str,args)],cwd=repo,env=env,capture_output=True,timeout=60)
        if expect==0:assert r.returncode==0,(args[0],r.returncode,r.stderr[-300:])
        elif expect==1:assert r.returncode!=0,(args[0],r.stdout[-300:])
        return r
    def g(repo,*args,expect=0):return run(go,repo,*args,expect=expect)
    def new(name):r=t/name;r.mkdir();g(r,'init');return r
    def clone(name,r):d=t/name;shutil.copytree(r,d,symlinks=True);return d
    def good(name,r,extra=None):
        snap=snapshot(r)
        result=run(native,r,'fsck',r)
        go_result=g(r,'fsck')
        assert result.stdout==go_result.stdout and not result.stderr and snapshot(r)==snap
        m,ids=parse(run(native,r,'fsck-inventory',r).stdout)
        allids,reach,loose,packed=expected(r)
        expected_ids={idtext(i):'reachable' if i in reach else 'unreachable' for i in allids}
        assert ids==expected_ids and int(m['objects'])==len(allids) and int(m['reachable'])==len(reach) and int(m['unreachable'])==len(allids)-len(reach)
        assert int(m['loose-copies'])==loose and int(m['packed-copies'])==packed and int(m['duplicate-copies'])==loose+packed-len(allids)
        assert list(ids)==[idtext(i) for i in sorted(allids)]
        if extra:
            assert all(m[k]==str(v) for k,v in extra.items()),(name,m,extra)
        assert snapshot(r)==snap
        check(name,True,dict(objects=m['objects'],reachable=m['reachable'],unreachable=m['unreachable'],loose=loose,packed=packed,go_stdout_equal=True))
        return m
    def bad(name,r,oracle=True):
        snap=snapshot(r);v=run(native,r,'fsck',r,expect=1)
        assert not v.stdout and snapshot(r)==snap
        if oracle:g(r,'fsck',expect=1)
        check(name,True,{'reason':v.stderr.decode().strip()[:100],'go_oracle_reject':oracle})
    r=new('unborn');good('actual Go unborn, no new guards',r,{'objects':0,'index-state':'neutral'})
    v=wire(1,b'valid unreachable chunk');put(r,v);good('valid orphan included and classified unreachable',r,{'objects':1,'unreachable':1})
    leaf(r,v).write_bytes(v[:-1]+bytes([v[-1]^1]));bad('unreachable corrupt loose payload rejected',r)
    r=new('go-history');(r/'a').write_bytes(b'A'*4096);(r/'run').write_bytes(b'#!/bin/sh\n');(r/'run').chmod(0o755)
    g(r,'add','.');g(r,'commit','-m','first')
    (r/'a').write_bytes(b'B'*4096);g(r,'add','a');(r/'a').write_bytes(b'C'*4096)
    good('actual Go staged A working B, stage roots counted',r,{'index-state':'staged'})
    g(r,'commit','-m','second');good('actual Go committed dirty worktree',r,{'index-state':'neutral'})
    source=r
    # Actual native init/add/commit on disposable repository.
    r=t/'native-history';r.mkdir();run(bundle/'pebble-blood',r,'init')
    (r/'asset').write_bytes(bytes(range(256))*16);d=t/'native-add';d.mkdir()
    run(bundle/'pebble-blood',r,'add',r,d,'--file','asset');good('actual native staged raw pack store',r,{'index-state':'staged'})
    d=t/'native-commit';d.mkdir()
    run(bundle/'pebble-blood',r,'commit',r,d,'A','a@example.invalid','A','a@example.invalid','0','0','+0000','native')
    m=good('actual native committed raw pack store',r,{'index-state':'neutral','loose-copies':0})
    old=snapshot(r);assert run(public,r,'fsck',r).stdout==g(r,'fsck').stdout and snapshot(r)==old
    check('actual public CLI fsck routing exact Go output',True)
    native_source=r
    # Qualified compound native fixture, exact prepared and consumed metadata.
    d=json.loads((prepared/'fixture.json').read_text());r=clone('prepared-packed',prepared/'compound');meta=r/'.pebble'
    (meta/'index').write_bytes(base64.b64decode(d['prepared_index']));good('native raw packed consumed prepared index',r,{'index-state':'consumed'})
    changed=next(k for k in d['base'] if k.startswith('refs/') and d['base'][k]!=d['final'][k]);(meta/changed).write_bytes(base64.b64decode(d['base'][changed]))
    good('native raw packed pending prepared index',r,{'index-state':'prepared'})
    (meta/'HEAD').write_bytes(b'ref: heads/else\n');bad('stale symbolic head rejected',r)
    # Independent Go fixture and Go-produced raw/zlib packs, including duplicate copies.
    r=t/'go-tag';r.mkdir();run(gofix,r,r)
    (r/'.pebble/HEAD').write_bytes(b'ref: heads/main\n');(r/'.pebble/index').write_bytes(neutral)
    tag=next((r/'.pebble/objects').glob('06-*.obj')).read_bytes();commit=next((r/'.pebble/objects').glob('05-*.obj')).read_bytes()
    ref(r,'heads/main',addr(commit));ref(r,'tags/portable-fixture',addr(tag))
    put(r,wire(1,b'not referenced by anything'))
    good('Go synthetic annotated tag and orphan',r,{'unreachable':1})
    packed=clone('go-packed-mixed',r);out=run(packer,packed,packed,'auto').stdout.split()
    assert int(out[1])>0 and int(out[2])>0
    good('independent Go mixed raw/zlib plus loose duplicate copies',packed)
    run(packer,packed,packed,'raw');good('same typed objects in loose and two packs',packed)
    for f in (packed/'.pebble/objects').glob('*.obj'):f.unlink()
    good('two packed physical copies all verified',packed,{'loose-copies':0})
    packed_source=packed
    for mode in ('absent','checksum','offset','oversize'):
        q=clone('bad-index-'+mode,packed_source);f=next((q/'.pebble').glob('pack-*.idx'))
        if mode=='absent':f.unlink();want={'missing-derived-indexes':1}
        elif mode=='checksum':b=f.read_bytes();f.write_bytes(b[:-1]+bytes([b[-1]^1]));want={'invalid-derived-indexes':1}
        elif mode=='offset':b=bytearray(f.read_bytes()[:-32]);b[94:102]=u64(1);f.write_bytes(checked(b));want={'invalid-derived-indexes':1}
        else:os.truncate(f,44+58*100000+33);want={'invalid-derived-indexes':1}
        good('derived index in-memory recovery '+mode,q,want)
    for mode in ('missing','lagging','bad-checksum','unknown','duplicate','unsorted'):
        q=clone('catalog-'+mode,packed_source);f=q/'.pebble/pack-catalog';names=sorted(p.name[5:69] for p in (q/'.pebble').glob('pack-*.pack'))
        if mode=='missing':f.unlink();good('missing derived catalog accepted',q,{'catalog':'absent'})
        elif mode=='lagging':catalog(q,names[:1]);good('lagging valid catalog accepted',q,{'catalog':'partial'})
        else:
            if mode=='bad-checksum':b=f.read_bytes();f.write_bytes(b[:-1]+bytes([b[-1]^1]))
            elif mode=='unknown':catalog(q,['0'*64])
            elif mode=='duplicate':catalog(q,[names[0],names[0]])
            else:catalog(q,list(reversed(names)))
            bad('corrupt catalog '+mode,q)
    q=clone('physical-corruption',packed_source);f=next((q/'.pebble').glob('pack-*.pack'));b=f.read_bytes();f.write_bytes(b[:-1]+bytes([b[-1]^1]));bad('corrupt physical duplicate pack rejected',q)
    q=clone('orphan-index',packed_source);next((q/'.pebble').glob('pack-*.pack')).unlink();bad('orphan index rejected',q)
    q=clone('symlink-pack',packed_source);f=next((q/'.pebble').glob('pack-*.pack'));out=t/'outside.pack';f.rename(out);f.symlink_to(out);bad('symlink pack refused',q)
    q=clone('symlink-index',packed_source);f=next((q/'.pebble').glob('pack-*.idx'));out=t/'outside.idx';f.rename(out);f.symlink_to(out);bad('symlink derived index refused conservatively',q,oracle=False)
    q=clone('bad-pack-name',packed_source);fd=os.open(os.fsencode(q/'.pebble')+b'/pack-\xff',os.O_CREAT|os.O_WRONLY,0o600);os.close(fd);bad('malformed raw pack name rejected',q)
    q=clone('bad-loose-name',source);fd=os.open(os.fsencode(q/'.pebble/objects')+b'/bad-\xff',os.O_CREAT|os.O_WRONLY,0o600);os.close(fd);bad('malformed raw loose name rejected',q)
    q=clone('uppercase-loose-name',source);f=next((q/'.pebble/objects').glob('*.obj'));f.rename(f.with_name(f.name.upper()));bad('noncanonical loose filename rejected',q)
    q=clone('symlink-object',source);f=next((q/'.pebble/objects').glob('*.obj'));out=t/'outside.obj';f.rename(out);f.symlink_to(out);bad('symlink object refused',q)
    q=clone('fifo-object',source);f=next((q/'.pebble/objects').glob('*.obj'));f.unlink();os.mkfifo(f);bad('FIFO object refused',q)
    q=clone('orphan-logical-corrupt-pack',source);w=wire(1,b'not in current tree');ident=addr(w);badwire=w[:-1]+bytes([w[-1]^1]);pack_records(q,[(ident,badwire,0,len(w))]);bad('unreachable valid-footer pack with corrupt logical payload',q)
    q=clone('mixed-logical-corrupt-pack',source);w=next((q/'.pebble/objects').glob('*.obj')).read_bytes();badwire=w[:-1]+bytes([w[-1]^1]);pack_records(q,[(addr(w),badwire,0,len(w))]);bad('good loose copy cannot mask corrupt packed duplicate',q)
    q=clone('mixed-logical-corrupt-loose',source);w=next((q/'.pebble/objects').glob('*.obj')).read_bytes();pack_records(q,[(addr(w),w,0,len(w))]);leaf(q,w).write_bytes(w[:-1]+bytes([w[-1]^1]));bad('good pack cannot mask corrupt loose duplicate',q)
    q=clone('orphan-zlib-trailing',source);w=wire(1,b'x'*1024);pack_records(q,[(addr(w),zlib.compress(w)+b'\0',1,len(w))]);bad('unreachable zlib trailing compressed payload rejected',q)
    q=clone('orphan-zlib-bad-length',source);w=wire(1,b'x'*1024);pack_records(q,[(addr(w),zlib.compress(w),1,len(w)+1)]);bad('unreachable zlib expanded raw length mismatch',q)
    # Independent graph-only malformed objects not reachable from any refs.
    vectors={v['name']:v for v in json.loads(goldens.read_text())['vectors']}
    graph_cases=['page-chunk-size-mismatch','manifest-wrong-page-length','manifest-wrong-checksum','manifest-partial-nonfinal','manifest-missing-page','commit-missing-parent','tree-link-empty-target','tree-link-nul-target']
    for label in graph_cases:
        q=new('golden-'+label);(q/'.pebble/format').write_bytes(both);(q/'.pebble/index').write_bytes(neutral)
        done=set()
        def add(k):
            if k in done:return
            done.add(k);v=vectors[k];put(q,bytes.fromhex(v['wire_hex']))
            for e in v.get('dependencies',[]):add(e)
        add(label);bad('unreachable graph semantic failure '+label,q)
    q=clone('missing-side-ref',source);ref(q,'heads/side',bytes([5])+bytes(32));bad('unrelated ref missing object rejected',q)
    q=clone('invalid-branch-kind',source);w=next((q/'.pebble/objects').glob('01-*.obj')).read_bytes();ref(q,'heads/side',addr(w));bad('non-commit branch target rejected',q)
    q=clone('bad-ref-name',source);ref(q,'heads/MAIN',refid(q));bad('case-colliding refs rejected',q)
    q=clone('bad-prefix-ref',source);ref(q,'heads/main/child',refid(q));bad('prefix-colliding refs rejected',q)
    q=clone('tag-binding',r);ref(q,'tags/wrong-name',addr(tag));bad('noncurrent annotated-tag binding mismatch',q)
    q=clone('bad-head',source);(q/'.pebble/HEAD').write_bytes(b'ref: heads/missing\n');bad('nonunborn missing HEAD target rejected',q)
    q=clone('bad-head-syntax',source);(q/'.pebble/HEAD').write_bytes(b'HEAD\n');bad('HEAD invalid syntax rejected',q)
    q=clone('index-missing',source);(q/'.pebble/index').unlink();bad('enabled staging missing index',q)
    q=clone('index-malformed',source);(q/'.pebble/index').write_bytes(b'bad');bad('malformed index refused',q)
    q=clone('stale-index',source)
    commit_wire=next(f.read_bytes() for f in (q/'.pebble/objects').glob('05-*.obj') if addr(f.read_bytes())==refid(q))
    tree=commit_wire[13:46];idx(q,'heads/main',bytes(33),tree);bad('valid but stale index base refused',q)
    idx(q,'heads/main',refid(q),tree,refid(q));bad('wrong prepared commit parent refused',q)
    q=new('capability-legacy');(q/'.pebble/format').write_bytes(b'pebble-format 2\n');(q/'.pebble/index').write_bytes(neutral);good('neutral index without staging allowed',q)
    idx(q,'heads/main',bytes(33),tree);bad('nonneutral index without staging refused',q)
    q=clone('unknown-reflogs',source);(q/'.pebble/reflogs').mkdir();bad('unknown reflog namespace fail closed',q,oracle=False)
    q=clone('journal',source);(q/'.pebble/worktree-journal').mkdir();bad('active recovery journal unsupported fail closed',q,oracle=False)
    for name in ('worktree.lock','write.lock'):
        q=clone('legacy-'+name,source);(q/'.pebble'/name).write_text('legacy');bad('legacy '+name+' refused',q,oracle=False)
    for name in ('worktree.guard','write.guard'):
        q=clone('locked-'+name,source);f=q/'.pebble'/name
        with f.open('ab')as fd:
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);bad('held '+name+' refused without writes',q,oracle=False)
    # Effective tree portability is a repository-level check, not all
    # historical canonical objects: construct a valid typed case alias tree.
    q=new('effective-tree-collision');raw=wire(1,b'a');put(q,raw)
    page=wire(2,u32(1)+addr(raw)+u64(1));put(q,page)
    manifest=wire(3,u64(1)+sha(b'a')+u32(1)+addr(page)+u64(1));put(q,manifest)
    tw=wire(4,u32(2)+text(b'A')+b'\0'+addr(manifest)+text(b'a')+b'\0'+addr(manifest));put(q,tw)
    good('unreachable canonical tree case aliases remain stored valid',q)
    ident=text(b'A')+text(b'a@example.invalid')+u64(0)+u32(0)+b'+0000'+text(b'')
    cw=wire(5,addr(tw)+u32(0)+ident);put(q,cw);ref(q,'heads/main',addr(cw));bad('effective head tree path collision refused',q)
    # Structural depth independent of root ordering. Do not run quadratic
    # old Go per-root inventory on this adversarial synthetic chain.
    q=new('too-deep');cur=wire(1,b'');put(q,cur)
    for i in range(4097):
        cur=wire(6,text(b'deep')+addr(cur)+ident);put(q,cur)
    bad('structural depth limit independent of forest memoization',q,oracle=False)
report.write_text(json.dumps({'tested':len(rows),'passed':len(rows),'cases':rows,'timing_claim':False},indent=2)+'\n')
print(len(rows),'native full fsck cases passed')
