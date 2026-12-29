#!/usr/bin/env python3
"""Bind new native managed generations to deterministic local Git descendants."""
import argparse, json, re, sys
import bridge as B

def load_pinned(path,digest):
    B.require(B.HEX64.fullmatch(digest) and path.is_file() and path.stat().st_size<=B.MAX_MANIFEST,'external file bound')
    raw=path.read_bytes()
    B.require(B.sha(raw)==digest,'external digest mismatch')
    m=json.loads(raw);B.require(B.canonical(m)==raw,'noncanonical external JSON')
    return m,raw

def ident(x):
    B.require(isinstance(x,dict) and set(x)=={'name','email','unix','timezone'},'identity schema')
    n,e,t,z=x['name'],x['email'],x['unix'],x['timezone']
    # A deliberately narrow canonical Git identity grammar. No header
    # injection, Git's leading/trailing identity trimming, or unsafe dates.
    B.require(isinstance(n,str) and 1<=len(n.encode('utf-8'))<=256 and n==n.strip() and n[0] not in '.,:;""\'' and n[-1] not in '.,:;""\'' and all(ord(c)>=32 and ord(c)!=127 and c not in '<>' for c in n),'identity name')
    B.require(isinstance(e,str) and re.fullmatch(r'[A-Za-z0-9_.+%-]+@[A-Za-z0-9.-]+',e) and len(e)<=254,'identity email')
    B.require(type(t) is int and 1<=t<=253402300799,'identity unix timestamp')
    B.require(isinstance(z,str) and re.fullmatch(r'[+-][0-9]{4}',z) and z!='-0000' and int(z[1:3])<=14 and int(z[3:])<60 and (int(z[1:3])<14 or z[3:]=='00'),'identity timezone')
    return f'{n} <{e}> {t} {z}'.encode('utf-8')

def metadata_row(r,paths):
    B.require(isinstance(r,dict) and set(r)=={'pin','author','committer','message','modes'},'metadata row schema')
    B.require(isinstance(r['pin'],str) and B.HEX64.fullmatch(r['pin']),'metadata pin')
    a=ident(r['author']);c=ident(r['committer']);m=r['message']
    B.require(isinstance(m,str) and 0<len(m.encode('utf-8'))<=65536 and m.endswith('\n') and '\0' not in m and '\r' not in m,'canonical commit message ending newline required')
    modes=r['modes'];B.require(isinstance(modes,dict) and set(modes)==set(paths) and all(v in ('100644','100755') for v in modes.values()),'complete regular-file modes required')
    return a,c,m.encode('utf-8')

def new_tree(previous,files):
    # Preserve the original tree structure (including explicit empty trees).
    # Replace only known regular leaf modes and IDs, then hash canonical raw
    # Git tree bytes. A repeated old subtree can resolve differently by path.
    out={}
    def walk(h,prefix=''):
        old=B.un64(previous['trees'][h],B.MAX_TREE);pos=0;rows=[]
        while pos<len(old):
            sp=old.index(b' ',pos);z=old.index(b'\0',sp+1)
            mode=old[pos:sp];name=old[sp+1:z];ch=old[z+1:z+21].hex();pos=z+21
            path=prefix+name.decode('ascii')
            if mode==b'40000':new=walk(ch,path+'/');newmode=mode
            else:
                f=files[path];new=f['blob'];newmode=f['mode'].encode()
            rows.append(newmode+b' '+name+b'\0'+bytes.fromhex(new))
        raw=b''.join(rows);h=B.oid('tree',raw);out[h]=B.b64(raw);return h
    root=walk(previous['tree'])
    return root,out

def extend(exe,managed,old_manifest,old_digest,expected_head,metadata,metadata_digest,output):
    managed=B.abs_path(managed);old_manifest=B.abs_path(old_manifest);metadata=B.abs_path(metadata);output=B.new_path(output)
    B.no_overlap(managed,old_manifest,metadata,output);B.outside_repo(output)
    B.require(B.HEX64.fullmatch(expected_head),'explicit expected current native HEAD required')
    m,old_raw=load_pinned(old_manifest,old_digest)
    md,_=load_pinned(metadata,metadata_digest)
    B.require(isinstance(md,dict) and set(md)=={'format','rows'} and md['format']=='pebble-managed-git-descendants-1','metadata format')
    # Verify all imported raw Git objects and every old native snapshot at
    # the exact new current HEAD, plus complete current native physical scrub.
    ancestry=B.verify_manifest(exe,managed,m,expected_head=expected_head)
    prior=len(m['records']);new_pins=ancestry[prior:]
    rows=md['rows']
    B.require(isinstance(rows,list) and 1<=len(rows)==len(new_pins) and len(ancestry)<=B.MAX_HISTORY,'one metadata row for each new generation')
    previous=m['records'][-1];paths=previous['files']
    parsed=[metadata_row(row,paths) for row in rows]
    B.require([r['pin'] for r in rows]==new_pins,'metadata pins must exactly follow new ancestry')
    records=list(m['records'])
    for pin,row,(author,committer,message) in zip(new_pins,rows,parsed):
        inventory=B.ng(exe,'status',managed,pin).decode().splitlines()[1:]
        sizes={x.split()[0]:int(x.split()[1]) for x in inventory}
        B.require(sizes=={p:f['size'] for p,f in previous['files'].items()},'native path/size changed')
        files={}
        for p,size in sorted(sizes.items()):
            blob=B.ng(exe,'export-pinned',managed,pin,p)
            B.require(len(blob)==size,'native file length')
            files[p]=dict(mode=row['modes'][p],blob=B.oid('blob',blob),sha256=B.sha(blob),size=size)
        root,trees=new_tree(previous,files)
        raw=b'tree '+root.encode()+b'\nparent '+previous['commit'].encode()+b'\nauthor '+author+b'\ncommitter '+committer+b'\n\n'+message
        r=dict(commit=B.oid('commit',raw),raw=B.b64(raw),tree=root,trees=trees,files=files,pin=pin)
        records.append(r);previous=r
    result=dict(format=m['format'],tip=previous['commit'],records=records)
    payload=B.canonical(result)
    B.require(len(payload)<=B.MAX_MANIFEST and result['records'][:prior]==m['records'],'new manifest bound or old history changed')
    # Independent second pass of the existing exporter verifier, exact full
    # manifest incl newly generated Git records, native bytes, and cache bound.
    B.verify_manifest(exe,managed,result)
    B.require(old_manifest.read_bytes()==old_raw,'old manifest changed')
    B.write_new(output,payload)
    print(B.sha(payload),expected_head,result['tip'])

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--native',required=True);p.add_argument('--native-sha256',required=True)
    p.add_argument('managed');p.add_argument('old_manifest');p.add_argument('old_manifest_sha256')
    p.add_argument('expected_native_head');p.add_argument('metadata');p.add_argument('metadata_sha256');p.add_argument('new_manifest')
    a=p.parse_args()
    try:extend(B.native(a.native,a.native_sha256),a.managed,a.old_manifest,a.old_manifest_sha256,a.expected_native_head,a.metadata,a.metadata_sha256,a.new_manifest)
    except (ValueError,KeyError,TypeError,OSError,B.subprocess.SubprocessError) as e:
        print('descendants refused:',e,file=sys.stderr);return 1
    return 0
if __name__=='__main__':sys.exit(main())
