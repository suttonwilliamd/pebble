import argparse, hashlib, io, json, os, pathlib, shutil, signal, subprocess, sys, tarfile, tempfile, time, platform, struct, re
P = pathlib.Path
p = argparse.ArgumentParser()
p.add_argument('--approved-timing', action='store_true', required=True)
p.add_argument('--source',type=P,required=True)
p.add_argument('--source-ref',required=True)
p.add_argument('--edit-mode', choices=['first','single','all'],required=True)
p.add_argument('--pairs', type=int, default=3)
p.add_argument('--base',type=P,required=True)
p.add_argument('--candidate',type=P)
p.add_argument('--layout',choices=['flat','nested'],default='flat')
p.add_argument('--audit-dir',type=P,required=True)
p.add_argument('--go-reader',type=P)
p.add_argument('--report',type=P,required=True)
p.add_argument('--temp-root',type=P)
p.add_argument('--interposer',type=P);p.add_argument('--timeout',type=int,default=600)
a=p.parse_args(); assert a.approved_timing and 1<=a.pairs<=9
sys.path.insert(0,str(a.audit_dir.resolve()))
import fixture, verify_raw_history as audit
git=shutil.which('git'); assert git
base=a.base.resolve(); candidate=a.candidate.resolve() if a.candidate else None; report=a.report.resolve(); assert not report.exists()
go=a.go_reader.resolve() if a.go_reader else None

def sha(b): return hashlib.sha256(b).hexdigest()
def digest_file(p): return fixture.digest(p)
# Real tracked text files at a fixed Git revision, not fabricated repeated
# lines. Verify every chosen file's Git blob hash against the committed tree.
source=a.source.resolve()
assert subprocess.check_output([git,'-C',str(source),'rev-parse','HEAD']).decode().strip()==a.source_ref
files={};manifest=[]
for row in subprocess.check_output([git,'-C',str(source),'ls-tree','-r','-z',a.source_ref,'blood-port','internal','cmd','docs']).split(b'\0'):
    if not row:continue
    hdr,name=row.split(b'\t',1);mode,kind,oid=hdr.split();name=name.decode('utf-8')
    if kind!=b'blob' or mode not in (b'100644',b'100755') or not re.fullmatch(r'[A-Za-z0-9_./-]+',name):continue
    f=source/name
    if f.suffix not in {'.go','.blood','.md','.py','.sh','.yml','.yaml','.toml','.html','.css','.js','.txt'} or f.stat().st_size>65536:continue
    b=f.read_bytes();assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==oid.decode()
    try:b.decode('utf-8')
    except UnicodeDecodeError:continue
    if not b or b'\0' in b or b'\r' in b or not b.endswith(b'\n') or b'# actual selected edit\n' in b:continue
    files[name]=b
    manifest.append({'path':name,'git_blob':oid.decode(),'sha256':sha(b),'bytes':len(b)})
