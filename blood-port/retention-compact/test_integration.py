#!/usr/bin/env python3
"""Native compact exchange/retire continuation, disposable repositories only."""
import argparse, fcntl, hashlib, os, pathlib, select, shutil, subprocess, tempfile
from verify_compact import sha,meta_snap,reconstruct
P=pathlib.Path(__file__).resolve().parent;ROOT=P.parent
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--go',type=pathlib.Path,required=True)
for flag,default in [('init',ROOT/'repo-foundation/pebble-repo'),('add',ROOT/'add-workflow/pebble-native-add'),('seal',ROOT/'retention-receipt/pebble-retentionreceipt'),('commit',ROOT/'commit-workflow/pebble-native-commit'),('compact',P/'pebble-retentioncompact')]:p.add_argument('--'+flag,type=pathlib.Path,default=default)
a=p.parse_args();GO,INIT,ADD,SEAL,COMMIT,COMPACT=[getattr(a,k).resolve(strict=True) for k in ('go','init','add','seal','commit','compact')]
def run(r,bin,*args,ok=True):
 q=subprocess.run([str(bin),*map(str,args)],cwd=r,capture_output=True,timeout=90)
 if ok:assert q.returncode==0,(q.returncode,args,q.stdout,q.stderr)
 return q
def replace_same(p):
 old=p.read_bytes();q=p.with_name(p.name+'.foreign');q.write_bytes(old);q.chmod(0o600);os.replace(q,p)
def is_full(i):return (i/'intent.bin').read_bytes().startswith(b'PBADD\0\0\1')
def swap_for(i,orig):return i/('intent-swap-'+sha(orig).hex())
count=0
def record(label,pred):
 global count
 assert pred,label
 count+=1;print('PASS',label,flush=True)
