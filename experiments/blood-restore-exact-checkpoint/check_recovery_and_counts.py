#!/usr/bin/env python3
"""Untimed equality/corruption/recovery tests + optional diagnostic I/O counts.
All mutation takes place in fresh synthetic copies; never use real repositories.
"""
import argparse, hashlib, json, os, pathlib, shutil, subprocess, tempfile, sys, selectors
P=pathlib.Path
ap=argparse.ArgumentParser();ap.add_argument('--old',type=P,required=True);ap.add_argument('--new',type=P,required=True);ap.add_argument('--out',type=P,required=True);ap.add_argument('--source-history',type=P,required=True);ap.add_argument('--interposer',type=P,required=True);a=ap.parse_args()
a.out.mkdir(parents=True,exist_ok=False)
result={'tests':[],'counts':{}}
def run(b,*args,expect=0,env=None,cwd=None):
 p=subprocess.run([str(b),*map(str,args)],capture_output=True,env=env,cwd=cwd,timeout=120)
 assert p.returncode==expect,(args,p.returncode,p.stdout,p.stderr)
 return p
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def stable_meta(r):
 m=r/'.pebble';return {p.relative_to(m).as_posix():sha(p) for p in m.rglob('*') if p.is_file() and not p.is_symlink() and not p.name.endswith('.guard') and not p.relative_to(m).as_posix().startswith('worktree-')}
def record(name):result['tests'].append(name);(a.out/'results.json').write_text(json.dumps(result,indent=2)+'\n')
def pause(b,repo,seam):
 p=subprocess.Popen([b,'restore',repo,'HEAD','outer/file',f'--pause={seam}'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 with selectors.DefaultSelector() as s:
  s.register(p.stdout,selectors.EVENT_READ);assert s.select(timeout=30),seam
 assert p.stdout.readline()==f'PAUSED {seam}\n'.encode()
 return p
with tempfile.TemporaryDirectory(prefix='pebble-test-same-root-') as tmp:
 root=P(tmp);t=root/'template';t.mkdir();(t/'outer').mkdir();(t/'outer/file').write_bytes(b'older bytes\x00');(t/'outer/file').chmod(0o644)
 run(a.old,'init',cwd=t);ai=root/'add0';ai.mkdir();run(a.old,'add',t,ai,'--file','outer/file');ci=root/'commit0';ci.mkdir();identity=['Test','qa@example.invalid','Test','qa@example.invalid','1700000000','0','+0000','initial'];run(a.old,'commit',t,ci,*identity)
 (t/'outer/file').write_bytes(b'new bytes\xff');(t/'outer/file').chmod(0o644);ai=root/'add1';ai.mkdir();run(a.old,'add',t,ai,'--file','outer/file');ci=root/'commit1';ci.mkdir();run(a.old,'commit',t,ci,*identity[:-1],'second');(t/'outer/file').write_bytes(b'dirty bytes');(t/'untracked').write_bytes(b'untouched')
 for mode,b in [('old',a.old),('new',a.new)]:
  # Same root and actual ancestor differ; prove both selected target bytes/mode
  for revision,want,modebits in [('HEAD',b'new bytes\xff',0),('HEAD~1',b'older bytes\x00',0)]:
   r=root/(mode+'-'+revision);shutil.copytree(t,r);before=stable_meta(r);run(b,'restore',r,revision,'outer/file');assert (r/'outer/file').read_bytes()==want and ((r/'outer/file').stat().st_mode&0o111)==modebits;assert stable_meta(r)==before and not (r/'.pebble/worktree-journal').exists() and (r/'untracked').read_bytes()==b'untouched';record(f'{mode}:{revision}:exact')
  # Fresh corruption gate before journal, at first mutation checkpoint, and
  # after installation. Restore physical bytes before recovery; no fake success.
  for seam,want_rc,want_journal,want_live in [('journal-publish',1,False,b'dirty bytes'),('retain',3,True,b'dirty bytes'),('complete',3,True,b'new bytes\xff')]:
   r=root/(mode+'-'+seam);shutil.copytree(t,r);before=stable_meta(r);p=pause(b.parent/'pebble-nestedrestore',r,seam)
   pack=sorted((r/'.pebble').glob('pack-*.pack'))[0];original=pack.read_bytes();broken=bytearray(original);broken[len(broken)//2]^=1;pack.write_bytes(broken)
   stdout,stderr=p.communicate(b'\n',timeout=30);assert p.returncode==want_rc,(seam,p.returncode,stdout,stderr);assert (r/'outer/file').read_bytes()==want_live and (r/'.pebble/worktree-journal').exists()==want_journal
   pack.write_bytes(original)
   if want_journal:run(b,'recover-nested',r);assert (r/'outer/file').read_bytes()==b'new bytes\xff'
   assert stable_meta(r)==before and not (r/'.pebble/worktree-journal').exists();record(f'{mode}:{seam}:pack-corruption-refused')
# Independently clone same actual synthetic 6 revision fixture for counts.
# No release timing; libc wrapper counters only, no comparisons of elapsed.
for mode,b in [('old',a.old),('new',a.new)]:
 r=a.out/mode;shutil.copytree(a.source_history,r);asset=r/'assets/scene.bin';expected=sha(asset);before=stable_meta(r)
 with asset.open('r+b') as f:f.seek(123);f.write(b'corruption to restore')
 profile=a.out/f'{mode}-restore.json';env=os.environ.copy();env.update(LD_PRELOAD=str(a.interposer),PEBBLE_IO_PROFILE=str(profile));run(b,'restore',r,'HEAD','assets/scene.bin',env=env)
 assert sha(asset)==expected and stable_meta(r)==before and not (r/'.pebble/worktree-journal').exists();d=json.loads(profile.read_text());result['counts'][mode]={'pack_reads':sum(x['bytes'] for k,x in d.items() if k in ('pread/pack_data','read/pack_data')),'pack_preads':d.get('pread/pack_data',{}).get('calls',0),'pack_opens':sum(x['calls'] for k,x in d.items() if k in ('open/pack_data','openat/pack_data')),'fsync_calls':sum(x['calls'] for k,x in d.items() if k.startswith('fsync/'))};record(f'{mode}:large-profiled:exact')
print(json.dumps(result,indent=2))
