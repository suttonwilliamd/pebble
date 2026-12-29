import pathlib,sys,tempfile,json,hashlib,os
from pathlib import Path
import argparse
p=argparse.ArgumentParser();p.add_argument('format_dir',type=Path);p.add_argument('base',type=Path);p.add_argument('whole',type=Path);p.add_argument('window',type=Path);p.add_argument('report',type=Path);a=p.parse_args()
sys.path.insert(0,str(a.format_dir.resolve()))
from check_packs import *
from check_graphs import init, snapshot, address, invoke
bins={k:getattr(a,k).resolve() for k in ('base','whole','window')}
def wire(payload):return b'PB2\0\1'+U64(len(payload))+payload
def frame(w):return write_record(w)
w2=wire(b'target-small-chunk')
rows=[]
def check(label,records,ok,mut=None,index=True):
 with tempfile.TemporaryDirectory(prefix='window-scan-') as t:
  r=Path(t)/'repo';init(r);body=MAGIC+U32(len(records))+b''.join(records)
  p=publish(r,body,records if index else None)
  if mut:
   with p.open('r+b') as f:f.seek(mut);x=f.read(1);f.seek(mut);f.write(bytes([x[0]^1]))
  before=snapshot(r);results={}
  for k,b in bins.items():
   s=invoke(b,'copy-object',r,address(w2));results[k]=(s.returncode,hashlib.sha256(s.stdout).hexdigest(),s.stderr.decode());assert (s.returncode==0 and s.stdout==w2 and not s.stderr) if ok else (s.returncode!=0 and not s.stdout),(label,k,s.stderr)
  assert len(set(results.values()))==1 and before==snapshot(r)
  rows.append({'name':label,'pack_bytes':p.stat().st_size,'results':results,'pass':True});print(label,flush=True)
# Force every split position (plus exact boundary and no split) in 50-byte record header.
for tail in (0,1,2,7,25,48,49,50,51):
 n=262144-tail-12-50-13
 for j in range(256):
  w1=wire(bytes([j])*n)
  if sha(w1)<sha(w2):break
 assert sha(w1)<sha(w2)
 records=[frame(w1),frame(w2)]
 check('header-tail-'+str(tail),records,True)
 if tail in (1,49):
  check('header-tail-no-index-'+str(tail),records,True,index=False)
  check('header-tail-corrupt-'+str(tail),records,False,mut=262144-tail+1)
# Large valid packs on either side of whole-pack threshold; both candidate strategies
# tested; record logical size constrained below 8MiB. Demand the small object.
for size in (6,7):
 wires=[wire(bytes([j])*(size<<20)) for j in range(5)]+[w2]
 records=[frame(w) for w in sorted(wires,key=sha)]
 check('large-'+str(size*5)+'MiB',records,True)
 check('large-'+str(size*5)+'MiB-corrupt',records,False,mut=1024*1024)
a.report.write_text(json.dumps(rows,indent=2)+'\n')
