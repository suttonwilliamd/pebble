import argparse, hashlib, io, json, os, pathlib, shutil, signal, subprocess, sys, tarfile, tempfile, time, platform, struct, re
P = pathlib.Path
p = argparse.ArgumentParser()
p.add_argument('--approved-timing', action='store_true', required=True)
p.add_argument('--count', type=int, choices=[512,1000], required=True)
p.add_argument('--edit-mode', choices=['single','all'],required=True)
p.add_argument('--pairs', type=int, default=3)
p.add_argument('--base',type=P,required=True)
p.add_argument('--candidate',type=P)
p.add_argument('--layout',choices=['flat','nested'],default='flat')
p.add_argument('--audit-dir',type=P,required=True)
p.add_argument('--go-reader',type=P)
p.add_argument('--report',type=P,required=True)
p.add_argument('--temp-root',type=P)
p.add_argument('--timeout',type=int,default=600)
a=p.parse_args(); assert a.approved_timing and 1<=a.pairs<=9
sys.path.insert(0,str(a.audit_dir.resolve()))
import fixture, verify_raw_history as audit
N=a.count; git=shutil.which('git'); assert git
base=a.base.resolve(); candidate=a.candidate.resolve() if a.candidate else None; report=a.report.resolve(); assert not report.exists()
go=a.go_reader.resolve() if a.go_reader else None

def sha(b): return hashlib.sha256(b).hexdigest()
def digest_file(p): return fixture.digest(p)
def fname(i): return f'src/f{i:04}.py' if a.layout=='flat' else f'src/d{i//64:03}/f{i:04}.py'
paths=[fname(i) for i in range(N)]
selected=paths[0]; dirty=paths[1]; dirt=b'# dirty unselected must survive\n'; untracked=b'untracked preserved\n'
initial={name:(f'# synthetic class {i%256:03}\nvalue={i%256}\n'*3).encode() for i,name in enumerate(paths)}
assert len(set(initial.values()))==256 and max(map(len,initial.values()))<512 and 3*256+1<=4096
hist=[initial]
for rev in [1,2]:
    nxt=hist[-1].copy()
    for name in (paths if a.edit_mode=='all' else [selected]):nxt[name]+=f'# revision {rev}\n'.encode()
    hist.append(nxt)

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

def timed(cmd,cwd,env):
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
    # Independent raw v2 parser for this known all-regular, nonempty <=512 B fixture.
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
            assert 0<len(payload)<512; parsed[oid]=payload;deps[oid]=[]
        elif k==2:
            assert r.n32()==1;c=r.link(1);n=r.n64();r.end()
            assert c in parsed and len(parsed[c])==n
            parsed[oid]=parsed[c];deps[oid]=[c]
        elif k==3:
            n=r.n64();ck=r.take(32);assert r.n32()==1
            pg=r.link(2);pn=r.n64();r.end();assert pg in parsed
            blob=parsed[pg];assert pn==n==len(blob) and hashlib.sha256(blob).digest()==ck
            parsed[oid]=blob;deps[oid]=[pg]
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

def add_cmd(cli,repo,d,sel):return [cli,'add',repo,d,*[x for f in sel for x in ('--file',f)]]
def commit_cmd(cli,repo,d,rev):return [cli,'commit',repo,d,*fixture.identity(rev,message(rev))]
def fsck(cli,repo,env):
    run([cli,'fsck',repo],repo,env)
    if go:
        with tempfile.TemporaryDirectory(prefix='manyflat-go-audit-') as td:
            cp=P(td)/'repo';shutil.copytree(repo,cp);(cp/'.pebble/format').write_bytes(b'pebble-format 2\nrequires filesystem-v1\nrequires staging-v1\n');run([go,'fsck'],cp,env)

def write_tree(repo):
    repo.mkdir()
    for name,data in initial.items():
        q=repo/name;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(data);q.chmod(0o644)

def lane_proof(repo):
    for name,data in hist[2].items():
        q=repo/name
        assert q.is_file() and q.read_bytes()==(dirt if name==dirty else data)
        assert q.stat().st_mode&0o111==0
    assert (repo/'local-dirty.txt').read_bytes()==untracked

def bundle_hashes(cli):
    return {q.name:digest_file(q) for q in sorted(cli.parent.iterdir()) if q.is_file() and (q.name.startswith('pebble-') or q.name=='pv2-codec') and os.access(q,os.X_OK)}


# Same immutable prepared native source and staged bytes across both native
# lanes; stock Git built separately, exact expected file images and statuses.
def workbytes(repo):
    return {x.relative_to(repo).as_posix():digest_file(x) for x in repo.rglob('*') if x.is_file() and not x.relative_to(repo).as_posix().startswith(('.git/','.pebble/'))}
