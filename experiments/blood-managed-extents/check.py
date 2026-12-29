#!/usr/bin/env python3
"""Independent Python implementation; native CLI exercised with disposable files."""
import hashlib, json, os, random, statistics, struct, subprocess, tempfile, time
from pathlib import Path
B=65536
BIN=Path(__file__).resolve().parent/'pebble-extent'
SEED=Path(os.environ.get('PEBBLE_SEED', '/tmp/pebble-single-proof-e2e-timed/seed.bin'))
def H(*parts):
    h=hashlib.sha256()
    for p in parts:h.update(p)
    return h.digest()
def U(*xs):return struct.pack('>'+'Q'*len(xs),*xs)
def leaf(i,b):return H(b'PBEXT1-leaf\0',U(i,len(b)),b)
def branch(i,n,l,r):return H(b'PBEXT1-branch\0',U(i,n),l,r)
def outer(size,t):return H(b'PBEXT1-root\0',U(size,B),t)
def build(data):
    leaves=[leaf(i,data[p:p+B]) for i,p in enumerate(range(0,len(data),B))]
    nodes={}
    def recur(i,n):
        if n==0:return H(b'PBEXT1-empty\0')
        if n==1:r=leaves[i]
        else:
            k=n//2;r=branch(i,n,recur(i,k),recur(i+k,n-k))
        nodes[i,n]=r;return r
    return outer(len(data),recur(0,len(leaves))),nodes
def prove(nodes,n,i):
    start=0;out=b''
    while n>1:
        k=n//2
        if i<start+k:out+=nodes[start+k,n-k];n=k
        else:out+=nodes[start,k];start+=k;n-=k
    assert start==i
    return out
def req(total,index,off,new,old,proof):
    return b'PBEXT1\0\0'+U(total,index,off,len(new),len(old),len(proof))+old+new+proof
def invoke(*args,valid=True):
    t=time.perf_counter_ns()
    p=subprocess.run([str(BIN),*map(str,args)],capture_output=True,timeout=30)
    elapsed=(time.perf_counter_ns()-t)/1e6
    if valid:assert p.returncode==0,p.stderr
    else:assert p.returncode!=0 and not p.stdout,(p.returncode,p.stdout,p.stderr)
    return p.stdout,elapsed
