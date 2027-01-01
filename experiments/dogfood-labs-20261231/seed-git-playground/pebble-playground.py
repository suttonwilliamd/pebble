#!/usr/bin/env python3
"""Convenience front-end for a NEW guarded Pebble snapshot playground.
Explicit selection only; external retained intents; no implicit restore, delete,
migration, source Git modification or publication.
"""
import argparse,json,os,pathlib,subprocess,sys,time,uuid
P=pathlib.Path
def sync_dir(path):
    fd=os.open(path,os.O_DIRECTORY|os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)
def save(path,data):
    # New private files only; never modify the core native intent.
    f=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(f,'w') as out:
        json.dump(data,out,indent=2);out.write('\n');out.flush();os.fsync(out.fileno())
    sync_dir(path.parent)
def regular_dir(path):
    if path.is_symlink() or not path.is_dir():raise ValueError(f"not a regular directory: {path.name}")
    return path
def valid_name(s):
    if not s or '\\' in s or ':' in s or len(s.encode())>4096 or any(
        c in ('','.','..') or c.lower() in ('.git','.pebble') for c in s.split('/')
    ) or any(ord(c)<32 or 127<=ord(c)<=159 for c in s):
        raise ValueError(f"invalid repo-relative path: {s!r}")
    return s
def invoke(argv,repo):
    return subprocess.run(list(map(str,argv)),cwd=repo,check=False).returncode
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--bundle',type=P,required=True);p.add_argument('--playground',type=P,required=True)
    sub=p.add_subparsers(dest='op',required=True)
    for op in ('status','diff','log','fsck'):sub.add_parser(op)
    show=sub.add_parser('show');show.add_argument('revision');show.add_argument('path',nargs='?')
    add=sub.add_parser('add');add.add_argument('files',nargs='*');add.add_argument('--delete',action='append',default=[])
    commit=sub.add_parser('commit');commit.add_argument('message');commit.add_argument('--author',default='Dogfood');commit.add_argument('--email',default='dogfood@example.invalid')
    resume=sub.add_parser('resume');resume.add_argument('operation_id')
    a=p.parse_args()
    root=regular_dir(a.playground.absolute()).resolve(strict=True);repo=regular_dir(root/'repo');regular_dir(repo/'.pebble')
    # Origin witness identifies a seeded sandbox. It is not a live tree proof;
    # native Pebble remains solely responsible for repository correctness.
    manifest=root/'snapshot-manifest.json'
    if manifest.is_symlink() or not manifest.is_file() or not json.loads(manifest.read_text()).get('verified_committed_content'):
        raise ValueError('requires a verified seeded playground')
    cli=a.bundle.resolve(strict=True)/'pebble-blood'
    if not cli.is_file() or not os.access(cli,os.X_OK):raise ValueError('missing executable bundle')
    if a.op in ('status','diff','log','fsck'):return invoke([cli,a.op,repo],repo)
    if a.op=='show':
        if a.revision.startswith('-'):raise ValueError('invalid revision')
        return invoke([cli,'show',repo,a.revision,*(['--',valid_name(a.path)] if a.path else [])],repo)
    ops=root/'operations'
    try:ops.mkdir(mode=0o700);sync_dir(root)
    except FileExistsError:pass
    regular_dir(ops)
    if a.op=='resume':
        if not a.operation_id or not all(c in 'abcdefghijklmnopqrstuvwxyz0123456789-' for c in a.operation_id):raise ValueError('invalid operation ID')
        d=regular_dir(ops/a.operation_id);intent=regular_dir(d/'intent')
        req=d/'request.json'
        if req.is_symlink() or not req.is_file():raise ValueError('missing request metadata')
        kind=json.loads(req.read_text())['kind']
        if kind not in ('add','commit'):raise ValueError('invalid saved operation')
        print(f"Resuming exact native {kind} intent {d.name}",flush=True)
        return invoke([cli,'resume-'+kind,repo,intent],repo)
    if a.op=='add':
        files=[valid_name(s) for s in a.files];deletes=[valid_name(s) for s in a.delete]
        if not files+deletes or len(set(files+deletes))!=len(files+deletes):raise ValueError('select unique explicit file paths or --delete paths')
        args=[v for x in files for v in ('--file',x)]+[v for x in deletes for v in ('--delete',x)]
    else:
        if not a.message.strip() or not a.author.strip() or not a.email.strip():raise ValueError('commit needs message and identity')
        args=[a.author,a.email,a.author,a.email,str(int(time.time())),'0','+0000',a.message]
    # Unique operation directory: native intent itself starts empty and retained
    # on every exit. No implicit retry or attempt to modify/delete prior intent.
    d=ops/(a.op+'-'+uuid.uuid4().hex);d.mkdir(mode=0o700);sync_dir(ops)
    intent=d/'intent';intent.mkdir(mode=0o700);sync_dir(d)
    save(d/'request.json',{'kind':a.op,'selection_or_metadata':args})
    print(f"Operation {d.name}; keep for exact resume",flush=True)
    rc=invoke([cli,a.op,repo,intent,*args],repo)
    save(d/'return.json',{'returncode':rc})
    if rc:print(f"Operation did not acknowledge success. Inspect state; resume exact intent with resume {d.name}.",file=sys.stderr)
    return rc

if __name__=='__main__':
    try:sys.exit(main())
    except (ValueError,RuntimeError,OSError,KeyError,json.JSONDecodeError) as e:
        print(f"ERROR: {e}",file=sys.stderr);sys.exit(1)
