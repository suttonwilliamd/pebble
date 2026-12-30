#!/usr/bin/env python3
"""Independent raw-history audit and paired ordinary ADD diagnostic/timing. Disposable repos only."""
import hashlib, json, os, pathlib, random, re, resource, shutil, statistics, subprocess as S, sys, time
import fixture, verify_raw_history as audit
P=pathlib.Path; folder=P(__file__).resolve().parent; root=folder.parent; out=folder/'result-dec30-reader-verified'; out.mkdir(); seed=out/'seed.bin';seed.write_bytes(random.Random(fixture.SEED).randbytes(16<<20));assert fixture.digest(seed)=='7308d10c21d77e99446deae2aec2b7a174b7bb38587916c0a94051a2b8c12993'.lower(),fixture.digest(seed)
base=root/'base-bundle'/'pebble-blood';cand=root/'add-candidate-bundle'/'pebble-blood';go=root/'go-verified-reader';io=folder/'io.so'; env=fixture.environment(out/'home',out/'temp')
selection=['assets/scene.bin','src/file000.py']; pairs=6

def run(argv,cwd,diagnostic=False):
 e={**env};
 if diagnostic:e['LD_PRELOAD']=str(io)
 r0=resource.getrusage(resource.RUSAGE_CHILDREN);t=time.perf_counter_ns();p=S.run([str(x) for x in argv],cwd=cwd,env=e,capture_output=True,timeout=180);wall=(time.perf_counter_ns()-t)/1e9;r1=resource.getrusage(resource.RUSAGE_CHILDREN)
 assert p.returncode==0,(argv,p.returncode,p.stdout[-500:],p.stderr[-500:]);return p.stdout,p.stderr,{'cpu_s':r1.ru_utime+r1.ru_stime-r0.ru_utime-r0.ru_stime,'wall_s':wall}
def add(cli,repo,intent,files,diag=False):
 intent.mkdir(mode=0o700);args=[cli,'add',repo,intent];
 for f in files:args+=['--file',f]
 stdout,stderr,t=run(args,repo,diag);assert b'OK staged' in stdout,(stdout,stderr); return stdout,stderr,t
def commit(repo,intent,rev):
 intent.mkdir(mode=0o700);out,err,t=run([base,'commit',repo,intent,*fixture.identity(rev,'initial' if rev==0 else f'edit {rev}')],repo);m=re.search(rb'\bcommit=(pv2:commit:sha256:[0-9a-f]{64})\b',out);assert m,out;return m.group(1).decode()
def physical(repo):
 m=repo/'.pebble'; return {str(p.relative_to(m)):fixture.digest(p) for p in sorted(m.rglob('*')) if p.is_file() and (p.name in ('format','HEAD','index','pack-catalog') or re.fullmatch('pack-[a-f0-9]{64}\\.(idx|pack)',p.name) or p.parent.name=='refs')}
def fsck(repo):
 for args in ([base,'fsck',repo],[go,'fsck']):run(args,repo)
def independent(repo,rev,partial=False):
 r=audit.verify(repo,seed,rev,allow_partial=partial,check_worktree=False);assert r['verified'];return r

def io_result(stderr):
 assert b'ATR_IO_INVALID' not in stderr; records=[json.loads(line[len(b'ATR_IO '):]) for line in stderr.splitlines() if line.startswith(b'ATR_IO ')]; relevant=[r for r in records if r['exe']=='pebble-native-add'];assert relevant and len([r for r in relevant if r['name']=='TOTAL'])==1;total=next(r for r in relevant if r['name']=='TOTAL');packs=[r for r in relevant if r['name'].endswith('.pack')];assert packs and len({r['name'] for r in packs})==len(packs);return {'pack_read_bytes':sum(r['read_bytes'] for r in packs),'pack_opens':sum(r['opens'] for r in packs),'total':total,'records':relevant}

