#!/usr/bin/env python3
"""Convenience front-end for a NEW guarded Pebble snapshot playground.
Explicit selection only; external retained intents; no implicit restore, delete,
migration, source Git modification or publication.
"""
import argparse,json,os,pathlib,re,subprocess,sys,time,uuid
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
def branch_name(s):
    # Intentionally restrict convenience wrapper to short portable names.
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,127}",s) or any(
        not part or part.startswith(".") or part.endswith((".",".lock")) or part in ("..",".")
        for part in s.split("/")
    ):raise ValueError("invalid short branch name")
    return "heads/"+s
def read_native(argv,repo):
    r=subprocess.run(list(map(str,argv)),cwd=repo,capture_output=True,check=False)
    if r.returncode:
        raise RuntimeError(f"native {argv[1]} refused ({r.returncode}): "+r.stderr.decode(errors="replace")[:1000])
    return r.stdout.decode("utf-8",errors="strict")
def checkout_plan(cli,repo,name):
    # Observational only. Native checkout must independently acquire gates and
    # revalidate actual worktree, refs, journal, aliases, and durability.
    target_ref=branch_name(name)
    initial=read_native([cli,"head",repo],repo)
    current_ref,current=initial.strip().split("\t")
    if current=="unborn":raise ValueError("checkout plan requires a committed HEAD")
    target=read_native([cli,"get-ref",repo,target_ref],repo).strip()
    status=read_native([cli,"status",repo],repo)
    changes=[]; start=0; expected=None
    while True:
        raw=read_native([cli,"review-page",repo,current,target,str(start),"64"],repo)
        fields={};rows=[]
        for line in raw.splitlines():
            cols=line.split("\t")
            if cols[0]=="change":
                if len(cols)!=11:raise ValueError("unrecognized native review row")
                path=bytes.fromhex(cols[1]).decode("utf-8",errors="strict")
                rows.append({"path":path,"kind":cols[2],"old":cols[3:7],"new":cols[7:11]})
            else:
                if len(cols)!=2 or cols[0] in fields:raise ValueError("unrecognized review header")
                fields[cols[0]]=cols[1]
        if fields.get("schema")!="pebble-review-page-v1" or fields.get("base")!=current or fields.get("target")!=target:
            raise ValueError("review revision mismatch")
        count=int(fields["count"]);total=int(fields["total"])
        if int(fields["start"])!=start or count!=len(rows) or count>64 or total>20000 or total<0:
            raise ValueError("review pagination mismatch")
        context=(fields["base-tree"],fields["target-tree"],total,fields["unchanged"])
        if expected is None:expected=context
        elif context!=expected:raise ValueError("review context changed")
        changes.extend(rows)
        if fields["next"]=="none":
            if len(changes)!=total:raise ValueError("incomplete review")
            break
        if int(fields["next"])!=start+count or count==0:raise ValueError("invalid review cursor")
        start+=count
    if read_native([cli,"head",repo],repo)!=initial or read_native([cli,"get-ref",repo,target_ref],repo).strip()!=target:
        raise ValueError("branch refs changed during preview")
    tracked_dirty=any(line[:2]!="??" and len(line)>2 and line[2]==" "
                      for line in status.splitlines()[1:] if line!="Working tree clean")
    blockers=[]
    if tracked_dirty:blockers.append("tracked or staged work is not clean")
    if len(changes)>32:blockers.append("above 32 changed files")
    combined=0
    for e in changes:
        path=e["path"];old,new=e["old"],e["new"]
        if e["kind"] in ("added","removed"):blockers.append(f"{path}: addition/deletion unsupported");continue
        if "/" in path or not re.fullmatch(r"[A-Za-z0-9._-]+",path) or path.startswith(".pebble-"):
            blockers.append(f"{path}: outside root regular replacement scope")
        if old[0] not in ("0","1") or new[0] not in ("0","1"):blockers.append(f"{path}: nonregular mode")
        a,b=int(old[2]),int(new[2]);combined+=a+b
        if max(a,b)>64*1024*1024:blockers.append(f"{path}: individual size above 64 MiB")
    if combined>128*1024*1024:blockers.append("combined original + target >128 MiB")
    if not changes and expected[0]!=expected[1]:blockers.append("different tree identity without reported changed paths")
    print(f"Read-only checkout preview: {current_ref} -> {target_ref}")
    print(f"{len(changes)} committed path changes; combined known old/new bytes {combined}")
    for e in changes:print(f"  {e['kind']:20} {e['path']}")
    if blockers:
        print("Outside current guarded checkout scope (or observed dirty):")
        for b in blockers:print("  - "+b)
    else:print("Fits the observed bounded scope; NOT authorization to write. Native checkout must revalidate independently.")
    print("No checkout attempted. Review is a point-in-time observation, not a transaction.")
    return 0

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--bundle',type=P,required=True);p.add_argument('--playground',type=P,required=True)
    sub=p.add_subparsers(dest='op',required=True)
    for op in ('status','diff','log','fsck','head','list-refs','history'):sub.add_parser(op)
    for op in ('branch-create','branch-switch','checkout-plan'):
        bp=sub.add_parser(op);bp.add_argument('branch')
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
    if a.op in ('status','diff','log','fsck','head','list-refs','history'):return invoke([cli,a.op,repo],repo)
    if a.op=='checkout-plan':return checkout_plan(cli,repo,a.branch)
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
        verbs={'add':'resume-add','commit':'resume-commit','branch-create':'branch-resume','branch-switch':'branch-switch-resume'}
        if kind not in verbs:raise ValueError('invalid saved operation')
        print(f"Resuming exact native {kind} intent {d.name}",flush=True)
        return invoke([cli,verbs[kind],repo,intent],repo)
    if a.op=='add':
        files=[valid_name(s) for s in a.files];deletes=[valid_name(s) for s in a.delete]
        if not files+deletes or len(set(files+deletes))!=len(files+deletes):raise ValueError('select unique explicit file paths or --delete paths')
        args=[v for x in files for v in ('--file',x)]+[v for x in deletes for v in ('--delete',x)]
    elif a.op in ('branch-create','branch-switch'):
        args=[branch_name(a.branch)]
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
