#!/usr/bin/env python3
"""Native working-tree import, strict link confinement, real stock Git parity."""
import argparse,hashlib,json,os,pathlib,random,shutil,stat,subprocess,tempfile
P=pathlib.Path;p=argparse.ArgumentParser()
for k in ('reader','native','go','git','export','report'):p.add_argument('--'+k,type=P,required=True)
a=p.parse_args();rows=[]
def call(*cmd,cwd=None,env=None,inp=None):return subprocess.run(list(map(str,cmd)),cwd=cwd,env={**os.environ,**(env or {})},input=inp,capture_output=True,timeout=120)
def must(q):assert q.returncode==0,(q.args,q.returncode,q.stderr[:1000]);return q.stdout
def tree(d):
 out={}
 for base,dirs,files in os.walk(d,followlinks=False):
  for n in dirs+files:
   f=P(base)/n;rel=f.relative_to(d).as_posix()
   if rel.split('/')[0] in ('.git','.pebble'):continue
   s=f.lstat();out[rel]=('link',os.readlink(f)) if f.is_symlink() else ('dir',) if f.is_dir() else ('regular',bool(s.st_mode&0o111),f.read_bytes())
 return out
def snapshot(d):
 return sorted((x.relative_to(d).as_posix(),x.lstat().st_ino,x.lstat().st_mode,x.lstat().st_mtime_ns,x.lstat().st_ctime_ns,os.readlink(x) if x.is_symlink() else hashlib.sha256(x.read_bytes()).hexdigest() if x.is_file() else None) for x in d.rglob('*'))
def record(name,**kw):rows.append(dict(case=name,verified=True,**kw));a.report.write_text(json.dumps(rows,indent=2)+'\n');print(name,flush=True)
with tempfile.TemporaryDirectory(prefix='native-git-worktree-import-') as temp:
 t=P(temp);source=t/'source';source.mkdir();env={'GIT_CONFIG_NOSYSTEM':'1','GIT_CONFIG_GLOBAL':'/dev/null','GIT_AUTHOR_NAME':'Test','GIT_AUTHOR_EMAIL':'a@example.invalid','GIT_COMMITTER_NAME':'Test','GIT_COMMITTER_EMAIL':'a@example.invalid','GIT_AUTHOR_DATE':'1700000000 +0000','GIT_COMMITTER_DATE':'1700000000 +0000'}
 def g(*args,cwd=source):return must(call(a.git,*args,cwd=cwd,env=env))
 g('init','-q','-b','main','--object-format=sha1');(source/'asset').write_bytes(random.Random(8).randbytes(50000));(source/'empty').write_bytes(b'');(source/'run').write_bytes(b'#!/bin/sh\n');(source/'run').chmod(0o755);(source/'nest').mkdir();(source/'nest'/'deeper').mkdir();(source/'nest'/'deeper'/'link').symlink_to('../../asset');(source/'nest'/'dirlink').symlink_to('deeper',target_is_directory=True);(source/'nest'/'café').write_bytes('unicode'.encode());(source/'rootlink').symlink_to('asset');g('add','.');g('commit','-qm','initial');expected=tree(source)
 (source/'asset').write_bytes(b'uncommitted change');(source/'untracked').write_bytes(b'not part of import');g('gc','--prune=now');held=snapshot(source);head=g('rev-parse','HEAD').strip()
 q=call(a.reader,'import-worktree',source/'.git',t,'published');assert b'working tree materialized' in must(q);pub=t/'published';assert tree(pub)==expected and snapshot(source)==held
 assert (pub/'.pebble'/'import-map').read_text().splitlines()[2]=='worktree\tmaterialized';assert b'Working tree clean' in must(call(a.native,'status',pub));go=must(call(a.go,'status',cwd=pub));assert b'clean' in go.lower(),go;must(call(a.native,'fsck',pub));must(call(a.go,'fsck',cwd=pub));record('exact-clean-working-tree',files=sum(v[0]!='dir' for v in expected.values()))
 back=t/'roundtrip';must(call(a.export,'export',pub,t,back.name));g('--git-dir',back,'fsck','--full','--strict','--no-reflogs');assert g('--git-dir',back,'rev-parse','HEAD').strip()==head;record('working-tree-exact-git-roundtrip')
 for name,target in [('absolute','/etc/passwd'),('escape','../outside'),('internal','./.pebble/HEAD'),('dangling','nonexistent'),('chain','rootlink'),('link-ancestor','nest/dirlink/link'),('nonportable','CON')]:
  clone=t/('src-'+name);shutil.copytree(source,clone,symlinks=True);g('reset','--hard','HEAD',cwd=clone);(clone/'untracked').unlink();(clone/'unsafe').symlink_to(target);g('add','unsafe',cwd=clone);g('commit','-qm','unsafe link',cwd=clone);before=snapshot(clone);q=call(a.reader,'import-worktree',clone/'.git',t,'bad-'+name);assert q.returncode!=0 and not q.stdout and not (t/('bad-'+name)).exists() and snapshot(clone)==before,(name,q.returncode,q.stdout,q.stderr);record('refuse-'+name,reason=q.stderr.decode().strip());# Metadata-only still retains original link bytes.
  must(call(a.reader,'import-metadata',clone/'.git',t,'metadata-'+name));must(call(a.native,'fsck',t/('metadata-'+name)))
 assert snapshot(source)==held
print(len(rows),'actual worktree cases passed')
