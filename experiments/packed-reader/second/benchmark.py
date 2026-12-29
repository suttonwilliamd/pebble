import argparse,hashlib,json,pathlib,random,shutil,subprocess,time
def arguments():
 p=argparse.ArgumentParser();p.add_argument('--small-fixtures',required=True,type=pathlib.Path);p.add_argument('--large-fixture',required=True,type=pathlib.Path);p.add_argument('--large-expected',required=True,type=pathlib.Path);p.add_argument('--large-revision',required=True);p.add_argument('--strict',required=True);p.add_argument('--session',required=True);p.add_argument('--out',required=True,type=pathlib.Path);p.add_argument('--approved-timing',action='store_true');return p,p.parse_args()
p,a=arguments()
if not a.approved_timing:p.error('exclusive timing reservation required')
R=a.out;R.mkdir(exist_ok=False)
bins={'strict-five-patch':str(pathlib.Path(a.strict).resolve()),'fsck-session':str(pathlib.Path(a.session).resolve())}
def digest_tree(root):
 h=hashlib.sha256()
 for p in sorted(root.rglob('*')):
  if p.is_file():
   h.update(str(p.relative_to(root)).encode()+b'\0')
   h.update(hashlib.sha256(p.read_bytes()).digest())
 return h.hexdigest()
rows=[]
def run(tool,trial,source,workload,limit):
 dest=R/f'{workload}-{tool}-{trial}'
 shutil.copytree(source,dest);before=digest_tree(dest)
 start=time.monotonic()
 try:
  p=subprocess.run([bins[tool],'fsck'],cwd=dest,capture_output=True,timeout=limit)
  status=p.returncode;out=p.stdout.decode(errors='replace');err=p.stderr.decode(errors='replace')
 except subprocess.TimeoutExpired as e:
  status='timeout';out=(e.stdout or b'').decode(errors='replace');err=(e.stderr or b'').decode(errors='replace')
 duration=time.monotonic()-start
 after=digest_tree(dest)
 if before!=after:raise RuntimeError('fsck mutated synthetic fixture')
 expected='Verified 500 stored objects and all references\n' if workload=='native-1m' else 'Verified 4253 stored objects and all references\n'
 if status==0 and (out!=expected or err):raise RuntimeError('unexpected verifier result '+out+err)
 if status not in (0,'timeout'):raise RuntimeError('unexpected error '+out+err)
 r={'tool':tool,'trial':trial,'fixture':f'blood-{trial}/repo' if workload=='native-1m' else 'large-native-committed/repo','workload':workload,'elapsed_s':duration,'status':status,'stdout':out,'stderr':err,'timeout_s':limit,'before':before,'after':after}
 rows.append(r);(R/'report.json').write_text(json.dumps(rows,indent=2)+'\n');print(json.dumps(r),flush=True)
 return dest,status
# Prioritize larger committed one-revision raw-packed fixture. A bounded
# timeout is a censored observation, not an exact baseline time.
large={}
for tool in ['fsck-session','strict-five-patch']:
 large[tool]=run(tool,1,a.large_fixture,'native-16m-one-revision',30)
# Three matched small-history pairs, alternate randomized initial order.
for trial in range(1,4):
 order=list(bins);random.Random(20261229+trial).shuffle(order)
 for tool in order:run(tool,trial,a.small_fixtures/f'blood-{trial}'/'repo','native-1m',90)
# Outside timers, check actual public show bytes against independent native
# staged source; working src/file000.py intentionally differs in committed fixture.
repo,status=large['fsck-session'];verify=[]
if status==0:
 for rel in ['assets/scene.bin','src/file000.py']:
  result=subprocess.run([bins['fsck-session'],'show',a.large_revision,'--',rel],cwd=repo,capture_output=True,timeout=90,check=True)
  expected=(a.large_expected/rel).read_bytes()
  if result.stdout!=expected:raise RuntimeError('public show mismatch '+rel)
  verify.append({'path':rel,'bytes':len(expected),'sha256':hashlib.sha256(expected).hexdigest(),'revision':a.large_revision,'exact':True})
(R/'large-show-verification.json').write_text(json.dumps(verify,indent=2)+'\n');print('large show verification',verify,flush=True)
