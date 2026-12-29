#!/usr/bin/env python3
"""End-to-end native edit, Git descendant publication, exact independent oracle."""
import argparse, copy, hashlib, json, os, pathlib, random, shutil, subprocess, sys
import bridge as B
from check_bridge import snapshot,make_repo,commit
P=pathlib.Path
def main():
    a=argparse.ArgumentParser();a.add_argument('native');a.add_argument('work');a.add_argument('report');a.add_argument('--oracle-dir',required=True);a=a.parse_args()
    exe=P(a.native).resolve();work=P(a.work).resolve();work.mkdir();report=P(a.report)
    sys.path.insert(0,str(P(a.oracle_dir).resolve()));import segment_oracle as O
    src=work/'source';make_repo(src);(src/'dir').mkdir()
    asset=bytearray(random.Random(12).randbytes(8*1024*1024));(src/'asset.bin').write_bytes(asset);(src/'dir'/'script.sh').write_bytes(b'echo 0\n');(src/'empty.txt').touch()
    B.git(src,'add','--all');old_ids=[commit(src,'initial')]
    for i in (1,2):
        offset=65536*i-5;asset[offset:offset+12]=bytes([i])*12;(src/'asset.bin').write_bytes(asset)
        (src/'dir'/'script.sh').write_bytes(f'echo {i}\n'.encode());B.git(src,'add','--all');old_ids.append(commit(src,f'original {i}',i))
    B.git(src,'gc','--prune=now');source_before=snapshot(src)
    expected=work/'expected';shutil.copytree(src,expected)
    managed=work/'managed';old_manifest=work/'old.json'
    df=[sys.executable,P(__file__).resolve().with_name('bridge.py'),'--native',exe,'--native-sha256',B.hash_file(exe)]
    ef=[sys.executable,P(__file__).resolve().with_name('descendants.py'),'--native',exe,'--native-sha256',B.hash_file(exe)]
    def cli(prefix,args,ok=True):
        r=subprocess.run([str(x) for x in prefix+list(args)],capture_output=True,timeout=180)
        assert (r.returncode==0)==ok,(args,r.stdout,r.stderr)
        return r.stdout.decode().strip()
    old_digest,old_pin=cli(df,['import',src,old_ids[-1],managed,old_manifest]).split()
    assert snapshot(src)==source_before
    raw_old=old_manifest.read_bytes();before=json.loads(raw_old)
    pin=old_pin;rows=[];new_ids=[];pinned_snapshots=[];patch_requests=[]
    modes={'asset.bin':'100644','dir/script.sh':'100644','empty.txt':'100644'}
    replacement=work/'edit.bin'
    # Four genuine native descendant generations: two binary changes,
    # one source-only mode transition, then one metadata/mode-only version.
    for i in range(1,5):
        if i in (1,2):
            offset=262144*i-3;data=bytes([94+i])*31;replacement.write_bytes(data)
            args=['asset.bin',str(offset),replacement]
            asset[offset:offset+31]=data;(expected/'asset.bin').write_bytes(asset)
            patch_requests.append(O.patch([('asset.bin',offset,data)]))
        elif i==3:
            data=b'8';replacement.write_bytes(data);args=['dir/script.sh','5',replacement]
            (expected/'dir'/'script.sh').write_bytes(b'echo 8\n')
            modes['dir/script.sh']='100755';os.chmod(expected/'dir'/'script.sh',0o755)
            patch_requests.append(O.patch([('dir/script.sh',5,data)]))
        else:
            data=asset[:1];replacement.write_bytes(data);args=['asset.bin','0',replacement]
            modes['dir/script.sh']='100644';os.chmod(expected/'dir'/'script.sh',0o644)
            patch_requests.append(O.patch([('asset.bin',0,bytes(data))]))
        pin=B.ng(exe,'patch-files',managed,pin,*args).decode().split()[0]
        assert B.HEX64.fullmatch(pin)
        pinned_snapshots.append({p:(expected/p).read_bytes() for p in modes})
        author={'name':f'Native Author {i}','email':'native@example.invalid','unix':1700000000+i,'timezone':'+0530'}
        committer={'name':'Review Bot','email':'review@example.invalid','unix':1700004000+i,'timezone':'-0330'}
        msg=f'Native generation {i}\n\nExact signed-off description.\n'
        row={'pin':pin,'author':author,'committer':committer,'message':msg,'modes':dict(modes)};rows.append(row)
        # Git itself independently constructs the expected tree and raw
        # descendant commit, not bridge's tree or commit generator.
        B.git(expected,'add','--all');tree=B.git(expected,'write-tree').strip().decode()
        env=B.git_env()
        for k,w in [('AUTHOR',author),('COMMITTER',committer)]:
            env['GIT_'+k+'_NAME']=w['name'];env['GIT_'+k+'_EMAIL']=w['email'];env['GIT_'+k+'_DATE']=f"{w['unix']} {w['timezone']}"
        parent=(new_ids or old_ids)[-1]
        new_id=B.run(['git','-C',expected,'-c','core.hooksPath=/dev/null','commit-tree',tree,'-p',parent,'-F','-'],msg.encode(),env).strip().decode()
        B.git(expected,'update-ref','refs/heads/main',new_id,parent)
        new_ids.append(new_id)
    md={'format':'pebble-managed-git-descendants-1','rows':rows}
    metadata=work/'metadata.json';metadata.write_bytes(B.canonical(md));md_digest=B.hash_file(metadata)
    final_pin=pin;managed_before=snapshot(managed);expected_before=snapshot(expected)
    groups=[]
    new=work/'new.json'
    args=[managed,old_manifest,old_digest,final_pin,metadata,md_digest,new]
    digest,p,git_tip=cli(ef,args).split()
    assert p==final_pin and git_tip==new_ids[-1] and digest==B.hash_file(new)
    assert old_manifest.read_bytes()==raw_old and snapshot(managed)==managed_before and snapshot(src)==source_before
    result=json.loads(new.read_bytes());assert result['records'][:len(old_ids)]==before['records']
    assert [r['commit'] for r in result['records']]==old_ids+new_ids
    groups.append('four native descendant edits, exact old history and Git-generated new IDs, no mutation')
    # Immutable and deterministic new manifest; separate destination only.
    repeat=work/'repeat.json';digest2,p2,t2=cli(ef,args[:-1]+[repeat]).split()
    assert (digest2,p2,t2)==(digest,p,git_tip) and repeat.read_bytes()==new.read_bytes()
    groups.append('deterministic immutable manifest extension')
    target=work/'export.git';assert cli(df,['export',managed,new,digest,target])==git_tip
    B.git(target,'fsck','--full','--strict')
    assert B.git(target,'rev-list','--reverse','HEAD').decode().split()==old_ids+new_ids
    records=0;raw_bytes=0
    for h in old_ids+new_ids:
        assert B.git(expected,'cat-file','commit',h)==B.git(target,'cat-file','commit',h)
        ls=B.git(expected,'ls-tree','-rzt','--full-tree',h);assert ls==B.git(target,'ls-tree','-rzt','--full-tree',h)
        for line in ls.split(b'\0'):
            if not line:continue
            mode,kind,obj=line.split(b'\t',1)[0].decode().split()
            b=B.git(expected,'cat-file',kind,obj);assert b==B.git(target,'cat-file',kind,obj)
            records+=1
            if kind=='blob':raw_bytes+=len(b)
    assert snapshot(managed)==managed_before and snapshot(src)==source_before and snapshot(expected)==expected_before
    groups.append('all seven exact commits, raw tree/blob records, modes, author/time/message and strict fsck')
    # Independent native physical oracle for full history. Original patches
    # are calculated from known actual old Git bytes; new requests were
    # supplied explicitly in the test independently of the bridge.
    marker=next(f.read_bytes() for f in managed.iterdir() if f.is_file() and f.stat().st_size==48 and f.read_bytes().startswith(b'PBMF-MANAGED-v5'))
    ident=marker[16:];prev=bytes(32);last=None;native_bytes=0
    for i,r in enumerate(result['records']):
        xs={p:B.git(expected,'cat-file','blob',f['blob']) for p,f in r['files'].items()}
        if i==0:req=O.enroll(xs)
        elif i<3:
            at=65536*i-5
            lo=next(j for j in range(at,at+12) if last['asset.bin'][j]!=xs['asset.bin'][j]);hi=next(j for j in range(at+11,at-1,-1) if last['asset.bin'][j]!=xs['asset.bin'][j])+1
            req=O.patch([('asset.bin',lo,xs['asset.bin'][lo:hi]),('dir/script.sh',5,xs['dir/script.sh'][5:6])])
        else:req=patch_requests[i-3];assert xs==pinned_snapshots[i-3]
        token=bytes.fromhex(r['pin'])
        O.check_physical(managed,xs,ident,prev,req,token)
        for p,b in xs.items():
            assert B.ng(exe,'export-pinned',managed,r['pin'],p)==b;native_bytes+=len(b)
        prev=token;last=xs
    groups.append('independent native canonical physical oracle and all 21 historical files')
    # Faults and mismatches before any new manifest creation, existing data
    # checked unchanged. No use of actual external repo.
    def reject(name,modify=None,override=None):
        x=copy.deepcopy(md)
        if modify:modify(x)
        f=work/(name+'.json');f.write_bytes(B.canonical(x));out=work/(name+'-out.json')
        aa=[managed,old_manifest,old_digest,final_pin,f,B.hash_file(f),out]
        if override:override(aa)
        cli(ef,aa,False);assert not out.exists() and snapshot(managed)==managed_before and old_manifest.read_bytes()==raw_old
        groups.append(name)
    reject('wrong metadata digest',override=lambda a:a.__setitem__(5,'0'*64))
    reject('wrong old manifest digest',override=lambda a:a.__setitem__(2,'0'*64))
    reject('stale expected HEAD',override=lambda a:a.__setitem__(3,old_pin))
    reject('forged expected HEAD',override=lambda a:a.__setitem__(3,'0'*64))
    reject('missing metadata for generation',lambda m:m['rows'].pop())
    reject('extra metadata for generation',lambda m:m['rows'].append(m['rows'][-1]))
    reject('reordered metadata pins',lambda m:m['rows'].reverse())
    reject('duplicate metadata pins',lambda m:m['rows'][1].update(pin=m['rows'][0]['pin']))
    reject('author header injection',lambda m:m['rows'][0]['author'].update(name='Jane\nparent fake'))
    reject('committer email injection',lambda m:m['rows'][0]['committer'].update(email='a@b\n'))
    reject('invalid timestamp',lambda m:m['rows'][0]['author'].update(unix=-1))
    reject('invalid timezone',lambda m:m['rows'][0]['committer'].update(timezone='+1460'))
    reject('missing message',lambda m:m['rows'][0].pop('message'))
    reject('message NUL',lambda m:m['rows'][0].update(message='a\0\n'))
    reject('missing mode',lambda m:m['rows'][0]['modes'].pop('empty.txt'))
    reject('unsupported mode',lambda m:m['rows'][0]['modes'].update({'asset.bin':'120000'}))
    reject('path injection',lambda m:m['rows'][0]['modes'].update({'../evil':'100644'}))
    cli(ef,args,False);assert new.read_bytes()==repeat.read_bytes();groups.append('existing output refusal')
    cli(df,['export',managed,old_manifest,old_digest,work/'stale-export'],False);assert not (work/'stale-export').exists()
    groups.append('original manifest cannot export advanced workspace')
    assert snapshot(managed)==managed_before and snapshot(src)==source_before and snapshot(expected)==expected_before
    # A second publication extends the already extended immutable manifest:
    # actual native no-op snapshot, pure metadata-only new Git commit, all
    # earlier Git history remains exact. No previous export is modified.
    old_export=snapshot(target);old_new=new.read_bytes()
    replacement.write_bytes(asset[:1])
    p5=B.ng(exe,'patch-files',managed,final_pin,'asset.bin','0',replacement).decode().split()[0]
    a5={'name':'Native Author 5','email':'native@example.invalid','unix':1700000005,'timezone':'+0530'}
    c5={'name':'Review Bot','email':'review@example.invalid','unix':1700004005,'timezone':'-0330'}
    msg5='Metadata-only published descendant\n'
    row5={'pin':p5,'author':a5,'committer':c5,'message':msg5,'modes':dict(modes)}
    md5=work/'metadata5.json';md5.write_bytes(B.canonical({'format':'pebble-managed-git-descendants-1','rows':[row5]}))
    env=B.git_env()
    for k,w in [('AUTHOR',a5),('COMMITTER',c5)]:
        env['GIT_'+k+'_NAME']=w['name'];env['GIT_'+k+'_EMAIL']=w['email'];env['GIT_'+k+'_DATE']=f"{w['unix']} {w['timezone']}"
    tree=B.git(expected,'write-tree').strip().decode()
    id5=B.run(['git','-C',expected,'commit-tree',tree,'-p',git_tip,'-F','-'],msg5.encode(),env).strip().decode()
    B.git(expected,'update-ref','refs/heads/main',id5,git_tip)
    md_before=snapshot(managed);expect_before=snapshot(expected)
    second=work/'second.json'
    d5,p55,t5=cli(ef,[managed,new,digest,p5,md5,B.hash_file(md5),second]).split()
    assert (p55,t5)==(p5,id5) and json.loads(second.read_bytes())['records'][:-1]==result['records']
    target2=work/'export2.git';assert cli(df,['export',managed,second,d5,target2])==id5
    B.git(target2,'fsck','--full','--strict');assert B.git(target2,'rev-list','--reverse','HEAD').decode().split()==old_ids+new_ids+[id5]
    assert B.git(target2,'cat-file','commit',id5)==B.git(expected,'cat-file','commit',id5)
    ls=B.git(expected,'ls-tree','-rzt','--full-tree',id5);assert ls==B.git(target2,'ls-tree','-rzt','--full-tree',id5)
    for line in ls.split(b'\0'):
        if not line:continue
        mode,kind,obj=line.split(b'\t',1)[0].decode().split()
        b=B.git(expected,'cat-file',kind,obj);assert b==B.git(target2,'cat-file',kind,obj)
        records+=1
        if kind=='blob':raw_bytes+=len(b)
    assert snapshot(src)==source_before and snapshot(managed)==md_before and snapshot(expected)==expect_before and snapshot(target)==old_export and new.read_bytes()==old_new
    O.check_physical(managed,last,ident,prev,O.patch([('asset.bin',0,bytes(asset[:1]))]),bytes.fromhex(p5))
    for p,b in last.items():assert B.ng(exe,'export-pinned',managed,p5,p)==b;native_bytes+=len(b)
    groups.append('second immutable extension, pure metadata-only native descendant, independent Git identity')
    new_ids.append(id5)
    out=dict(groups=groups,count=len(groups),original_commits=len(old_ids),native_descendants=len(new_ids),historical_tree_blob_records=records,raw_git_file_bytes=raw_bytes,raw_native_file_bytes=native_bytes,all_original_ids_preserved=True,all_new_ids_match_independent_git=True,source_and_managed_unchanged=True,strict_git_fsck=True,native_sha256=B.hash_file(exe),scope='explicit local bridge; no source mutation or remote publication')
    report.write_text(json.dumps(out,sort_keys=True,indent=2)+'\n');print(len(groups),'groups passed')
if __name__=='__main__':main()
