#!/usr/bin/env python3
"""Native SHA1 Git pack reader verified against stock Git + independent crafted corruptions."""
import argparse,binascii,select,hashlib,json,os,pathlib,random,struct,subprocess,tempfile,zlib
P=pathlib.Path
p=argparse.ArgumentParser();p.add_argument('--reader',type=P,required=True);p.add_argument('--git',type=P,required=True);p.add_argument('--report',type=P,required=True);p.add_argument('--shim',type=P,required=True);a=p.parse_args()
K={1:'commit',2:'tree',3:'blob',4:'tag'}
def sha1(b):return hashlib.sha1(b).digest()
def oid(k,b):return sha1(f'{K[k]} {len(b)}\0'.encode()+b)
def u32(n):return struct.pack('>I',n)
def call(*args,cwd=None,inp=None,env=None):
 q=subprocess.run(list(map(str,args)),cwd=cwd,input=inp,env=env,capture_output=True,timeout=120);return q
def must(q):
 assert q.returncode==0,(q.args,q.returncode,q.stderr[:500]);return q.stdout
def decode(raw):
 assert len(raw)>=46 and hashlib.sha256(raw[:-32]).digest()==raw[-32:]
 data=memoryview(raw[:-32]);pos=0
 def take(n):
  nonlocal pos
  assert pos+n<=len(data);x=bytes(data[pos:pos+n]);pos+=n;return x
 assert take(10)==b'PBGITPACK\0' and int.from_bytes(take(4),'big')==1
 out={}
 for i in range(int.from_bytes(take(4),'big')):
  k=take(1)[0];h=take(20);n=int.from_bytes(take(8),'big');b=take(n);assert oid(k,b)==h and h.hex() not in out;out[h.hex()]=(K[k],b)
 assert pos==len(data) and list(out)==sorted(out)
 return out
def pack_types(pack,idx):
 count=int.from_bytes(idx[1028:1032],'big');off=1032+count*24
 small=[int.from_bytes(idx[off+i*4:off+i*4+4],'big') for i in range(count)]
 assert not any(v&0x80000000 for v in small)
 return [pack[v]>>4&7 for v in small]
def header(kind,n):
 b=(kind<<4)|(n&15);n>>=4;out=bytearray()
 if n:b|=128
 out.append(b)
 while n:
  b=n&127;n>>=7
  if n:b|=128
  out.append(b)
 return bytes(out)
def pack_pair(records):
 # records: (declared object OID, exact record bytes)
 pack=b'PACK'+u32(2)+u32(len(records));rows=[]
 for h,r in records:
  rows.append((h,binascii.crc32(r)&0xffffffff,len(pack)));pack+=r
 pack+=sha1(pack)
 rows.sort();fan=[0]*256
 for h,c,o in rows:fan[h[0]]+=1
 for i in range(1,256):fan[i]+=fan[i-1]
 idx=b'\xfftOc'+u32(2)+b''.join(u32(x) for x in fan)+b''.join(h for h,c,o in rows)+b''.join(u32(c) for h,c,o in rows)+b''.join(u32(o) for h,c,o in rows)+pack[-20:]
 idx+=sha1(idx);return pack,idx
