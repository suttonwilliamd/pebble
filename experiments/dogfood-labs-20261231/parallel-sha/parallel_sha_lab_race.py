"""CPU-only actual parallel vs serial SHA256, not an end-to-end Pe​​bble latency claim."""
import pathlib,subprocess,hashlib,json,platform,time
r=pathlib.Path(__file__).resolve().parent;out=r/'parallel-sha-lab-race.json';assert not out.exists()
rows=[]
for case,n in [('small',128),('medium',4096),('large',16384)]:
 agg=hashlib.sha256()
 for i in range(n):
  raw=(bytes(range(251))*18)[i%251:i%251+4096+i%31]
  assert len(raw)==4096+i%31
  agg.update(hashlib.sha256(raw).digest())
 for pair in range(8):
  for lane in (('serial','pool') if pair%2==0 else ('pool','serial')):
   start=time.perf_counter_ns();q=subprocess.run([str(r/'parallel-sha-lab-bin'),lane,case],capture_output=True,timeout=180);wall=time.perf_counter_ns()-start
   assert q.returncode==0,(q.returncode,q.stdout,q.stderr)
   got,size,nanos,digest=q.stdout.decode().strip().split('\t')
   assert (got,int(size),digest)==(lane,n,agg.hexdigest()),(got,size,digest,agg.hexdigest())
   row=dict(case=case,count=n,pair=pair,lane=lane,nanos=int(nanos),process_wall_ns=wall,digest=digest);rows.append(row);print(row,flush=True)
   out.write_text(json.dumps({'host':platform.platform(),'rows':rows,'scope':'Independent ordered per-chunk SHA256, elapsed includes pool creation/join; only CPU digest microbench, not real repo/Git speed.'},indent=2)+'\n')
print('PASS',len(rows),'matched exact CPU-only trials')
