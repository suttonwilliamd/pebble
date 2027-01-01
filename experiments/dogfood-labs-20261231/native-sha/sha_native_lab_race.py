"""Read-only SHA256 compute microbenchmark, not a Git or Pebble operation result."""
import pathlib as P, subprocess, hashlib, statistics, json, platform
r=P.Path(__file__).resolve().parent;out=r/'sha-native-lab-race.json';assert not out.exists()
rows=[]
for name,size,repeats in [('small',4096,8192),('medium',1048576,128),('large',16777216,16)]:
 raw=(bytes(range(251))*((size+250)//251))[:size]
 expected=[hashlib.sha256(raw[:size-i]).digest() for i in range(31)]
 aggregate=bytearray(32)
 for i in range(repeats):
  for j,value in enumerate(expected[i%31]):aggregate[j]^=value^(i%251)
 for pair in range(8):
  for lane in (('builtin','native') if pair%2==0 else ('native','builtin')):
   q=subprocess.run([str(r/'sha-native-lab-bin'),lane,name],capture_output=True,timeout=120);assert q.returncode==0,(q.returncode,q.stdout,q.stderr)
   got,n,k,nanos,digest=q.stdout.decode().strip().split('\t');assert (got,int(n),int(k),digest)==(lane,size,repeats,aggregate.hex()),(got,n,k,digest,aggregate.hex())
   row=dict(case=name,size=size,repeats=repeats,pair=pair,lane=lane,nanos=int(nanos),digest=digest);rows.append(row);print(row,flush=True)
   out.write_text(json.dumps({'rows':rows,'host':platform.platform(),'openssl':subprocess.check_output(['openssl','version'],text=True).strip(),'scope':'Different digest implementations, same SHA256 of varying slice lengths, independent Python hashlib aggregate; isolated CPU-only timed loop. No filesystem/storage/CLI latency or Git win.'},indent=2)+'\n')
print('PASS',len(rows),'actual SHA256 compute trials')
