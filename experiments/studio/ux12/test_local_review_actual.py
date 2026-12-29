"""Future actual qualification: disposable non-UX10 native graph only.
Never accepts a root or user repository argument. Run exclusively after approval.
"""
import argparse,hashlib,json,os,secrets,stat,struct,subprocess,sys,http.client,time,select
from pathlib import Path
from urllib.parse import urlencode,urlsplit
import adapter as a,reconcile_fixture as f,local_review as lr,native_resolution as nr,candidate_oracle as co
from qualify_actual import snap

HERE=Path(__file__).resolve().parent

def graph(parent):
    """Independent raw canonical native graph, distinct commits/names/1 conflict/70+ paths."""
    root=parent/"research-project";root.mkdir(mode=0o700);meta=root/".pebble";meta.mkdir(mode=0o700)
    objects=meta/"objects";objects.mkdir(mode=0o700);refs=meta/"refs";refs.mkdir(mode=0o700)
    (meta/"format").write_bytes(b"pebble-format 2\nrequires filesystem-v1\nrequires staging-v1\n");(meta/"HEAD").write_bytes(b"ref: heads/main\n")
    def put(kind,payload):
        raw=b"PB2\0"+bytes([kind])+f.u64(len(payload))+payload;h=hashlib.sha256(raw).digest();p=objects/(f"{kind:02x}-{h.hex()}.obj")
        if p.exists():assert p.read_bytes()==raw
        else:p.write_bytes(raw)
        return f"pv2:{f.KINDS[kind]}:sha256:{h.hex()}",bytes([kind])+h
    def entry(data,mode=0):
        x=put(1,data);page=put(2,f.u32(1)+x[1]+f.u64(len(data)));m=put(3,f.u64(len(data))+hashlib.sha256(data).digest()+f.u32(1)+page[1]+f.u64(len(data)))
        return {"manifest":m[0],"mode":mode,"kind":("regular","executable","symlink","directory-link")[mode],"length":str(len(data)),"sha256":hashlib.sha256(data).hexdigest()}
    def tree(entries):return put(4,f.u32(len(entries))+b"".join(f.string(p)+bytes([e['mode'],3])+bytes.fromhex(e['manifest'].split(':')[-1]) for p,e in sorted(entries.items())))
    def commit(t,parents,msg):return put(5,t[1]+f.u32(len(parents))+b"".join(p[1] for p in parents)+f.string("Local synthetic developer")+f.string("local@example.invalid")+f.u64(2)+f.u32(0)+b"+0000"+f.string(msg))
    common=entry(b"unchanged\n");data=b"<script>inert review bytes</script>\r\nsecond line\n"
    base={f"docs/page-{i:02d}.txt":common for i in range(70)};base["docs/guide.txt"]=entry(b"base\n");base["asset.bin"]=entry(b"\0\xff")
    left=dict(base);right=dict(base);left['docs/guide.txt']=entry(data);right['docs/guide.txt']=entry(b"right\n");left['script.sh']=entry(b"#!/bin/sh\n",1);right['extra.txt']=entry(b"right independent\n")
    bt,lt,rt=(tree(x) for x in (base,left,right));b=commit(bt,[],"new synthetic base");l=commit(lt,[b],"new synthetic left");r=commit(rt,[b],"new synthetic right")
    ref='heads/main';(refs/(hashlib.sha256(ref.encode()).hexdigest()+'.ref')).write_bytes(f.string(ref)+l[1]);triple=(b[0],l[0],r[0]);h=dict(zip(('base','left','right'),triple));h.update(base_tree=bt[0],left_tree=lt[0],right_tree=rt[0],total=74,conflicts=1,namespace_conflicts=0,unchanged=71,collision_groups=0)
    rows=[]
    import conflict
    for p in sorted(set(base)|set(left)|set(right)):
        old,a_,z=base.get(p),left.get(p),right.get(p);d,s=conflict.decision(old,a_,z);rows.append({'path':p,'decision':d,'base':old,'left':a_,'right':z,'candidate':s})
    return root,triple,h,rows,data

