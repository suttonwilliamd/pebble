"""Diagnostic libc imported I/O during actual first ADD; not measured latency."""
from pathlib import Path
import json,sys,tempfile,subprocess
r=Path(__file__).resolve().parent;t=r.parent/'pebble-toolchain-dec30';sys.path.insert(0,str(t/'add-audit'));import fixture
seed=t/'add-audit/result-dec30-qualified/seed.bin'
rows=[]
for lane in ('strict','fast'):
 with tempfile.TemporaryDirectory(prefix='pebble-first-add-trace-') as td:
  w=Path(td);repo=w/'repo';fixture.prepare_tree(repo,seed);env=fixture.environment(w/'home',w/'tmp');cli=r/('verify-actual-full-bundle' if lane=='strict' else 'bootstrap-bundle')/'pebble-blood'
  q=subprocess.run([cli,'init' if lane=='strict' else 'fast-init'],cwd=repo,env=env,capture_output=True);assert q.returncode==0
  i=w/'intent';i.mkdir(mode=0o700);env['LD_PRELOAD']=str(r.parent/'pebble-range-profile-dec30/range.so')
  q=subprocess.run([cli,'add' if lane=='strict' else 'fast-add',repo,i,*[v for f in fixture.select_initial() for v in ('--file',f)]],cwd=repo,env=env,capture_output=True)
  (r/f'fast-bootstrap-{lane}-first-add-trace.stderr').write_bytes(q.stderr);assert q.returncode==0,(q.stdout,q.stderr[-1000:])
  facts=[json.loads(line[7:]) for line in q.stderr.splitlines() if line.startswith(b'ATR_IO ')]
  asset=[x for x in facts if x['name'].endswith('/scene.bin') or x['name']=='scene.bin'];pack=[x for x in facts if x['name'].endswith('.pack')];total=[x for x in facts if x['name']=='TOTAL']
  assert asset and total
  d={'lane':lane,'asset_read_bytes':sum(x['read_bytes'] for x in asset),'pack_read_bytes':sum(x['read_bytes'] for x in pack),'total':{k:sum(x[k] for x in total) for k in ['read_bytes','write_bytes','pread','pwrite','fsync']}}
  rows.append(d);print(d,flush=True)
(r/'fast-bootstrap-first-add-trace.json').write_text(json.dumps({'rows':rows,'scope':'actual successful libc read/pread/write/pwrite return bytes, not timed; synthetic first ADD'},indent=2)+'\n')
