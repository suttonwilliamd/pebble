"""Phase diagnostic only; no latency claim based on probe overhead."""
from pathlib import Path
import json,sys,tempfile,subprocess
r=Path(__file__).resolve().parent;t=r.parent/'pebble-toolchain-dec30';sys.path.insert(0,str(t/'add-audit'));import fixture
seed=t/'add-audit/result-dec30-qualified/seed.bin'
with tempfile.TemporaryDirectory(prefix='pebble-first-add-phase-') as td:
 w=Path(td);repo=w/'repo';fixture.prepare_tree(repo,seed);env=fixture.environment(w/'home',w/'tmp')
 q=subprocess.run([r/'bootstrap-bundle/pebble-blood','fast-init'],cwd=repo,env=env,capture_output=True);assert q.returncode==0
 i=w/'intent';i.mkdir(mode=0o700);env['LD_PRELOAD']=str(r/'phase.so')
 q=subprocess.run([r/'fast-bootstrap-profile-add','fast-add',repo,i,*[v for f in fixture.select_initial() for v in ('--file',f)]],cwd=repo,env=env,capture_output=True)
 (r/'fast-bootstrap-first-add-phases.stderr').write_bytes(q.stderr);assert q.returncode==0,(q.stdout,q.stderr[-1000:])
 facts=[json.loads(line[10:]) for line in q.stderr.splitlines() if line.startswith(b'PBP_PHASE ')]
 assert len(facts)>=13
 for f in facts:print(f['label'],round(f['wall_ns']/1e6,3),'ms',f['all']['read_bytes'],'bytes read',flush=True)
 (r/'fast-bootstrap-first-add-phases.json').write_text(json.dumps({'rows':facts,'scope':'instrumented phase timing; no paired benchmark latency claim'},indent=2)+'\n')
