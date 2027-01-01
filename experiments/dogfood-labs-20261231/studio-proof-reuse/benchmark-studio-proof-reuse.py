#!/usr/bin/env python3
"""Paired real seeded Studio query timings, exact output parity and read-only checks.
No Git comparator: exact same structured native audit semantics.
"""
import argparse,hashlib,json,pathlib,resource,shutil,statistics,subprocess,tempfile,time,os
P=pathlib.Path
p=argparse.ArgumentParser();p.add_argument('--base',type=P,required=True);p.add_argument('--candidate',type=P,required=True);p.add_argument('--seed',type=P,required=True);p.add_argument('--report',type=P,required=True);p.add_argument('--pairs',type=int,default=6);p.add_argument('--only',choices=['commit-meta','tree-first','tree-middle','review','full-fsck']);p.add_argument('--interposer',type=P);a=p.parse_args();a.report=a.report.resolve()
base=a.base.resolve()/'pebble-blood';candidate=a.candidate.resolve()/'pebble-blood';seed=a.seed.resolve()
def sha(data):return hashlib.sha256(data).hexdigest()
def snaps(root):return {x.relative_to(root).as_posix():sha(x.read_bytes()) for x in root.rglob('*') if x.is_file()}
def invoke(cli,args,repo,env=None):
 before=resource.getrusage(resource.RUSAGE_CHILDREN);t=time.monotonic_ns()
 r=subprocess.run(list(map(str,[cli,*args])),cwd=repo,env=env,capture_output=True,timeout=180)
 ms=(time.monotonic_ns()-t)/1e6;after=resource.getrusage(resource.RUSAGE_CHILDREN)
 assert r.returncode==0,(r.args,r.stderr)
 return r.stdout,{'wall_ms':ms,'cpu_ms':1000*(after.ru_utime-before.ru_utime+after.ru_stime-before.ru_stime),'out_bytes':len(r.stdout),'out_sha256':sha(r.stdout)}
initial=snaps(seed);m=json.loads((seed/'snapshot-manifest.json').read_text());assert len(m['files'])==400 and m['verified_committed_content']
with tempfile.TemporaryDirectory(prefix='studio-proof-reuse-') as td:
 root=P(td);repo=root/'repo';shutil.copytree(seed/'repo',repo)
 first=invoke(base,['head',repo],repo)[0].decode().strip().split('\t')[1]
 doc=next(x['path'] for x in m['files'] if x['path'].endswith('.md') and x['bytes']<16000)
 delete=next(x['path'] for x in m['files'] if x['path'].endswith('.md') and x['path']!=doc and x['bytes']<16000)
 new='studio-proof-reuse-new.bin';(repo/doc).write_bytes((repo/doc).read_bytes()+b'\nSelected real edit.\n');(repo/delete).unlink();(repo/new).write_bytes(b'\x00\xff')
 add=root/'add';add.mkdir(mode=0o700);commit=root/'commit';commit.mkdir(mode=0o700)
 invoke(base,['add',repo,add,'--file',doc,'--file',new,'--delete',delete],repo)
 invoke(base,['commit',repo,commit,'Fixture','fixture@example.invalid','Fixture','fixture@example.invalid','1800000001','0','+0000','actual Studio proof benchmark'],repo)
 second=invoke(base,['head',repo],repo)[0].decode().strip().split('\t')[1]
 before=snaps(repo)
 cases={'commit-meta':['commit-meta',repo,second],'tree-first':['tree-page',repo,second,'0','64'],'tree-middle':['tree-page',repo,second,'192','64'],'review':['review-page',repo,first,second,'0','64'],'full-fsck':['fsck',repo]}
 if a.only:cases={a.only:cases[a.only]}
 def execute(cli,args):
  out,stats=invoke(cli,args,repo)
  return out,stats
 expected={}
 # Uninstrumented baseline/candidate correctness before any timing runs.
 for name,args in cases.items():
  expected[name]=execute(base,args)[0]
  assert execute(candidate,args)[0]==expected[name],name
 assert snaps(repo)==before
 report={'source_git_commit':m['source_git_commit'],'files':400,'fixture_bytes':m['total_bytes'],'old':first,'new':second,'pairs':a.pairs,'cpu_affinity':sorted(os.sched_getaffinity(0)),'baseline_codec_sha256':sha((base.parent/'pv2-codec').read_bytes()),'candidate_codec_sha256':sha((candidate.parent/'pv2-codec').read_bytes()),'rows':[]}
 for name,args in cases.items():
  for i in range(a.pairs):
   for lane,cli in (('base',base),('candidate',candidate)) if i%2==0 else (('candidate',candidate),('base',base)):
    out,stats=execute(cli,args);assert out==expected[name]
    row={'case':name,'pair':i,'lane':lane,**stats};report['rows'].append(row);print(row,flush=True)
   assert snaps(repo)==before,('mutation',name,i)
   a.report.write_text(json.dumps(report,indent=2)+'\n')
 assert snaps(seed)==initial;report['verified_read_only']=True;report['verified_seed_unchanged']=True
 if a.interposer:
  diagnostic=[]
  for name in ('commit-meta','tree-first','review','full-fsck'):
   if name not in cases:continue
   for lane,cli in (('base',base),('candidate',candidate)):
    env={**os.environ,'LD_PRELOAD':str(a.interposer.resolve())};r=subprocess.run(list(map(str,[cli,*cases[name]])),cwd=repo,env=env,capture_output=True,timeout=180)
    assert r.returncode==0 and r.stdout==expected[name],(r.args,r.stderr)
    diagnostic.append({'case':name,'lane':lane,'stderr':r.stderr.decode(errors='replace')})
  assert snaps(repo)==before;report['untimed_diagnostics']=diagnostic
 a.report.write_text(json.dumps(report,indent=2)+'\n')
 print('PASS',len(report['rows']),'paired actual Studio query timings; exact stdout and repository bytes')
