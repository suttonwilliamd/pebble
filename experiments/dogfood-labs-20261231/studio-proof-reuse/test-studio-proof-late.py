"""Actual late pack mutation on both read-only Studio lanes, only disposable copies."""
import hashlib,os,pathlib,re,shutil,subprocess,sys,tempfile,json
P=pathlib.Path
b=P(sys.argv[1]).resolve();c=P(sys.argv[2]).resolve();seed=P(sys.argv[3]).resolve();so=P(sys.argv[4]).resolve();report=P(sys.argv[5])
def snap(root):return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file()}
def run(args,repo,env=None):return subprocess.run(list(map(str,args)),cwd=repo,env=env,capture_output=True,timeout=180)
before=snap(seed);rows=[]
with tempfile.TemporaryDirectory(prefix='studio-proof-late-') as td:
 root=P(td)
 for name,bundle in [('base',b),('candidate',c)]:
  repo=root/name;shutil.copytree(seed/'repo',repo);cli=bundle/'pebble-blood'
  q=run([cli,'head',repo],repo);assert q.returncode==0
  revision=q.stdout.decode().strip().split('\t')[1]
  pack=max((repo/'.pebble').glob('pack-*.pack'),key=lambda x:x.stat().st_size);raw=pack.read_bytes();original=snap(repo)
  env={**os.environ,'LD_PRELOAD':str(so),'PEBBLE_TEST_PACK':str(pack),'PEBBLE_TEST_BYTE':'80'}
  for case,args in [('tree-page',['tree-page',repo,revision,'0','64']),('commit-meta',['commit-meta',repo,revision]),('review-page',['review-page',repo,revision,revision,'0','64'])]:
   q=run([cli,*args],repo,env);assert q.returncode==0,q.stderr
   m=re.search(rb'STUDIO_TEST_PACK count=(\d+) fired=0',q.stderr);assert m,q.stderr
   count=int(m.group(1));assert count>=3
   # After the last actual physical read of the named byte, mutate that byte.
   # A correct query still refuses before output because final pins are fresh.
   q=run([cli,*args],repo,{**env,'PEBBLE_TEST_NTH':str(count)})
   assert q.returncode!=0 and not q.stdout,(name,case,q.returncode,q.stderr)
   assert b'fired=1' in q.stderr,q.stderr
   expected=bytearray(raw);expected[80]^=1;assert pack.read_bytes()==expected
   after=snap(repo);assert {p for p in original.keys()|after.keys() if original.get(p)!=after.get(p)}=={pack.relative_to(repo).as_posix()}
   # Restore test-only exact original bytes before next independent query.
   pack.write_bytes(raw);assert snap(repo)==original
   row={'lane':name,'case':case,'clean_covering_reads':count,'injected_on_final_covering_read':True,'refused_zero_stdout':True,'only_injected_pack_changed':True};rows.append(row);print(row,flush=True)
assert snap(seed)==before;report.write_text(json.dumps(rows,indent=2)+'\n')
print('PASS',len(rows),'actual final-covering-read mutation cases')