def main(browser=False):
    parent=HERE/"local-review-qualification"/("scratch-"+secrets.token_hex(8));parent.mkdir(mode=0o700,parents=True);root,triple,h,rows,expected=graph(parent);before=snap(root);checks=[]
    def check(name,value):assert value,name;checks.append(name)
    # Independent non-fixture IDs, paginated facts, raw candidate hash.
    check('not UX10 fixture triple',triple!=tuple(nr.facts()[0][k] for k in ('base','left','right')))
    x=lr.LocalReview(str(root),*triple);check('actual 74 union 1 conflict pages',x.header==h and x.entries==rows);check('actual exact page boundary',x.conflict_page(*triple,'64','64')['count']==10)
    direct=x.candidate_file(*triple,'l','docs/guide.txt');raw,c,s=lr.plan_for(h,rows,'l','docs/guide.txt');check('direct candidate raw and oracle',bytes.fromhex(direct['bytes_hex'])==expected and direct['candidate_tree']==c['candidate_tree'] and direct['selected']==s)
    for label,fun in [('wrong triple',lambda:lr.LocalReview(str(root),triple[1],triple[1],triple[2])),('mutable ref',lambda:lr.LocalReview(str(root),'HEAD',*triple[1:])),('root symlink',lambda:lr.LocalReview(str(parent/'alias'),*triple))]:
        if label=='root symlink':(parent/'alias').symlink_to(root,target_is_directory=True)
        try:fun();ok=False
        except a.AdapterError:ok=True
        check(label+' refused',ok)
    check('direct nonmutation',before==snap(root))
    # Explicit test harness mutations of disposable data only. Exact historical
    # identity survives ref advance; corrupted selected manifest must fail closed.
    ref=next((root/".pebble"/"refs").iterdir());ref.write_bytes(f.string("heads/main")+bytes([5])+bytes.fromhex(triple[2].split(":")[-1]));before=snap(root)
    check('exact IDs stable after synthetic ref advance',x.candidate_file(*triple,'l','docs/guide.txt')==direct and snap(root)==before)
    manifest=root/".pebble"/"objects"/("03-"+s["manifest"].split(":")[-1]+".obj");original=manifest.read_bytes();manifest.write_bytes(original[:-1]+bytes([original[-1]^1]));corrupt=snap(root)
    try:
        try:x.candidate_file(*triple,'l','docs/guide.txt');ok=False
        except a.AdapterError:ok=True
        check('corrupt native manifest refused without mutation',ok and snap(root)==corrupt)
    finally:manifest.write_bytes(original)
    bad=root/".pebble"/"objects"/"metadata-alias";bad.symlink_to(manifest)
    try:
        try:lr.LocalReview(str(root),*triple);ok=False
        except a.AdapterError:ok=True
        check('actual metadata symlink refused',ok)
    finally:bad.unlink()
    before=snap(root)
    p=subprocess.Popen([sys.executable,'-B',str(HERE/'server.py'),'--repo',str(root),'--base',triple[0],'--left',triple[1],'--right',triple[2],'--i-understand-read-only-local-review'],cwd=HERE,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    try:
        ready,_,_=select.select([p.stdout],[],[],90);assert ready,'server startup timeout';line=p.stdout.readline();assert 'LOCAL READ-ONLY REVIEW:' in line;url=line.split()[3];u=urlsplit(url);assert u.hostname=='127.0.0.1' and u.fragment.startswith('session=');token=u.fragment.split('=')[1];origin=f'http://{u.netloc}';assert len(token)==64
        def req(path,params=None,headers=None,method='GET',auth=True,duplicate_token=False):
            dest=path+('?' + urlencode(params) if params else '');h_=({'X-Pebble-Session':token} if auth else {});h_.update(headers or {})
            conn=http.client.HTTPConnection("127.0.0.1",u.port,timeout=60)
            try:
                if duplicate_token:
                    conn.putrequest(method,dest);conn.putheader("X-Pebble-Session",token);conn.putheader("X-Pebble-Session",token);conn.endheaders()
                else:conn.request(method,dest,headers=h_)
                r=conn.getresponse();body=r.read(1024*1024);return r.status,json.loads(body)
            finally:conn.close()
        q=dict(zip(('base','left','right'),triple));cp={**q,'start':'0','limit':'4'};txt={**q,'recipe':'l','path':'docs/guide.txt'}
        for name,path,params,headers,method,auth,status in [('no token','/api/repository',None,{},'GET',False,403),('bad token','/api/repository',None,{'X-Pebble-Session':'0'*64},'GET',False,403),('wrong Host','/api/repository',None,{'Host':'attacker.invalid'},'GET',True,403),('request body','/api/repository',None,{'Content-Length':'1'},'GET',True,400),('cross-origin','/api/repository',None,{'Origin':'https://example.invalid'},'GET',True,403),('cross-site','/api/repository',None,{'Sec-Fetch-Site':'cross-site'},'GET',True,403),('old route','/api/log',{'revision':triple[0]}, {},'GET',True,404),('write','/api/candidate-file',txt,{},'POST',True,405),('repo query','/api/conflict-page',{**cp,'repo':'/etc'}, {},'GET',True,400),('wrong triple','/api/conflict-page',{**cp,'left':triple[2]}, {},'GET',True,400),('forged path','/api/candidate-file',{**txt,'path':'../format'}, {},'GET',True,400),('empty recipe','/api/candidate-file',{**txt,'recipe':'none'}, {},'GET',True,400),('binary','/api/candidate-file',{**txt,'path':'asset.bin'}, {},'GET',True,422)]:
            check(name,req(path,params,headers,method,auth)[0]==status)
        check('duplicate token refused',req('/api/repository',duplicate_token=True)[0]==403)
        status,view=req('/api/repository');check('metadata only fixed IDs no root/token',status==200 and view['data']['mode']=='local-review' and str(root) not in json.dumps(view) and token not in json.dumps(view));status,got=req('/api/candidate-file',txt);check('HTTP exact native response parity',status==200 and got['data']==direct)
        if browser:
            # URL capability is sent only in transient process argv to local harness; never saved to report.
            env=dict(os.environ,UX11_BROWSER_OUTPUT=str(parent/'browser-exports'));(parent/'browser-exports').mkdir(mode=0o700)
            run=subprocess.run(['node',str(HERE/'test_local_review_browser.cjs'),url],env=env,cwd=HERE,capture_output=True,timeout=360);check('actual desktop/mobile browser workflow',run.returncode==0)
            for width in (1440,390):
                notes=(parent/'browser-exports'/f'notes-{width}.json').read_bytes();plan=(parent/'browser-exports'/f'plan-{width}.json').read_bytes();check('browser exact canonical plan '+str(width),plan==raw)
                obj=json.loads(notes);digest=obj.pop('digest_sha256');check('browser independent note digest '+str(width),digest==nr.digest(nr.canonical(obj)) and obj['plan_digest']==c['plan_digest'] and obj['candidate_tree']==c['candidate_tree'] and obj['notes'][0]['lines']['sha256']==hashlib.sha256(expected.splitlines(keepends=True)[0]).hexdigest())
            check('both browser artifacts deterministic',(parent/'browser-exports'/'notes-1440.json').read_bytes()==(parent/'browser-exports'/'notes-390.json').read_bytes())
    finally:
        if p.poll() is None:p.terminate()
        try:p.communicate(timeout=5)
        except subprocess.TimeoutExpired:p.kill();p.communicate()
    check('source fixture unchanged after HTTP/browser',snap(root)==before)
    result={'qualified':True,'count':len(checks),'checks':checks,'triple':triple,'candidate_tree':c['candidate_tree'],'browser':browser,'scope':'disposable non-fixture native graph only; no production or user repository'};(parent/'report.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--execute-synthetic-only',action='store_true',required=True);p.add_argument('--browser',action='store_true');main(p.parse_args().browser)