assert len(files)>=400
initial={('src/'+name if a.layout=='nested' else f'src/f{i:04}'+P(name).suffix):data for i,(name,data) in enumerate(sorted(files.items()))}
N=len(initial);paths=list(initial);selected=sorted(paths,key=lambda x:len(initial[x]))[N//2];dirty=paths[1];dirt=b'# dirty unselected must survive\n';untracked=b'untracked preserved\n'
changed=paths if a.edit_mode in ('first','all') else [selected]
hist=[initial]
if a.edit_mode!='first':
    edited=initial.copy()
    for name in changed:edited[name]+=b'# actual selected edit\n'
    hist.append(edited)
revision=len(hist)-1

def run(cmd,cwd,env,data=None):
    q=subprocess.Popen(list(map(str,cmd)),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,cwd=cwd,env=env,start_new_session=True)
    try: out,err=q.communicate(data,timeout=a.timeout)
    except subprocess.TimeoutExpired:
        try: os.killpg(q.pid,signal.SIGKILL)
        except ProcessLookupError: pass
        q.communicate()
        raise
    assert q.returncode==0,(cmd[:5],out[-400:],err[-800:])
    return out

def timed(cmd,cwd,env,helper):
    if a.interposer:
        q=subprocess.run(list(map(str,cmd)),cwd=cwd,env={**env,'LD_PRELOAD':str(a.interposer.resolve())},capture_output=True,timeout=a.timeout)
        assert q.returncode==0,(cmd[:5],q.returncode,q.stderr[-500:])
        rec=[]
        for line in q.stderr.decode(errors='replace').splitlines():
            for prefix in ('PATHCLASS_IO ','METADATA_IO ','DIFF_IO ','ATR_IO '):
                if line.startswith(prefix):rec.append(json.loads(line[len(prefix):]))
        assert b'ATR_IO_INVALID' not in q.stderr and any(x.get('exe')==helper and 'read_bytes' in x for x in rec),q.stderr
        return {'diagnostic_only':True,'actual_libc_wrapped_events':rec},q.stdout
    with tempfile.TemporaryFile() as stdout,tempfile.TemporaryFile() as stderr:
        at=time.perf_counter_ns()
        q=subprocess.Popen(list(map(str,cmd)),cwd=cwd,env=env,stdout=stdout,stderr=stderr,start_new_session=True)
        def expire(signum,frame):
            try: os.killpg(q.pid,signal.SIGKILL)
            except ProcessLookupError: pass
        previous=signal.signal(signal.SIGALRM,expire);signal.setitimer(signal.ITIMER_REAL,a.timeout)
        try:
            _,status,ru=os.wait4(q.pid,0)
            wall=(time.perf_counter_ns()-at)/1e9
            q.returncode=os.waitstatus_to_exitcode(status)
        finally:
            signal.setitimer(signal.ITIMER_REAL,0);signal.signal(signal.SIGALRM,previous)
        stdout.seek(0);stderr.seek(0);out=stdout.read();err=stderr.read()
        assert q.returncode==0,(cmd[:5],out[-400:],err[-800:])
        return {'wall_s':wall,'cpu_s':ru.ru_utime+ru.ru_stime,'maxrss_kib':ru.ru_maxrss},out

def git_env(env,rev):
    date=f'@{fixture.BLOOD_EPOCH+rev} +0000'
    return {**env,'GIT_AUTHOR_DATE':date,'GIT_COMMITTER_DATE':date}

def message(rev): return 'initial' if rev==0 else f'edit {rev}'
def physical(repo):
    m=repo/'.pebble'
    return {str(x.relative_to(m)):digest_file(x) for x in sorted(m.rglob('*')) if x.is_file() and (x.name in ('format','HEAD','index','pack-catalog') or re.fullmatch(r'pack-[a-f0-9]{64}\.(idx|pack)',x.name) or x.parent.name=='refs')}

def tree_digest(files):
    h=hashlib.sha256()
    for name,data in sorted(files.items()): h.update(name.encode()+b'\0'+hashlib.sha256(data).digest())
    return h.hexdigest()

def native_audit(repo, revisions, staged=None):
    # Independent raw v2 parser for all-regular nonempty actual source files.
    objects,pack_counts,total=audit.raw_objects(repo) # full pack/frame/address/index/catalog validation
    m=repo/'.pebble'; ef=audit.exact_file
    assert ef(m/'format',128)==b'pebble-format 2\nrequires incremental-integrity-v2\nrequires staging-v1\n'
    assert ef(m/'HEAD',4096)==b'ref: heads/main\n' and not (m/'worktree-journal').exists()
    refname=b'heads/main';ref=m/'refs'/(sha(refname)+'.ref');tip=None
    if revisions:
        assert set((m/'refs').iterdir())=={ref};r=audit.Reader(ef(ref,8192));assert r.take(r.n32())==refname;tip=r.link(5);r.end()
    else:assert not list((m/'refs').iterdir())
    parsed={};deps={}
    for oid,payload in sorted(objects.items()):
        k=oid[0];r=audit.Reader(payload)
        if k==1:
            assert 0<len(payload)<=audit.MAX_CHUNK;parsed[oid]=payload;deps[oid]=[]
        elif k==2:
            n=r.n32();assert 0<n<=audit.PAGE_ENTRIES;chunks=[];links=[]
            for _ in range(n):
                c=r.link(1);length=r.n64();assert c in parsed and len(parsed[c])==length;chunks.append(parsed[c]);links.append(c)
            r.end();parsed[oid]=b''.join(chunks);deps[oid]=links
        elif k==3:
            n=r.n64();ck=r.take(32);count=r.n32();assert 0<count<=audit.MAX_PAGES;pages=[];links=[]
            for _ in range(count):
                pg=r.link(2);pn=r.n64();assert pg in parsed and len(parsed[pg])==pn;pages.append(parsed[pg]);links.append(pg)
            r.end();blob=b''.join(pages);assert n==len(blob) and hashlib.sha256(blob).digest()==ck;parsed[oid]=blob;deps[oid]=links
        elif k==4:
            n=r.n32();assert n==N
            files={};links=[];prev=''
            for _ in range(n):
                path=r.text(4096);assert path>prev and r.take(1)==b'\0';kid=r.link(3);assert kid in parsed
                files[path]=parsed[kid];links.append(kid);prev=path
            r.end();assert set(files)==set(paths);parsed[oid]=files;deps[oid]=links
        elif k==5:
            tree=r.link(4);n=r.n32();assert n<=1;parents=[r.link(5) for _ in range(n)]
            author=r.text();email=r.text();seconds=struct.unpack('>q',r.take(8))[0];nanos=r.n32();zone=r.take(5);msg=r.text()
            assert r.take(1)==b'\1'; committer=r.text();committer_email=r.text();r.end()
            assert author==committer==fixture.AUTHOR and email==committer_email==fixture.EMAIL and nanos==0 and zone==b'+0000'
            parsed[oid]=(tree,parents,seconds,msg);deps[oid]=[tree]+parents
        else: raise AssertionError(k)
    # Verify exact ordered, linear historical snapshots and commit metadata.
    ids=[];cur=tip
    for revision in reversed(range(revisions)):
        assert cur in parsed and cur not in ids and cur[0]==5;ids.append(cur)
        tree,parents,seconds,msg=parsed[cur]
        assert seconds==fixture.BLOOD_EPOCH+revision and msg==message(revision)
        assert parsed[tree]==hist[revision] and len(parents)==(revision>0)
        cur=parents[0] if parents else None
    assert cur is None
    index=ef(m/'index',8192);roots=[tip] if tip else []; staged_digest=None
    if staged is None: assert index==fixture.NEUTRAL_INDEX
    else:
        assert index.startswith(b'pebble-index 1\n') and hashlib.sha256(index[:-32]).digest()==index[-32:]
        r=audit.Reader(index[len(b'pebble-index 1\n'):-32]);assert r.take(r.n32())==refname
        assert r.take(33)==(tip if tip else bytes(33));tree=r.link(4);assert r.take(33)==bytes(33);r.end()
        assert parsed[tree]==hist[staged];roots.append(tree);staged_digest=tree_digest(parsed[tree])
    seen=set();todo=roots[:]
    while todo:
        q=todo.pop()
        if q in seen: continue
        assert q in deps;seen.add(q);todo.extend(deps[q])
    # Fresh ordinary ADD suppresses capture-only tree (build_stage_plan strips
    # kind 4 from captured.objects before appending merged tree). Every chunk,
    # page, and manifest is selected by that merged tree or retained history.
    # No orphan is expected. Refuse any extra; report IDs for investigation.
    extra=set(objects)-seen
    assert not extra, ('unexpected orphan records',len(extra),[audit.typed(x) for x in sorted(extra)[:20]])
    return {'history':[x.hex() for x in reversed(ids)],'history_files':N*revisions,'staged_files':N if staged is not None else 0,'stage_digest':staged_digest,'records':len(objects),'pack_counts':pack_counts,'pack_bytes':total}

def git_stage(repo,env,expected):
    # No write-tree or index refresh after timed ADD: one ls-files and one batch process.
    raw=run([git,'ls-files','--stage','-z'],repo,env);mapping={}
    for row in raw.split(b'\0')[:-1]:
        header,path=row.split(b'\t',1);mode,oid,stage=header.split();assert mode==b'100644' and stage==b'0'
        path=path.decode('utf-8');assert path not in mapping;mapping[path]=oid
    assert set(mapping)==set(expected)
    unique=sorted(set(mapping.values()))
    source=run([git,'cat-file','--batch'],repo,env,b''.join(x+b'\n' for x in unique)); stream=io.BytesIO(source);blobs={}
    for oid in unique:
        obj,typ,size=stream.readline().split();assert obj==oid and typ==b'blob'
        blob=stream.read(int(size));assert len(blob)==int(size) and stream.read(1)==b'\n';blobs[oid]=blob
    assert stream.read()==b''
    got={name:blobs[oid] for name,oid in mapping.items()};assert got==expected
    return tree_digest(got)

def git_history(repo,env,revisions):
    chain=[row.split() for row in run([git,'rev-list','--reverse','--parents','HEAD'],repo,env).decode().splitlines()]
    assert len(chain)==revisions
    ids=[row[0] for row in chain]
    for rev,oid in enumerate(ids):
        assert chain[rev]==[oid]+([ids[rev-1]] if rev else [])
        raw=run([git,'archive','--format=tar',oid],repo,env)
        with tarfile.open(fileobj=io.BytesIO(raw),mode='r:') as tar:
            got={m.name:tar.extractfile(m).read() for m in tar.getmembers() if m.isfile()}
            assert got==hist[rev] and all((m.mode&0o111)==0 for m in tar.getmembers() if m.isfile())
        # One metadata query per commit; git archive is used only after the timed commit.
        info=run([git,'show','-s','--format=%an%x00%ae%x00%cn%x00%ce%x00%at%x00%ct%x00%s',oid],repo,env).decode().rstrip('\n').split('\0')
        assert info==[fixture.AUTHOR,fixture.EMAIL,fixture.AUTHOR,fixture.EMAIL,str(fixture.BLOOD_EPOCH+rev),str(fixture.BLOOD_EPOCH+rev),message(rev)]
    run([git,'fsck','--full','--no-dangling'],repo,env)
    return ids


def intent(where,name):
    q=where/name;q.mkdir(mode=0o700);return q
def snapshots(repo):
    return {x.relative_to(repo).as_posix():digest_file(x) for x in repo.rglob('*') if x.is_file()}
def check_worktree(repo,kind):
    expected=initial.copy()
    if kind=='dirty':
        for path in changed:expected[path]+=b'# actual selected edit\n'
    actual={x.relative_to(repo).as_posix():x.read_bytes() for x in (repo/'src').rglob('*') if x.is_file()}
    assert actual==expected
def verify_native(repo,env,revisions,staged=None):
    result=native_audit(repo,revisions,staged)
    run([base,'fsck',repo],repo,env)
    cp=repo.parent/'raw-audit-copy';shutil.copytree(repo,cp)
    try:
        (cp/'.pebble/format').write_bytes(b'pebble-format 2\nrequires filesystem-v1\nrequires staging-v1\n')
        run([go,'fsck'],cp,env)
    finally:shutil.rmtree(cp)
    return result

def verify_worktree(repo,expected):
    actual={x.relative_to(repo).as_posix():x.read_bytes() for x in (repo/'src').rglob('*') if x.is_file()}
    assert actual==expected
def witness(repo,env,lane,staged):
    if lane=='git':
        r=revision if staged else revision+1
        ids=git_history(repo,env,r) if r else []
        return {'history':ids,'stage_digest':git_stage(repo,env,hist[revision]),'history_files':N*r}
    r=verify_native(repo,env,revision if staged else revision+1,revision if staged else None)
    r['physical_sha256']=sha(json.dumps(physical(repo),sort_keys=True).encode())
    return r
rows=[]
result={'basis':'fixed actual Pebble source corpus, ordinary public ADD and COMMIT; same selected bytes; independent raw, native and Go audit; diagnostic wrappers excluded from timing comparisons','source_ref':a.source_ref,'source_manifest':manifest,'fixture_bytes':sum(map(len,initial.values())),'selected_count':len(changed),'edit_mode':a.edit_mode,'layout':a.layout,'count':N,'platform':platform.platform(),'git_version':subprocess.check_output([git,'--version']).decode().strip(),'native_base_bundle_sha256':{p.name:digest_file(p) for p in sorted(base.parent.glob('pebble-*'))},'native_candidate_bundle_sha256':{p.name:digest_file(p) for p in sorted(candidate.parent.glob('pebble-*'))} if candidate else None,'diagnostic_only':bool(a.interposer),'rows':rows}
with tempfile.TemporaryDirectory(prefix='pebble-real-add-',dir=a.temp_root) as td:
    w=P(td);env=fixture.environment(w/'home',w/'tmp');env['GIT_OPTIONAL_LOCKS']='0';sources={};frozen={}
    for lane in ('base','git') if not a.interposer else ('base',):
        d=w/lane;d.mkdir();repo=d/'repo';repo.mkdir()
        for name,data in initial.items():
            leaf=repo/name;leaf.parent.mkdir(parents=True,exist_ok=True);leaf.write_bytes(data)
        if lane=='base':
            run([base,'fast-init-branches'],repo,env)
            if revision:
                run([base,'add',repo,intent(d,'add'),*[v for f in paths for v in ('--file',f)]],repo,env)
                run([base,'commit',repo,intent(d,'commit'),*fixture.identity(0,'initial')],repo,env)
                verify_native(repo,env,1)
        else:
            run([git,'init','--quiet','--initial-branch=main'],repo,env)
            if revision:
                run([git,'add','--',*paths],repo,env);run([git,'commit','--quiet','-m','initial'],repo,git_env(env,0))
                git_history(repo,env,1);git_stage(repo,env,initial)
        sources[lane]=repo;frozen[lane]=snapshots(repo)
    lanes=['base']+(['candidate'] if candidate else [])+([] if a.interposer else ['git'])
    exact={}
    for pair in range(a.pairs):
        for lane in lanes[pair%len(lanes):]+lanes[:pair%len(lanes)]:
            d=w/f'{pair}-{lane}';d.mkdir();repo=d/'repo';shutil.copytree(sources['git' if lane=='git' else 'base'],repo)
            if revision:
                for path in changed:(repo/path).write_bytes(hist[revision][path])
            engine=base if lane=='base' else candidate
            adddir=intent(d,'add') if lane!='git' else None
            addcmd=[git,'add','--',*changed] if lane=='git' else [engine,'add',repo,adddir,*[v for f in changed for v in ('--file',f)]]
            e=git_env(env,revision) if lane=='git' else env
            ta,o=timed(addcmd,repo,e,'pebble-native-add')
            stage=witness(repo,env,lane,True)
            if lane!='git':
                ss=snapshots(repo);si=snapshots(adddir);run([engine,'resume-add',repo,adddir],repo,env);assert snapshots(repo)==ss and snapshots(adddir)==si
            commitdir=intent(d,'commit') if lane!='git' else None
            commitcmd=[git,'commit','--quiet','-m',message(revision)] if lane=='git' else [engine,'commit',repo,commitdir,*fixture.identity(revision,message(revision))]
            tc,o=timed(commitcmd,repo,e,'pebble-native-commit')
            final=witness(repo,env,lane,False)
            if lane!='git':
                ss=snapshots(repo);si=snapshots(commitdir);run([engine,'resume-commit',repo,commitdir],repo,env);assert snapshots(repo)==ss and snapshots(commitdir)==si
                if pair in exact:assert exact[pair]==(stage,final)
                exact[pair]=(stage,final)
            verify_worktree(repo,hist[revision])
            assert all(snapshots(sources[k])==v for k,v in frozen.items())
            row={'pair':pair,'lane':lane,'add':ta,'commit':tc,'stage':stage,'final':final}
            if not a.interposer:row['combined_wall_s']=ta['wall_s']+tc['wall_s'];row['combined_cpu_s']=ta['cpu_s']+tc['cpu_s']
            rows.append(row);report.write_text(json.dumps(result,indent=2)+'\n');print(row,flush=True);shutil.rmtree(d)
print('PASS',len(rows),'actual source ADD/COMMIT workflows' if not a.interposer else 'actual source ADD/COMMIT diagnostics')
