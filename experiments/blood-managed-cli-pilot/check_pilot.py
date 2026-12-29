#!/usr/bin/env python3
"""Opt-in native managed pilot: actual CLI entry point, independent canonical oracle."""
import argparse,hashlib,json,os,pathlib as P,random,shutil,subprocess as S,tempfile
import segment_oracle as so
p=argparse.ArgumentParser();p.add_argument('binary',type=P.Path);p.add_argument('--v2-bundle',type=P.Path,required=True);p.add_argument('--go-reference',type=P.Path,required=True);p.add_argument('--work',type=P.Path,required=True);p.add_argument('--report',type=P.Path,required=True);a=p.parse_args()
exe=a.binary.resolve();v2=(a.v2_bundle/'pebble-blood').resolve();go=a.go_reference.resolve();checks=[]
def run(*args,ok=True,cwd=None,binary=exe):
 q=S.run([binary,*map(str,args)],cwd=cwd,capture_output=True,timeout=90)
 assert (q.returncode==0)==ok,(q.args,q.returncode,q.stdout[:200],q.stderr[:400]);return q.stdout
def snapshot(d):
 return [(str(x.relative_to(d)),x.lstat().st_mode,x.read_bytes() if x.is_file() and not x.is_symlink() else os.readlink(x) if x.is_symlink() else b'') for x in sorted(d.rglob('*'))]
def refuse_nochange(repo,*args,binary=exe,cwd=None):
 before=snapshot(repo);run(*args,ok=False,cwd=cwd,binary=binary);assert snapshot(repo)==before
def pin(out):return bytes.fromhex(out.decode().split()[0])
def expect(repo,token,xs,id,prev,req):
 so.check_physical(repo,xs,id,prev,req,token)
 for label,b in xs.items():assert run('export-pinned',repo,token.hex(),label)==b
 assert run('scrub',repo,token.hex()).decode().splitlines()==[f'{k} {so.sha(v).hex()}' for k,v in sorted(xs.items())]
