import argparse,hashlib,json,pathlib,shutil,subprocess
p=argparse.ArgumentParser();p.add_argument('--fixtures',required=True,type=pathlib.Path);p.add_argument('--out',required=True,type=pathlib.Path);p.add_argument('--session',required=True);args=p.parse_args();args.out.mkdir(exist_ok=False)
bin=str(pathlib.Path(args.session).resolve())
def digest(root):
 h=hashlib.sha256()
 for path in sorted(root.rglob('*')):
  if path.is_file():h.update(str(path.relative_to(root)).encode()+b'\0');h.update(hashlib.sha256(path.read_bytes()).digest())
 return h.hexdigest()
rows=[]
for i in range(1,4):
 source=args.fixtures/f'blood-{i}'/'repo';dest=args.out/f'five-revision-native-16m-{i}'
 shutil.copytree(source,dest);before=digest(dest)
 run=subprocess.run([bin,'fsck'],cwd=dest,capture_output=True,timeout=30,check=True);after=digest(dest)
 if before!=after or run.stdout!=b'Verified 4295 stored objects and all references\n' or run.stderr:raise RuntimeError('verification mismatch')
 rows.append({'fixture':f'blood-{i}/repo','stdout':run.stdout.decode(),'stderr':run.stderr.decode(),'before':before,'after':after,'exact':True})
(args.out/'five-revision-native-16m-verification.json').write_text(json.dumps(rows,indent=2)+'\n')
