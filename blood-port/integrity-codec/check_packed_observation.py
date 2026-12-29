#!/usr/bin/env python3
"""Actual disposable v2 native edit/add/commit observation + independent
physical projection and append comparison. Do not run without qualification
slot. No actual Pebble verifier is invoked in --static-only.
"""
import argparse,copy,fcntl,hashlib,json,os,pathlib,random,select,shutil,stat,struct,subprocess,tempfile,zlib
from check_oracle import sha,u32,u64,address,astr,seg,receipt,leaf,rng,rebuild,proof,proofwire
P=pathlib.Path
POLICY=sha(b'PCS01b-v2-packed-observation-v1');VALIDATOR=0x50435302;MIB=1<<20;MASK=(1<<64)-1
def tid(w):return w[4:5]+sha(w)
def pin(p):
 s=p.lstat();return (s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid,s.st_nlink,s.st_size,s.st_mtime_ns&MASK,s.st_ctime_ns&MASK)
def snapshot(r):
 return {str(p.relative_to(r)):(pin(p),p.read_bytes() if p.is_file() and not p.is_symlink() else os.readlink(p) if p.is_symlink() else None) for p in [r,*sorted(r.rglob('*'))]}
def catalog(names):
 b=b'PBCATL\0\1'+u32(len(names))+b''.join(sorted(names));return b+sha(b)
def pack_make(records,codec=0):
 b=b'PBPACK\0\1'+u32(len(records));items=[]
 for w in sorted(records,key=tid):
  stored=w if codec==0 else zlib.compress(w);h=tid(w)+bytes([codec])+u64(len(w))+u64(len(stored))
  offset=len(b)+50;items.append(h+u64(offset));b+=h+stored
 name=sha(b);idx=b'PBINDX\0\1'+u32(len(items))+name+b''.join(items);return name,b+name,idx+sha(idx)
def pack_read(name,data,index):
 assert data[:8]==b'PBPACK\0\1' and sha(data[:-32])==data[-32:]==name
 count=int.from_bytes(data[8:12],'big');pos=12;prev=None;rows=[];items=[]
 for _ in range(count):
  header=data[pos:pos+50];assert len(header)==50
  oid=header[:33];raw=int.from_bytes(header[34:42],'big');stored=int.from_bytes(header[42:50],'big');at=pos+50
  assert (prev is None or oid>prev) and header[33]==0 and stored==raw and at+raw<=len(data)-32
  w=data[at:at+raw];assert w[:4]==b'PB2\0' and len(w)>=13 and tid(w)==oid and int.from_bytes(w[5:13],'big')==len(w)-13
  rows.append((oid,at,w));items.append(header+u64(at));pos=at+raw;prev=oid
 assert pos==len(data)-32
 idx=b'PBINDX\0\1'+u32(count)+name+b''.join(items);assert idx+sha(idx)==index
 return rows
def page_edges(w):
 n=int.from_bytes(w[13:17],'big');assert 0<n<=1024 and len(w)==17+41*n
 return [(w[17+41*i:50+41*i],int.from_bytes(w[50+41*i:58+41*i],'big')) for i in range(n)]
def projection(packs):
 # Independent full Patricia construction over complete snapshot; all real
 # physical ranges, only chunks/pages semantic receipt projection.
 segments=[];ranges={};objects=[];receipts=[];actual={};by_pack=[]
 for name,data,idx in sorted(packs):
  rows=pack_read(name,data,idx);rr={};leaves=[]
  for i,off,w in rows:
   assert i not in actual;actual[i]=w;r=rng(i,off,len(w),len(w),0,sha(w));rr[i]=r;leaves.append(leaf(5,i,1,7,address(r)[1:]))
  root,nodes=rebuild(leaves);whole=sha(data);descriptor=seg(whole,len(data),len(rows),root,validator=VALIDATOR)
  segments.append(leaf(2,whole,1,1,address(descriptor)[1:]))
  entries=[]
  for i,off,w in rows:
   r=rr[i];l=leaf(5,i,1,7,address(r)[1:]);pr=proofwire(proof(root,nodes,l))
   entries.append((r,pr));ranges[i]=(descriptor,r,off)
  by_pack.append((name,descriptor,entries))
 for i,w in sorted(actual.items()):
  if i[0] not in (1,2):continue
  edges=[] if i[0]==1 else page_edges(w)
  assert all(k in actual and k[0]==1 and n==len(actual[k])-13 and n>0 for k,n in edges)
  total=len(w)-13 if i[0]==1 else sum(n for _,n in edges)
  sm=sha(b'PCS01b-semantic-v1\0'+i+u64(total)+u32(len(edges))+b''.join(k+u64(n)for k,n in edges))
  se,ra,off=ranges[i];rc=receipt(i,address(se),address(ra),off,len(w),len(w),0,VALIDATOR,sm,sorted(set(k for k,_ in edges)))
  receipts.append(rc);objects.append(leaf(1,i,1,2,address(rc)[1:]))
 return {'objects':rebuild(objects)[0],'segments':rebuild(segments)[0],'packs':by_pack,'receipts':receipts,'actual':actual}
