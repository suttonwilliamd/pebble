#!/usr/bin/env python3
"""Independent IV02 event byte/state oracle + actual synthetic-dir faults.
All mutations and deliberate corruption are disposable test fixtures only.
No real repo, network, key storage, benchmark or distinct-UID trust claim.
"""
import argparse,copy,hashlib,json,os,pathlib,shutil,struct,subprocess,tempfile,selectors
P=pathlib.Path
S=lambda x:hashlib.sha256(x).digest();U32=lambda x:struct.pack('>I',x);U64=lambda x:struct.pack('>Q',x);ZERO=bytes(32);UUID=bytes(range(1,17));MARK=b'PBIV02-FIXTURE 1\n'+UUID.hex().encode()+b'\n'
def auth_token(w):return S(b'PBAU-event-v1\0'+w)
def bind(a,r):
 at=a.stat();rt=r.stat();g=(a/'authority.guard').stat();m=(r/'iv02-fixture').stat();return UUID+U32(os.geteuid())+b''.join(U64(x) for x in (at.st_dev,at.st_ino,rt.st_dev,rt.st_ino,g.st_dev,g.st_ino,m.st_dev,m.st_ino))+S(MARK)
def wire(seq,prior,op,b,old=b'',new=b'',journal=b''):
 raw=b'PBAU'+bytes([1,op])+U64(seq)+prior+b+b''.join(U32(len(x))+x for x in (old,new,journal));return raw+S(b'PBAU-check-v1\0'+raw)
def filename(seq):return f'event-{seq:016x}'
def ivaddr(w):return f'ic1:{w[5]}:sha256:'+S(b'PBIC-address-v1\0'+w).hex()
def alter_journal(w):
 x=bytearray(w);x[10+16+16+33*2+1]^=1;return bytes(x[:-32])+S(b'PBIC-check-v1\0'+bytes(x[:-32]))
def private(p,b):p.write_bytes(b);p.chmod(0o600)
def replace(p,data=None):
 t=p.with_name('external-replacement');private(t,p.read_bytes() if data is None else data);os.replace(t,p)
def process_line(q):
 assert q.returncode==0,(q.returncode,q.stdout,q.stderr);line=q.stdout.decode().strip();parts=line.split();assert parts[0] in ('OK','OBSERVED') and parts[1]=='cooperative-prototype',line;return dict(x.split('=',1) for x in parts[2:])
