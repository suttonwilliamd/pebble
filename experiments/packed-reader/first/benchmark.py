import argparse,hashlib,json,os,pathlib,random,shutil,subprocess,time
parser=argparse.ArgumentParser()
parser.add_argument('--fixtures',required=True,type=pathlib.Path)
parser.add_argument('--out',required=True,type=pathlib.Path)
parser.add_argument('--original',required=True)
parser.add_argument('--strict',required=True)
parser.add_argument('--session',required=True)
parser.add_argument('--approved-timing',action='store_true')
args=parser.parse_args()
if not args.approved_timing:parser.error('reserve an exclusive measurement interval before timing')
R=args.out
R.mkdir(exist_ok=False)
base=args.fixtures
bins={'old':str(pathlib.Path(args.original).resolve()),'strict-five-patch':str(pathlib.Path(args.strict).resolve()),'session':str(pathlib.Path(args.session).resolve())}
def digest_tree(root):
 h=hashlib.sha256()
 for p in sorted(root.rglob('*')):
  if p.is_file():
   h.update(str(p.relative_to(root)).encode()+b'\0')
   h.update(hashlib.sha256(p.read_bytes()).digest())
 return h.hexdigest()
rows=[]
def run(tool,trial,root,limit=90):
 dest=R/f'{tool}-{trial}'
 shutil.copytree(root,dest)
 before=digest_tree(dest)
 start=time.monotonic()
 try:
  p=subprocess.run([bins[tool],'fsck'],cwd=dest,capture_output=True,timeout=limit)
  status=p.returncode;out=p.stdout.decode(errors='replace');err=p.stderr.decode(errors='replace')
 except subprocess.TimeoutExpired as e:
  status='timeout';out=(e.stdout or b'').decode(errors='replace');err=(e.stderr or b'').decode(errors='replace')
 duration=time.monotonic()-start
 after=digest_tree(dest)
 if before!=after:raise RuntimeError('fsck mutated synthetic fixture')
 r={'tool':tool,'trial':trial,'source':f'blood-{trial}/repo','elapsed_s':duration,'status':status,'stdout':out,'stderr':err,'timeout_s':limit,'before':before,'after':after}
 rows.append(r);(R/'report.json').write_text(json.dumps(rows,indent=2));print(json.dumps(r),flush=True)
 if status not in (0,'timeout'):raise RuntimeError('unexpected error')
for trial in range(1,4):
 tools=list(bins);random.Random(20261228+trial).shuffle(tools)
 for tool in tools:run(tool,trial,base/f'blood-{trial}'/'repo')
