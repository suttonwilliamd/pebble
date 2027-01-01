#!/usr/bin/env python3
"""Seed a NEW experimental Pebble playground from ONE committed Git tree.
No source worktree changes, Git history conversion, remotes or in-place migration.
Requires Python 3, local Git, exact guarded Linux helper directory.
"""
import argparse, hashlib, json, os, pathlib, re, subprocess, sys, time

P=pathlib.Path
MAX_FILES=1000
MAX_BYTES=128*1024*1024
MAX_ARG_BYTES=96*1024

def digest(data): return hashlib.sha256(data).hexdigest()

def invoke(argv,cwd,env,*,capture=True):
    result=subprocess.run([str(x) for x in argv],cwd=cwd,env=env,
                          stdout=subprocess.PIPE if capture else None,
                          stderr=subprocess.PIPE,check=False)
    if result.returncode:
        raise RuntimeError(f"{argv[0]} {argv[1]} failed ({result.returncode}): "
                           +result.stderr.decode(errors="replace")[:1000])
    return result.stdout

def validated_paths(raw):
    rows=[]; spellings={}
    for item in raw.split(b'\0'):
        if not item: continue
        meta, path = item.split(b'\t',1)
        mode, kind, oid=meta.decode('ascii').split()
        if kind!='blob' or mode not in ('100644','100755'):
            raise ValueError(f"unsupported Git entry {path!r} ({mode}/{kind}); source not changed")
        if not re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}',oid):
            raise ValueError("invalid Git object ID")
        name=path.decode('utf-8',errors='strict')
        parts=name.split('/')
        if not name or len(path)>4096 or '\\' in name or ':' in name or any(
            ord(c)<32 or 127<=ord(c)<=159 for c in name
        ) or any(p in ('','.','..') or p.lower() in ('.git','.pebble') for p in parts):
            raise ValueError(f"unsupported path {name!r}")
        # Conservative cross-platform alias refusal, including directory components.
        for i in range(1,len(parts)+1):
            spelling='/'.join(parts[:i]); key=spelling.casefold()
            if spellings.setdefault(key,spelling)!=spelling:
                raise ValueError(f"case-fold collision {spelling!r}")
        rows.append((name,mode,oid))
    if not 1<=len(rows)<=MAX_FILES:
        raise ValueError(f"expected 1..{MAX_FILES} supported tracked files; found {len(rows)}")
    if sum(len(name.encode('utf-8'))+9 for name,_,_ in rows)>MAX_ARG_BYTES:
        raise ValueError("selection too large for conservative argv limit")
    return rows

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--bundle',required=True,type=P,help='extracted guarded Linux bundle')
    p.add_argument('--git-repo',required=True,type=P)
    p.add_argument('--ref',default='HEAD',help='locally available committed Git ref')
    p.add_argument('--subtree',action='append',default=[],help='optional tracked directory, repeat to select several (keeps root-relative paths)')
    p.add_argument('--output',required=True,type=P,help='new non-existing playground directory, outside Git source')
    a=p.parse_args()
    bundle=a.bundle.resolve(strict=True); src=a.git_repo.resolve(strict=True)
    cli=bundle/'pebble-blood'
    if not cli.is_file() or not os.access(cli,os.X_OK):raise ValueError("missing executable pebble-blood")
    dest=a.output.absolute()
    # Do not follow a pre-existing final symlink; require explicit new directory.
    if dest.exists() or dest.is_symlink():raise ValueError("output already exists")
    dest=dest.parent.resolve(strict=True)/dest.name
    if dest==src or src in dest.parents or dest in src.parents:
        raise ValueError("output must be outside source repository")
    env={k:v for k,v in os.environ.items() if not k.startswith('GIT_') and k!='LD_PRELOAD'}
    env.update(GIT_OPTIONAL_LOCKS='0',GIT_NO_LAZY_FETCH='1',GIT_TERMINAL_PROMPT='0')
    git=['git','--no-replace-objects','--literal-pathspecs','-C',src]
    root=P(invoke([*git,'rev-parse','--show-toplevel'],src,env).decode().strip()).resolve(strict=True)
    if root!=src:raise ValueError("--git-repo must be the worktree root")
    commit=invoke([*git,'rev-parse','--verify','--end-of-options',a.ref+'^{commit}'],src,env).decode().strip()
    for sub in a.subtree:
        if not sub or any(part in ('','.','..') for part in sub.split('/')) or ':' in sub or '\\' in sub:
            raise ValueError(f"invalid subtree {sub!r}")
        if invoke([*git,'cat-file','-t',commit+':'+sub],src,env).strip()!=b'tree':
            raise ValueError(f"not a committed directory: {sub!r}")
    rows=validated_paths(invoke([*git,'ls-tree','-r','-z',commit,*(['--',*a.subtree] if a.subtree else [])],src,env))
    # Preflight size before creating any output; exact blob bytes, not smudge/export filters.
    sizes={}
    for _,_,oid in rows:
        if oid not in sizes:sizes[oid]=int(invoke([*git,'cat-file','-s',oid],src,env))
    total=sum(sizes[oid] for _,_,oid in rows)
    if total>MAX_BYTES:raise ValueError(f"tree exceeds conservative {MAX_BYTES}-byte sandbox limit")
    # Never remove or overwrite an existing output; on failure retain only our
    # newly created playground for inspection, with source repo untouched.
    dest.mkdir(mode=0o700); repo=dest/'repo';repo.mkdir(mode=0o700)
    add=dest/'add-intent';add.mkdir(mode=0o700)
    commit_intent=dest/'commit-intent';commit_intent.mkdir(mode=0o700)
    manifest=[]
    try:
        for name,mode,oid in rows:
            blob=invoke([*git,'cat-file','blob',oid],src,env)
            if len(blob)!=sizes[oid]:raise ValueError("Git blob size changed")
            file=repo/name;file.parent.mkdir(parents=True,exist_ok=True)
            with file.open('xb') as f:f.write(blob)
            file.chmod(0o755 if mode=='100755' else 0o644)
            manifest.append({'path':name,'git_mode':mode,'git_blob':oid,'bytes':len(blob),'sha256':digest(blob)})
        invoke([cli,'fast-init-branches'],repo,env,capture=False)
        selection=[v for row in rows for v in ('--file',row[0])]
        invoke([cli,'add',repo,add,*selection],repo,env,capture=False)
        stamp=str(int(time.time()))
        invoke([cli,'commit',repo,commit_intent,'Dogfood','dogfood@example.invalid','Dogfood','dogfood@example.invalid',stamp,'0','+0000',f'Independent dogfood snapshot of Git {commit}'],repo,env,capture=False)
        invoke([cli,'fsck',repo],repo,env,capture=False)
        # All bytes independently read back from committed Pebble history, not
        # just the copied worktree or a success status.
        for row in manifest:
            data=invoke([cli,'show',repo,'HEAD','--',row['path']],repo,env)
            if len(data)!=row['bytes'] or digest(data)!=row['sha256']:
                raise ValueError(f"committed content mismatch: {row['path']!r}")
        (dest/'snapshot-manifest.json').write_text(json.dumps({'source_git_commit':commit,'subtrees':a.subtree,'files':manifest,
            'verified_committed_content':True,'total_bytes':total},indent=2,ensure_ascii=False)+'\n')
        print(f"PASS: {len(rows)} committed files, {total} bytes, independent Pebble copy: {repo}")
        print(f"Original Git repository untouched. Keep private intent directories in {dest}.")
    except BaseException:
        print(f"Incomplete sandbox retained at {dest}; original Git repository untouched. Do not treat as verified.",file=sys.stderr)
        raise

if __name__=='__main__':
    try:main()
    except (ValueError,OSError,RuntimeError) as error:
        print(f"ERROR: {error}",file=sys.stderr);sys.exit(1)
