import tempfile,subprocess,pathlib
p=pathlib.Path(__file__).resolve().parent/'bootstrap-bundle/pebble-blood'
with tempfile.TemporaryDirectory(prefix='fast-bootstrap-public-') as d:
 d=pathlib.Path(d);repo=d/'repo';repo.mkdir();add=d/'add';add.mkdir();commit=d/'commit';commit.mkdir()
 def run(*args):
  q=subprocess.run([str(p),*map(str,args)],cwd=repo,capture_output=True,text=True);print(args,q.returncode,repr(q.stdout),repr(q.stderr),flush=True);assert q.returncode==0;return q.stdout
 run('fast-init');assert run('status',repo).splitlines()==['On branch main','?? .pebbleignore']
 (repo/'src').mkdir();(repo/'src'/'a').write_text('hello\n')
 assert run('status',repo).splitlines()==['On branch main','?? .pebbleignore','?? src/a']
 run('fast-add',repo,add,'--file','src/a','--file','.pebbleignore');assert run('status',repo).splitlines()==['On branch main','A  .pebbleignore','A  src/a']
 run('fast-commit',repo,commit,'William','william@example.invalid','William','william@example.invalid','1700000000','0','+0000','first commit')
 assert run('status',repo).splitlines()==['On branch main','Working tree clean']
 run('fsck',repo);run('fast-resume',repo,commit)
 print('PASS public fresh init -> untracked -> staged -> parentless commit -> clean status -> fsck -> resume')