with tempfile.TemporaryDirectory(prefix='pebble-compact-test-') as temp:
 t=pathlib.Path(temp);home=t/'home';home.mkdir();os.environ.update(HOME=str(home),XDG_CONFIG_HOME=str(home),PEBBLE_AUTHOR='Fixture',PEBBLE_EMAIL='fixture@example.invalid')
 def fixture(name,sealed=True):
  r=t/name;r.mkdir();run(r,INIT,'init');(r/'a').write_bytes(b'alpha\0\xff');(r/'b').write_text('other')
  i=t/(name+'-intent');i.mkdir(mode=0o700);run(r,ADD,'add',r,i,'--file','a','--file','b')
  if sealed:run(r,SEAL,'seal',r,i)
  return r,i
 def compact(r,i,*args,ok=True,command='compact'):
  return run(r,COMPACT,command,r,i,'--retain-pins-no-gc',*args,ok=ok)
 def pause(r,i,label):
  proc=subprocess.Popen([str(COMPACT),'compact',str(r),str(i),'--retain-pins-no-gc','--pause='+label],cwd=r,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
  ready,_,_=select.select([proc.stdout],[],[],30);assert ready,(label,proc.poll())
  line=proc.stdout.readline();assert line==f'PAUSED {label}\n'.encode(),(label,line,proc.poll())
  return proc
 def unpause(proc):
  out,err=proc.communicate(b'x',timeout=30);return proc.returncode,out,err
 def before(i):p=i/'intent.bin';s=p.stat();return p.read_bytes(),(s.st_dev,s.st_ino)
 def exact(r,i,orig,source):return reconstruct(r,i,sha(orig),len(orig),source)==orig
 r,i=fixture('normal');orig,source=before(i);meta=meta_snap(r)
 (r/'a').write_text('later working edit')
 record('explicit opt-in required',run(r,COMPACT,'compact',r,i,ok=False).returncode==2 and is_full(i))
 record('resume refuses full source without changing it',compact(r,i,command='resume',ok=False).returncode!=0 and is_full(i))
 q=compact(r,i);record('actual compact retires exact payload, independent original reconstructed',b'compact_bytes=244' in q.stdout and not swap_for(i,orig).exists() and exact(r,i,orig,source) and meta_snap(r)==meta and (r/'a').read_text()=='later working edit')
 compact_before=((i/'intent.bin').stat().st_ino,(i/'intent.bin').read_bytes())
 record('old native add resume refuses distinct compact magic, no stage mutation',run(r,ADD,'resume',r,i,ok=False).returncode!=0 and meta_snap(r)==meta and compact_before==((i/'intent.bin').stat().st_ino,(i/'intent.bin').read_bytes()))
 q=compact(r,i,command='resume');q2=compact(r,i)
 record('exact compact resume/repeat no rewrite or recapture',b'reaffirmed=true' in q.stdout and b'reaffirmed=true' in q2.stdout and compact_before==((i/'intent.bin').stat().st_ino,(i/'intent.bin').read_bytes()) and meta_snap(r)==meta)
 record('original Go staged fsck accepts advisory pin',run(r,GO,'fsck').returncode==0)
 ci=t/'normal-commit';ci.mkdir();run(r,COMMIT,'commit',r,ci,'Fixture','fixture@example.invalid','Fixture','fixture@example.invalid','1798416000','0','+0000','compacted')
 record('actual native commit after compact, old Go fsck/history exact',run(r,GO,'fsck').returncode==0 and run(r,GO,'show','HEAD','--','a').stdout==b'alpha\0\xff')
 record('stale completed compact refuses resume after commit, no rollback',compact(r,i,command='resume',ok=False).returncode!=0 and compact_before==((i/'intent.bin').stat().st_ino,(i/'intent.bin').read_bytes()))
 r,i=fixture('unsealed',False);record('unsealed full intent retains payload, no retirement',compact(r,i,ok=False).returncode!=0 and is_full(i))
 r,i=fixture('public-dir');i.chmod(0o755);record('nonprivate directory refuses',compact(r,i,ok=False).returncode!=0 and is_full(i))
 r,i=fixture('hardlink');os.link(i/'intent.bin',t/'source-hardlink');record('hardlinked original refuses',compact(r,i,ok=False).returncode!=0 and is_full(i))
 r,i=fixture('symlink-dir');alias=t/'symlink-dir-alias';alias.symlink_to(i,target_is_directory=True);record('symlink external dir refuses',compact(r,alias,ok=False).returncode!=0 and is_full(i))
 r,i=fixture('wrong-repo');o,oi=fixture('other');record('wrong repo binding refuses',compact(o,i,ok=False).returncode!=0 and is_full(i))
 r,i=fixture('missing-receipt');(i/'completion.receipt').unlink();record('missing receipt refuses full retirement',compact(r,i,ok=False).returncode!=0 and is_full(i))
 r,i=fixture('corrupt-pin');pin=next((r/'.pebble').glob('retention-pin-*'));raw=pin.read_bytes();pin.write_bytes(raw[:-1]+bytes([raw[-1]^1]));record('corrupt pin refuses full retirement',compact(r,i,ok=False).returncode!=0 and is_full(i))
 r,i=fixture('corrupt-receipt');f=i/'completion.receipt';raw=f.read_bytes();f.write_bytes(raw[:-1]+bytes([raw[-1]^1]));record('corrupt receipt refuses full retirement',compact(r,i,ok=False).returncode!=0 and is_full(i))
 r,i=fixture('missing-root');pack=next((r/'.pebble').glob('*.pack'));pack.unlink();record('missing pinned physical objects refuse full retirement',compact(r,i,ok=False).returncode!=0 and is_full(i))
 r,i=fixture('missing-after');orig,source=before(i);compact(r,i);pack=next((r/'.pebble').glob('*.pack'));pack.unlink();record('missing physical objects after compaction fail closed, no invented reconstruction',compact(r,i,command='resume',ok=False).returncode!=0 and not is_full(i))
 r,i=fixture('copy-compact');orig,source=before(i);compact(r,i);copy=t/'copied-intent';shutil.copytree(i,copy);copy.chmod(0o700)
 record('copied compact to other external inode refuses',compact(r,copy,ok=False).returncode!=0 and exact(r,i,orig,source))
 for point in ['swap-write','swap-sync','swap-close','swap-before-publish','swap-visible','swap-durable','before-exchange','exchanged','exchange-durable','before-retire','retired-visible','retired-durable','ack']:
  r,i=fixture('fault-'+point);orig,source=before(i);meta=meta_snap(r);sw=swap_for(i,orig)
  q=compact(r,i,'--fail='+point,ok=False);assert q.returncode in (1,3),(point,q.stderr)
  observed=(is_full(i),sw.exists())
  expected=(True,False) if point in ('swap-write','swap-sync','swap-close','swap-before-publish') else (True,True) if point in ('swap-visible','swap-durable','before-exchange') else (False,True) if point in ('exchanged','exchange-durable','before-retire') else (False,False)
  assert observed==expected,(point,observed,expected,q.stderr)
  if observed[0]:assert (i/'intent.bin').read_bytes()==orig
  elif observed[1]:assert sw.read_bytes()==orig and (sw.stat().st_dev,sw.stat().st_ino)==source
  assert meta_snap(r)==meta
  compact(r,i);record('fault '+point+' exact continuation',exact(r,i,orig,source) and not sw.exists() and meta_snap(r)==meta)
 for point in ['swap-visible','exchanged','before-retire','retired-visible']:
  r,i=fixture('kill-'+point);orig,source=before(i);meta=meta_snap(r);proc=pause(r,i,point);proc.kill();proc.communicate(timeout=10)
  compact(r,i);record('process SIGKILL '+point+' exact continuation',exact(r,i,orig,source) and not swap_for(i,orig).exists() and meta_snap(r)==meta)
 r,i=fixture('resume-pending');orig,source=before(i);compact(r,i,'--fail=exchanged',ok=False);sw=swap_for(i,orig)
 q=compact(r,i,command='resume');record('resume verifies pending compact but does not retire full swap',b'pending_swap=true' in q.stdout and sw.read_bytes()==orig)
 compact(r,i);record('explicit compact resumes full swap retirement',not sw.exists() and exact(r,i,orig,source))
 r,i=fixture('foreign-swap');orig,source=before(i);sw=swap_for(i,orig);proc=pause(r,i,'swap-before-publish');sw.write_bytes(b'foreign');sw.chmod(0o600)
 rc,out,err=unpause(proc);record('foreign staged swap path never clobbered',rc!=0 and is_full(i) and sw.read_bytes()==b'foreign')
 r,i=fixture('foreign-original');orig,source=before(i);proc=pause(r,i,'before-exchange');replace_same(i/'intent.bin')
 rc,out,err=unpause(proc);record('same-byte new original inode before exchange refuses',rc!=0 and is_full(i) and compact(r,i,ok=False).returncode!=0 and swap_for(i,orig).exists())
 r,i=fixture('foreign-retire');orig,source=before(i);sw=swap_for(i,orig);proc=pause(r,i,'before-retire');replace_same(sw)
 rc,out,err=unpause(proc);record('same-byte foreign full swap inode never retired even after restart',rc!=0 and sw.read_bytes()==orig and compact(r,i,ok=False).returncode!=0 and sw.exists())
 r,i=fixture('foreign-pin');orig,source=before(i);proc=pause(r,i,'before-exchange');pin=next((r/'.pebble').glob('retention-pin-*'));replace_same(pin)
 rc,out,err=unpause(proc);record('same-byte pin inode substitution before exchange refuses',rc!=0 and is_full(i) and swap_for(i,orig).exists())
 r,i=fixture('foreign-receipt');orig,source=before(i);proc=pause(r,i,'before-retire');replace_same(i/'completion.receipt')
 rc,out,err=unpause(proc);record('same-byte receipt inode substitution before retirement refuses',rc!=0 and swap_for(i,orig).read_bytes()==orig)
 r,i=fixture('ref-changed');orig,source=before(i);proc=pause(r,i,'before-exchange');head=r/'.pebble/HEAD';head.write_bytes(b'ref: heads/foreign\n')
 rc,out,err=unpause(proc);record('external HEAD mutation refuses exchange, original full retained',rc!=0 and is_full(i) and head.read_bytes()==b'ref: heads/foreign\n')
 r,i=fixture('dir-changed');orig,source=before(i);proc=pause(r,i,'before-exchange');moved=i.with_name(i.name+'-moved');i.rename(moved);shutil.copytree(moved,i)
 rc,out,err=unpause(proc);record('external directory replacement refuses exchange in both locations',rc!=0 and is_full(i) and is_full(moved))
 r,i=fixture('pack-changed');orig,source=before(i);proc=pause(r,i,'before-retire');pack=next((r/'.pebble').glob('*.pack'));raw=pack.read_bytes();pack.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
 rc,out,err=unpause(proc);record('pack mutation after exchange refuses full retirement',rc!=0 and swap_for(i,orig).read_bytes()==orig)
 r,i=fixture('hardlink-swap');orig,source=before(i);proc=pause(r,i,'before-retire');sw=swap_for(i,orig);os.link(sw,t/'backup-hardlink')
 rc,out,err=unpause(proc);record('hardlink full swap refuses retirement, preserves original',rc!=0 and sw.read_bytes()==orig and compact(r,i,ok=False).returncode!=0)
 r,i=fixture('chmod-dir');orig,source=before(i);proc=pause(r,i,'before-retire');i.chmod(0o755)
 rc,out,err=unpause(proc);record('private owner-only directory requirement rechecked before retirement',rc!=0 and swap_for(i,orig).read_bytes()==orig)
 r,i=fixture('guard');orig,source=before(i);proc=pause(r,i,'writer-locked')
 held=[]
 for leaf in ('worktree.guard','write.guard'):
  with open(r/'.pebble'/leaf,'rb') as f:
   try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);held.append(False)
   except BlockingIOError:held.append(True)
 competing=t/'competing';competing.mkdir(mode=0o700)
 q=run(r,ADD,'add',r,competing,'--file','a',ok=False);rc,out,err=unpause(proc)
 record('existing locks serialize competing native add',all(held) and q.returncode!=0 and rc==0 and exact(r,i,orig,source))
 r,i=fixture('stale-older');orig,source=before(i);compact(r,i,'--fail=exchanged',ok=False);sw=swap_for(i,orig)
 new=t/'new-intent';new.mkdir(mode=0o700);(r/'a').write_text('new stage');run(r,ADD,'add',r,new,'--file','a');run(r,SEAL,'seal',r,new);neworig,newsource=before(new);compact(r,new)
 record('old outstanding pending compact cannot retire after superseding stage; new intent independently compacted',compact(r,i,ok=False).returncode!=0 and sw.read_bytes()==orig and exact(r,new,neworig,newsource))
print(f'{count}/{count} passed',flush=True)
