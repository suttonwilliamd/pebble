import pathlib as P, subprocess as S, hashlib as H, random as R, time as T, os, json, tempfile, statistics as ST
import argparse
p=argparse.ArgumentParser();p.add_argument('base',type=P.Path);p.add_argument('candidate',type=P.Path);p.add_argument('fixture',type=P.Path);p.add_argument('report',type=P.Path);a=p.parse_args()
base=a.base.resolve();cand=a.candidate.resolve();r=a.fixture.resolve()
def sha(p):
 with p.open('rb') as f:return H.file_digest(f,'sha256').hexdigest()
def snap():return {str(p.relative_to(r)):sha(p) for p in (r/'.pebble').rglob('*') if p.is_file()}
before=snap()
id=S.check_output([base,'head',r],text=True).split()[-1]
bins={'base':base,'candidate':cand}
q={'hashes':{k:sha(v) for k,v in bins.items()},'fixture':before,'pairs':{},'summary':{},'verified':False}
def measure(bin,args):
 with tempfile.TemporaryFile() as out,tempfile.TemporaryFile() as err:
  t=T.monotonic();p=S.Popen([bin,*args],stdout=out,stderr=err)
  _,status,u=os.wait4(p.pid,0);elapsed=T.monotonic()-t;p.returncode=os.waitstatus_to_exitcode(status)
  out.seek(0);err.seek(0);a=out.read();b=err.read()
  assert p.returncode==0,(p.returncode,a,b)
 return dict(seconds=elapsed,user=u.ru_utime,sys=u.ru_stime,rss=u.ru_maxrss,stdout=a.decode(),stderr=b.decode())
for op,args in [('graph',['verify-graph',r,id]),('fsck',['fsck',r])]:
 for b in bins.values():measure(b,args)
 orders=[False]*8+[True]*7;R.Random(20261229).shuffle(orders);rows=[]
 for flip in orders:
  order=['candidate','base'] if flip else ['base','candidate'];pair={k:measure(bins[k],args) for k in order}
  assert pair['base']['stdout']==pair['candidate']['stdout'] and pair['base']['stderr']==pair['candidate']['stderr']
  rows.append(pair)
 q['pairs'][op]=rows;q['summary'][op]={k:{m:ST.median(row[k][m] for row in rows) for m in ('seconds','user','sys','rss')} for k in bins};q['summary'][op]['paired_ratio']=ST.median(row['candidate']['seconds']/row['base']['seconds'] for row in rows);q['summary'][op]['wins']=sum(row['candidate']['seconds']<row['base']['seconds'] for row in rows)
 print(op,q['summary'][op],flush=True)
assert before==snap();q['verified']=True;a.report.write_text(json.dumps(q,indent=2)+'\n')
