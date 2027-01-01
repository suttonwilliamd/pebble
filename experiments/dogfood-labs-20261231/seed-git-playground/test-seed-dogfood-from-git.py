#!/usr/bin/env python3
import hashlib,json,os,pathlib,subprocess,sys,tempfile
P=pathlib.Path
script=P(__file__).with_name('seed-dogfood-from-git.py').resolve()
bundle=P(sys.argv[1]).resolve()
def run(args,cwd,success=True):
    r=subprocess.run([str(x) for x in args],cwd=cwd,capture_output=True)
    assert (r.returncode==0)==success,(r.args,r.returncode,r.stdout[-2000:],r.stderr[-2000:])
    return r
def snapshot(root):
    return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file() and not p.is_symlink()}
def seed(src,output,*args,success=True):
    return run([sys.executable,script,'--bundle',bundle,'--git-repo',src,'--output',output,*args],src,success)
with tempfile.TemporaryDirectory(prefix='seed-git-test-') as d:
    root=P(d);src=root/'source';src.mkdir()
    run(['git','init','-q'],src)
    run(['git','config','user.name','Fixture'],src);run(['git','config','user.email','fixture@example.invalid'],src)
    contents={'README.md':b'original\n','dir/with space.bin':b'\x00\x80\xff','dir/long.txt':b'long bytes\n'*9000,'unicode-ü.txt':b'utf8\n','tool.sh':b'#!/bin/sh\nexit 0\n','.hidden':b'hidden'}
    for n,b in contents.items():
        f=src/n;f.parent.mkdir(exist_ok=True,parents=True);f.write_bytes(b)
    (src/'tool.sh').chmod(0o755)
    run(['git','add','.'],src);run(['git','commit','-qm','initial'],src)
    ref=run(['git','rev-parse','HEAD'],src).stdout.decode().strip()
    (src/'README.md').write_bytes(b'uncommitted modification\n');(src/'untracked.txt').write_bytes(b'untracked')
    before=snapshot(src)
    dest=root/'playground';r=seed(src,dest)
    assert 'PASS:' in r.stdout.decode();assert snapshot(src)==before
    m=json.loads((dest/'snapshot-manifest.json').read_text());assert m['source_git_commit']==ref and m['verified_committed_content']
    assert {x['path']:x['sha256'] for x in m['files']}=={n:hashlib.sha256(v).hexdigest() for n,v in contents.items()}
    assert all((dest/'repo'/n).read_bytes()==v for n,v in contents.items())
    assert (dest/'repo'/'tool.sh').stat().st_mode&0o111 and not (dest/'repo'/'untracked.txt').exists()
    print('PASS snapshot bytes, binary, spaces, Unicode, executable, hidden; dirty/untracked and Git source unchanged')
    before_out=snapshot(dest);seed(src,dest,success=False);assert snapshot(dest)==before_out and snapshot(src)==before
    seed(src,src/'inside',success=False);assert not (src/'inside').exists()
    (root/'link').symlink_to(dest,target_is_directory=True);seed(src,root/'link',success=False);assert snapshot(dest)==before_out
    seed(src,root/'badref','--ref','--help',success=False);assert not (root/'badref').exists()
    print('PASS refused existing destination, inside source, symlink destination, bad ref')
    # Symlink and case collision are explicitly outside supported scope.
    (src/'symlink').symlink_to('README.md');run(['git','add','symlink'],src);run(['git','commit','-qm','symlink'],src)
    before=snapshot(src);seed(src,root/'unsupported',success=False);assert not (root/'unsupported').exists() and snapshot(src)==before
    (src/'symlink').unlink();run(['git','add','-u','symlink'],src)
    (src/'Alias').write_text('1');(src/'alias').write_text('2');run(['git','add','Alias','alias'],src);run(['git','commit','-qm','collision'],src)
    before=snapshot(src);seed(src,root/'collision',success=False);assert not (root/'collision').exists() and snapshot(src)==before
    print('PASS preflight symlink and case-fold collision refusals without mutation')
    # Explicit past ref ignores unsupported entries in later commits.
    dest2=root/'previous';seed(src,dest2,'--ref',ref);assert json.loads((dest2/'snapshot-manifest.json').read_text())['source_git_commit']==ref
    assert snapshot(src)==before
    print('PASS pinning historical Git ref without history conversion')
    subset=root/'subset';seed(src,subset,'--ref',ref,'--subtree','dir')
    sub=json.loads((subset/'snapshot-manifest.json').read_text());assert sub['subtrees']==['dir'] and {x['path'] for x in sub['files']}=={'dir/with space.bin','dir/long.txt'}
    seed(src,root/'bad-subtree','--ref',ref,'--subtree','README.md',success=False);assert not (root/'bad-subtree').exists()
    assert snapshot(src)==before
    print('PASS exact literal subtree selection, root-relative paths, file-as-directory refusal')
