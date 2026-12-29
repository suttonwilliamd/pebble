import argparse,hashlib,json,pathlib as P,subprocess as S,sys,tempfile
p=argparse.ArgumentParser()
for k in ['binary','go','seed','benchmark','out']:p.add_argument('--'+k,type=P.Path,required=True)
a=p.parse_args();sys.path.insert(0,str(a.benchmark));import fixture,verify_raw_history as audit
def run(cmd,cwd,env):
 q=S.run(list(map(str,cmd)),cwd=cwd,env=env,capture_output=True,timeout=180);assert q.returncode==0,(q.args,q.returncode,q.stderr);return q.stdout.decode(),q.stderr.decode()
with tempfile.TemporaryDirectory(prefix='pebble-default-multipart-') as t:
 t=P.Path(t);r=t/'repo';env=fixture.environment(t/'home',t/'tmp');b=a.binary.resolve()
 fixture.prepare_tree(r,a.seed)
 run([b,'init'],r,env);intent=t/'intent';intent.mkdir()
 args=[b,'add',r,intent]
 for f in fixture.select_initial():args+=['--file',f]
 stdout,stderr=run(args,r,env)
 proof=audit.verify(r,a.seed,0,allow_partial=True,check_worktree=False)
 assert proof['staged_file_hash_checks']==66 and proof['historical_file_hash_checks']==0
 assert 'pack new=' in stderr and len([x for x in stderr.splitlines() if x.startswith('pack new=')])==2,stderr
 assert all(fixture.digest(r/f)==h for f,h in audit.fixture_expected(a.seed,0)[0].items())
 g=run([a.go,'fsck'],r,env);n=run([b,'fsck',r],r,env)
 # Replay exact original add intent after later worktree change; stage must
 # retain original exact bytes and verified graph, with no new physical pack.
 canonical=(r/'.pebble/index').read_bytes();asset=r/'assets/scene.bin'
 with asset.open('r+b') as f:f.write(b'\x00'*8)
 retry=run([b,'resume-add',r,intent],r,env);assert (r/'.pebble/index').read_bytes()==canonical and 'reaffirmed=true' in retry[0]
 after=audit.verify(r,a.seed,0,allow_partial=True,check_worktree=False);assert after==proof
 o={'verified':True,'initial_stdout':stdout,'partition_stderr':stderr,'proof':proof,'native_fsck':n[0],'go_fsck':g[0],'retry':retry}
 a.out.write_text(json.dumps(o,indent=2)+'\n');print('PASS full default multi-part stage, 66 exact file hashes, unchanged staged retry, native and Go full fsck')
