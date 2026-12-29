#!/usr/bin/env python3
"""Exact completion receipt/pin native qualification; synthetic disposable only."""
import argparse, fcntl, hashlib, os, pathlib, select, shutil, stat, struct, subprocess, tempfile
P=pathlib.Path(__file__).resolve().parent;ROOT=P.parent
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--go',type=pathlib.Path,required=True)
p.add_argument('--init',type=pathlib.Path,default=ROOT/'repo-foundation/pebble-repo')
p.add_argument('--add',type=pathlib.Path,default=ROOT/'add-workflow/pebble-native-add')
p.add_argument('--commit',type=pathlib.Path,default=ROOT/'commit-workflow/pebble-native-commit')
p.add_argument('--seal',type=pathlib.Path,default=P/'pebble-retentionreceipt')
a=p.parse_args();GO,INIT,ADD,COMMIT,SEAL=[getattr(a,k).resolve(strict=True) for k in ('go','init','add','commit','seal')]
sha=lambda b:hashlib.sha256(b).digest()
NEUTRAL=b'pebble-index 1\nempty\n'
def run(repo,bin,*args,ok=True):
 r=subprocess.run([str(bin),*map(str,args)],cwd=repo,capture_output=True,timeout=90)
 if ok:assert r.returncode==0,(args,r.returncode,r.stdout,r.stderr)
 return r
from verify_wire import onepin,pins,snap,reconstruct
def rebind(path,data):
 tmp=path.with_name(path.name+'.foreign');tmp.write_bytes(data);tmp.chmod(0o600);os.replace(tmp,path)
count=0
def record(label,ok):
 global count
 assert ok,label
 count+=1;print('PASS',label,flush=True)