def snapshot(repo):
    return {x.relative_to(repo).as_posix():digest_file(x) for x in repo.rglob('*') if x.is_file()}
def status_entries(raw):
    return sorted(line for line in raw.decode().splitlines() if len(line)>3 and line[2]==' ' and all(c in ' MADRCU?!' for c in line[:2]))
rows=[];result={'source':'Native public STATUS, bounded normal versus grouped exact manifest summaries versus Git','count':N,'layout':a.layout,'payload_classes':256,'rows':rows,'platform':platform.platform(),'native_base_bundle_sha256':bundle_hashes(base),'native_candidate_bundle_sha256':bundle_hashes(candidate)}
with tempfile.TemporaryDirectory(prefix='pebble-status-many-',dir=a.temp_root) as td:
    w=P(td).resolve();env=fixture.environment(w/'home',w/'tmp');env.pop('LD_PRELOAD',None)
    source={};frozen={}
    for lane in ('base','git'):
        d=w/('setup-'+lane);d.mkdir();repo=d/'repo';write_tree(repo);ge=git_env(env,0)
        if lane=='git':
            run([git,'init','--quiet','--initial-branch=main'],repo,env)
            run([git,'add','--',*paths],repo,ge);run([git,'commit','--quiet','-m',message(0)],repo,ge);git_history(repo,ge,1)
        else:
            run([base,'fast-init-branches'],repo,env)
            run(add_cmd(base,repo,intent(d,'add'),paths),repo,env)
            run(commit_cmd(base,repo,intent(d,'commit'),0),repo,env);native_audit(repo,1);fsck(base,repo,env)
        # Native init creates an untracked .pebbleignore. Match it in Git
        # without staging it rather than silently suppressing its status row.
        if lane=='git':
            shutil.copy2(source['base','clean']/'.pebbleignore',repo/'.pebbleignore')
        source[lane,'clean']=repo;frozen[lane,'clean']=snapshot(repo)
        sp=d/'staged';shutil.copytree(repo,sp)
        (sp/selected).write_bytes(hist[1][selected])
        if lane=='git':
            run([git,'add','--',selected],sp,ge);assert git_stage(sp,ge,hist[0]|{selected:hist[1][selected]})==tree_digest(hist[0]|{selected:hist[1][selected]})
        else:
            run(add_cmd(base,sp,intent(d,'stage'),[selected]),sp,env);native_audit(sp,1,staged=1);fsck(base,sp,env)
        (sp/selected).write_bytes(b'later edit\n');(sp/dirty).write_bytes(dirt);(sp/paths[2]).unlink();(sp/'local-new.txt').write_bytes(untracked)
        source[lane,'mixed']=sp;frozen[lane,'mixed']=snapshot(sp)
    result['git_version']=run([git,'--version'],w,env).decode().strip()
    lanes=('base','candidate','git')
    expected={'clean':['?? .pebbleignore'],'mixed':sorted(['MM '+selected,' M '+dirty,' D '+paths[2],'?? local-new.txt','?? .pebbleignore'])}
    for kind in ('clean','mixed'):
        for pair in range(a.pairs):
            native=None
            for lane in lanes[pair%3:]+lanes[:pair%3]:
                d=w/f'{kind}-{pair}-{lane}';d.mkdir();repo=d/'repo';shutil.copytree(source['git' if lane=='git' else 'base',kind],repo)
                cli=base if lane=='base' else candidate
                cmd=[git,'status','--porcelain=v1','--untracked-files=all'] if lane=='git' else [cli,'status',repo]
                warm=run(cmd,repo,env);before=workbytes(repo);physical_before=snapshot(repo)
                timing,out=timed(cmd,repo,env);got=status_entries(out)
                assert got==expected[kind] and status_entries(warm)==got,(lane,kind,got,expected[kind])
                if lane!='git':
                    filters=[run(cmd+[f],repo,env) for f in ('--staged','--unstaged')]
                    if native is None:native=(out,filters)
                    else:assert (out,filters)==native
                    assert snapshot(repo)==physical_before
                assert workbytes(repo)==before
                if lane=='git':git_history(repo,env,1)
                else:fsck(cli,repo,env)
                assert all(snapshot(source[key])==value for key,value in frozen.items())
                row={'kind':kind,'pair':pair,'lane':lane,'status':timing,'entries':got,'exact_native':lane!='git'}
                rows.append(row);report.write_text(json.dumps(result,indent=2)+'\n');print(row,flush=True);shutil.rmtree(d)
print('PASS',len(rows),'verified paired many-file status workflows')
