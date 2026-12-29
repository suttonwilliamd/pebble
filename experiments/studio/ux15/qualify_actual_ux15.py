# Repo-location adaptation of actual successful runner; exact original run and hashes in evidence.
"""Authorized actual synthetic-only UX15 existing-helper qualification.
No native build/installation, no real repository, no publication. Fresh
private harness-generated source repos only; browser ephemeral URLs never log.
"""
import argparse,hashlib,http.client,json,os,select,secrets,stat,subprocess,sys,zipfile
from pathlib import Path
from urllib.parse import urlencode,urlsplit
HERE=Path(__file__).resolve().parent;C=HERE;BASE=HERE.parent/'ux14';PIN='84692ef74e6eeefc82c40c463f60e53b1a23529289fa2fbffd200e24f999ff8a'
sys.path[:0]=[str(C),str(BASE)]
import studio,local_review,server
from qualify_actual import snap
from test_local_review_actual import graph as prior_graph
from coverage_actual_fixture import graph as coverage_graph
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def floor():
    st=os.statvfs(SCRATCH_PARENT);n=st.f_bavail*st.f_frsize;assert n>350*1048576,'hard disk floor';return n

def main(bundle,scratch_parent,chromium):
    global BUNDLE,HELPER,SCRATCH_PARENT,CHROMIUM
    BUNDLE=bundle.resolve(strict=True);HELPER=BUNDLE/"pebble-reconcile-preview";SCRATCH_PARENT=scratch_parent.resolve(strict=True);CHROMIUM=chromium.resolve(strict=True)
    assert bundle==BUNDLE and scratch_parent==SCRATCH_PARENT and chromium==CHROMIUM and SCRATCH_PARENT.is_dir() and stat.S_IMODE(SCRATCH_PARENT.stat().st_mode)==0o700 and CHROMIUM.is_file()
    studio.reject_repo_ancestor(SCRATCH_PARENT)
    initial_free=floor();assert initial_free>=374*1048576
    assert sha(HELPER)==PIN and sha(HERE/'candidate-runtime-manifest.json')=='4bfc9ef7bc65439a3376d1dff9a3351b61f09a23a62b2630611dc06'
    for n,v in json.loads((HERE/'candidate-runtime-manifest.json').read_text()).items():assert sha(C/n)==v['sha256'],n
    parent=SCRATCH_PARENT/('ux15-synthetic-'+secrets.token_hex(12));parent.mkdir(mode=0o700,parents=True);checks=[]
    def check(name,ok):assert ok,name;checks.append(name);print('PASS',name,flush=True)
    def invoke(script,*args,ok=True):
        r=subprocess.run([sys.executable,'-B',str(script),*map(str,args)],cwd=script.parent,stdin=subprocess.DEVNULL,capture_output=True,timeout=120)
        if ok:assert r.returncode==0 and not r.stderr,r.stderr.decode('utf8','replace')[:400];return json.loads(r.stdout)
        assert r.returncode!=0 and b'#session=' not in r.stdout+r.stderr;return r
    script=C/'studio.py';verified=invoke(script,'verify-bundle','--bundle',BUNDLE);check('exact unchanged qualified helper and revised runtime source pins, no native read',verified['helper_sha256']==PIN and not verified['native_executed'])
    # Add exact unchanged documentation only to the isolated test packaging
    # closure, without editing any frozen runtime source or prior project.
    for n in ('QUICKSTART.md','UX11.md'):
        q=C/n;data=(BASE/n).read_bytes()
        assert q.is_file() and q.read_bytes()==data
    archive=parent/'studio-a.zip';repeat=parent/'studio-b.zip';a=invoke(script,'package','--bundle',BUNDLE,'--output',archive);b=invoke(script,'package','--bundle',BUNDLE,'--output',repeat)
    check('deterministic private kit and new static asset manifest',a['sha256']==b['sha256']==sha(archive)==sha(repeat) and stat.S_IMODE(archive.stat().st_mode)==0o600)
    check('existing archive refused without overwrite',invoke(script,'package','--bundle',BUNDLE,'--output',archive,ok=False).returncode!=0 and sha(archive)==a['sha256'])
    extracted=parent/'extracted';extracted.mkdir(mode=0o700)
    with zipfile.ZipFile(archive) as z:
        prefix='pebble-studio/';m=json.loads(z.read(prefix+'KIT-MANIFEST.json'));expected={prefix+x['path']:x for x in m['files']};check('exact safe package member set',set(z.namelist())==set(expected)|{prefix+'KIT-MANIFEST.json'} and len(z.namelist())==len(set(z.namelist())) and prefix+'web/coverage.js' in expected)
        for e in z.infolist():
            n=e.filename;assert n.startswith(prefix) and not any(x in ('','.','..') for x in n.split('/'));mode=stat.S_IMODE(e.external_attr>>16);assert mode in (0o644,0o755) and stat.S_ISREG(e.external_attr>>16);data=z.read(e)
            if n in expected:q=expected[n];assert len(data)==q['bytes'] and hashlib.sha256(data).hexdigest()==q['sha256'] and mode==int(q['mode'],8)
            p=extracted/n;p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            with p.open('xb') as f:f.write(data)
            p.chmod(mode)
    kit=extracted/'pebble-studio';launch=kit/'studio.py';check('actual extracted kit default helper and source pins match',invoke(launch,'verify-bundle')==verified)
    outputs={}
    def suite(label,fixture,browser_script,prior=False):
        floor();place=parent/label;place.mkdir(mode=0o700);root,triple,h,rows,*_=fixture(place);before=snap(root)
        direct=local_review.LocalReview(str(root),*triple,bundle=kit/'verified-bundle');check(label+' independent exact native facts',direct.header==h and direct.entries==rows and snap(root)==before)
        argv=['--repo',str(root),'--base',triple[0],'--left',triple[1],'--right',triple[2],'--accept-local-review'];r=invoke(launch,'check',*argv)
        check(label+' CLI actual read-only preflight',r['union_paths']==h['total'] and r['unresolved_content']==h['conflicts'] and r['triple']==dict(zip(('base','left','right'),triple)) and not r['server_started'] and r['native_executed'] and not r['repository_written'] and snap(root)==before)
        bad=list(argv);bad[bad.index('--left')+1]='HEAD';check(label+' CLI mutable ref refused',invoke(launch,'check',*bad,ok=False).returncode!=0)
        p=subprocess.Popen([sys.executable,'-B',str(launch),'review',*argv],cwd=kit,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            ready,_,_=select.select([p.stdout],[],[],90);assert ready,'startup timeout';line=p.stdout.readline();assert line.startswith('Local review preflight passed:');line=p.stdout.readline();assert line.startswith('Open privately in your browser: ');url=line.strip().split()[-1];u=urlsplit(url);assert u.hostname=='127.0.0.1' and u.fragment.startswith('session=');token=u.fragment.split('=')[1];origin=f'http://{u.netloc}'
            def req(path,method='GET',auth=True,headers=None):
                con=http.client.HTTPConnection(u.hostname,u.port,timeout=15);hs={'X-Pebble-Session':token} if auth else {};hs.update(headers or {})
                try:con.request(method,path,headers=hs);res=con.getresponse();return res.status,dict(res.getheaders()),res.read()
                finally:con.close()
            status,hs,body=req('/coverage.js',auth=False);check(label+' new exact static asset CSP + no cache',status==200 and body==(C/'web/coverage.js').read_bytes() and hs['Content-Security-Policy']==server.CSP and hs['Cache-Control']=='no-store' and hs['Cross-Origin-Resource-Policy']=='same-origin')
            for target,method,auth,headers,denied in [('/api/repository','GET',False,{},403),('/api/repository','GET',True,{'X-Pebble-Session':'0'*64},403),('/api/repository','GET',True,{'Host':'evil.invalid'},403),('/api/repository','GET',True,{'Origin':'https://evil.invalid'},403),('/api/repository','POST',True,{},405),('/api/repository','HEAD',True,{},405),('/api/repository?repo=/tmp','GET',True,{},400),('/coverage.js?x=1','GET',False,{},400),('/api/checklist','GET',True,{},404),('/api/log?revision='+triple[0],'GET',True,{},404)]:
                code,_,_=req(target,method,auth,headers);check(label+' exact route/auth refusal '+target.split('?')[0]+' '+str(denied),code==denied)
            code,_,raw=req('/api/repository');check(label+' authorized exact session metadata',code==200 and json.loads(raw)['data']['reconciliation_fixture']==dict(zip(('base','left','right'),triple)) and token.encode() not in raw)
            code,_,raw=req('/api/conflict-page?'+urlencode(dict(zip(('base','left','right'),triple))|{'start':'0','limit':'64'}));data=json.loads(raw)['data'];check(label+' actual HTTP exact native fact page',code==200 and all(data[k]==h[k] for k in h) and [{k:e[k] for k in local_review.FACT_KEYS} for e in data['entries']]==rows[:64])
            floor();r=subprocess.run(['node',str(browser_script),url],cwd=C,env=dict(os.environ,CHROMIUM_PATH=str(CHROMIUM)),capture_output=True,timeout=360)
            if r.returncode:raise AssertionError((label,'browser failure',r.stderr.decode('utf8','replace')[:2400].replace(url,'[session]').replace(token,'[token]')))
            outputs[label]=r.stdout.decode().strip();check(label+' desktop and mobile actual coverage browser',r.returncode==0)
            if prior:
                floor();exports=place/'prior-exports';exports.mkdir(mode=0o700);r=subprocess.run(['node',str(BASE/'test_handoff_browser.cjs'),url],cwd=BASE,env=dict(os.environ,CHROMIUM_PATH=str(CHROMIUM),UX11_BROWSER_OUTPUT=str(exports)),capture_output=True,timeout=360)
                if r.returncode:raise AssertionError(('inherited actual browser',r.stderr.decode('utf8','replace')[:2400].replace(url,'[session]').replace(token,'[token]')))
                outputs['inherited UX14']=r.stdout.decode().strip();check('inherited actual UX14 browser handoff/notes/text proofs green',r.returncode==0)
                check('inherited deterministic cross viewport handoff bytes',(exports/'handoff-1440.json').read_bytes()==(exports/'handoff-390.json').read_bytes())
        finally:
            if p.poll() is None:p.terminate()
            try:p.communicate(timeout=5)
            except subprocess.TimeoutExpired:p.kill();p.communicate()
        check(label+' source fixture physical snapshot unchanged',snap(root)==before);floor()
    suite('prior-74-path',prior_graph,HERE/'test_coverage_browser_corrected.cjs',True)
    suite('extended-31-path',coverage_graph,C/'test_coverage_extended_browser.cjs')
    check('helper and reviewed source pins unchanged',sha(HELPER)==PIN and all(sha(C/n)==v['sha256'] for n,v in json.loads((HERE/'candidate-runtime-manifest.json').read_text()).items()))
    report={'qualified_readonly_UI':True,'checks':checks,'count':len(checks),'browser_reports':outputs,'kit_sha256':a['sha256'],'kit_bytes':a['bytes'],'helper_sha256':PIN,'initial_free_bytes':initial_free,'final_free_bytes':floor(),'scope':'actual disposable native graphs and local extracted-kit HTTP/browser; stale returned facts test-only altered browser-side; same-tree distinct complete plans pure-only; no user repo, native build, merge, publication or authority'};(parent/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps(report))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--execute-synthetic-only',action='store_true',required=True);p.add_argument('--bundle',type=Path,required=True);p.add_argument('--scratch-parent',type=Path,required=True);p.add_argument('--chromium',type=Path,required=True);args=p.parse_args();main(args.bundle,args.scratch_parent,args.chromium)
