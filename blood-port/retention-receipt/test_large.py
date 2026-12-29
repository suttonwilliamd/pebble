#!/usr/bin/env python3
"""Bounded untimed synthetic 16 MiB native receipt + wire oracle."""
import argparse, pathlib, tempfile, subprocess, random, struct, hashlib
from verify_wire import onepin,pins,snap,reconstruct
P=pathlib.Path(__file__).resolve().parent;root=P.parent
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--init',type=pathlib.Path,default=root/'repo-foundation/pebble-repo')
p.add_argument('--add',type=pathlib.Path,default=root/'add-workflow/pebble-native-add')
p.add_argument('--seal',type=pathlib.Path,default=P/'pebble-retentionreceipt')
a=p.parse_args();INIT,ADD,SEAL=[getattr(a,k).resolve(strict=True) for k in ('init','add','seal')]
def sha(b):return hashlib.sha256(b).digest()
with tempfile.TemporaryDirectory(prefix='pebble-retention-large-') as tmp:
 t=pathlib.Path(tmp);r=t/'repo';r.mkdir();d=t/'intent';d.mkdir()
 def run(bin,*argv):
  q=subprocess.run([str(bin),*map(str,argv)],cwd=r,capture_output=True,timeout=180)
  assert q.returncode==0,(q.returncode,q.stderr)
  print(q.stdout.decode(),q.stderr.decode(),flush=True)
 run(INIT,'init')
 (r/'assets').mkdir();(r/'src').mkdir();(r/'assets/scene.bin').write_bytes(random.Random(20261228).randbytes(16<<20))
 (r/'.pebbleignore').write_bytes(b'# Git-compatible ignore patterns; loaded after .gitignore in this directory\n.pebble/\n.git/\n*.log\n')
 paths=['assets/scene.bin','.pebbleignore']
 for i in range(64):
  p=f'src/file{i:03}.py';paths.append(p);(r/p).write_text('# generated source-like fixture\n'+'\n'.join(f'def fn_{i}_{j}(): return {i*j}' for j in range(20))+'\n')
 flags=[a for p in paths for a in ('--file',p)]
 run(ADD,'add',r,d,*flags)
 orig=d/'intent.bin';before=(orig.stat().st_ino,sha(orig.read_bytes()))
 repo_before=snap(r);worktree_before={path:sha((r/path).read_bytes()) for path in paths}
 run(SEAL,'seal',r,d)
 assert before==(orig.stat().st_ino,sha(orig.read_bytes())) and repo_before==snap(r)
 assert worktree_before=={path:sha((r/path).read_bytes()) for path in paths}
 pin=onepin(r,orig);receipt=d/'completion.receipt';pbytes,rbytes,n=reconstruct(r,d)
 assert n==4252 and len(pins(r))==1 and pbytes==pin.stat().st_size and rbytes==receipt.stat().st_size
 print('LARGE_OBSERVED',{'original':orig.stat().st_size,'pin':pbytes,'receipt':rbytes,'retained_extra':pbytes+rbytes,'recipe_records':n},flush=True)
 before2=[(p.stat().st_ino,p.read_bytes()) for p in (pin,receipt)]
 run(SEAL,'seal',r,d)
 assert before2==[(p.stat().st_ino,p.read_bytes()) for p in (pin,receipt)] and before==(orig.stat().st_ino,sha(orig.read_bytes())) and repo_before==snap(r)
 assert worktree_before=={path:sha((r/path).read_bytes()) for path in paths}
 print('PASS large native seal + repeat; full original reconstructed independently, repo/worktree/intent unchanged except explicit new evidence')
