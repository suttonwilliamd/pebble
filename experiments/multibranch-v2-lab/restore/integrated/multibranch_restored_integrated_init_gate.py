"""Explicit v2 initialization and exact recovery routing, isolated directories."""
import pathlib as P, tempfile,subprocess,os,select,signal,hashlib,json,shutil
r=P.Path(__file__).resolve().parent;tool=r/'multibranch-restored-integrated-bundle/pebble-repo';codec=r/'multibranch-restored-integrated-bundle/pv2-codec'
v1=b'pebble-format 2\nrequires incremental-integrity-v1\nrequires staging-v1\n';v2=v1.replace(b'integrity-v1',b'integrity-v2')
def snap(w):return {f.relative_to(w).as_posix():hashlib.sha256(f.read_bytes()).hexdigest() for f in w.rglob('*') if f.is_file()}
def run(cmd,w,ok=True):
 p=subprocess.run(list(map(str,cmd)),cwd=w,capture_output=True,timeout=45);assert (p.returncode==0)==ok,(cmd,p.stdout,p.stderr,p.returncode);return p
def kill(w,seam):
 q=subprocess.Popen([str(tool),'fast-init-branches','--pause='+seam],cwd=w,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
 try:
  ready,_,_=select.select([q.stdout],[],[],30);assert ready,(seam,q.poll());assert q.stdout.readline()==f'PAUSED {seam}\n'.encode();os.killpg(q.pid,signal.SIGKILL);q.communicate(timeout=15)
 finally:
  if q.poll() is None:os.killpg(q.pid,signal.SIGKILL);q.communicate()
rows=[]
with tempfile.TemporaryDirectory(prefix='pb-init-branches-') as d:
 root=P.Path(d)
 for command,marker in [('fast-init',v1),('fast-init-branches',v2)]:
  w=root/command;w.mkdir();run([tool,command],w);assert (w/'.pebble/format').read_bytes()==marker;run([codec,'fsck',w],w);before=snap(w);run([tool,'fast-init-branches'],w,False);assert snap(w)==before
  rows.append({'case':command,'exact_marker':True,'full_audit':True,'existing_repo_refused':True})
 for seam in ('before-publish','published','before-unlock'):
  w=root/seam;w.mkdir();kill(w,seam);before=snap(w)
  run([tool,'recover-fast-init'],w,False);assert snap(w)==before
  run([tool,'recover-fast-init-branches'],w);assert (w/'.pebble/format').read_bytes()==v2 and not (w/'.pebble-init.lock').exists();run([codec,'fsck',w],w)
  rows.append({'case':seam,'actual_kill':True,'v1_recovery_refused':True,'v2_recovered':True})
 w=root/'stage-created';w.mkdir();kill(w,'stage-created');before=snap(w);run([tool,'recover-fast-init-branches'],w,False);assert snap(w)==before
 rows.append({'case':'stage-created','actual_kill':True,'unsealed_refused':True})
(r/'multibranch-restored-integrated-init-gate.json').write_text(json.dumps({'rows':rows,'scope':'disposable new repositories; no live migration'},indent=2)+'\n');print('PASS',len(rows),'actual explicit init gates')
