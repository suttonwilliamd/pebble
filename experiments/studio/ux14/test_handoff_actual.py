"""Exclusive future qualification only: exact pinned helper, synthetic native graph,
new explicit private ZIP, isolated extracted kit, actual local browser. No user repo.
"""
import argparse,hashlib,json,os,select,secrets,stat,subprocess,sys,zipfile
from pathlib import Path
import studio as s,native_resolution as nr,local_review as lr
from test_local_review_actual import graph
from qualify_actual import snap

HERE=Path(__file__).resolve().parent

def main(browser):
    parent=HERE/'studio-kit-qualification'/('scratch-'+secrets.token_hex(8));parent.mkdir(mode=0o700,parents=True);checks=[]
    def check(name,ok):assert ok,name;checks.append(name)
    archive=parent/'studio-a.zip';second=parent/'studio-b.zip';script=HERE/'studio.py';bundle=HERE/'verified-bundle'
    def invoke(script,*args,ok=True):
        r=subprocess.run([sys.executable,'-B',str(script),*map(str,args)],cwd=script.parent,stdin=subprocess.DEVNULL,capture_output=True,timeout=120)
        if ok:assert r.returncode==0 and not r.stderr, r.stderr.decode('utf8','replace')[:500];return json.loads(r.stdout)
        assert r.returncode!=0 and b'#session=' not in r.stdout+r.stderr;return r
    v=invoke(script,'verify-bundle','--bundle',bundle);check('actual exact helper bytes, no native run',v['helper_sha256']==s.HELPER_SHA and not v['native_executed'])
    first=invoke(script,'package','--bundle',bundle,'--output',archive);repeated=invoke(script,'package','--bundle',bundle,'--output',second)
    check('actual archive deterministic',first['sha256']==repeated['sha256']==hashlib.sha256(archive.read_bytes()).hexdigest() and archive.read_bytes()==second.read_bytes());check('actual kit no overwrite',invoke(script,'package','--bundle',bundle,'--output',archive,ok=False).returncode!=0 and hashlib.sha256(archive.read_bytes()).hexdigest()==first['sha256']);check('private ZIP mode',stat.S_IMODE(archive.stat().st_mode)==0o600)
    alias=parent/'archive-alias.zip';alias.symlink_to(archive);check('actual symlink ZIP output refused without overwrite',invoke(script,'package','--bundle',bundle,'--output',alias,ok=False).returncode!=0 and hashlib.sha256(archive.read_bytes()).hexdigest()==first['sha256'])
    bundle_alias=parent/'bundle-alias';bundle_alias.symlink_to(bundle,target_is_directory=True);check('actual symlink bundle root refused',invoke(script,'verify-bundle','--bundle',bundle_alias,ok=False).returncode!=0)
    pub=parent/'writable-parent';pub.mkdir(mode=0o755);check('actual nonprivate output parent refused',invoke(script,'package','--bundle',bundle,'--output',pub/'no.zip',ok=False).returncode!=0 and not (pub/'no.zip').exists())
    extracted=parent/'extracted';extracted.mkdir(mode=0o700);prefix='pebble-studio/'
    with zipfile.ZipFile(archive) as z:
        manifest=json.loads(z.read(prefix+'KIT-MANIFEST.json'));expected={prefix+m['path']:m for m in manifest['files']};check('fixed manifest member set',set(z.namelist())==set(expected)|{prefix+'KIT-MANIFEST.json'} and len(z.namelist())==len(set(z.namelist())) and manifest['signature'] is None)
        for i in z.infolist():
            name=i.filename;assert name.startswith(prefix) and not any(x in ('','.','..') for x in name.split('/'));data=z.read(i);mode=stat.S_IMODE(i.external_attr>>16);assert mode in (0o644,0o755) and stat.S_ISREG(i.external_attr>>16)
            if name in expected:
                m=expected[name];assert len(data)==m['bytes'] and hashlib.sha256(data).hexdigest()==m['sha256'] and mode==int(m['mode'],8)
            p=extracted/name;p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            with p.open('xb') as f:f.write(data)
            p.chmod(mode)
    kit=extracted/'pebble-studio';launch=kit/'studio.py';verified=invoke(launch,'verify-bundle');check('extracted kit default helper, no external paths',verified==v)
    # Fresh, distinct owner-local native graph, actual raw native CLI. Never user repo.
    root,triple,h,rows,expected=graph(parent);before=snap(root);check('actual repo output refused',invoke(script,'package','--bundle',bundle,'--output',root/'no.zip',ok=False).returncode!=0 and not (root/'no.zip').exists());argv=['--repo',str(root),'--base',triple[0],'--left',triple[1],'--right',triple[2],'--accept-local-review']
    report=invoke(launch,'check',*argv);check('actual read-only preflight with exact IDs and 74 paths/one conflict',report['union_paths']==74 and report['unresolved_content']==1 and report['triple']==dict(zip(('base','left','right'),triple)) and not report['server_started'] and report['native_executed'] and not report['repository_written']);check('preflight source repo unchanged',before==snap(root))
    bad=list(argv);bad[bad.index('--base')+1]=triple[1];check('incorrect base refuses before listening',invoke(launch,'review',*bad,ok=False).returncode!=0)
    bad=list(argv);bad[bad.index('--left')+1]='HEAD';check('mutable ref refused',invoke(launch,'check',*bad,ok=False).returncode!=0)
    helper=kit/'verified-bundle'/s.HELPER;original=helper.read_bytes();helper.write_bytes(original[:-1]+bytes([original[-1]^1]));check('tampered exact helper refused before native execution',invoke(launch,'verify-bundle',ok=False).returncode!=0);helper.write_bytes(original)
    js=kit/'web/app.js';original=js.read_bytes();js.write_bytes(original+b'\n');check('tampered source pin refused',invoke(launch,'verify-bundle',ok=False).returncode!=0);js.write_bytes(original)
    check('extracted kit bytes reverify',invoke(launch,'verify-bundle')==v)
    if browser:
        p=subprocess.Popen([sys.executable,'-B',str(launch),'review',*argv],cwd=kit,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            ready,_,_=select.select([p.stdout],[],[],90);assert ready,'review startup timeout';line=p.stdout.readline();assert line.startswith('Local review preflight passed:');line=p.stdout.readline();assert line.startswith('Open privately in your browser: ');url=line.strip().split()[-1]
            # No capability logging/persistence; pass ephemeral URL only to local harness.
            out=parent/'browser-exports';out.mkdir(mode=0o700);env=dict(os.environ,UX11_BROWSER_OUTPUT=str(out));r=subprocess.run(['node',str(HERE/'test_handoff_browser.cjs'),url],env=env,cwd=HERE,capture_output=True,timeout=360);
            if r.returncode: raise AssertionError(r.stderr.decode('utf8','replace')[:1500].replace(url,'[session]'))
            check('actual self-contained extracted kit desktop/mobile handoff',r.returncode==0)
            raw,c,_=lr.plan_for(h,rows,'l','docs/guide.txt')
            for width in (1440,390):
                plan=(out/f'plan-{width}.json').read_bytes();notes=(out/f'notes-{width}.json').read_bytes();obj=json.loads(notes);digest=obj.pop('digest_sha256');check('actual exact extracted-kit plan '+str(width),plan==raw);check('actual exact line note '+str(width),digest==nr.digest(nr.canonical(obj)) and obj['plan_digest']==c['plan_digest'] and obj['candidate_tree']==c['candidate_tree'] and obj['notes'][0]['lines']['sha256']==hashlib.sha256(expected.splitlines(keepends=True)[0]).hexdigest())
            for width in (1440,390):
                handoff=(out/f'handoff-{width}.json').read_bytes();obj=json.loads(handoff);d=obj.pop('digest_sha256')
                check('actual handoff canonical digest '+str(width),d==nr.digest(nr.canonical(obj)) and obj['plan_json'].encode()==(out/f'plan-{width}.json').read_bytes() and obj['notes_json'].encode()==(out/f'notes-{width}.json').read_bytes() and obj['candidate_tree']==c['candidate_tree'] and obj['plan_digest']==c['plan_digest'] and set(obj)=={'schema','base','left','right','candidate_tree','plan_digest','facts_sha256','plan_json','notes_json'})
            for width in (1440,390):
                raw_multi=(out/f'handoff-multi-{width}.json').read_bytes();multi=json.loads(raw_multi);digest=multi.pop('digest_sha256');notes=json.loads(multi['notes_json']);note_digest=notes.pop('digest_sha256')
                check('actual two independent native line anchors and binary note '+str(width),digest==nr.digest(nr.canonical(multi)) and note_digest==nr.digest(nr.canonical(notes)) and len(notes['notes'])==3 and {n['path']:n['lines']['sha256'] for n in notes['notes'] if n['lines']}=={'docs/guide.txt':hashlib.sha256(expected.splitlines(keepends=True)[0]).hexdigest(),'docs/page-00.txt':hashlib.sha256(b'unchanged\n').hexdigest()} and next(n for n in notes['notes'] if n['path']=='asset.bin')['lines'] is None)
            check('deterministic multi-anchor desktop/mobile handoff',(out/'handoff-multi-1440.json').read_bytes()==(out/'handoff-multi-390.json').read_bytes())
            check('deterministic desktop/mobile handoff',(out/'handoff-1440.json').read_bytes()==(out/'handoff-390.json').read_bytes())
            check('deterministic desktop/mobile notes',(out/'notes-1440.json').read_bytes()==(out/'notes-390.json').read_bytes())
        finally:
            if p.poll() is None:p.terminate()
            try:p.communicate(timeout=5)
            except subprocess.TimeoutExpired:p.kill();p.communicate()
    check('no source fixture mutation through launch/check/browser',snap(root)==before)
    result={'qualified':True,'scope':'self-contained local extracted kit and disposable native graph only','checks':checks,'count':len(checks),'browser':browser,'kit_sha256':first['sha256'],'kit_bytes':first['bytes'],'helper_sha256':v['helper_sha256'],'preflight':report};(parent/'report.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--execute-synthetic-only',required=True,action='store_true');p.add_argument('--browser',action='store_true');main(p.parse_args().browser)