with tempfile.TemporaryDirectory(prefix='pebble-receipt-test-') as temp:
 t=pathlib.Path(temp);home=t/'home';home.mkdir();os.environ.update(HOME=str(home),XDG_CONFIG_HOME=str(home),PEBBLE_AUTHOR='Fixture',PEBBLE_EMAIL='fixture@example.invalid')
 def fixture(name,stage=True,fail=None):
  r=t/name;r.mkdir();run(r,INIT,'init');(r/'a').write_bytes(b'alpha\0\xff');(r/'b').write_text('other')
  i=t/(name+'-intent');i.mkdir()
  if stage:
   cmd=['add',r,i,'--file','a','--file','b']
   if fail:cmd.append('--fail='+fail)
   q=run(r,ADD,*cmd,ok=not fail)
   if fail:assert q.returncode!=0
  return r,i
 def seal(r,i,*args,ok=True):return run(r,SEAL,'seal',r,i,*args,ok=ok)
 def pause(r,i,label):
  proc=subprocess.Popen([str(SEAL),'seal',str(r),str(i),'--pause='+label],cwd=r,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
  ready,_,_=select.select([proc.stdout],[],[],30);assert ready,(label,proc.poll())
  line=proc.stdout.readline();assert line==f'PAUSED {label}\n'.encode(),(label,line,proc.poll())
  return proc
 def unpause(proc):
  out,err=proc.communicate(b'x',timeout=30);return proc.returncode,out,err
 r,i=fixture('normal');orig=(i/'intent.bin').read_bytes();before=snap(r)
 (r/'a').write_text('later worktree edit')
 q=seal(r,i);pin=onepin(r,i/'intent.bin');receipt=i/'completion.receipt';stats=reconstruct(r,i)
 record('actual native seal full independent recipe reconstructs exact original bundle',len(pins(r))==1 and b'reaffirmed=false' in q.stdout and (i/'intent.bin').read_bytes()==orig and snap(r)==before and (r/'a').read_text()=='later worktree edit')
 record('private immutable files mode 0600 and single link',all(stat.S_IMODE(x.stat().st_mode)==0o600 and x.stat().st_nlink==1 for x in (pin,receipt)))
 pair=[(x.stat().st_ino,x.read_bytes()) for x in (pin,receipt)]
 q=seal(r,i);record('exact repeat reaffirms without rewrite, no unstaged recapture',b'reaffirmed=true' in q.stdout and pair==[(x.stat().st_ino,x.read_bytes()) for x in (pin,receipt)] and snap(r)==before)
 record('old Go staged fsck remains compatible with pin metadata',run(r,GO,'fsck').returncode==0)
 record('existing native add resume still accepts full original bundle',run(r,ADD,'resume',r,i).returncode==0 and (i/'intent.bin').read_bytes()==orig)
 ci=t/'commit-intent';ci.mkdir();run(r,COMMIT,'commit',r,ci,'Fixture','fixture@example.invalid','Fixture','fixture@example.invalid','1798416000','0','+0000','sealed')
 record('subsequent native commit preserves original immutable evidence, old Go fsck and show work',run(r,GO,'fsck').returncode==0 and run(r,GO,'show','HEAD','--','a').stdout==b'alpha\0\xff' and pair==[(x.stat().st_ino,x.read_bytes()) for x in (pin,receipt)])
 record('stale sealed intent refuses re-seal without mutation',seal(r,i,ok=False).returncode!=0 and pair==[(x.stat().st_ino,x.read_bytes()) for x in (pin,receipt)])
 r,i=fixture('pending',fail='after-bundle');record('prior pending intent not completion evidence',seal(r,i,ok=False).returncode!=0 and not pins(r) and not (i/'completion.receipt').exists())
 r,i=fixture('missing-pin');seal(r,i);pp=onepin(r,i/'intent.bin');pp.unlink();record('receipt without pin fail closed, no recreation',seal(r,i,ok=False).returncode!=0 and not pp.exists() and (i/'completion.receipt').exists())
 r,i=fixture('bad-receipt');(i/'completion.receipt').write_bytes(b'foreign');(i/'completion.receipt').chmod(0o600)
 record('conflict receipt no pin created, foreign bytes preserved',seal(r,i,ok=False).returncode!=0 and not pins(r) and (i/'completion.receipt').read_bytes()==b'foreign')
 r,i=fixture('bad-pin');pp=onepin(r,i/'intent.bin');pp.write_bytes(b'foreign');pp.chmod(0o600)
 record('conflict pin no receipt, foreign bytes preserved',seal(r,i,ok=False).returncode!=0 and pp.read_bytes()==b'foreign' and not (i/'completion.receipt').exists())
 r,i=fixture('symlink-pin');pp=onepin(r,i/'intent.bin');pp.symlink_to(r/'a');record('symlink pin refused, target untouched',seal(r,i,ok=False).returncode!=0 and (r/'a').read_bytes()==b'alpha\0\xff')
 r,i=fixture('linked-source');os.link(i/'intent.bin',t/'linked-copy');record('hardlink source refused',seal(r,i,ok=False).returncode!=0 and not pins(r))
 r,i=fixture('public-mode');(i/'intent.bin').chmod(0o644);record('nonprivate source refused',seal(r,i,ok=False).returncode!=0 and not pins(r))
 r,i=fixture('wrong-repo');other,oi=fixture('other');record('wrong binding refused',seal(other,i,ok=False).returncode!=0 and not pins(other))
 r,i=fixture('symlink-dir');alias=t/'alias';alias.symlink_to(i,target_is_directory=True);record('symlink external directory refused',seal(r,alias,ok=False).returncode!=0 and not pins(r))
 r,i=fixture('inside');inside=r/'inside';inside.mkdir();shutil.copy(i/'intent.bin',inside/'intent.bin');record('repo-internal intent refused',seal(r,inside,ok=False).returncode!=0 and not pins(r))
 for point in ['pin-write','pin-sync','pin-close','pin-before-publish','pin-visible','pin-durable','before-receipt','receipt-write','receipt-sync','receipt-close','receipt-before-publish','receipt-visible','receipt-durable','ack']:
  r,i=fixture('fault-'+point);orig=(i/'intent.bin').read_bytes();before=snap(r)
  q=seal(r,i,'--fail='+point,ok=False)
  assert q.returncode in (1,3)
  observed=(bool(pins(r)),(i/'completion.receipt').exists())
  expected=(False,False) if point in ('pin-write','pin-sync','pin-close','pin-before-publish') else (True,True) if point in ('receipt-visible','receipt-durable','ack') else (True,False)
  assert observed==expected,(point,observed,expected,q.stderr)
  assert (i/'intent.bin').read_bytes()==orig and snap(r)==before
  seal(r,i);reconstruct(r,i)
  record('fault phase '+point+' exact safe retry',snap(r)==before and (i/'intent.bin').read_bytes()==orig)
 for point in ['pin-visible','before-receipt','receipt-visible']:
  r,i=fixture('kill-'+point);proc=pause(r,i,point);proc.kill();proc.communicate(timeout=10)
  assert bool(pins(r)) and ((i/'completion.receipt').exists()==(point=='receipt-visible'))
  seal(r,i);reconstruct(r,i);record('SIGKILL '+point+' exact retry',True)
 r,i=fixture('source-replaced');proc=pause(r,i,'pin-before-publish');orig=(i/'intent.bin').read_bytes();rebind(i/'intent.bin',orig)
 rc,out,err=unpause(proc);record('source same bytes but inode replaced before pin detects',rc!=0 and not pins(r) and not (i/'completion.receipt').exists())
 r,i=fixture('dir-replaced');proc=pause(r,i,'pin-before-publish');old=i.with_name(i.name+'-moved');i.rename(old);i.mkdir();shutil.copy(old/'intent.bin',i/'intent.bin')
 rc,out,err=unpause(proc);record('external directory replacement fails before pin',rc!=0 and not pins(r) and not (i/'completion.receipt').exists())
 r,i=fixture('foreign-receipt');proc=pause(r,i,'receipt-before-publish');(i/'completion.receipt').write_bytes(b'foreign');(i/'completion.receipt').chmod(0o600)
 rc,out,err=unpause(proc);record('receipt foreign collision after pin preserved (uncertain)',rc==3 and bool(pins(r)) and (i/'completion.receipt').read_bytes()==b'foreign')
 r,i=fixture('foreign-pin');proc=pause(r,i,'pin-durable');pp=onepin(r,i/'intent.bin');rebind(pp,pp.read_bytes())
 rc,out,err=unpause(proc);record('pin same bytes inode substitution after publish fails uncertain',rc==3 and not (i/'completion.receipt').exists())
 r,i=fixture('foreign-receipt-ack');proc=pause(r,i,'ack');receipt=i/'completion.receipt';rebind(receipt,receipt.read_bytes())
 rc,out,err=unpause(proc);record('receipt same bytes inode substitution before ack fails uncertain',rc==3)
 r,i=fixture('index-foreign');proc=pause(r,i,'pin-before-publish');idx=r/'.pebble/index';rebind(idx,idx.read_bytes())
 rc,out,err=unpause(proc);record('index same bytes new inode fails before pin',rc!=0 and not pins(r))
 for leaf in ['pack','idx','catalog']:
  r,i=fixture('corrupt-'+leaf);pack=(r/'.pebble/pack-catalog') if leaf=='catalog' else next((r/'.pebble').glob('*.'+leaf))
  raw=pack.read_bytes();pack.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
  record('corrupt '+leaf+' refusal before pin',seal(r,i,ok=False).returncode!=0 and not pins(r))
 r,i=fixture('retention-namespace');proc=pause(r,i,'pin-before-publish');foreign=r/'.pebble'/('retention-pin-'+'f'*64);foreign.write_bytes(b'foreign unrelated pin');foreign.chmod(0o600)
 rc,out,err=unpause(proc);record('unrelated retention pin namespace change refuses target publication, preserves foreign name',rc!=0 and pins(r)==[foreign] and not (i/'completion.receipt').exists())
 r,i=fixture('pack-changed');proc=pause(r,i,'pin-before-publish');pack=next((r/'.pebble').glob('*.pack'));raw=pack.read_bytes();pack.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
 rc,out,err=unpause(proc);record('physical pack changed after verification refuses pin publication',rc!=0 and not pins(r))
 r,i=fixture('contention');proc=pause(r,i,'writer-locked')
 locked=[]
 for leaf in ['worktree.guard','write.guard']:
  with open(r/'.pebble'/leaf,'rb') as handle:
   try:fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB);locked.append(False)
   except BlockingIOError:locked.append(True)
 ci=t/'competing-intent';ci.mkdir();other=run(r,ADD,'add',r,ci,'--file','a',ok=False)
 rc,out,err=unpause(proc);record('existing worktree and write guards serialize competing native add',all(locked) and other.returncode!=0 and rc==0)
 r,i=fixture('stale-pin-only');q=seal(r,i,'--fail=before-receipt',ok=False);assert q.returncode==3
 pp=onepin(r,i/'intent.bin');old=pp.read_bytes();(r/'a').write_text('new stage');i2=t/'new-intent';i2.mkdir();run(r,ADD,'add',r,i2,'--file','a')
 record('pin-only crash then superseding stage never gets retroactive completion receipt',seal(r,i,ok=False).returncode!=0 and pp.read_bytes()==old and not (i/'completion.receipt').exists())
print(f'{count}/{count} passed',flush=True)
