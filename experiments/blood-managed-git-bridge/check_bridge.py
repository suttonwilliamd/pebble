#!/usr/bin/env python3
import argparse, hashlib, json, os, pathlib, random, shutil, subprocess, sys
import bridge as B
P=pathlib.Path
def snapshot(p):
    return {str(f.relative_to(p)):(f.lstat().st_mode,os.readlink(f) if f.is_symlink() else hashlib.sha256(f.read_bytes()).hexdigest() if f.is_file() else None)
            for f in p.rglob('*')}
def make_repo(p):
    p.mkdir();B.git(p,'init','--initial-branch=main','--template=')
    B.git(p,'config','user.name','Independent Tester');B.git(p,'config','user.email','test@example.invalid')
def commit(p,name,i=0):
    env=B.git_env();env.update(GIT_AUTHOR_NAME='Author '+str(i),GIT_AUTHOR_EMAIL='author@example.invalid',GIT_COMMITTER_NAME='Committer '+str(i),GIT_COMMITTER_EMAIL='committer@example.invalid',GIT_AUTHOR_DATE=f'2001-01-{i+1:02d}T12:34:56+0230',GIT_COMMITTER_DATE=f'2001-01-{i+1:02d}T08:01:04-0500')
    B.run(['git','-C',p,'-c','core.hooksPath=/dev/null','commit','--allow-empty','-m',name],env=env)
    return B.git(p,'rev-parse','HEAD').strip().decode()
