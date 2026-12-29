#!/usr/bin/env python3
import argparse,hashlib,json,os,pathlib as P,struct,subprocess as S,tempfile
p=argparse.ArgumentParser();p.add_argument('--before',required=True,type=P.Path);p.add_argument('--after',required=True,type=P.Path);p.add_argument('--seed',type=P.Path,required=True);p.add_argument('--wrapper',type=P.Path,required=True);p.add_argument('--work',type=P.Path,required=True);p.add_argument('--report',type=P.Path,required=True);a=p.parse_args()
sha=lambda b:hashlib.sha256(b).digest()
seed=a.seed.read_bytes();xs={'assets/a.bin':seed,'assets/b.bin':bytes(v^0x5a for v in seed),'src/code.txt':b'x'*4096}
req=b'PBMEN1\0\0'+struct.pack('>I',len(xs))+b''.join(struct.pack('>I',len(k.encode()))+k.encode()+struct.pack('>Q',len(v))+v for k,v in sorted(xs.items()))
results={}
for lane,binary,marker in [('before',a.before,b'PBMF-FIXTURE-v1\0'),('after',a.after,b'PBMF-FIXTURE-v2\0')]:
 with tempfile.TemporaryDirectory(dir=a.work,prefix='profile-') as tmp:
  d=P.Path(tmp);repo=d/'repo';repo.mkdir(mode=0o700);(repo/'guard').touch();(repo/'EXPERIMENT').write_bytes(marker+sha(b'sync-count'))
  q=d/'req';q.write_bytes(req);out=d/'count.json';env=dict(os.environ,LD_PRELOAD=str(a.wrapper.resolve()),SYNC_COUNT_OUTPUT=str(out))
  r=S.run([binary.resolve(),'enroll',repo,q],env=env,capture_output=True,check=True,timeout=90);token=r.stdout.decode().split()[0]
  counts=json.loads(out.read_text());assert counts['failed']==0
  for k,v in sorted(xs.items()):
   assert S.check_output([binary.resolve(),'export-pinned',repo,token,k],timeout=90)==v
  assert S.check_output([binary.resolve(),'scrub',repo,token],timeout=90).decode().splitlines()==[f'{k} {sha(v).hex()}' for k,v in sorted(xs.items())]
  results[lane]={'counts':counts,'verified':True,'binary_sha256':sha(binary.read_bytes()).hex()}
a.report.write_text(json.dumps(results,indent=2)+'\n');print(json.dumps(results,indent=2))
