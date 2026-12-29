#!/usr/bin/env python3
"""Actual guarded checkpoint race preservation and above-cap full fallback."""
import argparse,hashlib,json,os,pathlib,random,selectors,shutil,subprocess,tempfile
P=pathlib.Path
p=argparse.ArgumentParser();p.add_argument('--base',type=P,required=True);p.add_argument('--candidate',type=P,required=True);p.add_argument('--go',type=P,required=True);p.add_argument('--report',type=P,required=True);a=p.parse_args();rows=[]
def run(b,*args,cwd=None):
 q=subprocess.run([str(b),*map(str,args)],cwd=cwd,capture_output=True,timeout=180);assert q.returncode==0,(q.args,q.returncode,q.stderr);return q.stdout
def sha(p):return hashlib.file_digest(open(p,'rb'),'sha256').hexdigest()
def snapshot(r):
 return {p.relative_to(r/'.pebble').as_posix():sha(p) for p in (r/'.pebble').rglob('*') if p.is_file() and not p.is_symlink() and not p.name.endswith('.guard') and not p.relative_to(r/'.pebble').as_posix().startswith('worktree-')}
def record(name,**kw):
 rows.append({'case':name,'verified':True,**kw});a.report.write_text(json.dumps(rows,indent=2)+'\n')
with tempfile.TemporaryDirectory(prefix='pebble-restore-exact-pins-') as t:
 d=P(t);r=d/'template';r.mkdir();(r/'outer').mkdir();f=r/'outer/file';f.write_bytes(b'clean target');run(a.base,'init',cwd=r)
 add=d/'add';add.mkdir();run(a.base,'add',r,add,'--file','outer/file');commit=d/'commit';commit.mkdir();run(a.base,'commit',r,commit,'Test','qa@example.invalid','Test','qa@example.invalid','1700000000','0','+0000','base')
 f.write_bytes(b'dirty input')
 def branch(q):return next((q/'.pebble/refs').glob('*.ref'))
 def pack(q):return next((q/'.pebble').glob('pack-*.pack'))
 def mutate_file(p):
  old=p.read_bytes();x=bytearray(old);x[len(x)//2]^=1;p.write_bytes(x);return lambda:p.write_bytes(old)
 def replace_branch(q):
  p=branch(q);t=p.with_name('same-byte-temp');t.write_bytes(p.read_bytes());os.replace(t,p);return lambda:None
 def add_ref(q):
  name=b'heads/secondary';p=q/'.pebble/refs'/(hashlib.sha256(name).hexdigest()+'.ref');p.write_bytes(len(name).to_bytes(4,'big')+name+branch(q).read_bytes()[-33:]);return lambda:p.unlink()
 def add_loose(q):
  p=q/'.pebble/objects/foreign';p.write_bytes(b'outside change');return lambda:p.unlink()
 cases=[('journal-publish','pack-index',lambda q:mutate_file(next((q/'.pebble').glob('pack-*.idx'))),1,b'dirty input',False),
 ('retain','new-valid-ref',add_ref,3,b'dirty input',True),
 ('install','branch-same-bytes-replaced',replace_branch,3,None,True),
 ('head','pack-catalog',lambda q:mutate_file(q/'.pebble/pack-catalog'),3,b'clean target',True),
 ('complete','loose-new-file',add_loose,3,b'clean target',True),
 ('install','raw-pack-corrupt',lambda q:mutate_file(pack(q)),3,None,True)]
 for seam,name,mut,exit_code,live,journal in cases:
  q=d/(seam+'-'+name);shutil.copytree(r,q)
  process=subprocess.Popen([a.candidate.parent/'pebble-nestedrestore','restore',q,'HEAD','outer/file',f'--pause={seam}'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
  try:
   with selectors.DefaultSelector() as sel:sel.register(process.stdout,selectors.EVENT_READ);assert sel.select(timeout=30),(name,process.poll())
   assert process.stdout.readline()==f'PAUSED {seam}\n'.encode()
   undo=mut(q);changed=snapshot(q)
   out,err=process.communicate(b'x',timeout=30);assert process.returncode==exit_code,(name,process.returncode,out,err)
   assert snapshot(q)==changed and (q/'.pebble/worktree-journal').exists()==journal
   f=q/'outer/file';assert (f.read_bytes() if f.exists() else None)==live
   undo()
   if journal:run(a.candidate,'recover-nested',q);assert f.read_bytes()==b'clean target';run(a.go,'fsck',cwd=q)
   else:assert f.read_bytes()==b'dirty input'
   record(seam+'-'+name,exit=exit_code,known_live=live.decode() if live else None,recovered=journal)
  finally:
   if process.poll() is None:process.kill();process.communicate()
 # Actual >32MiB packed snapshot must use strict fallback without refusal.
 q=d/'above-cap';q.mkdir();(q/'outer').mkdir();f=q/'outer/file';f.write_bytes(random.Random(20261229).randbytes(33<<20));wanted=sha(f)
 run(a.base,'init',cwd=q);i=d/'big-add';i.mkdir();run(a.base,'add',q,i,'--file','outer/file');i=d/'big-commit';i.mkdir();run(a.base,'commit',q,i,'Test','qa@example.invalid','Test','qa@example.invalid','1700000000','0','+0000','large')
 packed=sum(p.stat().st_size for p in (q/'.pebble').glob('pack-*'));assert packed>33554432
 with f.open('r+b') as o:o.seek(0);o.write(b'dirty')
 run(a.candidate,'restore',q,'HEAD','outer/file');assert sha(f)==wanted;run(a.go,'fsck',cwd=q);record('above-cap-fallback',packed_bytes=packed,target_sha256=wanted)
print(len(rows),'passed')
