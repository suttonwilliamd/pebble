#!/usr/bin/env python3
"""A newer stage wins between two batches of an older large exact intent."""
import argparse,pathlib,random,select,subprocess,tempfile
P=pathlib.Path(__file__).resolve().parent
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--add',type=pathlib.Path,default=P/'pebble-multiadd')
parser.add_argument('--init',type=pathlib.Path,default=P.parent/'repo-foundation/pebble-repo')
a=parser.parse_args()
ADD,INIT=a.add.resolve(strict=True),a.init.resolve(strict=True)
def cmd(cwd,bin,*args):
 return subprocess.run([str(bin),*map(str,args)],cwd=cwd,capture_output=True,timeout=600)
with tempfile.TemporaryDirectory(prefix='pebble-multi-race-') as temp:
 t=pathlib.Path(temp);r=t/'repo';r.mkdir();assert cmd(r,INIT,'init').returncode==0
 i=t/'old-intent';i.mkdir();n=t/'new-intent';n.mkdir()
 (r/'asset').write_bytes(random.Random(20261228).randbytes(16<<20))
 paths=['asset']
 for j in range(64):
  p=f'f{j:03}';(r/p).write_text(f'fixture {j}\n');paths.append(p)
 flags=[x for p in paths for x in ('--file',p)]
 old=subprocess.Popen([str(ADD),'add',str(r),str(i),*flags,'--pause=between-packs'],cwd=r,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 ready,_,_=select.select([old.stdout],[],[],600);assert ready
 assert old.stdout.readline()==b'PAUSED between-packs\n'
 (r/'competing').write_bytes(b'new stage')
 out=cmd(r,ADD,'add',r,n,'--file','competing');assert out.returncode==0,out.stderr
 index=r/'.pebble/index';before=index.read_bytes()
 out,err=old.communicate(b'x',timeout=600)
 assert old.returncode!=0 and b'stale-stage-between-packs' in err,(old.returncode,err)
 assert index.read_bytes()==before
 again=cmd(r,ADD,'resume',r,i);assert again.returncode!=0 and index.read_bytes()==before
 print('PASS concurrent native stage between batches wins; old intent refuses and preserves index')
