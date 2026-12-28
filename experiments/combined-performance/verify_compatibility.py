#!/usr/bin/env python3
"""Verify candidate repos using the unmodified original Go Pebble reader."""
import argparse, hashlib, json, os, random, subprocess
from pathlib import Path
from collections import Counter
def main():
 ap=argparse.ArgumentParser()
 ap.add_argument('--original', required=True, type=Path)
 ap.add_argument('--candidate-run', required=True, type=Path)
 ap.add_argument('--baseline-run', required=True, type=Path)
 ap.add_argument('--out',required=True,type=Path)
 a=ap.parse_args()
 binary=a.original.resolve()
 report=json.loads((a.candidate_run/'report.json').read_text())
 size=report['dataset']['binary_bytes']; revs=report['dataset']['revisions_after_initial']
 data=bytearray(random.Random(report['dataset']['binary_random_seed']).randbytes(size))
 source0=("# generated source-like fixture\n"+"\n".join(f"def fn_0_{j}(): return 0" for j in range(20))+"\n").encode()
 expected=[]
 expected.append((hashlib.sha256(data).hexdigest(),hashlib.sha256(source0).hexdigest()))
 for rev in range(1,revs+1):
  off=(size//5*rev+4096)%(size-4096)
  data[off:off+4096]=bytes(x^0xa5 for x in data[off:off+4096])
  source0+=f"# revision {rev}\n".encode()
  expected.append((hashlib.sha256(data).hexdigest(),hashlib.sha256(source0).hexdigest()))
 def counts(base):
  rows=[]
  for d in sorted(base.glob('pebble-*')):
   objs=list((d/'.pebble/objects').glob('*.obj'))
   kinds=Counter(p.name.split('-')[0] for p in objs)
   row={'repo':d.name,'objects_by_kind':dict(kinds),'chunk_objects':kinds['01'],'chunk_envelope_bytes':sum(p.stat().st_size for p in objs if p.name.startswith('01-'))}
   rows.append(row)
  return rows
 compatibility=[]
 for d in sorted(a.candidate_run.glob('pebble-*')):
  def old(*args):
   r=subprocess.run([str(binary),*args],cwd=d,env={**os.environ,'PEBBLE_AUTHOR':'Benchmark','PEBBLE_EMAIL':'benchmark@example.invalid'},stdout=subprocess.PIPE,stderr=subprocess.PIPE)
   if r.returncode:
    raise RuntimeError(f'old CLI {args} failed: {r.stderr.decode(errors="replace")} {r.stdout[:200]!r}')
   return r.stdout
  checked=0
  for i,(asset,src) in enumerate(expected):
   revspec='HEAD' if i==revs else f'HEAD~{revs-i}'
   for path,want in [('assets/scene.bin',asset),('src/file000.py',src)]:
    got=hashlib.sha256(old('show',revspec,'--',path)).hexdigest()
    assert got==want, (d.name, revspec,path,got,want)
    checked+=1
  status=old('status').decode()
  assert 'Working tree clean' in status, (d.name,status)
  integrity=old('fsck').decode()
  compatibility.append({'repo':d.name,'history_checks':checked,'old_status_clean':True,'old_fsck_ok':True,'fsck_output':integrity.strip()[:200]})
  print(d.name,'verified',checked,'historical files plus old status/fsck',flush=True)
 out={'candidate':counts(a.candidate_run),'baseline':counts(a.baseline_run),'old_go_reader_compatibility':compatibility,'old_cli_commit':'b27e8fbd38d37e4f79c57dc45133321165f36f6e','method':'original unmodified Go CLI opens isolated candidate v2 repositories, reads both altered files in all five revisions, confirms clean status and fsck. Candidate restore verified during timed harness. Object counts based on canonical on-disk kind prefixes (01=chunk), not merely manifest reference count.'}
 a.out.write_text(json.dumps(out,indent=2)+'\n')
if __name__=='__main__':main()