# One exact native five-revision history; no precomputed staging or commit.
# Reuse the prior exact immutable 5-commit source; original strict Go timed
# out after 180s. Independently qualify with the previously reviewed Go
# session verifier revision 5e32fde (not a frozen-master fsck claim).
source=folder/'result-dec30-qualified'/'source'
assert fixture.digest(folder/'result-dec30-qualified'/'seed.bin')==fixture.digest(seed)
source_audit=independent(source,4);fsck(source);assert source_audit['historical_file_hash_checks']==330;source_physical=physical(source)
# Reuse source as immutable control, independent copies with different physical IDs.
records=[]
def pair(label,diag,order):
 pair={};expected=None;expected_stage=None;expected_commit=None;expected_batch=None
 for name in order:
  cli=base if name=='base' else cand;w=out/f'{label}-{name}';w.mkdir();repo=w/'repo';shutil.copytree(source,repo);assert physical(repo)==source_physical
  fixture.change(repo,5,seed.stat().st_size);(repo/'src/file001.py').write_bytes(b'dirty unselected fixture\n');(repo/'ignored.log').write_text('ignored fixture\n');dirty=fixture.digest(repo/'src/file001.py');ignored=fixture.digest(repo/'ignored.log')
  stdout,stderr,measured=add(cli,repo,w/'add-intent',selection,diag);(w/'add.stdout').write_bytes(stdout);(w/'add.stderr').write_bytes(stderr);staged=independent(repo,5,True);assert staged['historical_file_hash_checks']==330 and staged['staged_file_hash_checks']==66
  sp=physical(repo);bundle=fixture.inspect_bundle(w/'add-intent'/'intent.bin');assert bundle['records']>0
  if expected_stage is None:expected_stage=sp;expected_batch=bundle['sha256']
  else:assert sp==expected_stage and bundle['sha256']==expected_batch
  fsck(repo);commitid=commit(repo,w/'commit-intent',5);after=independent(repo,5);assert after['historical_file_hash_checks']==396;fsck(repo);assert fixture.digest(repo/'src/file001.py')==dirty and fixture.digest(repo/'ignored.log')==ignored
  ph=physical(repo)
  if expected is None:expected=ph;expected_commit=commitid
  else:assert ph==expected and commitid==expected_commit
  pair[name]={'measurement':measured,'batch':bundle,'staged_audit':staged,'commit_audit':after,'stage_physical':sp,'committed_physical':ph,'commit_id':commitid,'io':io_result(stderr) if diag else None};print(label,name,measured, 'pack bytes',pair[name]['io']['pack_read_bytes'] if diag else None,flush=True)
 assert physical(source)==source_physical;records.append({'label':label,'diagnostic':diag,'order':order,'pair':pair}); (out/'report.json').write_text(json.dumps({'scope':'exact published fixture generator: native public ordinary ADD sixth commit, actual paired diagnostic or timing, independent native/previously-reviewed Go session verifier and raw auditor; timing excludes audit/commit','base_add':fixture.digest(base.parent/'pebble-native-add'),'candidate_add':fixture.digest(cand.parent/'pebble-native-add'),'go_verifier_sha256':fixture.digest(go),'go_source_revision':'5e32fde099115f7ed3b3e0471e2812c6f0ead01b','frozen_master_fsck':'timed out 180 seconds on source; no pass claim','base_source_audit':source_audit,'source_physical':source_physical,'rows':records},indent=2)+'\n')
pair('diag',True,['base','candidate']);b,c=[records[-1]['pair'][n] for n in ('base','candidate')];io_ratio=c['io']['pack_read_bytes']/b['io']['pack_read_bytes'];cpu_ratio=c['measurement']['cpu_s']/b['measurement']['cpu_s'];print('diagnostic ratios pack I/O',io_ratio,'CPU',cpu_ratio,flush=True)
# Conservative gate: at least 5% actual pack read reduction without CPU regression, or >=5% CPU drop. Diagnostic noise requires timed paired confirmation.
if (io_ratio<=.95 and cpu_ratio<=1.0) or cpu_ratio<=.95:
 for i in range(pairs):pair(f'timed-{i+1}',False,['base','candidate'] if i%2==0 else ['candidate','base'])
 timed=[r for r in records if not r['diagnostic']];print('timed median paired CPU',statistics.median(r['pair']['candidate']['measurement']['cpu_s']/r['pair']['base']['measurement']['cpu_s'] for r in timed),'wall',statistics.median(r['pair']['candidate']['measurement']['wall_s']/r['pair']['base']['measurement']['wall_s'] for r in timed),flush=True)
else:print('diagnostic gate not met; no release timing or adoption',flush=True)
