"""Build only raw disposable canonical v2 objects, independently of native writer."""
import argparse,hashlib,json,os,secrets,struct,subprocess
from pathlib import Path
import adapter as a
import structured as s
from qualify_actual import snap

def verify():
    assert a.STRUCTURED_BUNDLE_QUALIFIED
    bin=a.BUNDLE_SOURCE
    for n,sha in a.BUNDLE_EXPECTED.items():a.read_pinned_file(bin/n,4*1024*1024,True,sha)
    root=a.HERE/"broad-fixtures"/secrets.token_hex(16);repo=root/"repo";meta=repo/".pebble";objects=meta/"objects";refs=meta/"refs";home=root/"home"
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
        return (f"pv2:{kinds[kind]}:sha256:{sha.hex()}",bytes([kind])+sha,p)
    def tree(entries):return put(4,u32(len(entries))+b"".join(string(path)+bytes([mode])+link for path,mode,link in entries))
    def commit(t,parents,message):
        ident=string("Málaga")+string("test@example.invalid")+u64(2**64-1)+u32(999999999)+b"-0000"+string(message)
        return put(5,t[1]+u32(len(parents))+b"".join(p[1] for p in parents)+ident)
    corpus=json.loads((a.HERE.parents[2]/"blood-port/format/testdata/v2.json").read_bytes())["vectors"]
    by={v["name"]:v for v in corpus}
    def load(n):
        v=by[n]
        for child in v.get("dependencies",[]):load(child)
        raw=bytes.fromhex(v["wire_hex"]);return put(raw[4],raw[13:])
    manifest=load("manifest-old")
    corpus_length=int.from_bytes(manifest[2].read_bytes()[13:21],"big")
    empty=tree([]);old=commit(empty,[],"old")
    names=[("A/space name",0),("B/é.txt",1),("C/link",2),("D/dirlink",3)]
    names += [(f"many/item-{i:04d}",0) for i in range(130)]
    # Near-maximum path length exercises hex output cap and exact UTF-8.
    names += [("z/"+("x"*4094),0)]
    names.sort(key=lambda x:x[0].encode())
    entries=[(p,m,manifest[1]) for p,m in names]
    big=tree(entries);left=commit(big,[old],"left");right=commit(empty,[old],"right")
    merged=commit(big,[left,right],"multi\nparent")
    def ref(commit):
        name="heads/main";(refs/(hashlib.sha256(name.encode()).hexdigest()+".ref")).write_bytes(string(name)+commit[1])
    def command(verb,*args):
        return subprocess.run([str(bin/"pebble-blood"),verb,str(repo),*args],cwd=repo,env=a.safe_env(home),stdin=subprocess.DEVNULL,capture_output=True,timeout=30)
    def ok(verb,*args):
        r=command(verb,*args);assert r.returncode==0 and r.stderr==b"", (verb,r.returncode,r.stderr);return r.stdout
    def refused(verb,*args):
        r=command(verb,*args);assert r.returncode!=0 and r.stdout==b"", (verb,r.returncode,r.stderr)
    ref(merged)
    before=snap(root)
    cm=s.commit(ok("commit-meta",merged[0]),merged[0])
    assert cm["parents"]==[left[0],right[0]] and cm["seconds_bits"]==str(2**64-1) and cm["nanos"]==999999999 and cm["offset"]=="-0000" and cm["message"]=="multi\nparent"
    assert s.commit(ok("commit-meta",old[0]),old[0])["parents"]==[]
    assert s.tree_page(ok("tree-page",old[0],"0","64"),old[0],0,64)["entries"]==[]
    def listing():
        result=[];raws=[]
        for off in range(0,len(entries),64):
            raw=ok("tree-page",merged[0],str(off),"64");raws.append(raw)
            p=s.tree_page(raw,merged[0],off,64);assert p["tree"]==big[0]
            result += [(x["path"],x["mode"],x["manifest"],int(x["length"])) for x in p["entries"]]
        assert result==[(p,m,manifest[0],corpus_length) for p,m in names]
        return raws
    first=listing()
    assert s.tree_page(ok("tree-page",merged[0],str(len(entries)),"1"),merged[0],len(entries),1)["entries"]==[]
    assert snap(root)==before
    ref(right)
    after_ref=snap(root)
    assert listing()==first and snap(root)==after_ref
    data=manifest[2].read_bytes()
    manifest[2].write_bytes(data[:-1]+bytes([data[-1]^1]))
    bad=snap(root);refused("commit-meta",merged[0]);refused("tree-page",merged[0],"0","64");assert snap(root)==bad
    manifest[2].write_bytes(data);assert listing()==first
    result={"actual":True,"scope":"synthetic raw canonical loose v2 objects, no real repo", "fixture":str(root),"entry_count":len(entries),"page_sizes":[64,64,len(entries)-128],"modes":[0,1,2,3],"unicode":True,"max_path_bytes":4096,"empty_tree":True,"two_ordered_parents":True,"exact_negative_second_bits":True,"stable_pages_across_ref":True,"corrupt_manifest_refused_both":True,"no_mutation_on_reads":True}
    out=a.HERE/"qualification"/"native-broad-result.json";out.parent.mkdir(exist_ok=True);out.write_text(json.dumps(result,indent=2)+"\n");print(json.dumps(result))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--execute-native-fixture-only",action="store_true",required=True);p.parse_args();verify()
