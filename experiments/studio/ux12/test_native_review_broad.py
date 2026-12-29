"""Exclusive qualification gate: independent synthetic PB2 raw-wire exact review."""
import argparse,hashlib,json,secrets,struct,subprocess
from pathlib import Path
import adapter as a
import review
from qualify_actual import snap

def verify():
    assert a.STRUCTURED_BUNDLE_QUALIFIED
    bin=a.BUNDLE_SOURCE
    for n,sha in a.BUNDLE_EXPECTED.items():a.read_pinned_file(bin/n,4*1024*1024,True,sha)
    root=a.HERE/"review-fixtures"/secrets.token_hex(16);repo=root/"repo";meta=repo/".pebble";objects=meta/"objects";refs=meta/"refs";home=root/"home"
    for d in (objects,refs,home):d.mkdir(parents=True,mode=0o700,exist_ok=False)
    (meta/"format").write_bytes(b"pebble-format 2\nrequires filesystem-v1\nrequires staging-v1\n")
    (meta/"HEAD").write_bytes(b"ref: heads/main\n")
    kinds={1:"chunk",2:"manifest-page",3:"manifest",4:"tree",5:"commit"}
    def u32(n):return struct.pack(">I",n)
    def u64(n):return struct.pack(">Q",n)
    def string(t):b=t.encode();return u32(len(b))+b
    def put(kind,payload):
        wire=b"PB2\0"+bytes([kind])+u64(len(payload))+payload
        sha=hashlib.sha256(wire).digest();p=objects/(f"{kind:02x}-{sha.hex()}.obj");p.write_bytes(wire)
        return f"pv2:{kinds[kind]}:sha256:{sha.hex()}",bytes([kind])+sha,p
    def manifest(parts):
        raw=b"".join(parts);chunks=[(put(1,x),len(x)) for x in parts]
        pg=put(2,u32(len(chunks))+b"".join(x[1]+u64(n) for x,n in chunks))
        m=put(3,u64(len(raw))+hashlib.sha256(raw).digest()+u32(1)+pg[1]+u64(len(raw)))
        return m,raw
    def tree(entries):return put(4,u32(len(entries))+b"".join(string(path)+bytes([mode])+m[1] for path,mode,m in entries))
    def commit(t,parents,message):
        ident=string("Fixture")+string("test@example.invalid")+u64(0)+u32(0)+b"+0000"+string(message)
        return put(5,t[1]+u32(len(parents))+b"".join(p[1] for p in parents)+ident)
    mid,raw=manifest([b"AB"]);rep,raw2=manifest([b"A",b"B"]);changed,newraw=manifest([b"Z"])
    large,largeraw=manifest([bytes(range(256))*321]);large2,largeraw2=manifest([bytes(range(256))*320+b"x"*256])
    assert raw==raw2 and mid[0]!=rep[0]
    before={"deleted":(0,mid),"filedir":(0,mid),"mode":(0,mid),"move-old":(0,mid),"content":(0,mid),"content-mode":(0,mid),"representation":(0,mid),"representation-mode":(0,mid),"link":(2,mid),"dir-link":(3,mid),"large":(0,large),"unchanged":(0,mid)}
    after={"added":(0,changed),"filedir/child":(0,mid),"mode":(1,mid),"move-new":(0,mid),"content":(0,changed),"content-mode":(1,changed),"representation":(0,rep),"representation-mode":(1,rep),"link":(2,changed),"dir-link":(3,changed),"large":(0,large2),"unchanged":(0,mid)}
    # Large review pagination and unusual names, including near maximum path.
    for i in range(130):
        name=f"many/π {i:04d}";before[name]=(0,mid);after[name]=(0,changed)
    p="z/"+("x"*4094);before[p]=(0,mid);after[p]=(0,changed)
    def sorted_tree(d):return tree([(p,*d[p]) for p in sorted(d,key=lambda p:p.encode())])
    bt=sorted_tree(before);at=sorted_tree(after);base=commit(bt,[],"base");target=commit(at,[base],"target")
    def ref(commit):
        name="heads/main";(refs/(hashlib.sha256(name.encode()).hexdigest()+".ref")).write_bytes(string(name)+commit[1])
    ref(target)
    def cmd(*args):return subprocess.run([str(bin/"pebble-blood"),"review-page",str(repo),*args],cwd=repo,env=a.safe_env(home),stdin=subprocess.DEVNULL,capture_output=True,timeout=90)
    def good(base,target,start,limit):
        r=cmd(base[0],target[0],str(start),str(limit));assert r.returncode==0 and not r.stderr,(r.returncode,r.stderr)
        return review.parse(r.stdout,base[0],target[0],start,limit),r.stdout
    def bad(*args):
        r=cmd(*args);assert r.returncode!=0 and not r.stdout,(r.returncode,r.stderr)
    def facts(mode,m):
        raw={mid[0]:raw_bytes,rep[0]:raw_bytes,changed[0]:newraw,large[0]:largeraw,large2[0]:largeraw2}[m[0]]
        return {"mode":mode,"kind":review.MODE[mode],"manifest":m[0],"length":str(len(raw)),"sha256":hashlib.sha256(raw).hexdigest()}
    raw_bytes=raw
    expected=[]
    for p in sorted(before.keys()|after.keys(),key=lambda p:p.encode()):
        old=facts(*before[p]) if p in before else None;new=facts(*after[p]) if p in after else None
        kind=review.classify(old,new)
        if kind!="unchanged":expected.append({"path":p,"change":kind,"old":old,"new":new,"preview_policy":review.preview_policy(old,new)})
    def collect(x,y):
        entries=[];raws=[];start=0
        while True:
            d,out=good(x,y,start,64);entries+=d["entries"];raws.append(out)
            if d["next"] is None:break
            start=d["next"]
        return entries,raws
    pre=snap(root)
    got,wire_pages=collect(base,target);assert got==expected
    rev,_=collect(target,base)
    assert [e["path"] for e in rev]==[e["path"] for e in expected]
    assert all(x["old"]==y["new"] and x["new"]==y["old"] and x["change"]==review.classify(y["new"],y["old"]) for x,y in zip(rev,expected))
    assert good(base,base,0,64)[0]["total"]==0 and good(base,base,0,64)[0]["unchanged"]==len(before)
    assert good(base,target,len(expected),1)[0]["entries"]==[]
    assert any("move-old" in x["removed"] and "move-new" in x["added"] and x["ambiguous"] for x in review.same_content_candidates(got))
    for args in (("HEAD",target[0],"0","1"),(base[0],target[0]+"~1","0","1"),(base[0],target[0],"00","1"),(base[0],target[0],"0","65"),(base[0],target[0],str(len(expected)+1),"1")):bad(*args)
    assert snap(root)==pre
    ref(base);post=snap(root);assert collect(base,target)[1]==wire_pages and snap(root)==post
    record=changed[2].read_bytes();changed[2].write_bytes(record[:-1]+bytes([record[-1]^1]))
    corrupt=snap(root);bad(base[0],target[0],"0","64");assert snap(root)==corrupt
    print(json.dumps({"qualified":True,"scope":"disposable raw canonical v2 loose graph, no real repo","changes":len(expected),"page_count":len(wire_pages),"mode_classes":sorted(set(e["change"] for e in expected)),"all_modes":True,"large_metadata_only":True,"representation_only_distinct":True,"same_content_candidate_ambiguity":True,"reverse_equal_pair":True,"stable_after_ref_move":True,"corrupt_manifest_refused_without_mutation":True}))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--execute-native-fixture-only",action="store_true",required=True);p.parse_args();verify()
