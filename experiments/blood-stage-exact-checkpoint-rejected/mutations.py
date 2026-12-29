#!/usr/bin/env python3
"""Fresh synthetic exact-intent mutation/refusal against both release binaries."""
import argparse,hashlib,json,os,pathlib,shutil,subprocess,tempfile
P=pathlib.Path
p=argparse.ArgumentParser();p.add_argument('--baseline',type=P,required=True);p.add_argument('--candidate',type=P,required=True);p.add_argument('--bundle',type=P,required=True);p.add_argument('--out',type=P,required=True);a=p.parse_args()
def sha(b):return hashlib.sha256(b).hexdigest()
def state(r):return {x.relative_to(r).as_posix():sha(x.read_bytes()) for x in r.rglob('*') if x.is_file() and not x.name.endswith('.guard')}
rows=[]
with tempfile.TemporaryDirectory(prefix='pebble-checkpoint-mutations-') as d:
 d=P(d); variants={}
 for name,exe in [('baseline',a.baseline),('candidate',a.candidate)]:
  b=d/(name+'-bundle');shutil.copytree(a.bundle,b);shutil.copy2(exe,b/'pebble-native-add');variants[name]=b/'pebble-blood'
 def run(bin,r,*args): return subprocess.run([str(bin),*map(str,args)],cwd=r,capture_output=True,timeout=45)
 base=d/'base';base.mkdir(); b=variants['baseline'];assert run(b,base,'init').returncode==0
 (base/'a').write_bytes(b'old-content');(base/'b').write_bytes(b'second-file'); idir=d/'initial-add';idir.mkdir();res=run(b,base,'add',base,idir,'--file','a','--file','b');assert res.returncode==0,res.stderr
 ci=d/'initial-commit';ci.mkdir();res=run(b,base,'commit',base,ci,'Fixture','fixture@example.invalid','Fixture','fixture@example.invalid','1767000000','0','+0000','base');assert res.returncode==0,res.stderr
 for mode,bin in variants.items():
  for change in ('working-byte','mode','marker','valid-new-head','competing-index','pack-byte','rehashed-forged-batch','installed-retry'):
   r=d/(mode+'-'+change);shutil.copytree(base,r);intent=d/(mode+'-intent-'+change);intent.mkdir();(r/'a').write_bytes(b'new-content')
   res=run(bin,r,'add',r,intent,'--file','a','--fail=after-stage' if change=='installed-retry' else '--fail=after-bundle');assert res.returncode!=0 and (intent/'intent.bin').is_file(),res.stderr
   m=r/'.pebble';pfile=intent/'intent.bin';original=pfile.read_bytes()
   if change=='working-byte':
    f=r/'a';st=f.stat();f.write_bytes(b'bad-content');os.utime(f,ns=(st.st_atime_ns,st.st_mtime_ns))
   elif change=='mode':(r/'a').chmod(0o755)
   elif change=='marker':(m/'format').write_bytes(b'pebble-format 2\nrequires filesystem-v1\n')
   elif change=='valid-new-head':
    branch=next((m/'refs').glob('*.ref'));wire=branch.read_bytes();n=int.from_bytes(wire[:4],'big');assert wire[4:4+n]==b'heads/main';name=b'heads/alternate';(m/'refs'/f'{sha(name)}.ref').write_bytes(len(name).to_bytes(4,'big')+name+wire[4+n:]);(m/'HEAD').write_bytes(b'ref: heads/alternate\n')
   elif change=='competing-index':
    other=d/(mode+'-competitor');other.mkdir();(r/'b').write_bytes(b'new-secondary');q=run(bin,r,'add',r,other,'--file','b');assert q.returncode==0,q.stderr
   elif change=='pack-byte':
    pack=next(m.glob('pack-*.pack'));st=pack.stat();raw=bytearray(pack.read_bytes());raw[-33]^=1;pack.write_bytes(raw);os.utime(pack,ns=(st.st_atime_ns,st.st_mtime_ns))
   elif change=='rehashed-forged-batch':
    n=int.from_bytes(original[40:48],'big');plan=original[56:56+n];batch=bytearray(original[56+n:-32]);old=sha(batch).encode();batch[-1]^=1;new=sha(batch).encode();assert old in plan;plan=plan.replace(old,new);body=original[:56]+plan+batch;pfile.write_bytes(body+hashlib.sha256(body).digest())
   elif change=='installed-retry':(r/'a').write_bytes(b'later-edits')
   before=state(r);intent_before=pfile.read_bytes();q=run(bin,r,'resume-add',r,intent)
   assert state(r)==before and pfile.read_bytes()==intent_before,(mode,change,'unexpected mutation')
   if change=='installed-retry':assert q.returncode==0 and b'reaffirmed=true' in q.stdout,(q.stdout,q.stderr)
   else:assert q.returncode!=0,(mode,change,q.stdout,q.stderr)
   rows.append({'mode':mode,'case':change,'verified':True,'exit':q.returncode,'stdout':q.stdout.decode(),'stderr':q.stderr.decode()});print(mode,change,q.returncode,flush=True)
a.out.write_text(json.dumps({'verified':True,'cases':rows},indent=2)+'\n')
