#!/usr/bin/env python3
"""Independent reference and native Linux process-crash test; fixture only."""
import fcntl, hashlib, json, os, random, select, struct, subprocess, tempfile, time
from pathlib import Path
B=65536
NATIVE=Path(__file__).with_name('managed')
SEED=Path(os.environ.get('PEBBLE_SEED','/tmp/pebble-single-proof-e2e-timed/seed.bin'))
def H(b):return hashlib.sha256(b).digest()
def U(*v):return struct.pack('>'+'Q'*len(v),*v)
def tree(data,d=None):
    n=(len(data)+B-1)//B
    def recur(i,n):
        if n==0:return H(b'PBEXT1-empty\0')
        if n==1:
            b=data[i*B:(i+1)*B];w=b'PBEXT1-leaf\0'+U(i,len(b))+b
        else:
            k=n//2;w=b'PBEXT1-branch\0'+U(i,n)+recur(i,k)+recur(i+k,n-k)
        h=H(w)
        if d is not None:assert (d/('node-'+h.hex())).read_bytes()==w
        return h
    t=recur(0,n);return t,H(b'PBEXT1-root\0'+U(len(data),B)+t)
def gen(asset,prev,data,request):
    t,r=tree(data);w=b'PBEXG1\0\0'+asset+prev+U(len(data))+t+request
    return H(w),r,w
def cmd(*a,ok=True):
    t=time.perf_counter_ns();p=subprocess.run([str(NATIVE),*map(str,a)],capture_output=True,timeout=60)
    dt=(time.perf_counter_ns()-t)/1e6
    if ok:assert p.returncode==0,(a,p.returncode,p.stderr)
    else:assert p.returncode!=0 and not p.stdout,(a,p.returncode,p.stdout,p.stderr)
    return p.stdout,dt
def report(b):
    tok,root,io=b.split();return bytes.fromhex(tok.decode()),bytes.fromhex(root.decode()),int(io)
def req(off,p):return b'PBEXUP1\0'+U(off,len(p))+p
def setup(base,data,asset):
    d=base/'store';d.mkdir(mode=0o700);(d/'EXPERIMENT').write_bytes(b'PBEX-FIXTURE-v1\0'+asset);(d/'guard').touch(mode=0o600)
    src=base/'asset';src.write_bytes(data)
    out,ms=cmd('enroll',d,src);tok,root,io=report(out);e,r,w=gen(asset,bytes(32),data,H(data))
    assert (tok,root,io)==(e,r,len(data));assert (d/'HEAD').read_bytes()==e
    assert (d/('gen-'+tok.hex())).read_bytes()==w
    tree(data,d);assert cmd('export',d,tok.hex())[0]==data
    return d,tok,ms
def patch(d,base,tok,asset,data,off,p,fault='',ok=True):
    wire=req(off,p);f=base/'request';f.write_bytes(wire)
    out,ms=cmd('patch',d,tok.hex(),f,fault,ok=ok)
    if not ok:return
    exp=data[:off]+p+data[off+len(p):]
    e,r,w=gen(asset,tok,exp,H(wire));g,root,io=report(out)
    assert (g,root)==(e,r);assert (d/'HEAD').read_bytes()==e
    assert (d/('gen-'+g.hex())).read_bytes()==w
    assert (d/('request-'+H(wire).hex())).read_bytes()==wire
    tree(exp,d);assert cmd('export',d,g.hex())[0]==exp
    return exp,g,io,ms
