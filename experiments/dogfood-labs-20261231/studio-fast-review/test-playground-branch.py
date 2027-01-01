#!/usr/bin/env python3
"""Disposable branch convenience and read-only review scope tests."""
import hashlib,pathlib,subprocess,sys,tempfile
P=pathlib.Path;base=P(__file__).resolve().parent;bundle=P(sys.argv[1]).resolve()
def run(args,cwd,success=True):
 r=subprocess.run(list(map(str,args)),cwd=cwd,capture_output=True)
 assert (r.returncode==0)==success,(r.args,r.returncode,r.stdout[-1800:],r.stderr[-1800:])
 return r.stdout
def snap(root):
 return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file()}
with tempfile.TemporaryDirectory(prefix='pebble-playground-branch-') as td:
 root=P(td);src=root/'git';src.mkdir()
 run(['git','init','-q'],src);run(['git','config','user.name','Fixture'],src);run(['git','config','user.email','fixture@example.invalid'],src)
 (src/'a').write_text('old a');(src/'nested').mkdir();(src/'nested/b').write_text('old b')
 run(['git','add','.'],src);run(['git','commit','-qm','base'],src);original=snap(src);dest=root/'playground';repo=dest/'repo'
 run([sys.executable,base/'seed-dogfood-from-git.py','--bundle',bundle,'--git-repo',src,'--output',dest],src)
 wrap=[sys.executable,base/'pebble-playground-branch.py','--bundle',bundle,'--playground',dest]
 run([*wrap,'head'],repo);run([*wrap,'history'],repo)
 initial=run([*wrap,'head'],repo).decode().strip().split('\t')[0];original_name=initial.rsplit('/',1)[-1]
 run([*wrap,'branch-create','lab'],repo);op=next((dest/'operations').glob('branch-create-*'))
 run([*wrap,'resume',op.name],repo);assert b'heads/lab' in run([*wrap,'list-refs'],repo)
 before=snap(dest);plan=run([*wrap,'checkout-plan','lab'],repo)
 assert b'0 committed path changes' in plan and b'Fits the observed bounded scope' in plan and snap(dest)==before
 run([*wrap,'branch-switch','lab'],repo);op=next((dest/'operations').glob('branch-switch-*'));run([*wrap,'resume',op.name],repo)
 assert b'lab' in run([*wrap,'head'],repo)
 print('PASS branch create/same-tree switch, both exact reaffirmations; read-only same-tree preview')
 (repo/'a').write_text('new a');run([*wrap,'add','a'],repo);run([*wrap,'commit','root change'],repo)
 before=snap(dest);plan=run([*wrap,'checkout-plan',original_name],repo)
 assert b'1 committed path changes' in plan and b'Fits the observed bounded scope' in plan and snap(dest)==before
 # Explicit core checkout (not wrapper) is allowed for the clean root change.
 run([bundle/'pebble-blood','checkout',repo,original_name],repo)
 assert (repo/'a').read_text()=='old a' and (repo/'nested/b').read_text()=='old b'
 run([bundle/'pebble-blood','checkout',repo,'lab'],repo)
 assert (repo/'a').read_text()=='new a'
 run([*wrap,'fsck'],repo)
 print('PASS actual bounded root checkout round trip, native fsck')
 (repo/'nested/b').write_text('new b');run([*wrap,'add','nested/b'],repo);run([*wrap,'commit','nested change'],repo)
 before=snap(dest);plan=run([*wrap,'checkout-plan',original_name],repo)
 assert b'2 committed path changes' in plan and b'nested/b: outside root regular replacement scope' in plan and snap(dest)==before
 before_native=snap(repo);run([bundle/'pebble-blood','checkout',repo,original_name],repo,False)
 assert snap(repo)==before_native
 print('PASS actual clean divergent nested checkout refusal leaves all repo bytes unchanged')
 (repo/'extra').write_bytes(b'added');run([*wrap,'add','extra'],repo);run([*wrap,'commit','extra'],repo)
 (repo/'a').write_text('unrelated dirty')
 before=snap(dest);plan=run([*wrap,'checkout-plan',original_name],repo)
 assert b'3 committed path changes' in plan and b'addition/deletion unsupported' in plan and b'tracked or staged work is not clean' in plan and snap(dest)==before
 # Underlying native same-tree route still refuses divergent trees, without
 # updating HEAD or working bytes (wrapper may retain failed operation).
 before=snap(repo);run([*wrap,'branch-switch',original_name],repo,False);assert snap(repo)==before
 run([*wrap,'fsck'],repo);assert snap(src)==original
 print('PASS root replacement fits scope, nested/addition/dirty blockers, divergent switch refusal; previews and original Git unchanged')
