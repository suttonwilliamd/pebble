#!/usr/bin/env python3
"""Use the 400-file verified disposable Git seed; original untouched."""
import hashlib,json,pathlib,shutil,statistics,subprocess,sys,tempfile,time
P=pathlib.Path;base=P(__file__).resolve().parent;bundle=P(sys.argv[1]).resolve();seed=P(sys.argv[2]).resolve();report=P(sys.argv[3])
manifest=json.loads((seed/'snapshot-manifest.json').read_text());assert manifest['verified_committed_content'] and len(manifest['files'])==400
def bits(root):return {str(x.relative_to(root)):hashlib.sha256(x.read_bytes()).hexdigest() for x in root.rglob('*') if x.is_file()}
def run(args,cwd,ok=True):
 t=time.monotonic_ns();r=subprocess.run(list(map(str,args)),cwd=cwd,capture_output=True,timeout=180);elapsed=(time.monotonic_ns()-t)/1e6
 assert (r.returncode==0)==ok,(r.args,r.returncode,r.stdout[-1000:],r.stderr[-1000:])
 return r.stdout,elapsed
before=bits(seed);cli=bundle/'pebble-blood'
with tempfile.TemporaryDirectory(prefix='studio-real-') as tmp:
 dest=P(tmp)/'copy';shutil.copytree(seed,dest);repo=dest/'repo';root=P(tmp)
 first=run([cli,'head',repo],repo)[0].decode().strip().split('\t')[1]
 original=bits(dest)
 times=[];entries=[];start=0
 while True:
  text,ms=run([cli,'tree-page',repo,first,str(start),'64'],repo);times.append(ms)
  d={}
  for ln in text.decode().splitlines():
   r=ln.split('\t')
   if r[0]=='entry':entries.append(r)
   else:d[r[0]]=r[1]
  assert d['total']=='400' and d['revision']==first
  if d['next']=='none':break
  start=int(d['next'])
 expected={m['path']:(m['bytes'],'1' if m['git_mode']=='100755' else '0') for m in manifest['files']}
 actual={bytes.fromhex(e[1]).decode():(int(e[4]),e[2]) for e in entries}
 assert actual==expected and len(entries)==400 and bits(dest)==original
 print('PASS actual 400-file tree pages, exact path/length/mode witnesses, no writes',flush=True)
 # Two independent selected changes: normal nested project, one removed one added.
 doc=next(m['path'] for m in manifest['files'] if m['path'].endswith('.md') and m['bytes']<16000)
 deleted=next(m['path'] for m in manifest['files'] if m['path'].endswith('.md') and m['path']!=doc and m['bytes']<16000)
 new='studio-test-new.bin';data=(repo/doc).read_bytes()+b'\nControlled new revision.\n';(repo/doc).write_bytes(data);(repo/deleted).unlink();(repo/new).write_bytes(b'\x00\xff')
 add=root/'add';add.mkdir(mode=0o700);commit=root/'commit';commit.mkdir(mode=0o700)
 run([cli,'add',repo,add,'--file',doc,'--file',new,'--delete',deleted],repo)
 run([cli,'commit',repo,commit,'Fixture','fixture@example.invalid','Fixture','fixture@example.invalid','1800000001','0','+0000','actual Studio review'],repo)
 second=run([cli,'head',repo],repo)[0].decode().strip().split('\t')[1]
 original=bits(dest)
 review,review_ms=run([cli,'review-page',repo,first,second,'0','64'],repo)
 d={};changes={}
 for ln in review.decode().splitlines():
  r=ln.split('\t')
  if r[0]=='change':changes[bytes.fromhex(r[1]).decode()]=r
  else:d[r[0]]=r[1]
 assert d['total']=='3' and d['unchanged']=='398' and set(changes)=={doc,deleted,new}
 assert changes[doc][2]=='content' and changes[doc][10]==hashlib.sha256(data).hexdigest()
 assert changes[deleted][2]=='removed' and changes[new][2]=='added' and changes[new][10]==hashlib.sha256(b'\x00\xff').hexdigest()
 assert bits(dest)==original;run([cli,'fsck',repo],repo);assert bits(dest)==original
 assert bits(seed)==before
 print('PASS actual independently verified review of three changes, original seed/other paths untouched; fsck',flush=True)
 report.write_text(json.dumps({'source_git_commit':manifest['source_git_commit'],'files':400,'tree_pages':len(times),'tree_page_elapsed_ms':times,'median_ms':statistics.median(times),'review_page_elapsed_ms':review_ms,'old':first,'new':second,'reviewed_paths':3,'unchanged':398,'verified_read_only':True,'verified_seed_unchanged':True},indent=2)+'\n')
