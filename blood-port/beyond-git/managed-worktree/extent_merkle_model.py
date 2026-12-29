#!/usr/bin/env python3
"""Work-count-only prototype for explicit fixed-block managed large assets.
Not a repository format, storage writer, syscall benchmark or trusted snapshot.
"""
import argparse,hashlib,json,random,struct,pathlib
B=65536
def h(data):return hashlib.sha256(data).digest()
def u(n):return struct.pack(">Q",n)
def leaf(data):return len(data),h(b"PB-ASSET-LEAF-EXPERIMENT-v1\0"+u(len(data))+data)
def branch(left,right):
    return left[0]+right[0],h(b"PB-ASSET-NODE-EXPERIMENT-v1\0"+u(left[0])+left[1]+u(right[0])+right[1])
def root_hash(node,length):
    assert node[0]==length
    return h(b"PB-ASSET-ROOT-EXPERIMENT-v1\0"+u(B)+u(length)+node[1])
def build(data):
    n=max(1,(len(data)+B-1)//B);cap=1<<(n-1).bit_length()
    a=[None]*(2*cap)
    for i in range(cap):a[cap+i]=leaf(bytes(data[i*B:(i+1)*B]))
    for i in range(cap-1,0,-1):a[i]=branch(a[2*i],a[2*i+1])
    return cap,a
def update(data,cap,a,offset,new):
    assert 0<=offset<=len(data) and offset+len(new)<=len(data) and new
    data[offset:offset+len(new)]=new
    touched=range(offset//B,(offset+len(new)-1)//B+1)
    ancestors=set();body=0
    for i in touched:
        d=bytes(data[i*B:(i+1)*B]);body+=len(d);j=cap+i;a[j]=leaf(d)
        while j>1:j//=2;ancestors.add(j)
    for j in sorted(ancestors,reverse=True):a[j]=branch(a[2*j],a[2*j+1])
    return {"changed_bytes":len(new),"leaf_payload_hashed_bytes":body,"leaf_hashes":len(touched),"ancestor_hashes":len(ancestors)}
def main():
    p=argparse.ArgumentParser();p.add_argument("--report",type=pathlib.Path,required=True);p.add_argument("--size-mib",type=int,default=16);x=p.parse_args()
    d=bytearray(hashlib.shake_256(b"pebble-managed-asset-seed-20261228").digest(x.size_mib<<20));n=len(d);cap,t=build(d);before=root_hash(t[1],n);rows=[]
    # Endpoints, exact block, crossing boundary, near middle, same-size
    # reversal, and seeded random locations. Every independent full rebuild
    # proves same root; raw SHA separately rehashed full bytes, not replaced.
    rng=random.Random(20261228)
    offsets=[0,B-2048,B,n//2,n-4096]+[rng.randrange(0,n-4096) for _ in range(5)]
    for i,off in enumerate(offsets):
        old=bytes(d[off:off+4096]);new=hashlib.shake_256(b"edit"+u(i)).digest(4096);old_root=root_hash(t[1],n)
        work=update(d,cap,t,off,new);_,full=build(d);assert root_hash(t[1],n)==root_hash(full[1],n);assert root_hash(t[1],n)!=old_root
        raw=h(d).hex();work.update(offset=off,merkle_matches_full=True,raw_sha256=raw,full_raw_sha_bytes=n)
        reverse=update(d,cap,t,off,old);assert root_hash(t[1],n)==old_root;_,full=build(d);assert root_hash(t[1],n)==root_hash(full[1],n)
        work["reversal_matches_original"]=True;rows.append(work)
    assert root_hash(t[1],n)==before
    report={"kind":"algorithmic work count; no timing/no speed claim","bytes":n,"block_bytes":B,"leaf_count":cap,"initial_root":before.hex(),"cases":rows,"passed":len(rows),"limitations":"Same-size overwrite only; canonical proof test uses fully materialized memory, not an authenticated working image; raw SHA256 remains whole-file work, new asset format not implemented. Counts exclude metadata/IO/journal/path index and initial import."}
    x.report.write_text(json.dumps(report,indent=2)+"\n");print(json.dumps({k:v for k,v in report.items()if k!="cases"},indent=2))
if __name__=="__main__":main()