def main():
    ap=argparse.ArgumentParser();ap.add_argument('native');ap.add_argument('work');ap.add_argument('report');ap.add_argument('--oracle-dir',required=True);a=ap.parse_args()
    sys.path.insert(0,str(P(a.oracle_dir).resolve()));import segment_oracle as O
    exe=P(a.native).resolve();work=P(a.work).resolve();work.mkdir();report=P(a.report)
    script=P(__file__).resolve().with_name('bridge.py')
    prefix=[sys.executable,script,'--native',exe,'--native-sha256',B.hash_file(exe)]
    groups=[]
    def invoke(*args,ok=True):
        p=subprocess.run([str(v) for v in prefix+list(args)],capture_output=True,timeout=180)
        assert (p.returncode==0)==ok,(args,p.stdout,p.stderr)
        return p.stdout.decode().strip()
    src=work/'git-source';make_repo(src);(src/'nested').mkdir()
    asset=bytearray(random.Random(42).randbytes(16*1024*1024));(src/'asset.bin').write_bytes(asset)
    (src/'nested'/'code.py').write_bytes(b'x = 1\n');(src/'empty.txt').touch()
    B.git(src,'add','--all');tips=[commit(src,'initial binary + code')]
    for i in range(1,5):
        at=65536*i-9;asset[at:at+37]=bytes([i])*37;(src/'asset.bin').write_bytes(asset)
        (src/'nested'/'code.py').write_bytes(f'x = {i+1}\n'.encode())
        if i==3:os.chmod(src/'nested'/'code.py',0o755)
        B.git(src,'add','--all');tips.append(commit(src,f'revision {i}',i))
    tips.append(commit(src,'metadata-only: author, committer, message',5))
    # Packed actual source, and an unrelated dirty worktree; import only pinned history.
    B.git(src,'gc','--prune=now');(src/'nested'/'code.py').write_bytes(b'dirty\n')
    source_before=snapshot(src)
    man=work/'history.json';managed=work/'managed';dest=work/'git-export'
    digest,pin=invoke('import',src,tips[-1],managed,man).split()
    assert digest==B.hash_file(man) and snapshot(src)==source_before
    managed_before=snapshot(managed);manifest_before=man.read_bytes()
    assert invoke('export',managed,man,digest,dest)==tips[-1]
    assert snapshot(managed)==managed_before and man.read_bytes()==manifest_before and snapshot(src)==source_before
    assert B.git(dest,'rev-list','--reverse','HEAD').decode().split()==tips
    groups.append('packed Git with dirty worktree -> native 6 exact pins -> bare Git; sources unchanged')
    count=0
    for h in tips:
        assert B.git(src,'cat-file','commit',h)==B.git(dest,'cat-file','commit',h)
        ls=B.git(src,'ls-tree','-rzt','--full-tree',h)
        assert ls==B.git(dest,'ls-tree','-rzt','--full-tree',h)
        for line in ls.split(b'\0'):
            if not line:continue
            mode,kind,oid=line.split(b'\t',1)[0].decode().split()
            assert B.git(src,'cat-file',kind,oid)==B.git(dest,'cat-file',kind,oid)
            count+=1
    B.git(dest,'fsck','--full','--strict');groups.append('exact SHA1 commit/tree/blob IDs, modes, raw bytes, metadata-only commit, strict fsck')
    # Independent managed-wire oracle, using only Git source bytes and known
    # fixture edit locations (not the bridge's request generator).
    m=json.loads(man.read_bytes());prev=bytes(32)
    marker=(managed/'MARKER').read_bytes() if (managed/'MARKER').exists() else None
    if marker is None:
        markers=[f.read_bytes() for f in managed.iterdir() if f.is_file() and f.stat().st_size==48 and f.read_bytes().startswith(b'PBMF-MANAGED-v5')]
        assert len(markers)==1;marker=markers[0]
    ident=marker[16:]
    for i,r in enumerate(m['records']):
        xs={p:B.git(src,'cat-file','blob',f['blob']) for p,f in r['files'].items()}
        if i==0:q=O.enroll(xs)
        elif i==5:q=O.patch([('asset.bin',0,xs['asset.bin'][:1])])
        else:
            at=65536*i-9
            # Actual patch may have equal boundary bytes; independently trim.
            earlier=B.git(src,'cat-file','blob',m['records'][i-1]['files']['asset.bin']['blob'])
            new=xs['asset.bin'];lo=next(j for j in range(at,at+37) if earlier[j]!=new[j]);hi=next(j for j in range(at+36,at-1,-1) if earlier[j]!=new[j])+1
            q=O.patch([('asset.bin',lo,new[lo:hi]),('nested/code.py',4,xs['nested/code.py'][4:5])])
        token=bytes.fromhex(r['pin'])
        O.check_physical(managed,xs,ident,prev,q,token);prev=token
        for p,b in xs.items():assert B.ng(exe,'export-pinned',managed,r['pin'],p)==b
    groups.append('independent native canonical segment/gen/guide/map and 18 raw exports')
    assert b'100755 blob' in B.git(dest,'ls-tree','-r',tips[-1])
    # Existing output and digest/manifest tampering: no side effect.
    existing=work/'exists';existing.mkdir();(existing/'keep').write_text('preserve')
    before=snapshot(existing)
    invoke('export',managed,man,digest,existing,ok=False);assert snapshot(existing)==before
    groups.append('existing destination refusal')
    def bad_manifest(name,modify,expected=None):
        m=json.loads(man.read_bytes());modify(m);p=work/f'{name}.json';p.write_bytes(B.canonical(m));d=work/f'bad-{name}'
        invoke('export',managed,p,expected or B.hash_file(p),d,ok=False)
        assert not d.exists() and snapshot(managed)==managed_before
        groups.append(name)
    bad_manifest('external digest mismatch',lambda m:m.update(tip='0'*40),digest)
    bad_manifest('forged commit identity',lambda m:m['records'][0].update(commit='0'*40))
    bad_manifest('forged generation pin',lambda m:m['records'][1].update(pin='0'*64))
    bad_manifest('forged file SHA256',lambda m:m['records'][0]['files']['asset.bin'].update(sha256='0'*64))
    bad_manifest('forged mode',lambda m:m['records'][0]['files']['asset.bin'].update(mode='100755'))
    bad_manifest('forged raw tree',lambda m:m['records'][0]['trees'].update({m['records'][0]['tree']:'AA=='}))
    # Native tamper (copy only): scrub must fail before creating destination.
    corrupt=work/'corrupt';shutil.copytree(managed,corrupt)
    pack=next(corrupt.rglob('base-pack-*'));w=bytearray(pack.read_bytes());w[-1]^=1;pack.write_bytes(w)
    d=work/'bad-corrupt';invoke('export',corrupt,man,digest,d,ok=False);assert not d.exists()
    groups.append('native cold payload corruption refused')
    # A later managed change must not silently export the old pinned manifest.
    stale=work/'stale';shutil.copytree(managed,stale)
    edit=work/'edit.bin';edit.write_bytes(b'q')
    B.ng(exe,'patch-files',stale,pin,'asset.bin','123',edit)
    d=work/'bad-stale';invoke('export',stale,man,digest,d,ok=False);assert not d.exists()
    groups.append('advanced managed HEAD refuses old manifest')
    d=src/'nested'/'output.git';invoke('export',managed,man,digest,d,ok=False);assert not d.exists() and snapshot(src)==source_before
    groups.append('output within source repository refused')
    def refusal(name,change):
        repo=work/f'src-{name}';make_repo(repo);(repo/'a').write_bytes(b'a'*(B.MAX_PATCH+2));B.git(repo,'add','--all');commit(repo,'initial');change(repo)
        h=B.git(repo,'rev-parse','HEAD').strip().decode()
        s=snapshot(repo);d=work/f'm-{name}';m=work/f'man-{name}.json'
        invoke('import',repo,h,d,m,ok=False);assert not d.exists() and not m.exists() and snapshot(repo)==s
        groups.append(name)
    def record(p):B.git(p,'add','--all');commit(p,'changed',1)
    def resize(p):(p/'a').write_bytes(b'changed size');record(p)
    def add(p):(p/'b').write_bytes(b'new');record(p)
    def rename(p):(p/'a').rename(p/'b');record(p)
    def delete(p):(p/'a').unlink();record(p)
    def symlink(p):(p/'a').unlink();(p/'a').symlink_to('b');record(p)
    def far(p):
        b=bytearray((p/'a').read_bytes());b[0]=b[-1]=ord('b');(p/'a').write_bytes(b);record(p)
    def unsafe(p):(p/'a').rename(p/'bad name');record(p)
    def case(p):(p/'A').write_bytes(b'x');record(p)
    def merge(p):
        base=B.git(p,'rev-parse','HEAD').strip().decode()
        B.git(p,'branch','other');commit(p,'first side',1)
        B.git(p,'checkout','other');commit(p,'second side',2)
        B.git(p,'checkout','main');B.git(p,'merge','--no-ff','other','-m','merge')
    def submodule(p):
        h=B.git(p,'rev-parse','HEAD').strip().decode()
        B.git(p,'update-index','--add','--cacheinfo',f'160000,{h},sub');commit(p,'submodule',1)
    for n,f in [('resize',resize),('add',add),('rename',rename),('delete',delete),('symlink',symlink),('wide-disjoint-change',far),('unsafe-path',unsafe),('case-alias',case),('merge',merge),('submodule',submodule)]:refusal(n,f)
    # All-empty metadata-only before initialization.
    p=work/'empty';make_repo(p);(p/'a').touch();B.git(p,'add','--all');commit(p,'empty');h=commit(p,'empty metadata-only',1)
    invoke('import',p,h,work/'m-empty',work/'empty.json',ok=False);assert not (work/'m-empty').exists()
    groups.append('all-empty metadata-only refusal')
    result=dict(groups=groups,count=len(groups),historical_commits=len(tips),historical_tree_blob_records=count,raw_bytes_verified=6*16*1024*1024,source_unchanged=True,managed_unchanged_during_export=True,native_sha256=B.hash_file(exe),scope='explicit local SHA1 linear fixed path/size managed bridge; not default Git or native Git parser')
    report.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n');print(len(groups),'groups passed')
if __name__=='__main__':main()