class Reader:
 def __init__(self,b):self.b=b;self.at=0
 def take(self,n):assert n<=len(self.b)-self.at;x=self.b[self.at:self.at+n];self.at+=n;return x
 def count(self):return int.from_bytes(self.take(4),'big')
 def blob(self):return self.take(self.count())
 def pin(self):return struct.unpack('>9Q',self.take(72))
def decode_observation(b):
 assert b[:5]==b'PBPO\x01' and b[5:37]==POLICY and sha(b'PBPO-observation-v1\0'+b[:-32])==b[-32:]
 v=Reader(b[37:-32]);out={'token':b[-32:],'dirs':[v.pin() for _ in range(4)],'guards':[v.pin() for _ in range(2)],'state':v.blob()}
 def files():
  return [(v.blob().decode(),v.pin(),v.blob())for _ in range(v.count())]
 out['metadata']=files();out['refs']=files();packs=[]
 for _ in range(v.count()):
  name=v.blob().decode();p=v.pin();i=v.pin();whole=v.take(32);idx=v.take(32);se=v.blob();rs=[(v.blob(),v.blob())for _ in range(v.count())]
  packs.append((name,p,i,whole,idx,se,rs))
 out['packs']=packs;out['objects']=v.take(33);out['segments']=v.take(33);out['receipts']=[v.blob()for _ in range(v.count())]
 assert v.at==len(v.b);return out
def oracle(repo,b):
 m=repo/'.pebble';o=decode_observation(b)
 assert o['dirs']==[pin(x)for x in (repo,m,m/'objects',m/'refs')]
 assert o['guards']==[pin(m/name)for name in ('worktree.guard','write.guard')]
 meta=['format','HEAD']+(['index'] if (m/'index').exists() else [])+['pack-catalog']
 assert o['metadata']==[(n,pin(m/n),(m/n).read_bytes())for n in meta]
 assert o['refs']==[(f.name,pin(f),f.read_bytes())for f in sorted((m/'refs').iterdir())]
 packs=[];physical=[]
 for p in sorted(m.glob('pack-*.pack')):
  name=bytes.fromhex(p.stem[5:]);idx=p.with_suffix('.idx');data=p.read_bytes();ib=idx.read_bytes();packs.append((name,data,ib));physical.append((name.hex(),pin(p),pin(idx),sha(data),sha(ib)))
 assert (m/'pack-catalog').read_bytes()==catalog([n for n,*_ in packs])
 projected=projection(packs)
 assert o['objects']==projected['objects'] and o['segments']==projected['segments'] and o['receipts']==projected['receipts']
 assert o['packs']==[(*a,se,rs)for a,(_,se,rs) in zip(physical,projected['packs'])] and len(o['packs'])==len(packs)
 return o,projected,packs
def old_subset(prev,new,all_new_packs):
 # Independent observed append demonstration only; not a native protected
 # epoch or authenticated previous-root command. Exact old physical bytes
 # and old map reconstructed from current retained old pack subset.
 old_ob,old_pr,old_packs=prev;new_ob,new_pr,_=new
 old_names={n for n,*_ in old_packs};assert old_names<={n for n,*_ in all_new_packs}
 subset=[x for x in all_new_packs if x[0] in old_names]
 assert subset==old_packs
 fresh=projection(subset)
 assert (fresh['objects'],fresh['segments'],fresh['receipts'],fresh['actual'])==(old_pr['objects'],old_pr['segments'],old_pr['receipts'],old_pr['actual'])
 assert set(old_pr['actual'])<=set(new_pr['actual'])
 oldpins={p[0]:p[1:]for p in old_ob['packs']};newpins={p[0]:p[1:]for p in new_ob['packs']}
 assert all(newpins[name]==value for name,value in oldpins.items())
 assert sha(catalog([n for n,*_ in subset]))==sha(next(w for n,_,w in old_ob['metadata']if n=='pack-catalog'))
 # Only same root/dirs identity, owner+mode; mtime/ctime may change on actual ops.
 assert [p[:5]for p in old_ob['dirs']]==[p[:5]for p in new_ob['dirs']]
 assert old_ob['guards']==new_ob['guards']
 return {'previous_token':old_ob['token'].hex(),'new_token':new_ob['token'].hex(),'old_records':len(old_pr['actual']),'new_records':len(new_pr['actual']),'retained_packs':len(old_packs),'new_packs':len(all_new_packs)-len(old_packs),'old_projection_rederived':True}