a.work.mkdir(parents=True,exist_ok=True)
with tempfile.TemporaryDirectory(dir=a.work,prefix='pilot-') as temp:
 root=P.Path(temp);repo=root/'managed';sources=root/'inputs';sources.mkdir()
 assert b'NOT ordinary Pebble' in run('--help') and b'absolute-new-directory' in run('help')
 out=run('init',repo);assert out.startswith(b'INITIALIZED ');id=bytes.fromhex(out.decode().split()[1])
 assert (repo/'EXPERIMENT').read_bytes()==b'PBMF-MANAGED-v5\0'+id
 assert (repo/'.pebble/format').read_bytes()==b'pebble-managed-experimental 5\n'
 assert (repo.stat().st_mode&0o777)==0o700 and not (repo/'HEAD').exists()
 assert not list(root.glob('.pebble-managed-init-*'));refuse_nochange(repo,'status',repo,'0'*64);checks.append('exclusive native init and format discriminator')
 refuse_nochange(repo,'init',repo)
 existing=root/'existing';existing.mkdir();(existing/'valuable').write_bytes(b'keep')
 refuse_nochange(existing,'init',existing)
 git=root/'gitrepo';git.mkdir();S.run(['git','-C',str(git),'init','-q'],check=True,capture_output=True);(git/'child').mkdir()
 refuse_nochange(git,'init',git/'child'/'managed')
 pointer=root/'git-pointer';pointer.mkdir();(pointer/'.git').write_text('gitdir: elsewhere\n');refuse_nochange(pointer,'init',pointer/'managed')
 old=root/'v2repo';old.mkdir();(old/'.pebble').mkdir();(old/'.pebble/format').write_text('pebble-format 2\n')
 refuse_nochange(old,'init',old/'managed')
 refuse_nochange(repo,'init',repo/'nested')
 alias=root/'alias';alias.symlink_to(existing,target_is_directory=True)
 assert not run('init',alias/'managed',ok=False) and not (existing/'managed').exists()
 assert not run('init',str(root/'existing')+'/../bad',ok=False) and not (root/'bad').exists()
 assert not run('init','relative',ok=False,cwd=root) and not (root/'relative').exists()
 checks.append('existing/ancestor/symlink/dotdot/relative refused without change')
 # Actual v2 CLI bundle must reject unsupported format before mutation.
 for args in [('init',),('discover',),('status',repo),('fsck',repo)]:
  refuse_nochange(repo,*args,binary=v2,cwd=repo)
 for args in [('init',),('status',),('fsck',),('log',)]:
  refuse_nochange(repo,*args,binary=go,cwd=repo)
 checks.append('normal Blood v2 and frozen Go reference refuse pilot format without mutation')
 # Invalid source types and duplicate / unsupported labels before enrollment.
 xa=random.Random(44).randbytes(65536+7);xb=random.Random(45).randbytes(65536+11);xc=b''
 for f,b in [('a',xa),('b',xb),('empty',xc)]: (sources/f).write_bytes(b)
 (sources/'link').symlink_to(sources/'a');os.link(sources/'b',sources/'hard')
 refuse_nochange(repo,'enroll-files',repo,'a',sources/'link')
 sl=root/'source-link';sl.symlink_to(sources,target_is_directory=True);refuse_nochange(repo,'enroll-files',repo,'a',sl/'a')
 refuse_nochange(repo,'enroll-files',repo,'a','relative-input')
 badarg=S.run([os.fsencode(exe),b'enroll-files',os.fsencode(repo),b'invalid-\xff',os.fsencode(sources/'a')],capture_output=True,timeout=10);assert badarg.returncode and b'UTF-8' in badarg.stderr
 refuse_nochange(repo,'enroll-files',repo,'b',sources/'hard')
 (sources/'hard').unlink()
 os.mkfifo(sources/'fifo')
 refuse_nochange(repo,'enroll-files',repo,'a',sources/'fifo')
 refuse_nochange(repo,'enroll-files',repo,'A',sources/'a','a',sources/'b')
 refuse_nochange(repo,'enroll-files',repo,'../escape',sources/'a')
 refuse_nochange(repo,'enroll-files',repo,'a',sources/'a','a/b',sources/'b')
 refuse_nochange(repo,'enroll-files',repo,'a',sources/'a','a',sources/'b')
 checks.append('selected input type, alias, traversal and conflict refusal')
 xs={'assets/a':xa,'assets/b':xb,'src/empty':xc};req=so.enroll(xs)
 t0=pin(run('enroll-files',repo,'src/empty',sources/'empty','assets/b',sources/'b','assets/a',sources/'a'))
 expect(repo,t0,xs,id,so.Z,req)
 assert pin(run('enroll-files',repo,'assets/a',sources/'a','assets/b',sources/'b','src/empty',sources/'empty'))==t0
 assert b'MANAGED current' in run('status',repo,t0.hex())
 assert len(run('log',repo,t0.hex()).splitlines())==2;checks.append('enroll unordered explicit files and exact retry, pinned exports')
 rawrepo=root/'raw-enroll';rid=bytes.fromhex(run('init',rawrepo).decode().split()[1]);(sources/'enrollreq').write_bytes(req);rt=pin(run('enroll-request',rawrepo,sources/'enrollreq'));expect(rawrepo,rt,xs,rid,so.Z,req);assert pin(run('enroll-request',rawrepo,sources/'enrollreq'))==rt;checks.append('canonical raw enrollment option exact history and retry')
 # Patch across leaf boundary, unordered asset pairs, caller exact pin.
 (sources/'edit1').write_bytes(b'Q'*9);(sources/'edit2').write_bytes(b'R'*8)
 rows=[('assets/a',65533,b'Q'*9),('assets/b',10,b'R'*8)]
 args=('patch-files',repo,t0.hex(),'assets/b','10',sources/'edit2','assets/a','65533',sources/'edit1')
 t1=pin(run(*args));ys=dict(xs)
 for label,o,b in rows:ys[label]=ys[label][:o]+b+ys[label][o+len(b):]
 expect(repo,t1,ys,id,t0,so.patch(rows));assert pin(run(*args))==t1
 assert b'MANAGED historical' in run('status',repo,t0.hex()) and b'MANAGED current' in run('status',repo,t1.hex())
 assert run('export-pinned',repo,t0.hex(),'assets/a')==xa
 assert run('diff-pinned',repo,t0.hex(),t1.hex()).decode().splitlines()[1:]==['assets/a 65533 9','assets/b 10 8']
 assert len(run('log',repo,t1.hex()).splitlines())==3
 checks.append('atomic cross-leaf patch exact retry old pin metadata and all history')
 # Refuse stale conflicting request, unsupported operations, malformed offsets and inputs.
 (sources/'different').write_bytes(b'Z')
 for x in [('patch-files',repo,t0.hex(),'assets/a','0',sources/'different'),('patch-files',repo,t1.hex(),'assets/a','01',sources/'different'),('patch-files',repo,t1.hex(),'assets/a','-1',sources/'different'),('patch-files',repo,t1.hex(),'assets/a','134217729',sources/'different'),('patch-files',repo,t1.hex(),'assets/a',str(len(xa)),sources/'different'),('patch-files',repo,t1.hex(),'missing','0',sources/'different'),('patch-files',repo,t1.hex(),'assets/a','0',sources/'link'),('patch-files',repo,t1.hex(),'assets/a','0',sources/'empty'),('patch-files',repo,t1.hex(),'assets/a','0',sources/'different','assets/a','1',sources/'different'),('patch-request',repo,t1.hex(),sources/'different'),('patch',repo,t1.hex(),sources/'different','pause-segment-staged'),('status',repo,'f'*64),('log',repo,'f'*64),('checkout',repo,t1.hex())]:
  refuse_nochange(repo,*x)
 checks.append('unsupported operations, malformed ranges, stale pins and fault hooks refused')
 # Native raw request API, exact immutable history and payload.
 r=so.patch([('assets/a',5,b'R')]);(sources/'request').write_bytes(r)
 t2=pin(run('patch-request',repo,t1.hex(),sources/'request'));zs=dict(ys);zs['assets/a']=ys['assets/a'][:5]+b'R'+ys['assets/a'][6:]
 expect(repo,t2,zs,id,t1,r);assert pin(run('patch-request',repo,t1.hex(),sources/'request'))==t2
 checks.append('raw exact request option, idempotent retry')
 # External sources and v2 repo unchanged.
 assert (sources/'a').read_bytes()==xa and (sources/'b').read_bytes()==xb
 # Refuse missing/forged format, linked repo path, and prior fixture marker.
 cp=root/'broken';shutil.copytree(repo,cp);(cp/'.pebble/format').write_text('pebble-format 2\n')
 refuse_nochange(cp,'status',cp,t2.hex())
 cp2=root/'fixture';shutil.copytree(repo,cp2);(cp2/'EXPERIMENT').write_bytes(b'PBMF-FIXTURE-v5\0'+id)
 refuse_nochange(cp2,'status',cp2,t2.hex())
 linkrepo=root/'linkedrepo';linkrepo.symlink_to(repo,target_is_directory=True)
 refuse_nochange(repo,'status',linkrepo,t2.hex())
 refuse_nochange(repo,'status',str(root/'existing')+'/../managed',t2.hex())
 checks.append('wrong format, fixture and symbolic aliases refused')
 # Full actual 16 MiB x2 + source, six native CLI snapshots.
 big=root/'big';bid=bytes.fromhex(run('init',big).decode().split()[1]);seed=random.Random(20261228).randbytes(16<<20)
 data={'assets/a.bin':seed,'assets/b.bin':bytes(v^0x5a for v in seed),'src/code.txt':b'x'*4096}
 bfiles=[]
 for p,b in sorted(data.items()):
  f=sources/p.replace('/','_');f.write_bytes(b);bfiles.extend([p,f])
 bt=pin(run('enroll-files',big,*bfiles));expect(big,bt,data,bid,so.Z,so.enroll(data));states=[(bt,data)]
 for i in range(1,6):
  off=(len(seed)//5*i+4096)%(len(seed)-4096);rows=[(p,off,bytes(v^0xa5 for v in data[p][off:off+4096])) for p in ('assets/a.bin','assets/b.bin')]+[('src/code.txt',i,b'y')]
  argv=[];nextdata=dict(data)
  for p,o,b in rows:
   f=sources/('big-'+p.replace('/','_'));f.write_bytes(b);argv.extend([p,str(o),f]);nextdata[p]=data[p][:o]+b+data[p][o+len(b):]
  old=bt;bt=pin(run('patch-files',big,old.hex(),*argv));expect(big,bt,nextdata,bid,old,so.patch(rows));data=nextdata;states.append((bt,data))
 for token,x in states:
  for p,b in x.items():assert run('export-pinned',big,token.hex(),p)==b
 checks.append('actual 2x16MiB+source, 6 snapshots and 18 historical raw files')
 for args in [('init',),('discover',),('status',big),('fsck',big)]:
  refuse_nochange(big,*args,binary=v2,cwd=big)
 for args in [('init',),('status',),('fsck',),('log',)]:
  refuse_nochange(big,*args,binary=go,cwd=big)
 checks.append('normal Blood v2 and frozen Go no mutation on populated pilot')
a.report.write_text(json.dumps({'verified':True,'checks':checks,'binary_sha256':so.sha(exe.read_bytes()).hex(),'v2_launcher_sha256':so.sha(v2.read_bytes()).hex(),'go_reference_sha256':so.sha(go.read_bytes()).hex()},indent=2)+'\n')
print(len(checks),'pilot groups passed')
