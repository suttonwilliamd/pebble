#!/usr/bin/env python3
import hashlib,json,pathlib,shutil,subprocess,sys,tempfile
P=pathlib.Path
base=P(__file__).resolve().parent
bundle=P(sys.argv[1]).resolve();guarded=bundle/'pebble-blood';seed=base/'seed-dogfood-from-git.py';wrap=base/'pebble-playground.py'
def run(args,cwd,success=True):
 r=subprocess.run(list(map(str,args)),cwd=cwd,capture_output=True)
 assert (r.returncode==0)==success,(r.args,r.returncode,r.stdout[-1200:],r.stderr[-1200:])
 return r.stdout
def sha(root):
 return {str(x.relative_to(root)):hashlib.sha256(x.read_bytes()).hexdigest() for x in root.rglob('*') if x.is_file() and not x.is_symlink()}
with tempfile.TemporaryDirectory(prefix='pebble-playground-test-') as tmp:
 root=P(tmp);src=root/'git';src.mkdir();run(['git','init','-q'],src);run(['git','config','user.name','Fixture'],src);run(['git','config','user.email','fixture@example.invalid'],src)
 for n,v in {'a':'old a','b':'unrelated b','delete-me':'old delete'}.items():(src/n).write_text(v)
 run(['git','add','.'],src);run(['git','commit','-qm','initial'],src)
 before=sha(src);dest=root/'playground'
 run([sys.executable,seed,'--bundle',bundle,'--git-repo',src,'--output',dest],src)
 repo=dest/'repo';cli=[sys.executable,wrap,'--bundle',bundle,'--playground',dest]
 (repo/'a').write_text('edited a');(repo/'b').write_text('unrelated dirty');(repo/'new space').write_bytes(b'\x00\xff');(repo/'delete-me').unlink()
 run([*cli,'status'],repo);run([*cli,'diff'],repo)
 run([*cli,'add','a','new space','--delete','delete-me'],repo)
 add=next((dest/'operations').glob('add-*'));assert (add/'request.json').is_file() and json.loads((add/'return.json').read_text())['returncode']==0
 run([*cli,'resume',add.name],repo)
 run([*cli,'commit','Explicit selected changes'],repo)
 commit=next((dest/'operations').glob('commit-*'));run([*cli,'resume',commit.name],repo)
 assert run([*cli,'show','HEAD','a'],repo)==b'edited a'
 assert run([*cli,'show','HEAD','new space'],repo)==b'\x00\xff'
 assert run([*cli,'show','HEAD','b'],repo)==b'unrelated b' and (repo/'b').read_text()=='unrelated dirty'
 run([*cli,'show','HEAD','delete-me'],repo,False)
 run([*cli,'fsck'],repo);run([*cli,'log'],repo);assert sha(src)==before
 print('PASS explicit stage/add/delete/commit, retained intents and reaffirmation, untouched unrelated dirty bytes and original Git')
 # Native fault at durable pack boundary then wrapper resumes exact saved intent.
 (repo/'a').write_text('after interrupted write')
 d=dest/'operations'/'add-faultfixture';d.mkdir(mode=0o700);i=d/'intent';i.mkdir(mode=0o700)
 (d/'request.json').write_text(json.dumps({'kind':'add','selection_or_metadata':['--file','a']}))
 run([guarded,'add',repo,i,'--file','a','--fail=after-pack'],repo,False)
 run([*cli,'resume',d.name],repo);run([*cli,'commit','Recovered add'],repo)
 assert run([*cli,'show','HEAD','a'],repo)==b'after interrupted write';run([*cli,'fsck'],repo)
 # Invalid target/selection refuse before writing any native modifications.
 before_repo=sha(repo);before_ops=sha(dest/'operations')
 run([*cli,'add','../outside'],repo,False);run([*cli,'add','a','a'],repo,False);run([*cli,'resume','../add-faultfixture'],repo,False)
 assert sha(repo)==before_repo and sha(dest/'operations')==before_ops and sha(src)==before
 print('PASS native injected interruption + exact resume, refusal of invalid/duplicate selection and unsafe operation ID')