def kill_at(d,tok,f,point):
    p=subprocess.Popen([str(NATIVE),'patch',str(d),tok.hex(),str(f),'pause-'+point],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        assert select.select([p.stdout],[],[],20)[0],point
        got=p.stdout.readline();assert got==('PAUSED '+point+'\n').encode(),(point,got,p.stderr.read() if p.poll() is not None else '')
        p.kill();_,err=p.communicate(timeout=10);assert p.returncode==-9,(point,p.returncode,err)
    finally:
        if p.poll() is None:p.kill();p.communicate()
def metrics(d):
    files=list(d.iterdir())
    return dict(store_bytes=sum(f.stat().st_size for f in files),store_files=len(files),
                node_bytes=sum(f.stat().st_size for f in files if f.name.startswith('node-')),
                node_files=sum(f.name.startswith('node-') for f in files))
def main():
    rnd=random.Random(20261229);checks=[];events=[];hist=[]
    for size in [0,1,B-1,B,B+1,3*B+7]:
        with tempfile.TemporaryDirectory(prefix='pbex-') as p:
            b=Path(p);data=rnd.randbytes(size);asset=rnd.randbytes(32);d,t,_=setup(b,data,asset);checks.append(f'enroll-export-{size}')
            if size:
                ndata,t2,_,_=patch(d,b,t,asset,data,size-1,b'X');assert ndata==data[:-1]+b'X';checks.append(f'last-byte-{size}')
                assert cmd('export-pinned',d,t.hex())[0]==data;checks.append(f'old-generation-{size}')
    # Seven seams. Both actual SIGKILL and reported injected failure.
    for mode in ('kill','fail'):
        for point in ('partial-tree','nodes','manifest','objects-sync','head-stage','head-rename','head-sync'):
            with tempfile.TemporaryDirectory(prefix='pbex-') as p:
                b=Path(p);data=rnd.randbytes(4*B+31);asset=rnd.randbytes(32);d,t,_=setup(b,data,asset)
                # Four/five leaves split at 2: cross the root split.
                off=2*B-31;change=rnd.randbytes(95);w=req(off,change);f=b/'request';f.write_bytes(w)
                exp=data[:off]+change+data[off+len(change):];new,root,_=gen(asset,t,exp,H(w))
                if mode=='kill':kill_at(d,t,f,point)
                else:cmd('patch',d,t.hex(),f,point,ok=False)
                visible=(d/'HEAD').read_bytes()
                expected=new if point in ('head-rename','head-sync') else t
                assert visible==expected
                assert cmd('export',d,visible.hex())[0]==(exp if visible==new else data)
                # Exact retry: if old head still visible, publish, else reaffirm exact existing successor.
                out,_=cmd('patch',d,t.hex(),f,'');assert report(out)[:2]==(new,root)
                assert (d/'HEAD').read_bytes()==new;tree(exp,d)
                assert (d/('request-'+H(w).hex())).read_bytes()==w
                assert cmd('export',d,new.hex())[0]==exp and cmd('export-pinned',d,t.hex())[0]==data
                out,_=cmd('patch',d,t.hex(),f,'');assert report(out)[:2]==(new,root)
                f.write_bytes(req(off,b'W'));cmd('patch',d,t.hex(),f,'',ok=False)
                assert (d/'HEAD').read_bytes()==new
                checks.append(f'{mode}-{point}')
                events.append(dict(mode=mode,point=point,visible='new' if visible==new else 'old',retry='exact-new',stale='refused'))
    with tempfile.TemporaryDirectory(prefix='pbex-') as p:
        b=Path(p);data=rnd.randbytes(4*B+7);asset=rnd.randbytes(32);d,t,_=setup(b,data,asset);f=b/'request';f.write_bytes(req(0,b'K'))
        with (d/'guard').open('rb+') as fd:
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);cmd('patch',d,t.hex(),f,'',ok=False)
        assert (d/'HEAD').read_bytes()==t;checks.append('locked-writer')
        for k,w in [('bad-magic',b'x'+req(0,b'K')[1:]),('zero',req(0,b'')),('off',req(len(data),b'K')),('overflow',req(2**64-1,b'K')),('trailing',req(0,b'K')+b'W'),('truncated',req(0,b'K')[:-1]),('huge-len',b'PBEXUP1\0'+U(0,2**64-1)+b'K')]:
            f.write_bytes(w);cmd('patch',d,t.hex(),f,'',ok=False);assert (d/'HEAD').read_bytes()==t;checks.append(k)
        f.write_bytes(req(0,b'K'));cmd('patch',d,t.hex(),f,'typo',ok=False);checks.append('bad-fault')
        # Demanded leaf corruption: no new head.
        old=data[:B];file=d/('node-'+H(b'PBEXT1-leaf\0'+U(0,len(old))+old).hex());original=file.read_bytes();file.write_bytes(original[:-1]+bytes([original[-1]^1]))
        cmd('patch',d,t.hex(),f,'',ok=False);assert (d/'HEAD').read_bytes()==t;checks.append('demand-corruption-refused')
        file.write_bytes(original)
        # A cold leaf is NOT checked by selective mutation: strict export refuses.
        old=data[3*B:4*B];file=d/('node-'+H(b'PBEXT1-leaf\0'+U(3,len(old))+old).hex());original=file.read_bytes();file.write_bytes(original[:-1]+bytes([original[-1]^1]))
        out,_=cmd('patch',d,t.hex(),f,'');new,root,_=report(out)
        exp=b'K'+data[1:];assert root==tree(exp)[1]
        cmd('export',d,new.hex(),ok=False);checks.append('cold-corruption-strict-export-refused')
        file.write_bytes(original);assert cmd('export',d,new.hex())[0]==exp
        # Exact retry fails if retained request is corrupted; head remains intact.
        w=req(0,b'K');j=d/('request-'+H(w).hex());j.write_bytes(w[:-1]+b'X')
        cmd('patch',d,t.hex(),f,'',ok=False);assert (d/'HEAD').read_bytes()==new
        j.write_bytes(w);assert report(cmd('patch',d,t.hex(),f,'')[0])[0]==new;checks.append('retained-request-corruption-refused')
        # Historical generations and wrong marker identity.
        cmd('export',d,t.hex(),ok=False);assert cmd('export-pinned',d,t.hex())[0]==data;checks.append('pinned-old-vs-live')
        (d/'EXPERIMENT').write_bytes(b'PBEX-FIXTURE-v1\0'+rnd.randbytes(32));cmd('export',d,new.hex(),ok=False);checks.append('asset-id-binding')
    # Actual 16MiB seed on real workspace filesystem, same five edits as benchmark.
    # This measures only native managed transactions; not a speed comparison.
    with tempfile.TemporaryDirectory(prefix='pbex-actual-',dir=Path(__file__).parent) as p:
        b=Path(p);data=SEED.read_bytes() if SEED.exists() else random.Random(20261228).randbytes(16777216)
        assert H(data).hex()=='7308d10c21d77e99446deae2aec2b7a174b7bb38587916c0a94051a2b8c12993'
        asset=rnd.randbytes(32);d,t,m=setup(b,data,asset);expected=[(t,H(data))]
        hist.append(dict(revision=0,token=t.hex(),raw_sha=H(data).hex(),enroll_ms=m,bytes=len(data),**metrics(d)))
        for rev in range(1,6):
            off=(len(data)//5*rev+4096)%(len(data)-4096);p=bytes(x^0xa5 for x in data[off:off+4096])
            data,t,io,ms=patch(d,b,t,asset,data,off,p);expected.append((t,H(data)))
            hist.append(dict(revision=rev,token=t.hex(),root=tree(data)[1].hex(),raw_sha=H(data).hex(),old_node_bytes=io,patch_ms=ms,offset=off,**metrics(d)));checks.append(f'actual-{rev}')
        # True atomic cross-leaf edit at 2nd leaf boundary.
        off=2*B-17;data,t,io,ms=patch(d,b,t,asset,data,off,b'Q'*4096);expected.append((t,H(data)));hist.append(dict(revision=6,token=t.hex(),root=tree(data)[1].hex(),raw_sha=H(data).hex(),old_node_bytes=io,patch_ms=ms,offset=off,**metrics(d)))
        for old,h in expected:assert H(cmd('export-pinned',d,old.hex())[0])==h
        checks.append('actual-atomic-cross-leaf');checks.append('actual-all-seven-generations-exported')
    print(json.dumps(dict(checks=checks,events=events,history=hist,scope='Native disposable synchronized immutable store, process termination only, no production or power-loss claim; old_node_bytes is successful authenticated tree-read counter only, not total physical bytes.'),indent=2))
if __name__=='__main__':main()
