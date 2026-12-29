"""Future actual synthetic raw-native graph for UX15. No invocation on import.
Caller must provide a freshly generated private test parent, not a user path.
No native commands or server calls here; only fixture harness writes.
"""
import hashlib
from pathlib import Path
import reconcile_fixture as f, conflict

def graph(parent):
    root=parent/'coverage-fixture';root.mkdir(mode=0o700);meta=root/'.pebble';meta.mkdir(mode=0o700);objects=meta/'objects';objects.mkdir(mode=0o700);refs=meta/'refs';refs.mkdir(mode=0o700)
    (meta/'format').write_bytes(b'pebble-format 2\nrequires filesystem-v1\nrequires staging-v1\n');(meta/'HEAD').write_bytes(b'ref: heads/main\n')
    def put(kind,payload):
        raw=b'PB2\0'+bytes([kind])+f.u64(len(payload))+payload;digest=hashlib.sha256(raw).digest();p=objects/(f'{kind:02x}-{digest.hex()}.obj')
        if p.exists():assert p.read_bytes()==raw
        else:p.write_bytes(raw)
        return f'pv2:{f.KINDS[kind]}:sha256:{digest.hex()}',bytes([kind])+digest
    def entry(data,mode=0,parts=None):
        parts=parts or [data];assert b''.join(parts)==data
        chunks=[(put(1,x),len(x)) for x in parts];page=put(2,f.u32(len(chunks))+b''.join(c[1]+f.u64(n) for c,n in chunks));manifest=put(3,f.u64(len(data))+hashlib.sha256(data).digest()+f.u32(1)+page[1]+f.u64(len(data)))
        return {'manifest':manifest[0],'mode':mode,'kind':('regular','executable','symlink','directory-link')[mode],'length':str(len(data)),'sha256':hashlib.sha256(data).hexdigest()}
    def tree(entries):return put(4,f.u32(len(entries))+b''.join(f.string(p)+bytes([e['mode'],3])+bytes.fromhex(e['manifest'].split(':')[-1]) for p,e in sorted(entries.items())))
    def commit(t,parents,msg):return put(5,t[1]+f.u32(len(parents))+b''.join(p[1] for p in parents)+f.string('Local synthetic reviewer')+f.string('local@example.invalid')+f.u64(2)+f.u32(0)+b'+0000'+f.string(msg))
    common=entry(b'unchanged\n');same=b'represent same content\n';base={f'unchanged/{i:02d}.txt':common for i in range(5)}
    base.update({'removed.txt':common,'both-deleted.txt':common,'representation.txt':entry(same),'mode.sh':entry(b'#!/bin/sh\n')})
    left=dict(base);right=dict(base)
    for i in range(22):left[f'changed/{i:02d}.txt']=entry(f'independent left {i}\n'.encode())
    del left['removed.txt'];del left['both-deleted.txt'];del right['both-deleted.txt']
    left['mode.sh']=entry(b'#!/bin/sh\n',1);right['representation.txt']=entry(same,parts=[same[:9],same[9:]])
    bt,lt,rt=(tree(x) for x in (base,left,right));b=commit(bt,[],'coverage base');l=commit(lt,[b],'coverage left');r=commit(rt,[b],'coverage right');name='heads/main';(refs/(hashlib.sha256(name.encode()).hexdigest()+'.ref')).write_bytes(f.string(name)+l[1])
    triple=(b[0],l[0],r[0]);rows=[]
    for p in sorted(set(base)|set(left)|set(right)):
        old,a,z=base.get(p),left.get(p),right.get(p);d,c=conflict.decision(old,a,z);rows.append({'path':p,'decision':d,'base':old,'left':a,'right':z,'candidate':c})
    h=dict(zip(('base','left','right'),triple));h.update(base_tree=bt[0],left_tree=lt[0],right_tree=rt[0],total=len(rows),conflicts=0,namespace_conflicts=0,unchanged=sum(x['decision']=='unchanged' for x in rows),collision_groups=0)
    assert len(rows)==31
    return root,triple,h,rows