def ref_delta(base,wire,decl=None):return header(7,len(wire) if decl is None else decl)+base+zlib.compress(wire)
def offset_delta(back,wire):assert back<128;return header(6,len(wire))+bytes([back])+zlib.compress(wire)
def blob(b):return header(3,len(b))+zlib.compress(b)
rows=[]
with tempfile.TemporaryDirectory(prefix='pebble-native-pack-reader-') as td:
 t=P(td);repo=t/'git';repo.mkdir()
 env={**os.environ,'GIT_CONFIG_NOSYSTEM':'1','GIT_CONFIG_GLOBAL':'/dev/null','GIT_AUTHOR_NAME':'Fixture','GIT_AUTHOR_EMAIL':'test@example.invalid','GIT_COMMITTER_NAME':'Fixture','GIT_COMMITTER_EMAIL':'test@example.invalid'}
 def g(*args,inp=None,extra=None):return must(call(a.git,*args,cwd=repo,inp=inp,env={**env,**(extra or {})}))
 g('init','-q','-b','main','--object-format=sha1')
 data=bytearray(random.Random(20261229).randbytes(180000));(repo/'asset').write_bytes(data);(repo/'empty').write_bytes(b'');(repo/'run').write_bytes(b'run\n');(repo/'run').chmod(0o755);(repo/'link').symlink_to('asset')
 for i in range(8):
  if i:
   data[1000*i:1000*i+128]=bytes([i])*128;(repo/'asset').write_bytes(data)
  g('add','.');g('commit','-q','-m',f'edit {i}')
 g('tag','-a','tagged','-m','tag message')
 expected={}
 for line in g('cat-file','--batch-all-objects','--batch-check=%(objectname) %(objecttype) %(objectsize)').splitlines():
  h,k,n=line.decode().split();body=g('cat-file',k,h);assert len(body)==int(n);expected[h]=(k,body)
 def record(name,**kw):
  rows.append({'case':name,'pass':True,**kw});a.report.write_text(json.dumps(rows,indent=2)+'\n')
 def native(name,pack,idx,expected=None):
  d=t/name;d.mkdir();pf=d/'case.pack';ix=d/'case.idx';pf.write_bytes(pack);ix.write_bytes(idx)
  q=call(a.reader,'verify',pf,ix)
  before=(hashlib.sha256(pack).hexdigest(),hashlib.sha256(idx).hexdigest())
  assert (hashlib.sha256(pf.read_bytes()).hexdigest(),hashlib.sha256(ix.read_bytes()).hexdigest())==before
  if expected is None:assert q.returncode!=0 and not q.stdout,(name,q.returncode,q.stderr);record(name,refused=True,reason=q.stderr.decode().strip())
  else:assert q.returncode==0,(name,q.returncode,q.stderr);assert decode(q.stdout)==expected;record(name,objects=len(expected),exact=True)
 for mode in ('ofs','ref'):
  dest=t/mode;dest.mkdir();prefix=dest/'pack'
  args=['pack-objects','--all','--window=50','--depth=20']
  if mode=='ofs':args.append('--delta-base-offset')
  h=g(*args,prefix).decode().strip();pf=dest/('pack-'+h+'.pack');ix=dest/('pack-'+h+'.idx')
  types=pack_types(pf.read_bytes(),ix.read_bytes())
  assert (6 if mode=='ofs' else 7) in types,(mode,types)
  g('verify-pack','-v',ix)
  native('stock-git-'+mode,pf.read_bytes(),ix.read_bytes(),expected)
  record(mode+'-actual-deltas',delta_count=types.count(6 if mode=='ofs' else 7))
 base=b'hello';res=b'helxyz';bh=oid(3,base);rh=oid(3,res);br=blob(base);delta=bytes([5,6,144,3,3,120,121,122])
 for mode,enc in [('ofs',offset_delta(len(br),delta)),('ref',ref_delta(bh,delta))]:
  pack,idx=pack_pair([(bh,br),(rh,enc)]);native('crafted-'+mode,pack,idx,{bh.hex():('blob',base),rh.hex():('blob',res)})
 # Recompute pack and index outer checksums around invalid commands.
 for name,d in [('base-length',bytes([4])+delta[1:]),('copy-bounds',bytes([5,6,145,4,3,3,120,121,122])),('insert-truncated',bytes([5,6,144,3,4,120,121,122])),('zero-command',bytes([5,6,0])),('wrong-result-size',bytes([5,7])+delta[2:])]:
  pack,idx=pack_pair([(bh,br),(rh,ref_delta(bh,d))]);native(name,pack,idx)
 pack,idx=pack_pair([(bh,br),(rh,ref_delta(b'\x01'*20,delta))]);native('external-base',pack,idx)
 pack,idx=pack_pair([(bh,br),(rh,ref_delta(bh,delta,decl=len(delta)+1))]);native('declared-inflate-length',pack,idx)
 pack,idx=pack_pair([(bh,ref_delta(rh,delta)),(rh,ref_delta(bh,delta))]);native('delta-cycle',pack,idx)
 pack,idx=pack_pair([(bh,br),(rh,ref_delta(bh,delta)+b'junk')]);native('compressed-trailing',pack,idx)
 pack,idx=pack_pair([(bh,br),(rh,ref_delta(bh,delta))])
 def resign(x):return x[:-20]+sha1(x[:-20])
 bad=bytearray(idx);bad[1032+40]^=1;native('crc-rehashed',pack,resign(bytes(bad)))
 bad=bytearray(idx);bad[1032+48:1032+52]=bad[1032+52:1032+56];native('duplicate-offset-rehashed',pack,resign(bytes(bad)))
 bad=bytearray(idx);bad[8:12]=u32(1);native('fanout-rehashed',pack,resign(bytes(bad)))
 bad=bytearray(pack);bad[15]^=1;native('pack-checksum',bytes(bad),idx)
 bad=bytearray(idx);bad[-1]^=1;native('index-checksum',pack,bytes(bad))
 native('truncated-index',pack,idx[:-30])
 # Long forward-reference chain: each object resolved once; explicit bound.
 for count in (200,4097):
  recs=[];expected_chain={}
  for j in range(count):
   raw=j.to_bytes(2,'big');h=oid(3,raw);expected_chain[h.hex()]=('blob',raw)
   wire=blob(raw) if j==0 else ref_delta(oid(3,(j-1).to_bytes(2,'big')),bytes([2,2,2])+raw)
   recs.append((h,wire))
  pack2,idx2=pack_pair(list(reversed(recs)))
  native('forward-ref-chain-'+str(count),pack2,idx2,expected_chain if count==200 else None)
 # Test valid v2 large-offset table even with representable small offsets.
 cut=1032+48;table=idx[cut:cut+8];large_idx=idx[:cut]+u32(0x80000000)+table[4:]+int.from_bytes(table[:4],'big').to_bytes(8,'big')+idx[-40:]
 native('explicit-large-offset-table',pack,resign(large_idx),{bh.hex():('blob',base),rh.hex():('blob',res)})
 # Source changed on second physical pack open; no stdout, preserve injected bytes.
 d=t/'race';d.mkdir();pf=d/'case.pack';ix=d/'case.idx';pf.write_bytes(pack);ix.write_bytes(idx)
 proc=subprocess.Popen([str(a.reader),'verify',str(pf),str(ix)],env={**os.environ,'LD_PRELOAD':str(a.shim),'PB_STATUS_TEST_PAUSE_NAME':'case.pack','PB_STATUS_TEST_PAUSE_COUNT':'2'},stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 try:
  assert select.select([proc.stderr],[],[],30)[0] and proc.stderr.readline()==b'STATUS-PAUSED\n'
  changed=bytearray(pf.read_bytes());changed[15]^=1;pf.write_bytes(changed)
  out,err=proc.communicate(b'x',timeout=30)
  assert proc.returncode!=0 and not out and pf.read_bytes()==changed and ix.read_bytes()==idx,(proc.returncode,out,err)
  record('late-pack-source-race',refused=True,external_change_preserved=True)
 finally:
  if proc.poll() is None:proc.kill();proc.communicate()
print(len(rows),'verified actual pack cases')
