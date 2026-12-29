#!/usr/bin/env python3
"""Explicit, bounded local Git object bridge for native managed Pebble v5."""
import argparse, base64, hashlib, json, os, pathlib, re, struct, subprocess, sys, tempfile
P=pathlib.Path
MAX_FILE=64*1024*1024
MAX_PATCH=512*1024
MAX_BATCH=4*1024*1024
MAX_HISTORY=32
MAX_MANIFEST=8*1024*1024
MAX_TREE=1024*1024
MAX_CACHE=128*1024*1024
HEX40=re.compile(r'[0-9a-f]{40}\Z')
HEX64=re.compile(r'[0-9a-f]{64}\Z')
def require(ok, why):
    if not ok: raise ValueError(why)
def sha(b): return hashlib.sha256(b).hexdigest()
def oid(kind,b): return hashlib.sha1(kind.encode()+b' '+str(len(b)).encode()+b'\0'+b).hexdigest()
def b64(b): return base64.b64encode(b).decode('ascii')
def un64(s,limit):
    require(isinstance(s,str) and len(s)<=4*((limit+2)//3),'object bound')
    b=base64.b64decode(s,validate=True)
    require(len(b)<=limit and b64(b)==s,'noncanonical object')
    return b
def canonical(v): return (json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=True)+'\n').encode()
def hash_file(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def valid_path(p):
    return isinstance(p,str) and 0<len(p)<=240 and all(0<len(s)<=80 and not s.startswith('.') and not s.endswith('.') and re.fullmatch(r'[A-Za-z0-9_.-]+',s) for s in p.split('/'))
def abs_path(p):
    p=P(p)
    require(p.is_absolute() and p==p.resolve(),'absolute canonical nonsymlink path required')
    return p
def new_path(p):
    p=abs_path(p)
    require(not p.exists() and not p.is_symlink() and p.parent.is_dir(),'new path required')
    return p
def outside_repo(p):
    for parent in p.parents:
        marker=parent/'.git'
        require(not (marker.is_symlink() or marker.is_file() or (marker/'HEAD').exists() or (marker/'objects').exists() or (parent/'.pebble').exists() or ((parent/'HEAD').exists() and (parent/'objects').is_dir())), 'output inside existing repository')
def no_overlap(*paths):
    for i,p in enumerate(paths):
        for q in paths[i+1:]:
            require(p!=q and p not in q.parents and q not in p.parents,'overlapping source/output paths')
def run(args,data=None,env=None):
    a=subprocess.run([str(x) for x in args],input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,timeout=120)
    require(a.returncode==0,'command failed: '+str(args[0])+' '+a.stderr.decode(errors='replace')[:500])
    return a.stdout
# Disable environment-injected object/ref/worktree settings, replace objects,
# lazy network retrieval, external transport, global/system config, hooks.
def git_env():
    e={k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
    e.update(GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull,GIT_OPTIONAL_LOCKS='0',GIT_NO_REPLACE_OBJECTS='1',GIT_NO_LAZY_FETCH='1',GIT_ALLOW_PROTOCOL='',GIT_TERMINAL_PROMPT='0',LC_ALL='C')
    return e
def git(repo,*a,data=None):
    return run(['git','-C',repo,'-c','core.hooksPath=/dev/null','-c','protocol.allow=never','-c','core.fsmonitor=false','-c','core.untrackedCache=false',*a],data,git_env())
def read_obj(repo,kind,h,limit):
    require(HEX40.fullmatch(h),'invalid SHA1 object ID')
    require(git(repo,'cat-file','-t',h).strip()==kind.encode(),'object type')
    n=int(git(repo,'cat-file','-s',h))
    require(0<=n<=limit,'object size bound')
    b=git(repo,'cat-file',kind,h)
    require(len(b)==n and oid(kind,b)==h,'object hash mismatch')
    return b
def parse_commit(b):
    header,sep,_=b.partition(b'\n\n')
    require(sep and len(b)<=MAX_TREE,'unsupported commit')
    lines=header.split(b'\n')
    require(lines and lines[0].startswith(b'tree '),'missing tree')
    trees=[x[5:].decode('ascii') for x in lines if x.startswith(b'tree ')]
    parents=[x[7:].decode('ascii') for x in lines if x.startswith(b'parent ')]
    require(len(trees)==1 and HEX40.fullmatch(trees[0]) and len(parents)<=1 and all(HEX40.fullmatch(x) for x in parents),'nonlinear or malformed commit')
    require(sum(x.startswith(b'author ') for x in lines)==1 and sum(x.startswith(b'committer ') for x in lines)==1,'author/committer required')
    return trees[0],parents[0] if parents else None
def flatten(root,reader):
    trees={};files={};folded=set()
    def walk(h,prefix='',depth=0):
        require(depth<=32 and len(trees)<4096,'tree bound')
        b=reader(h)
        require(oid('tree',b)==h,'tree hash mismatch')
        trees[h]=b
        off=0;last=None
        while off<len(b):
            sp=b.find(b' ',off);z=b.find(b'\0',sp+1)
            require(sp>off and z>sp and z+21<=len(b),'tree record')
            mode=b[off:sp];name=b[sp+1:z].decode('ascii');ch=b[z+1:z+21].hex();off=z+21
            require('/' not in name,'invalid tree name')
            path=prefix+name
            require(valid_path(path) and path.casefold() not in folded,'unsafe/case-alias path')
            folded.add(path.casefold())
            key=name.encode()+ (b'/' if mode==b'40000' else b'')
            require(last is None or last<key,'noncanonical tree order');last=key
            if mode==b'40000': walk(ch,path+'/',depth+1)
            else:
                require(mode in (b'100644',b'100755'),'unsupported symlink, submodule or mode')
                require(len(files)<128,'asset count bound')
                files[path]={'mode':mode.decode(),'blob':ch}
    walk(root)
    require(files,'empty tree unsupported')
    return trees,files
def request(before,after):
    if before is None:
        return b'PBMEN1\0\0'+struct.pack('>I',len(after))+b''.join(pwire(p)+struct.pack('>Q',len(b))+b for p,b in sorted(after.items()))
    require(before.keys()==after.keys(),'path addition/deletion/rename unsupported')
    rows=[]
    for p,b in sorted(after.items()):
        a=before[p];require(len(a)==len(b),'size change unsupported')
        if a==b:continue
        lo=next(i for i,(x,y) in enumerate(zip(a,b)) if x!=y)
        end=len(b)-next(i for i,(x,y) in enumerate(zip(reversed(a),reversed(b))) if x!=y)
        require(end-lo<=MAX_PATCH,'changed span exceeds 512 KiB')
        rows.append((p,lo,b[lo:end]))
    if not rows:
        require(any(after.values()),'metadata-only change on all-empty assets unsupported')
        p=next(p for p in sorted(after) if after[p]);rows=[(p,0,after[p][:1])]
    q=b'PBMUP1\0\0'+struct.pack('>I',len(rows))+b''.join(pwire(p)+struct.pack('>QQ',o,len(b))+b for p,o,b in rows)
    require(len(q)<=MAX_BATCH,'patch batch too large')
    return q
def pwire(p): return struct.pack('>I',len(p))+p.encode()
def write_new(path,b):
    with path.open('xb') as f:
        f.write(b);f.flush();os.fsync(f.fileno())
def native(exe,expected):
    e=abs_path(exe);require(HEX64.fullmatch(expected) and hash_file(e)==expected,'native executable digest mismatch')
    return e
def ng(exe,*a): return run([exe,*a])
def preflight(source,tip,scratch):
    require(HEX40.fullmatch(tip),'exact Git SHA1 commit required')
    require(git(source,'rev-parse','--show-object-format').strip()==b'sha1','SHA256 Git unsupported')
    require(git(source,'rev-parse','--is-shallow-repository').strip()==b'false','shallow history unsupported')
    gitdir=P(os.fsdecode(git(source,'rev-parse','--absolute-git-dir').strip())).resolve()
    require(gitdir==source or gitdir==source/'.git','linked worktree/subdirectory unsupported')
    # Only explicit single-parent ancestry; do not trust graft/replacement traversal.
    chain=[];h=tip
    while h is not None:
        require(len(chain)<MAX_HISTORY and h not in {x[0] for x in chain},'history bound/cycle')
        b=read_obj(source,'commit',h,MAX_TREE);root,parent=parse_commit(b);chain.append((h,b,root));h=parent
    before=None;records=[];stored=0;unique={}
    for i,(h,b,root) in enumerate(reversed(chain)):
        trees,files=flatten(root,lambda t:read_obj(source,'tree',t,MAX_TREE))
        after={};size=0
        for p,f in sorted(files.items()):
            blob=read_obj(source,'blob',f['blob'],MAX_FILE)
            size+=len(blob);require(size<=MAX_FILE,'snapshot exceeds 64 MiB')
            after[p]=blob;f.update(size=len(blob),sha256=sha(blob))
            if f['blob'] in unique: require(unique[f['blob']][1]==f['sha256'],'blob collision')
            else: unique[f['blob']]=(len(blob),f['sha256'])
            require(sum(v[0] for v in unique.values())<=MAX_CACHE,'export cache bound')
        q=request(before,after);stored+=len(q);require(stored<=MAX_CACHE,'preflight request bound')
        write_new(scratch/f'req-{i}',q)
        records.append(dict(commit=h,raw=b64(b),tree=root,trees={t:b64(w) for t,w in trees.items()},files=files))
        require(len(canonical(records))+8192<=MAX_MANIFEST,'manifest bound')
        before=after
    git(source,'fsck','--full','--strict','--no-reflogs','--no-dangling',tip)
    return records
def import_git(exe,source,tip,managed,manifest):
    source=abs_path(source);managed=new_path(managed);manifest=new_path(manifest)
    no_overlap(source,managed,manifest);outside_repo(managed);outside_repo(manifest)
    with tempfile.TemporaryDirectory(prefix='pebble-bridge-') as tmp:
        records=preflight(source,tip,P(tmp)) # all unsupported cases before mutation
        ng(exe,'init',managed);old=None
        for i,r in enumerate(records):
            q=P(tmp)/f'req-{i}'
            out=ng(exe,'enroll-request',managed,q) if old is None else ng(exe,'patch-request',managed,old,q)
            old=out.decode().split()[0];require(HEX64.fullmatch(old),'native generation token')
            r['pin']=old
        data=dict(format='pebble-managed-git-bridge-1',tip=tip,records=records)
        w=canonical(data);require(len(w)<=MAX_MANIFEST,'manifest bound')
        verify_manifest(exe,managed,data)
        write_new(manifest,w)
        print(sha(w),old)
def verify_manifest(exe,managed,m,cache=None, *, expected_head=None):
    require(set(m)=={'format','tip','records'} and m['format']=='pebble-managed-git-bridge-1','manifest schema')
    rs=m['records'];require(isinstance(rs,list) and 1<=len(rs)<=MAX_HISTORY,'manifest history bound')
    pins=[r['pin'] for r in rs]
    require(all(HEX64.fullmatch(p) for p in pins) and len(set(pins))==len(pins),'manifest pins')
    tip=pins[-1] if expected_head is None else expected_head
    require(HEX64.fullmatch(tip),'expected native HEAD')
    status=ng(exe,'status',managed,tip).decode().splitlines()[0]
    require(status.startswith(f'MANAGED current {tip} HEAD {tip} '),'managed head differs from expected')
    log=ng(exe,'log',managed,tip).decode().splitlines()
    ancestry=[l.split()[0] for l in log[1:]]
    require(len(ancestry)<=MAX_HISTORY and all(HEX64.fullmatch(x) for x in ancestry) and len(set(ancestry))==len(ancestry) and ancestry[-1]==tip,'managed ancestry bound')
    require(ancestry==pins if expected_head is None else ancestry[:len(pins)]==pins,'managed ancestry mismatch')
    ng(exe,'scrub',managed,tip)
    parent=None;before=None;cached={};total=0
    for r in rs:
        require(set(r)=={'commit','raw','tree','trees','files','pin'},'record schema')
        c=un64(r['raw'],MAX_TREE);require(oid('commit',c)==r['commit'],'commit identity')
        root,prev=parse_commit(c);require(root==r['tree'] and prev==parent,'commit ancestry')
        require(isinstance(r['trees'],dict) and len(r['trees'])<=4096,'tree manifest bound')
        trees,files=flatten(root,lambda h:un64(r['trees'][h],MAX_TREE))
        require(trees.keys()==r['trees'].keys() and files.keys()==r['files'].keys(),'tree closure')
        sizes={};size=0
        for p,f in sorted(files.items()):
            given=r['files'][p]
            require(set(given)=={'mode','blob','size','sha256'} and f['mode']==given['mode'] and f['blob']==given['blob'],'file metadata binding')
            require(type(given['size']) is int and 0<=given['size']<=MAX_FILE and HEX64.fullmatch(given['sha256']),'file metadata size/hash')
            b=ng(exe,'export-pinned',managed,r['pin'],p)
            require(len(b)==given['size'] and sha(b)==given['sha256'] and oid('blob',b)==f['blob'],'native historical bytes mismatch')
            size+=len(b);require(size<=MAX_FILE,'snapshot bound');sizes[p]=len(b)
            h=f['blob']
            if h not in cached:
                total+=len(b);require(total<=MAX_CACHE,'export cache bound')
                if cache is not None:write_new(cache/h,b)
                cached[h]=given['sha256']
            else: require(cached[h]==given['sha256'],'blob collision')
        inventory=ng(exe,'status',managed,r['pin']).decode().splitlines()[1:]
        require({x.split()[0]:int(x.split()[1]) for x in inventory}==sizes,'native inventory mismatch')
        require(before is None or before==sizes,'path/size manifest mismatch')
        before=sizes;parent=r['commit']
    require(parent==m['tip'],'tip identity')
    require(ng(exe,'status',managed,tip).decode().splitlines()[0].startswith(f'MANAGED current {tip} HEAD {tip} '),'managed HEAD advanced during verification')
    return ancestry
def export_git(exe,managed,manifest,digest,destination):
    managed=abs_path(managed);manifest=abs_path(manifest);destination=new_path(destination)
    no_overlap(managed,manifest,destination);outside_repo(destination)
    require(HEX64.fullmatch(digest) and manifest.stat().st_size<=MAX_MANIFEST,'manifest bound')
    w=manifest.read_bytes();require(sha(w)==digest,'manifest digest mismatch')
    m=json.loads(w);require(canonical(m)==w,'noncanonical manifest')
    with tempfile.TemporaryDirectory(prefix='pebble-bridge-export-') as tmp:
        cache=P(tmp);verify_manifest(exe,managed,m,cache)
        # All history and authority checks before creating a new path.
        destination.mkdir(mode=0o700)
        git(destination,'init','--bare','--object-format=sha1','--initial-branch=main','--template=')
        def put(kind,h,b):
            require(git(destination,'hash-object','-t',kind,'-w','--stdin',data=b).strip().decode()==h,'Git write identity')
        for f in sorted(cache.iterdir()):put('blob',f.name,f.read_bytes())
        seen=set()
        for r in m['records']:
            for h,b in sorted(r['trees'].items()):
                if h not in seen:put('tree',h,un64(b,MAX_TREE));seen.add(h)
            put('commit',r['commit'],un64(r['raw'],MAX_TREE))
        git(destination,'update-ref','refs/heads/main',m['tip'],'0'*40)
        git(destination,'fsck','--full','--strict')
        require(git(destination,'rev-parse','HEAD').strip().decode()==m['tip'],'Git final tip mismatch')
        print(m['tip'])
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--native',required=True);parser.add_argument('--native-sha256',required=True)
    sub=parser.add_subparsers(dest='cmd',required=True)
    i=sub.add_parser('import');i.add_argument('source');i.add_argument('commit');i.add_argument('managed');i.add_argument('manifest')
    e=sub.add_parser('export');e.add_argument('managed');e.add_argument('manifest');e.add_argument('manifest_sha256');e.add_argument('destination')
    a=parser.parse_args()
    try:
        exe=native(a.native,a.native_sha256)
        if a.cmd=='import':import_git(exe,a.source,a.commit,a.managed,a.manifest)
        else:export_git(exe,a.managed,a.manifest,a.manifest_sha256,a.destination)
    except (ValueError,KeyError,TypeError,OSError,subprocess.SubprocessError) as e:
        print('bridge refused:',e,file=sys.stderr);return 1
    return 0
if __name__=='__main__':sys.exit(main())
