import argparse,hashlib,json,os,pathlib,random,shutil,statistics,subprocess,time
p=argparse.ArgumentParser()
p.add_argument('--small',required=True,type=pathlib.Path)
p.add_argument('--large',required=True,type=pathlib.Path)
p.add_argument('--git',required=True)
p.add_argument('--pebble',required=True)
p.add_argument('--out',required=True,type=pathlib.Path)
p.add_argument('--approved-timing',action='store_true')
a=p.parse_args()
if not a.approved_timing:p.error('exclusive timing reservation required')
git=str(pathlib.Path(a.git).resolve());pebble=str(pathlib.Path(a.pebble).resolve());R=a.out;R.mkdir(exist_ok=False)
tools={'git-full':('git',[git,'fsck','--full']),'pebble-packed':('blood',[pebble,'fsck']),'pebble-loose':('go',[pebble,'fsck'])}
env=os.environ.copy();env.update(GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL='/dev/null')
def digest(root,files):
 h=hashlib.sha256()
 for f in sorted(files):
  if f.is_file():
   h.update(str(f.relative_to(root)).encode()+b'\0');h.update(hashlib.sha256(f.read_bytes()).digest())
 return h.hexdigest()
def all_digest(root):return digest(root,root.rglob('*'))
def content_digest(root):
 files=[root/'.pebbleignore',*(root/'assets').rglob('*'),*(root/'src').rglob('*')]
 files=[p for p in files if p.is_file()]
 assert len(files)==66
 return digest(root,files)
rows=[];prior=[]
# Fixture reports verify all histories independent of this benchmark. No
# fixture generation or content checks are included in measurement.
for name,base,count in [('native-1m',a.small,500),('native-16m',a.large,4295)]:
 old=json.load(open(base/'report.json'))
 assert old['verified'] is True
 prior.append({'workload':name,'report_sha256':hashlib.sha256((base/'report.json').read_bytes()).hexdigest(),'verified':True,'expected_pebble_packed_objects':count,'expected_pebble_loose_objects':437 if name=='native-16m' else count,'logical_revisions':5})
 for trial in range(1,4):
  srcs={tool:base/f'{kind}-{trial}'/'repo' for tool,(kind,_) in tools.items()}
  work=[content_digest(s) for s in srcs.values()]
  if len(set(work))!=1:raise RuntimeError('working bytes mismatch '+name)
  git_commits=subprocess.check_output([git,'rev-list','--count','HEAD'],cwd=srcs['git-full'],env=env,text=True).strip()
  assert git_commits=='5'
  order=list(tools);random.Random(20261230+trial+count).shuffle(order)
  for tool in order:
   kind,cmd=tools[tool];src=srcs[tool];dest=R/f'{name}-{tool}-{trial}'
   shutil.copytree(src,dest)
   before=all_digest(dest);assert before==all_digest(src)
   start=time.monotonic();run=subprocess.run(cmd,cwd=dest,env=env,capture_output=True,timeout=60);elapsed=time.monotonic()-start
   after=all_digest(dest)
   if before!=after or run.returncode:raise RuntimeError('read-only fsck failed or changed fixture: '+tool+' '+run.stderr.decode(errors='replace'))
   out=run.stdout.decode(errors='replace');err=run.stderr.decode(errors='replace')
   if tool!='git-full' and (out!=f'Verified {437 if name=="native-16m" and tool=="pebble-loose" else count} stored objects and all references\n' or err):raise RuntimeError('unexpected Pebble verification result '+out+err)
   row={'workload':name,'trial':trial,'tool':tool,'fixture':f'{kind}-{trial}/repo','elapsed_s':elapsed,'exit_code':run.returncode,'stdout':out,'stderr':err,'repo_digest_before':before,'repo_digest_after':after,'selected_worktree_digest':work[0],'git_commit_count':int(git_commits),'git_representation':'packed after gc' if name=='native-16m' else 'loose','pebble_representation':'raw packed, original ROCK policy' if tool=='pebble-packed' else ('loose, optimized large-file policy' if name=='native-16m' and tool=='pebble-loose' else ('loose, original ROCK policy' if tool=='pebble-loose' else None)),'fixture_prior_verified':True}
   rows.append(row);print(json.dumps(row),flush=True)
   (R/'report.json').write_text(json.dumps({'source_reports':prior,'samples':rows},indent=2)+'\n')
summary={}
for name in ['native-1m','native-16m']:
 summary[name]={}
 for tool in tools:
  v=[r['elapsed_s'] for r in rows if r['workload']==name and r['tool']==tool]
  summary[name][tool]={'samples_s':v,'median_s':statistics.median(v),'min_s':min(v),'max_s':max(v)}
report={'source_reports':prior,'samples':rows,'summaries':summary,'verified':True,'conditions':{'trials':3,'order':'randomized serialized interleaved tools per workload and paired trial','cache':'warm; no eviction or CPU pinning','timed_scope':'process startup and real full CLI fsck only; cloning, hash checks and logical history qualification excluded','git_version':subprocess.check_output([git,'--version'],text=True).strip(),'pebble_source':'23f47b5f6d09a8f87269a2e0e76fe79ccc5b32a0','pebble_binary_sha256':hashlib.sha256(pathlib.Path(pebble).read_bytes()).hexdigest(),'git_binary_sha256':hashlib.sha256(pathlib.Path(git).read_bytes()).hexdigest(),'semantic_scope':'Git full fsck validates Git object/connectivity integrity; Pebble fsck physical copies, typed object IDs, graph/ordered reconstructed manifests, refs and index; not identical coverage; neither operation verifies arbitrary dirty worktree bytes.'}}
(R/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(summary,indent=2),flush=True)