def main():
 a=argparse.ArgumentParser();a.add_argument('--helper',type=P);a.add_argument('--bundle',type=P);a.add_argument('--go',type=P);a.add_argument('--report',type=P);a.add_argument('--static-only',action='store_true');opts=a.parse_args()
 if opts.static_only:
  x=b'PB2\0\1'+u64(3)+b'abc';y=b'PB2\0\1'+u64(2)+b'xy';n,p,i=pack_make([x,y]);a=projection([(n,p,i)]);assert len(a['actual'])==2 and len(a['receipts'])==2
  print('PASS source-only actual raw framing/projection fixture sanity; no native execution');return
 assert all((opts.helper,opts.bundle,opts.go,opts.report));helper=opts.helper.resolve(strict=True);b=opts.bundle/'pebble-blood';go=opts.go.resolve(strict=True)
 rows=[]
 with tempfile.TemporaryDirectory(prefix='pcs01b-actual-') as tmp:
  t=P(tmp);r=t/'repo';r.mkdir(mode=0o700);(r/'assets').mkdir();asset=r/'assets/scene.bin'
  seed=random.Random(20261229).randbytes(MIB);asset.write_bytes(seed)
  def run(exe,cwd,*args,ok=True):
   q=subprocess.run([str(exe),*map(str,args)],cwd=cwd,capture_output=True,timeout=120)
   assert (q.returncode==0)==ok,(q.args,q.returncode,q.stdout[:300],q.stderr[:300]);return q
  def p(cmd,*args,ok=True,repo=r):return run(b,repo,cmd,*([]if cmd=='init' else [repo]),*args,ok=ok)
  def intent(n):d=t/n;d.mkdir(mode=0o700);return d
  def commit(d,n,*flags,ok=True,repo=r):return p('commit',d,'QA','qa@example.invalid','QA','qa@example.invalid',n,0,'+0000',f'pcs {n}',*flags,ok=ok,repo=repo)
  def observe(repo,ok=True,*flags):
   before=snapshot(repo);q=run(helper,repo,'inspect-packed-observation',repo,*flags,ok=ok)
   assert snapshot(repo)==before,'observer mutated source'
   if not ok:assert not q.stdout;return q.stderr.decode()
   return oracle(repo,q.stdout)
  def both_fsck(repo):
   n=p('fsck',repo=repo).stdout;g=run(go,repo,'fsck').stdout;assert n==g;return n.decode().strip()
  p('init');p('add',intent('add1'),'--file','assets/scene.bin');commit(intent('commit1'),1)
  first=observe(r);again=observe(r);assert first[0]['token']==again[0]['token']
  rows.append({'name':'initial actual native packed history observation and exact repeat','fsck':both_fsck(r),'records':len(first[1]['actual'])})
  changed=bytearray(seed);changed[6000:6016]=b'changed bytes!!!';asset.write_bytes(changed);st=intent('add2');p('add',st,'--file','assets/scene.bin')
  staged=observe(r);rows.append({'name':'actual new staged bytes, append old root independent rederivation',**old_subset(first,staged,staged[2]),'fsck':both_fsck(r)})
  # Native commit must preserve exact staged A even after working B edit.
  asset.write_bytes(b'later dirty working B');commit(intent('commit2'),2);committed=observe(r)
  assert run(go,r,'show','HEAD','--','assets/scene.bin').stdout==bytes(changed)
  assert asset.read_bytes()==b'later dirty working B'
  assert committed[0]['objects']==staged[0]['objects']
  rows.append({'name':'native commit pack append, same projected chunk/page root, exact stage A/work B',**old_subset(staged,committed,committed[2]),'fsck':both_fsck(r)})
  # Negative disposable copies. Preserve original actual test history.
  def mutate_case(name,mutate):
   repo=t/('negative-'+name);shutil.copytree(r,repo);m=repo/'.pebble';mutate(m)
   err=observe(repo,False);rows.append({'name':name,'refused':True,'diagnostic':err.strip()})
   shutil.rmtree(repo)
  def file(m,glob):return next(m.glob(glob))
  def flip(p):w=p.read_bytes();p.write_bytes(w[:-1]+bytes([w[-1]^1]))
  mutate_case('corrupt-pack',lambda m:flip(file(m,'*.pack')))
  mutate_case('corrupt-index',lambda m:flip(file(m,'*.idx')))
  mutate_case('missing-index',lambda m:file(m,'*.idx').unlink())
  mutate_case('incomplete-catalog',lambda m:(m/'pack-catalog').write_bytes(catalog([])))
  mutate_case('unknown-metadata',lambda m:(m/'unknown').write_bytes(b'x'))
  mutate_case('retention-pin',lambda m:(m/'retention-pin-test').write_bytes(b'x'))
  mutate_case('active-journal',lambda m:(m/'worktree-journal').mkdir())
  mutate_case('missing-writer-guard',lambda m:(m/'write.guard').unlink())
  mutate_case('legacy-lock',lambda m:(m/'write.lock').write_bytes(b'x'))
  # Valid extra compressed/duplicate representation raw pack+idx+catalog.
  sample=next(w for i,w in committed[1]['actual'].items()if i[0]==1)
  def extra_pack(m,codec):
   records=[sample] if codec else [sample,b'PB2\0\1'+u64(15)+b'new unique test']
   name,pd,idx=pack_make(records,codec);stem='pack-'+name.hex()
   (m/(stem+'.pack')).write_bytes(pd);(m/(stem+'.idx')).write_bytes(idx)
   for f in (m/(stem+'.pack'),m/(stem+'.idx')):f.chmod(0o600)
   (m/'pack-catalog').write_bytes(catalog([bytes.fromhex(x.stem[5:])for x in m.glob('*.pack')]))
  mutate_case('compressed-unsupported',lambda m:extra_pack(m,1))
  mutate_case('duplicate-representation',lambda m:extra_pack(m,0))
  def loose(m):
   f=m/'objects'/('01-'+sha(sample).hex()+'.obj');f.write_bytes(sample);f.chmod(0o600)
  mutate_case('loose-unsupported',loose)
  # Guard contention leaves existing guard unchanged.
  with (r/'.pebble/write.guard').open('r+b')as lock:
   fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);observe(r,False)
  rows.append({'name':'guard contention refusal','refused':True})
  # Fault hooks and kill tests are read-only, require no stdout receipt.
  for point in ('locked','before-fsck','after-fsck','repinned','released'):
   observe(r,False,'--fail='+point)
   before=snapshot(r);child=subprocess.Popen([helper,'inspect-packed-observation',r,'--pause='+point],cwd=r,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
   assert select.select([child.stderr],[],[],30)[0] and child.stderr.readline()==f'PAUSED {point}\n'.encode()
   child.kill();out,err=child.communicate(timeout=30);assert not out and snapshot(r)==before
   observe(r)
   rows.append({'name':'actual fail and SIGKILL cut '+point,'refused':True,'subsequent_observe':True})
  # Same-byte inode replacement inside held proof seam, and later historical
  # observation after release (not authoritative current view).
  rr=t/'race';shutil.copytree(r,rr);m=rr/'.pebble';target=file(m,'*.pack')
  child=subprocess.Popen([helper,'inspect-packed-observation',rr,'--pause=after-fsck'],cwd=rr,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
  assert select.select([child.stderr],[],[],30)[0] and child.stderr.readline()==b'PAUSED after-fsck\n'
  replacement=t/'replacement';shutil.copy2(target,replacement);os.replace(replacement,target)
  before=snapshot(rr);out,err=child.communicate(b'x',timeout=120);assert child.returncode==1 and not out and snapshot(rr)==before
  rows.append({'name':'same-byte pack inode replacement after strict fsck','refused':True})
  # Actual native prepared commit failure and explicit old-style recovery.
  asset.write_bytes(seed[:4096]+b'new data'+seed[4104:]);p('add',intent('add3'),'--file','assets/scene.bin');d=intent('commit3');commit(d,3,'--commit-fail=prepare-durable',ok=False)
  err=observe(r,False);rows.append({'name':'actual prepared native commit interruption','refused':True,'diagnostic':err.strip()})
  p('resume-commit',d);final=observe(r);rows.append({'name':'existing native explicit recovery then fresh strict capture','fsck':both_fsck(r),'records':len(final[1]['actual'])})
 report={'verified':True,'scope':'actual guarded historical read-only observation, independent old subset append comparison in Python only; no native append authority, no timing','cases':rows,'helper_sha256':sha(helper.read_bytes()).hex()}
 opts.report.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