def snap(d):return {p.relative_to(d).as_posix():(p.lstat().st_ino,p.read_bytes() if p.is_file() and not p.is_symlink() else os.readlink(p) if p.is_symlink() else b'') for p in d.rglob('*')}
class Model:
 def __init__(self,a,r,g):self.a=a;self.r=r;self.wires=[];self.seq=-1;self.token=ZERO;self.epoch=0;self.root=ivaddr(g);self.pending='empty';self.journal='empty';self.pending_epoch=0
 def event(self,op,old,new,journal):
  w=wire(self.seq+1,self.token,op,bind(self.a,self.r),old,new,journal);return w
 def accept(self,op,old,new,journal,q,replay=False):
  if not replay:
   w=self.event(op,old,new,journal);self.seq+=1;self.token=auth_token(w);self.wires.append(w)
   if op==1:self.pending=ivaddr(new);self.journal=ivaddr(journal);self.pending_epoch=self.epoch+1
   elif op==2:self.epoch+=1;self.root=ivaddr(new);self.pending='empty';self.journal='empty';self.pending_epoch=0
   elif op==3:self.pending='empty';self.journal='empty';self.pending_epoch=0
  got=process_line(q);assert got=={'token':self.token.hex(),'seq':str(self.seq),'epoch':str(self.epoch),'root':self.root,'pending':self.pending,'pending_epoch':str(self.pending_epoch),'journal':self.journal,'reaffirmed':str(replay).lower()},got
  assert [x.name for x in sorted(self.a.glob('event-*'))]==[filename(i) for i in range(self.seq+1)]
  for i,w in enumerate(self.wires):assert (self.a/filename(i)).read_bytes()==w
  assert list(self.r.iterdir())==[self.r/'iv02-fixture'] and (self.r/'iv02-fixture').read_bytes()==MARK
 def observe(self,q):
  got=process_line(q);assert q.stdout.startswith(b'OBSERVED ') and got['token']==self.token.hex() and got['epoch']==str(self.epoch) and got['root']==self.root and got['pending']==self.pending and got['journal']==self.journal

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--blood',type=P,required=True);ap.add_argument('--vectors',type=P,required=True);ap.add_argument('--out',type=P,required=True);ap.add_argument('--shim',type=P,required=True);a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=False);v={k:bytes.fromhex(x['hex']) for k,x in json.loads(a.vectors.read_text()).items()};g0,g1,g2,g3=[v[k] for k in ('genesis','staged-gen','commit-gen','compound-gen')];j1,j2,j3=[v[k]for k in ('stage-journal','commit-journal','compound-journal')];report={'scope':'cooperative synthetic authority only, independent byte/state model, no production trust or actual FS crash guarantee','tests':[]}
 def record(group,name,**kw):report['tests'].append({'group':group,'name':name,**kw})
 with tempfile.TemporaryDirectory(prefix='iv02-oracle-') as root:
  root=P(root);evidence=root/'evidence';evidence.mkdir();lookup={};counter=0
  def f(data):
   nonlocal counter
   if data not in lookup:counter+=1;p=evidence/f'e{counter:03d}';p.write_bytes(data);lookup[data]=p
   return lookup[data]
  def fresh(label):
   p=root/label;p.mkdir();ad=p/'authority';rd=p/'repo';ad.mkdir(mode=0o700);rd.mkdir(mode=0o700);private(rd/'iv02-fixture',MARK);return ad,rd,Model(ad,rd,g0)
  def argv(cmd,ad,rd,expected,old=g0,new=g1,j=j1,flags=()):
   if cmd=='init':return [a.blood,cmd,ad,rd,expected,f(new),*flags]
   if cmd=='inspect':return [a.blood,cmd,ad,rd,expected,*flags]
   return [a.blood,cmd,ad,rd,expected,f(old),f(new),f(j),*flags]
  def call(cmd,ad,rd,expected,old=g0,new=g1,j=j1,flags=()):return subprocess.run(argv(cmd,ad,rd,expected,old,new,j,flags),capture_output=True,timeout=10)
  def success(cmd,ad,rd,m,old=g0,new=g1,j=j1,expected=None,replay=False):
   op={'init':0,'reserve':1,'advance':2,'cancel':3}[cmd];q=call(cmd,ad,rd,expected or ('empty' if op==0 else m.token.hex()),old,new,j);m.accept(op,b'' if op==0 else old,new,b'' if op==0 else j,q,replay);return q
  def init(label):ad,rd,m=fresh(label);success('init',ad,rd,m,new=g0);return ad,rd,m
  def refusal(name,cmd,ad,rd,expected,old=g0,new=g1,j=j1,flags=(),group='refusal'):
   # No success output or authority event/marker mutation. Draft creation is
   # allowed only in explicitly injected pre-publication crash/fault cases.
   before=snap(ad) if ad.is_dir() and not ad.is_symlink() else None;rb=snap(rd) if rd.is_dir() and not rd.is_symlink() else None
   q=call(cmd,ad,rd,expected,old,new,j,flags);assert q.returncode in (1,2,3) and not q.stdout,(name,q.returncode,q.stdout,q.stderr)
   if before is not None:assert snap(ad)==before,name
   if rb is not None:assert snap(rd)==rb,name
   record(group,name,exit=q.returncode)
  ad,rd,m=init('normal');record('model','genesis exact bytes')
  success('init',ad,rd,m,new=g0,expected='empty',replay=True);record('model','genesis exact replay')
  prior=m.token.hex();success('reserve',ad,rd,m);record('model','reserve exact bytes');success('reserve',ad,rd,m,expected=prior,replay=True);record('model','reserve exact replay')
  refusal('conflicting successor','reserve',ad,rd,prior,j=alter_journal(j1),group='model')
  refusal('pending duplicate from current token','reserve',ad,rd,m.token.hex(),group='model')
  refusal('advance mismatched pending journal','advance',ad,rd,m.token.hex(),j=alter_journal(j1),group='model')
  pending=m.token.hex();success('cancel',ad,rd,m);record('model','cancel preserves epoch');success('cancel',ad,rd,m,expected=pending,replay=True);record('model','cancel exact replay')
  refusal('advance absent reservation','advance',ad,rd,m.token.hex(),group='model')
  success('reserve',ad,rd,m);before=m.token.hex();success('advance',ad,rd,m);record('model','advance epoch monotonic');success('advance',ad,rd,m,expected=before,replay=True);record('model','advance exact replay')
  for old,new,j in [(g1,g2,j2),(g2,g3,j3)]:success('reserve',ad,rd,m,old,new,j);success('advance',ad,rd,m,old,new,j);record('model','subsequent full transition')
  m.observe(call('inspect',ad,rd,m.token.hex()));record('model','read-only exact token inspect');refusal('stale inspected token','inspect',ad,rd,prior);refusal('stale older expected token','reserve',ad,rd,prior);refusal('wrong generation under current token','reserve',ad,rd,m.token.hex());refusal('bootstrap already advanced','init',ad,rd,'empty',new=g0)
  # Independent oracle checks lost/visible event outcomes around every phase.
  opnum={'init':0,'reserve':1,'advance':2}
  stages=['write','sync','staged','before-publish','visible','durable']
  for cmd in ('init','reserve','advance'):
   for stage in stages:
    label=f'fault-{cmd}-{stage}';ad,rd,m=fresh(label) if cmd=='init' else init(label)
    if cmd=='advance':success('reserve',ad,rd,m)
    expected='empty' if cmd=='init' else m.token.hex();old=b'' if cmd=='init' else g0;new=g0 if cmd=='init' else g1;j=b'' if cmd=='init' else j1
    q=call(cmd,ad,rd,expected,new=new,flags=('--fail='+stage,));visible=stage in ('visible','durable');assert q.returncode==(3 if visible else 1) and not q.stdout,(label,q.returncode,q.stderr)
    if visible:
     w=m.event(opnum[cmd],old,new,j);assert (ad/filename(m.seq+1)).read_bytes()==w
     # Model the visible successor once before replay; actual retry fsyncs.
     m.seq+=1;m.token=auth_token(w);m.wires.append(w)
     if cmd=='reserve':m.pending=ivaddr(new);m.pending_epoch=1;m.journal=ivaddr(j)
     elif cmd=='advance':m.epoch=1;m.root=ivaddr(new);m.pending='empty';m.pending_epoch=0;m.journal='empty'
    else:assert len(list(ad.glob('event-*')))==m.seq+1
    q=call(cmd,ad,rd,expected,new=new);m.accept(opnum[cmd],old,new,j,q,replay=visible);record('fault',label,visible=visible,reaffirmed=visible)
  # Actual process kill before and after publication (visibility, not simulated
  # disk power-loss ordering), exact replay or new candidate as applicable.
  def paused(args,stage):
   p=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
   try:
    with selectors.DefaultSelector() as sel:sel.register(p.stdout,selectors.EVENT_READ);assert sel.select(timeout=10),stage
    line=p.stdout.readline();assert line==f'PAUSED {stage}\n'.encode(),(stage,line,p.poll());return p
   except BaseException:p.kill();p.communicate();raise
  for stage in ('staged','before-publish','visible','durable'):
   ad,rd,m=init('kill-'+stage);prior=m.token.hex();p=paused(argv('reserve',ad,rd,prior,flags=('--pause='+stage,)),stage);p.kill();p.communicate(timeout=5);visible=stage in ('visible','durable')
   if visible:
    w=m.event(1,g0,g1,j1);assert (ad/filename(1)).read_bytes()==w;m.seq=1;m.token=auth_token(w);m.wires.append(w);m.pending=ivaddr(g1);m.pending_epoch=1;m.journal=ivaddr(j1)
   else:assert len(list(ad.glob('event-*')))==1
   m.accept(1,g0,g1,j1,call('reserve',ad,rd,prior),replay=visible);record('process-kill',stage,visible=visible)
  ad,rd,m=init('replay-sync');prior=m.token.hex();success('reserve',ad,rd,m);q=call('reserve',ad,rd,prior,flags=('--fail=replay-sync',));assert q.returncode==3 and not q.stdout;success('reserve',ad,rd,m,expected=prior,replay=True);record('fault','lost replay sync acknowledgement')
  # Two actual concurrent authorities; held flock prevents competing writer.
  ad,rd,m=init('concurrent');prior=m.token.hex();p=paused(argv('reserve',ad,rd,prior,flags=('--pause=before-publish',)),'before-publish')
  try:
   refusal('concurrent guard held','reserve',ad,rd,prior);so,se=p.communicate(b'x',timeout=10);q=subprocess.CompletedProcess([],p.returncode,so,se);m.accept(1,g0,g1,j1,q);record('race','one accepted writer under flock')
  finally:
   if p.poll() is None:p.kill();p.communicate()
  # Actual races before publish; externally observed mutation unchanged by CLI.
  def race(label,mut):
   ad,rd,m=init('race-'+label);p=paused(argv('reserve',ad,rd,m.token.hex(),flags=('--pause=before-publish',)),'before-publish')
   try:
    mut(ad,rd);before=snap(ad);rb=snap(rd);so,se=p.communicate(b'x',timeout=10);assert p.returncode==1 and not so,(label,p.returncode,so,se);assert snap(ad)==before and snap(rd)==rb and not (ad/filename(1)).exists(),label;record('race',label)
   finally:
    if p.poll() is None:p.kill();p.communicate()
  def rebind(d):o=d.with_name(d.name+'-old');d.rename(o);shutil.copytree(o,d)
  race('authority-rebind',lambda ad,rd:rebind(ad));race('repo-rebind',lambda ad,rd:rebind(rd));race('marker-same-bytes-replaced',lambda ad,rd:replace(rd/'iv02-fixture'));race('marker-bytes',lambda ad,rd:private(rd/'iv02-fixture',MARK[:-2]+b'f\n'));race('foreign-repo-file',lambda ad,rd:private(rd/'foreign',b'x'));race('guard-identity',lambda ad,rd:replace(ad/'authority.guard'));race('prior-event-identity',lambda ad,rd:replace(ad/filename(0)));race('prior-event-corruption',lambda ad,rd:private(ad/filename(0),(ad/filename(0)).read_bytes()[:-1]+b'x'));race('draft-identity',lambda ad,rd:replace(next(ad.glob('draft-*'))));race('draft-bytes',lambda ad,rd:private(next(ad.glob('draft-*')),b'corrupt'));race('unexpected-event',lambda ad,rd:private(ad/filename(2),(ad/filename(0)).read_bytes()));race('foreign-authority-name',lambda ad,rd:private(ad/'foreign',b'bad'))
  # Actual kernel syscall errors / no-clobber contender between last check
  # and rename. The test-only shim injects a foreign file or EIO; app must
  # never overwrite it or acknowledge a failed durability barrier.
  ad,rd,m=init('syscall-collision');env={**os.environ,'LD_PRELOAD':str(a.shim),'IV02_COLLIDE':'1'};q=subprocess.run(argv('reserve',ad,rd,m.token.hex()),capture_output=True,timeout=10,env=env);assert q.returncode==1 and not q.stdout and (ad/filename(1)).read_bytes()==b'foreign contender\n' and b'no-clobber' in q.stderr;record('syscall','renameat2 no-clobber foreign contender')
  for mode in ('file','dir'):
   ad,rd,m=init('sync-'+mode);prior=m.token.hex();env={**os.environ,'LD_PRELOAD':str(a.shim),'IV02_SYNC_ERROR':mode};q=subprocess.run(argv('reserve',ad,rd,prior),capture_output=True,timeout=10,env=env);visible=mode=='dir';assert q.returncode==(3 if visible else 1) and not q.stdout and b'errno=5' in q.stderr,(mode,q.returncode,q.stderr)
   if visible:
    w=m.event(1,g0,g1,j1);assert (ad/filename(1)).read_bytes()==w;m.seq=1;m.token=auth_token(w);m.wires.append(w);m.pending=ivaddr(g1);m.pending_epoch=1;m.journal=ivaddr(j1)
   else:assert not (ad/filename(1)).exists()
   m.accept(1,g0,g1,j1,call('reserve',ad,rd,prior),replay=visible);record('syscall',mode+' fsync EIO, exact retry')
  for phase in ('before','after'):
   ad,rd,m=init('rename-'+phase);prior=m.token.hex();env={**os.environ,'LD_PRELOAD':str(a.shim),'IV02_RENAME_ERROR':phase};q=subprocess.run(argv('reserve',ad,rd,prior),capture_output=True,timeout=10,env=env);visible=phase=='after';assert q.returncode==3 and not q.stdout and b'errno=5' in q.stderr,(phase,q.returncode,q.stderr)
   if visible:
    w=m.event(1,g0,g1,j1);assert (ad/filename(1)).read_bytes()==w;m.seq=1;m.token=auth_token(w);m.wires.append(w);m.pending=ivaddr(g1);m.pending_epoch=1;m.journal=ivaddr(j1)
   else:assert not (ad/filename(1)).exists()
   m.accept(1,g0,g1,j1,call('reserve',ad,rd,prior),replay=visible);record('syscall','rename EIO '+phase+' visibility, uncertain then exact retry')
  # After-visible event identity replacement: operation must return uncertain
  # without acknowledging, exact replay can affirm logical same-byte token.
  ad,rd,m=init('post-visible');prior=m.token.hex();p=paused(argv('reserve',ad,rd,prior,flags=('--pause=visible',)),'visible')
  try:
   w=m.event(1,g0,g1,j1);assert (ad/filename(1)).read_bytes()==w;replace(ad/filename(1));so,se=p.communicate(b'x',timeout=10);assert p.returncode==3 and not so,(p.returncode,so,se);record('race','same-byte new event rebind after visible before acknowledgement')
  finally:
   if p.poll() is None:p.kill();p.communicate()
  m.seq=1;m.token=auth_token(w);m.wires.append(w);m.pending=ivaddr(g1);m.pending_epoch=1;m.journal=ivaddr(j1);m.accept(1,g0,g1,j1,call('reserve',ad,rd,prior),replay=True);record('race','reaffirm exact logical successor after uncertainty')
  # Real physical and expected-token refusals outside transaction.
  def event_symlink(ad,rd):
   (ad/filename(0)).rename(ad.parent/'event-copy');(ad/filename(0)).symlink_to(ad.parent/'event-copy')
  for name,mut in [('event-hardlink',lambda ad,rd:os.link(ad/filename(0),ad.parent/'copy')),('event-symlink',event_symlink),('duplicate-sequence',lambda ad,rd:private(ad/filename(1),(ad/filename(0)).read_bytes())),('missing-sequence',lambda ad,rd:(ad/filename(0)).rename(ad/filename(2))),('event-corrupt',lambda ad,rd:private(ad/filename(0),(ad/filename(0)).read_bytes()[:-1]+b'x')),('guard-replaced',lambda ad,rd:replace(ad/'authority.guard')),('marker-replaced',lambda ad,rd:replace(rd/'iv02-fixture')),('permission',lambda ad,rd:ad.chmod(0o755)),('foreign-repo-data',lambda ad,rd:private(rd/'data',b'not fixture'))]:
   ad,rd,m=init('reject-'+name);mut(ad,rd);refusal(name,'inspect',ad,rd,m.token.hex())
  # An external trusted current token notices valid-prefix rollback; same-UID
  # attacker able to change caller's token as well is OUTSIDE the prototype.
  ad,rd,m=init('rollback');old=m.token.hex();success('reserve',ad,rd,m);(ad/filename(1)).rename(ad.parent/'removed-event');refusal('valid log rollback against current trusted token','inspect',ad,rd,m.token.hex());q=call('inspect',ad,rd,old);assert q.returncode==0;record('limitation','if caller also rolls back its expected token, cooperative helper observes old prefix; no anti-rollback claim against same-UID authority compromise')
  ad,rd,m=fresh('no-authority');refusal('missing initialized authority','inspect',ad,rd,'1'*64);refusal('expected token absent','inspect',ad,rd,'empty');ad.chmod(0o755);refusal('non-private authority root','init',ad,rd,'empty',new=g0)
  # Explicit marker/paths before any guard creation.
  ad,rd,m=fresh('wrong-marker');private(rd/'iv02-fixture',b'not fixture');refusal('not synthetic fixture','init',ad,rd,'empty',new=g0)
  ad,rd,m=fresh('nested');nested=rd/'nested-auth';nested.mkdir(mode=0o700);refusal('authority inside repo','init',nested,rd,'empty',new=g0)
  ad,rd,m=fresh('same');refusal('same directory','init',rd,rd,'empty',new=g0)
  ad,rd,m=fresh('symlink');sy=ad.parent/'symlink';sy.symlink_to(ad,target_is_directory=True);refusal('symlink authority','init',sy,rd,'empty',new=g0);refusal('missing authority directory','init',ad.parent/'missing',rd,'empty',new=g0)
  # Synthetic exhaustive bounded immutable log fixture: no real repository.
  ad,rd,m=init('cap');b=bind(ad,rd);prior=m.token
  for seq in range(1,128):
   w=wire(seq,prior,1 if seq%2 else 3,b,g0,g1,j1);private(ad/filename(seq),w);prior=auth_token(w)
  q=call('inspect',ad,rd,prior.hex());assert process_line(q)['seq']=='127';refusal('max event count','advance',ad,rd,prior.hex())
  ad,rd,m=init('draftcap')
  for n in range(64):private(ad/f'draft-{n:032x}',b'')
  refusal('max inert draft count','reserve',ad,rd,m.token.hex())
 report['passed']=len(report['tests']);report['groups']={g:sum(x['group']==g for x in report['tests'])for g in sorted({x['group']for x in report['tests']})};(a.out/'results.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='tests'},indent=2))
if __name__=='__main__':main()
