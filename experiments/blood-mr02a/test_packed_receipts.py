#!/usr/bin/env python3
"""Convert only generated MR01 fixture canonical bytes to an independently
verified synthetic raw-packed copy, then compare exact MR02 receipts."""
import argparse,hashlib,json,pathlib,shutil,stat,struct,subprocess,tempfile
P=pathlib.Path
p=argparse.ArgumentParser()
for name in ('native','go','pack','init','fixture','report'):p.add_argument('--'+name,type=P,required=True)
a=p.parse_args()
native,go,pack,init,fixture,report=[getattr(a,k).resolve() for k in ('native','go','pack','init','fixture','report')]
def sha(x):return hashlib.sha256(x).hexdigest()
def snap(repo):
    return {str(f.relative_to(repo)):(f.lstat().st_ino,f.lstat().st_mode,f.lstat().st_ctime_ns,sha(f.read_bytes()) if stat.S_ISREG(f.lstat().st_mode) else None) for f in repo.rglob('*')}
def run(bin,repo,*args,rc=0):
    r=subprocess.run([str(bin),*map(str,args)],cwd=repo,capture_output=True,timeout=60)
    assert r.returncode==rc,(args[0],r.returncode,r.stderr[-500:])
    return r.stdout
def plan_id(raw):return raw.splitlines()[0].split(b'\t')[1].decode()
def leaf(id):return 'plan-'+id.split(':')[-1]+'.mrplan'
rows=[]
with tempfile.TemporaryDirectory(prefix='mr02-packed-') as t:
    t=P(t);r=t/'packed';r.mkdir();run(init,r,'init')
    old=fixture/'.pebble';new=r/'.pebble';original=snap(fixture)
    # Fixture-only marker setup, no source writes; publish all canonical
    # object payloads through actual validated native initial pack writer.
    (new/'format').write_bytes((old/'format').read_bytes())
    items=[]
    for f in (old/'objects').glob('*.obj'):
        wire=f.read_bytes();assert wire[:4]==b'PB2\0';ident=wire[4:5]+hashlib.sha256(wire).digest()
        assert f.name==f'0{ident[0]}-{ident[1:].hex()}.obj'
        items.append((ident,wire))
    assert len(items)<4096
    batch=t/'batch';batch.write_bytes(b'PBBATCH\0'+struct.pack('>I',len(items))+b''.join(ident+struct.pack('>Q',len(wire))+wire for ident,wire in sorted(items)))
    run(pack,r,'pack',r,batch)
    (new/'HEAD').write_bytes((old/'HEAD').read_bytes());(new/'index').write_bytes((old/'index').read_bytes())
    for f in (old/'refs').glob('*.ref'):shutil.copyfile(f,new/'refs'/f.name)
    for f in fixture.iterdir():
        if f.name=='.pebble':continue
        if f.is_dir():shutil.copytree(f,r/f.name,symlinks=True)
        elif f.is_symlink():(r/f.name).symlink_to(f.readlink())
        else:shutil.copy2(f,r/f.name)
    assert not list((new/'objects').iterdir())
    run(go,r,'fsck')
    baseline=snap(r);d1=t/'loose-plans';d2=t/'packed-plans';d1.mkdir();d2.mkdir()
    for x,y in [('main','clean-topic'),('main','conflict-topic'),('collision-left','collision-right')]:
        loose=run(native,fixture,'create-plan',fixture,x,y,d1)
        packed=run(native,r,'create-plan',r,x,y,d2)
        id=plan_id(loose)
        assert plan_id(packed)==id and (d1/leaf(id)).read_bytes()==(d2/leaf(id)).read_bytes()
        cross=run(native,r,'inspect-plan',r,d1,id)
        assert cross.splitlines()[1]==b'plan-state\tcurrent' and snap(fixture)==original and snap(r)==baseline
        rows.append({'name':x+' '+y,'exact_packed_loose_receipt':True,'cross_store_inspection':True})
    pth=next(new.glob('pack-*.pack'));wire=pth.read_bytes();pth.write_bytes(wire[:-1]+bytes([wire[-1]^1]));bad=snap(r)
    assert not run(native,r,'inspect-plan',r,d2,id,rc=1) and snap(r)==bad
    rows.append({'name':'packed footer corruption invalidates historical receipt','rejected':True,'source_unchanged':True})
    assert snap(fixture)==original
report.write_text(json.dumps({'checks':rows,'raw_object_count':len(items),'go_fsck_verified':True,'fixture_scope':'same synthetic Git-imported history repacked using actual native pack writer, not live conversion'},indent=2)+'\n')
print('PASS',len(rows),'packed receipt checks; canonical records',len(items))