def quant(xs):return dict(min=min(xs),median=statistics.median(xs),max=max(xs))
def main():
    r=random.Random(20261229); checks=[]; hist=[]
    with tempfile.TemporaryDirectory(prefix='pebble-extent-') as d:
        d=Path(d); f=d/'asset'; w=d/'request'
        def root(data):
            expect,_=build(data);f.write_bytes(data)
            got,_=invoke('root',f);assert got==expect;return expect
        def one(data,i,off,new):
            before,nodes=build(data)
            old=data[i*B:(i+1)*B]
            proof=prove(nodes,(len(data)+B-1)//B,i)
            request=req(len(data),i,off,new,old,proof)
            w.write_bytes(request)
            out,_=invoke('patch',before.hex(),w)
            patched=old[:off]+new+old[off+len(new):]
            # Exact byte reconstruction using only native returned leaf; independent target.
            actual=data[:i*B]+out[32:]+data[i*B+len(old):]
            expected=data[:i*B+off]+new+data[i*B+off+len(new):]
            assert actual==expected and out[32:]==patched and len(out)==32+len(old)
            assert out[:32]==root(expected)
            return actual,before,request,out[:32],len(proof)
        for size in [0,1,2,B-1,B,B+1,2*B,2*B+1,3*B,5*B-27,17*B+31]:
            data=r.randbytes(size);root(data);checks.append(f'root-{size}')
            if size:
                for index in sorted({0,(size-1)//B}):
                    n=min(B,size-index*B);offset=n-1
                    data,*_=one(data,index,offset,b'\xf1');checks.append(f'edge-{size}-{index}')
        data=r.randbytes(5*B+31)
        for j in range(100):
            off=r.randrange(len(data));i=off//B
            size=min(r.randrange(1,4097),B-off%B,len(data)-off)
            data,*_=one(data,i,off%B,r.randbytes(size));checks.append(f'random-{j}')
        # Two independent sequential proofs for one cross-boundary overwrite.
        old=data; start=B-17; repl=r.randbytes(70)
        data,*_=one(data,0,start,repl[:17]);data,*_=one(data,1,0,repl[17:])
        assert data==old[:start]+repl+old[start+70:];checks.append('cross-boundary-sequential')
        # Non-power-of-two proof, final short extent, corruption and framing.
        data=r.randbytes(2*B+17);root(data)
        _,prior,request,newroot,_=one(data,2,2,b'abc')
        def rejected(name,request,expected=prior):
            w.write_bytes(request);invoke('patch',expected.hex(),w,valid=False);checks.append(name)
        def flip(s,at):
            b=bytearray(s);b[at]^=1;return bytes(b)
        def field(s,index,value):return s[:8+index*8]+U(value)+s[16+index*8:]
        for name,b in [('bad-magic',flip(request,0)),('bad-old',flip(request,56)),
                       ('bad-sibling',flip(request,-1)),('truncated',request[:-1]),
                       ('trailing',request+b'x'),('truncated-header',request[:55])]:
            rejected(name,b)
        for name,index,value in [('wrong-total',0,len(data)+1),('empty-total',0,0),('huge-total',0,2**64-1),
                                 ('wrong-index',1,1),('huge-index',1,2**64-1),('bad-offset',2,17),
                                 ('huge-offset',2,2**64-1),('empty-patch',3,0),('oversized-patch',3,16),
                                 ('wrong-old-length',4,16),('noncanonical-proof-length',5,31),
                                 ('excessive-proof-length',5,2**64-1)]:
            rejected(name,field(request,index,value))
        rejected('wrong-prior-root',request,flip(prior,0))
        rejected('stale-request-after-update',request,newroot)
        # Valid proof length is shape-dependent, not just <= max.
        prooflen=int.from_bytes(request[48:56],'big')
        rejected('extra-proof-node',field(request,5,prooflen+32)+bytes(32))
        rejected('missing-proof-node',field(request,5,prooflen-32)[:-32])
        # Explicitly prove the selective contract: an untouched cold extent is
        # not read by patch, but a full reconstruction checks it.
        w.write_bytes(request);out,_=invoke('patch',prior.hex(),w)
        corrupted=flip(data,0);f.write_bytes(corrupted)
        coldroot,_=invoke('root',f);assert coldroot!=prior
        reconstructed=corrupted[:2*B]+out[32:]
        f.write_bytes(reconstructed);coldnew,_=invoke('root',f)
        assert coldnew!=out[:32] and out[:32]==newroot
        checks.append('cold-corruption-requires-full-scrub')
        # Actual seed + the benchmark's exact localized XOR edits.
        data=SEED.read_bytes();root(data)
        seed_sha=H(data).hex()
        for revision in range(1,6):
            off=(len(data)//5*revision+4096)%(len(data)-4096)
            patch=bytes(x^0xa5 for x in data[off:off+4096])
            before=data;cursor=0
            while cursor<len(patch):
                n=min(len(patch)-cursor,B-(off+cursor)%B)
                data,prior,request,newroot,prooflen=one(data,(off+cursor)//B,(off+cursor)%B,patch[cursor:cursor+n])
                cursor+=n
            assert data==before[:off]+patch+before[off+4096:]
            hist.append(dict(revision=revision,offset=off,root=build(data)[0].hex(),raw_sha256=H(data).hex()))
            checks.append(f'actual-revision-{revision}')
        assert request and len(request)<len(data) and newroot==build(data)[0]
        f.write_bytes(data);w.write_bytes(request)
        # Exclude prior enrollment, proof generation, and materializing full new
        # file; measure only root rebuild vs already-proved bounded update.
        rows=[]
        for j in range(31):
            modes=['root','patch'];r.shuffle(modes);timings={}
            for mode in modes:
                if mode=='root':
                    out,ms=invoke('root',f);assert out==newroot
                else:
                    out,ms=invoke('patch',prior.hex(),w);assert out[:32]==newroot
                timings[mode]=ms
            rows.append(dict(order=modes,**timings))
        result=dict(seed_sha256=seed_sha,asset_bytes=len(data),checks=checks,history=hist,
                    last_patch_request_bytes=len(request),last_patch_bytes=len(patch),proof_bytes=prooflen,
                    full_bytes=len(data),rows=rows,
                    full_ms=quant([x['root'] for x in rows]),patch_ms=quant([x['patch'] for x in rows]),
                    paired_speedup=quant([x['root']/x['patch'] for x in rows]),
                    patch_wins=sum(x['patch']<x['root'] for x in rows),
                    scope='Native CLI, equal-length fixed extent root rebuild vs prior-root authenticated patch, not Git or v2 raw SHA, excludes enrollment/proof preparation and durable storage.')
        print(json.dumps(result,indent=2))
if __name__=='__main__':main()
