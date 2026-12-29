#!/usr/bin/env python3
"""Untimed native full fsck qualification on three actual generated 16MiB histories."""
import argparse,hashlib,json,os,pathlib,shutil,stat,subprocess,sys,tempfile
P=pathlib.Path
p=argparse.ArgumentParser()
for x in ('binary','benchmark','go-session','report'):p.add_argument('--'+x,type=P,required=True)
a=p.parse_args()
b,bench,go,report=[getattr(a,k).resolve() for k in ('binary','benchmark','go_session','report')]
sys.path.insert(0,str(bench))
import verify_raw_history as audit
known=json.loads((bench/'run-native-16m/native-raw-audit.json').read_text())
assert known['verified']
go_sha=hashlib.sha256(go.read_bytes()).hexdigest()
assert go_sha=='d44216e051d72e39fba2c3e472ab2e92c74002926cc9dcbf40fbb5672630c785','unexpected Go session verifier'
def snap(root):
    out={}
    for parent,dirs,files in os.walk(root,followlinks=False):
        for name in dirs+files:
            f=P(parent)/name;s=f.lstat()
            if stat.S_ISREG(s.st_mode):
                with f.open('rb') as fd:value=hashlib.file_digest(fd,'sha256').hexdigest()
            elif stat.S_ISLNK(s.st_mode):value=os.readlink(f)
            else:value=None
            out[str(f.relative_to(root))]=(s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns,value)
    return out
rows=[]
with tempfile.TemporaryDirectory(prefix='native-full-fsck-large-') as tmp:
    for i in range(1,4):
        repo=P(tmp)/str(i);shutil.copytree(bench/f'run-native-16m/blood-{i}/repo',repo)
        before=snap(repo)
        n=subprocess.run([str(b),'fsck',str(repo)],cwd=repo,capture_output=True,timeout=120)
        g=subprocess.run([str(go),'fsck'],cwd=repo,capture_output=True,timeout=120)
        assert n.returncode==g.returncode==0 and n.stdout==g.stdout==b'Verified 4295 stored objects and all references\n'
        detail=subprocess.run([str(b),'fsck-inventory',str(repo)],cwd=repo,capture_output=True,timeout=120)
        assert detail.returncode==0,detail.stderr
        lines=detail.stdout.decode().splitlines();m={};ids={}
        for l in lines:
            x=l.split('\t')
            if x[0]=='object':assert x[1] not in ids;ids[x[1]]=x[2]
            else:m[x[0]]=x[1]
        raw=audit.raw_objects(repo)[0]
        exact={audit.typed(k):'reachable' for k in raw}
        assert ids==exact and len(raw)==4295 and m['reachable']=='4295' and m['unreachable']=='0' and m['loose-copies']=='0' and m['packed-copies']=='4295' and m['packs']=='11'
        assert before==snap(repo)
        rows.append({'trial':i,'objects':len(raw),'all_inventory_ids_exact':True,'all_reachable':True,'native_go_session_stdout_exact':True,'metadata_worktree_unchanged':True})
        print('PASS generated native 16MiB history',i,flush=True)
report.write_text(json.dumps({'verified':True,'scope':'Untimed disposable clone verification of actual previously qualified native five-revision 16MiB histories; independent raw typed inventory and separately qualified Go fsck-only session binary, not original old packed verifier','go_session_sha256':go_sha,'native_sha256':hashlib.sha256(b.read_bytes()).hexdigest(),'trials':rows},indent=2)+'\n')
