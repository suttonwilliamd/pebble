#!/usr/bin/env python3
"""Separate libc fsync diagnostic only; not part of timed trials."""
import argparse,json,os,pathlib as P,subprocess as S,tempfile
import segment_oracle as so
p=argparse.ArgumentParser();p.add_argument('--before',type=P.Path,required=True);p.add_argument('--after',type=P.Path,required=True);p.add_argument('--seed',type=P.Path,required=True);p.add_argument('--wrapper',type=P.Path,required=True);p.add_argument('--work',type=P.Path,required=True);p.add_argument('--report',type=P.Path,required=True);a=p.parse_args()
seed=a.seed.read_bytes();initial={'assets/a.bin':seed,'assets/b.bin':bytes(v^0x5a for v in seed),'src/code.txt':b'x'*4096}
results={}
for name,binary,marker in [('before',a.before,b'PBMF-FIXTURE-v4\0'),('after',a.after,b'PBMF-FIXTURE-v5\0')]:
 with tempfile.TemporaryDirectory(dir=a.work,prefix='profile-') as tmp:
  root=P.Path(tmp);repo=root/'repo';repo.mkdir(mode=0o700);(repo/'guard').touch();id=so.sha(b'patch-sync');(repo/'EXPERIMENT').write_bytes(marker+id)
  def run(*args,env=None):return S.check_output([binary.resolve(),*map(str,args)],env=env,timeout=90)
  q=root/'request';q.write_bytes(so.enroll(initial));t=run('enroll',repo,q).decode().split()[0];states=[(t,initial)];xs=initial;counts=[]
  for i in range(1,6):
   off=(len(seed)//5*i+4096)%(len(seed)-4096);rows=[(p,off,bytes(v^0xa5 for v in xs[p][off:off+4096])) for p in ('assets/a.bin','assets/b.bin')]+[('src/code.txt',i,b'y')]
   q.write_bytes(so.patch(rows));out=root/f'count-{i}.json';env=dict(os.environ,LD_PRELOAD=str(a.wrapper.resolve()),SYNC_COUNT_OUTPUT=str(out))
   t=run('patch',repo,t,q,'',env=env).decode().split()[0]
   c=json.loads(out.read_text());assert c['failed']==0;counts.append(c)
   nx=dict(xs)
   for p,o,b in rows:nx[p]=xs[p][:o]+b+xs[p][o+len(b):]
   xs=nx;states.append((t,xs))
  for token,x in states:
   for p,b in x.items():assert run('export-pinned',repo,token,p)==b
   assert run('scrub',repo,token).decode().splitlines()==[f'{p} {so.sha(b).hex()}' for p,b in sorted(x.items())]
  results[name]={'verified':True,'each':counts,'totals':{k:sum(c[k] for c in counts) for k in counts[0]},'binary_sha256':so.sha(binary.read_bytes()).hex()}
a.report.write_text(json.dumps(results,indent=2)+'\n');print(json.dumps(results,indent=2))
