"""Diagnostic libc bytes and open counts, not wall-clock throughput."""
import pathlib as P,subprocess,tempfile,shutil,sys,json
r=P.Path(__file__).resolve().parent;t=r.parent/'pebble-toolchain-dec30';sys.path.insert(0,str(t/'add-audit'));import fixture
rows=[]
for case,rev,src in [('default16',5,'result-dec30-qualified'),('long1',20,'result-long1-reader-verified')]:
 for lane,bundle in [('base','integrated-bundle'),('inventory','integrated-inventory-extend-bundle'),('touch','integrated-touched-transition-bundle')]:
  for op in ('add','commit'):
   with tempfile.TemporaryDirectory(prefix='pebble-reader-transition-trace-') as d:
    w=P.Path(d);repo=w/'repo';source=t/'add-audit'/src
    shutil.copytree(source/'source' if op=='add' else r/f'probe-{case}'/'staged',repo)
    (repo/'.pebble/format').write_bytes(b'pebble-format 2\nrequires incremental-integrity-v1\nrequires staging-v1\n')
    if op=='add':fixture.change(repo,rev,(source/'seed.bin').stat().st_size)
    i=w/'intent';i.mkdir(mode=0o700);e=fixture.environment(w/'home',w/'temp');e['LD_PRELOAD']=str(r.parent/'pebble-range-profile-dec30/range.so')
    tail=['--file','assets/scene.bin','--file','src/file000.py'] if op=='add' else fixture.identity(rev,f'edit {rev}')
    p=subprocess.run([r/bundle/f'pebble-native-{op}',f'fast-{op}',repo,i,*tail],cwd=repo,env=e,capture_output=True)
    path=r/f'reader-transition-{case}-{lane}-{op}.stderr';path.write_bytes(p.stderr)
    assert p.returncode==0,(p.stdout,p.stderr[-1000:])
    data=[json.loads(x[7:]) for x in p.stderr.splitlines() if x.startswith(b'ATR_IO ')];packs=[x for x in data if x['name'].endswith('.pack')];total=[x for x in data if x['name']=='TOTAL'];assert packs and total
    row={'case':case,'lane':lane,'op':op,'pack':{k:sum(x[k] for x in packs) for k in ['read_bytes','pread','opens']},'total':{k:sum(x[k] for x in total) for k in ['read_bytes','write_bytes','pread','pwrite','fsync']}}
    rows.append(row);print(row,flush=True)
    (r/'reader-transition-trace.json').write_text(json.dumps({'rows':rows,'scope':'actual libc read/pread/write and open counts, not performance timing; synthetic disposable repos'},indent=2)+'\n')
