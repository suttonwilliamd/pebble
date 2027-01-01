"""Reconstructed independent six-case gate from archived prior assertions, not original missing script."""
from pathlib import Path as P
import argparse,tempfile,shutil,subprocess,json,hashlib,os,re,struct
p=argparse.ArgumentParser();p.add_argument('--source',type=P,required=True);p.add_argument('--strict',type=P,required=True);p.add_argument('--candidate',type=P,required=True);p.add_argument('--report',type=P,required=True);a=p.parse_args();assert not a.report.exists()
src=a.source.resolve();strict=a.strict.resolve();candidate=a.candidate.resolve()
legacy=b'pebble-format 2\nrequires filesystem-v1\nrequires staging-v1\n'
modern=b'pebble-format 2\nrequires incremental-integrity-v1\nrequires staging-v1\n'
def snap(repo):return {x.relative_to(repo).as_posix():hashlib.sha256(x.read_bytes()).hexdigest() for x in repo.rglob('*') if x.is_file()}
def mutate(repo,case):
 m=repo/'.pebble'
 if case=='missing-index':next(m.glob('pack-*.idx')).unlink()
 elif case=='bad-index':
  q=next(m.glob('pack-*.idx'));b=bytearray(q.read_bytes());b[-1]^=1;q.write_bytes(b)
 elif case=='missing-catalog':(m/'pack-catalog').unlink()
 elif case=='partial-catalog':
  q=m/'pack-catalog';b=q.read_bytes();n=struct.unpack_from('>I',b,8)[0];assert n>1 and len(b)==12+32*n+32;body=b[:8]+struct.pack('>I',n-1)+b[12:12+32*(n-1)];q.write_bytes(body+hashlib.sha256(body).digest())
 elif case=='truncated-catalog':
  q=m/'pack-catalog';b=q.read_bytes();q.write_bytes(b[:len(b)//2])
 elif case=='payload-corrupt':
  q=next(m.glob('pack-*.pack'));b=bytearray(q.read_bytes());b[62]^=1;q.write_bytes(b)
def run(cli,repo,marker):
 (repo/'.pebble/format').write_bytes(marker);before=snap(repo)
 q=subprocess.run([cli,'fsck',repo],cwd=repo,capture_output=True,timeout=180)
 assert snap(repo)==before
 return q.returncode,q.stderr.decode(errors='replace')[-300:]
rows=[];frozen=snap(src)
with tempfile.TemporaryDirectory(prefix='pebble-audit-policy-regression-') as td:
 w=P(td)
 for case in ('pristine','missing-index','bad-index','missing-catalog','partial-catalog','payload-corrupt','truncated-catalog'):
  repo=w/case;shutil.copytree(src,repo);mutate(repo,case)
  x=run(strict,repo,legacy);y=run(candidate,repo,legacy);z=run(candidate,repo,modern)
  assert (x[0]==0)==(y[0]==0)==(case not in ('payload-corrupt','truncated-catalog')) and (z[0]==0)==(case=='pristine'),(case,x,y,z)
  assert snap(src)==frozen
  row={'case':case,'legacy_rc':x[0],'new_legacy_rc':y[0],'new_policy_rc':z[0],'stderr':[x[1],y[1],z[1]]}
  rows.append(row);a.report.write_text(json.dumps({'rows':rows,'source_unchanged':True,'reconstructed_original_case_expectations':True},indent=2)+'\n');print(row,flush=True)
print('PASS',len(rows),'recreated audit policy cases')
