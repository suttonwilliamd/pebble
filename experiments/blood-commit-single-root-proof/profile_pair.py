#!/usr/bin/env python3
import argparse,hashlib,json,os,pathlib,shutil,subprocess,sys
P=pathlib.Path;p=argparse.ArgumentParser()
for k in ('base','candidate','template','seed','benchmark','go','shim','out'):p.add_argument('--'+k,type=P,required=True)
a=p.parse_args();sys.path.insert(0,str(a.benchmark));import fixture,verify_raw_history as audit
a.out.mkdir();rows={};ref=None
for name,b in [('base',a.base),('candidate',a.candidate)]:
 root=a.out/name;root.mkdir();repo=root/'repo';shutil.copytree(a.template,repo);ci=root/'intent';ci.mkdir();env=fixture.environment(root/'home',root/'tmp');env.update(LD_PRELOAD=str(a.shim),PEBBLE_IO_PROFILE=str(a.out/(name+'.json')));q=subprocess.run([str(b),'commit',str(repo),str(ci),*fixture.identity(5,'edit 5')],cwd=repo,env=env,capture_output=True,timeout=180);assert q.returncode==0,(q.returncode,q.stderr);assert b'file_syncs=32 directory_syncs=6' in q.stdout
 r=audit.verify(repo,a.seed,5);assert r['historical_file_hash_checks']==396;m={p.relative_to(repo/'.pebble').as_posix():hashlib.sha256(p.read_bytes()).hexdigest()for p in (repo/'.pebble').rglob('*')if p.is_file() and not p.is_symlink() and not p.name.endswith('.guard') and not p.relative_to(repo/'.pebble').as_posix().startswith('worktree-')};ref=ref or m;assert m==ref;env2=fixture.environment(root/'verify-home',root/'verify-tmp');g=subprocess.run([str(a.go),'fsck'],cwd=repo,env=env2,capture_output=True,timeout=90);assert g.returncode==0;rows[name]={'verified':True,'historical_hashes':396,'stdout':q.stdout.decode(),'fsck':g.stdout.decode(),'profile':json.loads((a.out/(name+'.json')).read_text())};(a.out/'results.json').write_text(json.dumps(rows,indent=2)+'\n');shutil.rmtree(root)
for k in ('pread/pack_data','openat/pack_data','fsync/pack_data','fsync/directory'):
 print(k,rows['base']['profile'][k],rows['candidate']['profile'][k])
