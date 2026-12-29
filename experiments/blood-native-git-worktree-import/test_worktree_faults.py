#!/usr/bin/env python3
"""Real publication faults, external races and clean native/Go verification."""
import argparse,hashlib,json,os,pathlib,select,shutil,subprocess,tempfile
P=pathlib.Path;p=argparse.ArgumentParser()
for k in ('reader','native','go','git','export','shim','report'):p.add_argument('--'+k,type=P,required=True)
a=p.parse_args();rows=[]
def call(*args,cwd=None,extra=None):return subprocess.run(list(map(str,args)),cwd=cwd,env={**os.environ,**(extra or {})},capture_output=True,timeout=120)
def must(q):assert q.returncode==0,(q.args,q.returncode,q.stderr);return q.stdout
def snap(d):return sorted((x.relative_to(d).as_posix(),x.lstat().st_ino,x.lstat().st_mtime_ns,hashlib.sha256(x.read_bytes()).hexdigest() if x.is_file() else None) for x in d.rglob('*'))
def record(name,**kw):rows.append(dict(case=name,verified=True,**kw));a.report.write_text(json.dumps(rows,indent=2)+'\n');print(name,flush=True)
with tempfile.TemporaryDirectory(prefix='worktree-publication-faults-') as t:
 t=P(t);source=t/'src';source.mkdir();env={'GIT_CONFIG_NOSYSTEM':'1','GIT_CONFIG_GLOBAL':'/dev/null','GIT_AUTHOR_NAME':'Test','GIT_AUTHOR_EMAIL':'test@example.invalid','GIT_COMMITTER_NAME':'Test','GIT_COMMITTER_EMAIL':'test@example.invalid','GIT_AUTHOR_DATE':'1700000000 +0000','GIT_COMMITTER_DATE':'1700000000 +0000'}
 def g(*args,cwd=source):return must(call(a.git,*args,cwd=cwd,extra=env))
 g('init','-q','-b','main','--object-format=sha1');(source/'data').write_bytes(bytes(range(256))*400);(source/'run').write_bytes(b'#!/bin/sh\n');(source/'run').chmod(0o755);(source/'link').symlink_to('data');g('add','.');g('commit','-qm','fixture');g('gc','--prune=now');gitdir=source/'.git';original=snap(gitdir);raw=must(call(a.reader,'plan-import',gitdir));git_head=g('rev-parse','HEAD').strip()
 def check(dest):
  assert (dest/'data').read_bytes()==(source/'data').read_bytes() and (dest/'run').stat().st_mode&0o111 and (dest/'link').is_symlink() and os.readlink(dest/'link')=='data'
  assert b'Working tree clean' in must(call(a.native,'status',dest));must(call(a.native,'fsck',dest));must(call(a.go,'fsck',cwd=dest));must(call(a.export,'export',dest,dest.parent,'back'));g('--git-dir',dest.parent/'back','fsck','--full','--strict','--no-reflogs');assert g('--git-dir',dest.parent/'back','rev-parse','HEAD').strip()==git_head
 for mode,want,visible in [('before-rename',1,False),('contender',1,True),('after-rename',3,True),('post-visible-sync',3,True),('file-sync',1,False),('kill-before',-9,False),('kill-after',-9,True)]:
  parent=t/mode;parent.mkdir();dest=parent/'imported';q=call(a.reader,'import-worktree',gitdir,parent,dest.name,extra={'LD_PRELOAD':str(a.shim),'PUB_FAULT':mode});assert q.returncode==want and not q.stdout and dest.exists()==visible and snap(gitdir)==original,(mode,q.returncode,q.stdout,q.stderr)
  if mode=='contender':assert list(dest.iterdir())==[dest/'foreign'] and (dest/'foreign').read_bytes()==b'foreign\n'
  elif visible:check(dest)
  else:assert len(list(parent.glob('.pebble-import-*')))==1
  record(mode,exit=want,visible=visible,valid_native=visible and mode!='contender')
 for mode in ('source','stage','link'):
  parent=t/('race-'+mode);parent.mkdir();dest=parent/'imported';r=gitdir
  if mode=='source':r=t/'source-copy';shutil.copytree(gitdir,r)
  proc=subprocess.Popen([str(a.reader),'import-worktree',str(r),str(parent),dest.name],env={**os.environ,'LD_PRELOAD':str(a.shim),'PUB_PAUSE':('stage' if mode=='link' else mode),'PUB_PARENT':str(parent)},stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
  try:
   assert select.select([proc.stderr],[],[],30)[0] and proc.stderr.readline()==b'PUBLISH-PAUSED\n',(mode,proc.poll())
   draft=list(parent.glob('.pebble-import-*'));assert len(draft)==1
   if mode=='source':
    pack=next((r/'objects'/'pack').glob('*.pack'));b=bytearray(pack.read_bytes());b[len(b)//2]^=1;pack.chmod(0o600);pack.write_bytes(b)
   elif mode=='stage':(draft[0]/'foreign').write_bytes(b'foreign content')
   else:(draft[0]/'link').unlink();(draft[0]/'link').symlink_to('../foreign')
   changed=snap(r);out,err=proc.communicate(b'x',timeout=90)
   assert proc.returncode!=0 and not out and not dest.exists() and snap(r)==changed,(mode,proc.returncode,out,err)
   if mode=='stage':assert (draft[0]/'foreign').read_bytes()==b'foreign content'
   if mode=='link':assert os.readlink(draft[0]/'link')=='../foreign'
   record('race-'+mode,refused=True,external_change_preserved=True)
  finally:
   if proc.poll() is None:proc.kill();proc.communicate()
 assert snap(gitdir)==original
print(len(rows),'actual worktree import publication fault cases passed')
