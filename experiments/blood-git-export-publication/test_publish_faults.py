#!/usr/bin/env python3
"""Independent synthetic destination/source races; actual libc failures."""
import argparse,hashlib,json,os,pathlib,select,shutil,subprocess,tempfile
from test_publish import snapshot,decode
P=pathlib.Path
p=argparse.ArgumentParser()
for x in ('planner','native','git','shim','report'):p.add_argument('--'+x,type=P,required=True)
a=p.parse_args();rows=[]
def call(b,*args,cwd=None,extra=None):
 return subprocess.run([str(b),*map(str,args)],cwd=cwd,env={**os.environ,**(extra or {})},capture_output=True,timeout=90)
def must(q):
 assert q.returncode==0,(q.args,q.returncode,q.stdout,q.stderr);return q.stdout
def record(n,**x):
 rows.append({'case':n,'verified':True,**x});a.report.write_text(json.dumps(rows,indent=2)+'\n')
with tempfile.TemporaryDirectory(prefix='pebble-export-faults-') as t:
 t=P(t);source=t/'source';source.mkdir();(source/'data').write_bytes(bytes(range(256))*400)
 must(call(a.native,'init',cwd=source));i=t/'i';i.mkdir();must(call(a.native,'add',source,i,'--file','data'));i=t/'c';i.mkdir();must(call(a.native,'commit',source,i,'Test','qa@example.invalid','Test','qa@example.invalid','1700000000','0','+0000','fixture'))
 raw=must(call(a.planner,'plan',source));plan=decode(raw);original=snapshot(source)
 def check_git(dest):
  assert must(call(a.git,'-C',dest,'fsck','--full','--strict','--no-reflogs')) is not None
  for oid,(kind,body) in plan['objects'].items():assert must(call(a.git,'-C',dest,'cat-file',kind,oid))==body
  assert must(call(a.git,'-C',dest,'symbolic-ref','HEAD')).strip().decode()==plan['head']
  out=must(call(a.git,'-C',dest,'for-each-ref','--format=%(refname) %(objectname)'))
  assert dict(x.decode().split() for x in out.splitlines())==plan['refs']
 for mode,want,visible in [('before-rename',1,False),('contender',1,True),('after-rename',3,True),('post-visible-sync',3,True),('file-sync',1,False)]:
  parent=t/mode;parent.mkdir();dest=parent/'export.git'
  q=call(a.planner,'export',source,parent,dest.name,extra={'LD_PRELOAD':str(a.shim),'PUB_FAULT':mode})
  assert q.returncode==want and not q.stdout and dest.exists()==visible and snapshot(source)==original,(mode,q.returncode,q.stdout,q.stderr)
  if mode=='contender':assert (dest/'foreign').read_bytes()==b'foreign\n' and list(dest.iterdir())==[dest/'foreign']
  elif visible:assert b'uncertain' in q.stderr;check_git(dest)
  else:assert len(list(parent.glob('.pebble-export-*')))==1
  record(mode,exit=want,visible=visible,verified_git=visible and mode!='contender')
 for mode,visible in [('kill-before',False),('kill-after',True)]:
  parent=t/mode;parent.mkdir();dest=parent/'export.git'
  q=call(a.planner,'export',source,parent,dest.name,extra={'LD_PRELOAD':str(a.shim),'PUB_FAULT':mode})
  assert q.returncode==-9 and not q.stdout and dest.exists()==visible and snapshot(source)==original,(mode,q.returncode,q.stdout,q.stderr)
  if visible:check_git(dest)
  else:assert len(list(parent.glob('.pebble-export-*')))==1
  record(mode,process_killed=True,visible=visible,verified_git=visible)
 for mode in ('source','stage'):
  parent=t/('race-'+mode);parent.mkdir();dest=parent/'export.git';r=source
  if mode=='source':r=t/'source-copy';shutil.copytree(source,r)
  proc=subprocess.Popen([str(a.planner),'export',str(r),str(parent),dest.name],env={**os.environ,'LD_PRELOAD':str(a.shim),'PUB_PAUSE':mode,'PUB_PARENT':str(parent)},stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
  try:
   assert select.select([proc.stderr],[],[],30)[0],(mode,proc.poll())
   assert proc.stderr.readline()==b'PUBLISH-PAUSED\n',(mode,proc.poll())
   draft=list(parent.glob('.pebble-export-*'));assert len(draft)==1
   if mode=='source':
    pack=next((r/'.pebble').glob('pack-*.pack'));b=bytearray(pack.read_bytes());b[len(b)//2]^=1;pack.write_bytes(b);changed=snapshot(r)
   else:(draft[0]/'foreign').write_bytes(b'foreign content');changed=snapshot(r)
   out,err=proc.communicate(b'x',timeout=90)
   assert proc.returncode!=0 and not out and not dest.exists() and snapshot(r)==changed,(mode,proc.returncode,out,err)
   if mode=='stage':assert (draft[0]/'foreign').read_bytes()==b'foreign content'
   record('race-'+mode,refused=True,external_change_preserved=True)
  finally:
   if proc.poll() is None:proc.kill();proc.communicate()
 assert snapshot(source)==original
print(len(rows),'actual publication fault cases passed')
