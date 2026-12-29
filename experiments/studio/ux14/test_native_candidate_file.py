"""Explicit actual synthetic candidate text CLI qualification; read-only."""
import argparse,hashlib,json,secrets,subprocess
import adapter as a,reconcile_fixture as f,native_resolution as n,candidate_oracle as c,candidate_file as cf
from test_candidate_file import wire
from test_native_review_directory import raw_data
from qualify_actual import snap
def verify():
    assert a.STRUCTURED_BUNDLE_QUALIFIED
    helper=a.BUNDLE_SOURCE/"pebble-reconcile-preview";a.read_pinned_file(helper,4*1024*1024,True,a.BUNDLE_EXPECTED[helper.name])
    parent=a.HERE/"conflict-fixtures"/("fixture-"+secrets.token_hex(16));parent.mkdir(mode=0o700,parents=True,exist_ok=False)
    home=parent/"home";home.mkdir(mode=0o700);repo=f.write_fixture(parent);docs=parent/"plans";docs.mkdir(mode=0o700)
    g=f.graph();ids=tuple(g["ids"][k] for k in ("base","left","right"));b,l,r=ids;checks=[]
    def cmd(path,plan,triple=ids,inline=False):
        return subprocess.run([str(helper),"preview-resolution-file-inline" if inline else "preview-resolution-file",str(repo),*triple,str(plan),path],cwd=repo,env=a.safe_env(home),stdin=subprocess.DEVNULL,capture_output=True,timeout=30)
    def valid(name,raw,path,triple=ids,h=None,entries=None,data=None):
        p=docs/(name+".json");p.write_bytes(raw);candidate,_=c.candidate(raw,h,entries);s=next(e["chosen"] for e in candidate["entries"] if e["path"]==path)
        if data is None:data=raw_data(g,s)
        expected=wire(*triple,path,candidate,s,data)
        before=snap(parent);q=cmd(path,p,triple);z=cmd(path,raw.decode(),triple,True)
        assert q.returncode==z.returncode==0 and not q.stderr and not z.stderr and q.stdout==z.stdout==expected and snap(parent)==before,(name,q,z)
        proof=cf.parse(q.stdout,*triple,path,candidate,s);assert bytes.fromhex(proof["bytes_hex"])==data
        checks.append({"case":name,"native_file_and_inline_exact":True,"bytes":len(data),"sha256":s["sha256"],"candidate_tree":candidate["candidate_tree"],"repo_unchanged":True})
    def bad(name,raw,path,triple=ids):
        p=docs/(name+".json");p.write_bytes(raw);before=snap(parent);q=cmd(path,p,triple)
        assert q.returncode!=0 and not q.stdout and q.stderr and snap(parent)==before,(name,q)
        checks.append({"case":name,"refused":True,"repo_unchanged":True})
    full=n.artifact(n.COMPLETE)
    valid("common",full,"README.md")
    valid("selected-regular",full,"mode.txt")
    valid("selected-executable",n.artifact({**n.COMPLETE,"mode.txt":"left"}),"mode.txt")
    valid("chosen-nested",full,"Folder/left.txt")
    valid("representation-selected",full,"representation.txt")
    rev={p:{"left":"right","right":"left"}.get(v,v) for p,v in n.COMPLETE.items()};h,e=n.facts(True);valid("reverse",n.artifact(rev,True),"representation.txt",(b,r,l),h,e)
    for name,path in (("binary","assets/mesh.bin"),("deleted","deleted.txt"),("unknown","unknown"),("prefix","collision"),("traversal","../README.md")):bad(name,full,path)
    bad("partial",n.artifact({"assets/mesh.bin":"left"}),"README.md")
    bad("stale",full,"README.md",(b,r,l));bad("wrong-base",full,"README.md",(l,l,r));bad("mutable-ref",full,"README.md",("HEAD",l,r))
    bad("collision",n.artifact({**n.COMPLETE,"collision":"left"}),"README.md")
    obj=json.loads(full);obj["selections"][0]["selected"]["sha256"]="0"*64;bad("rehashed-tamper",n.resign(obj),"README.md")
    before=snap(parent);q=cmd("README.md","x"*8193,inline=True);assert q.returncode!=0 and not q.stdout and snap(parent)==before;checks.append({"case":"inline-limit","refused":True})
    # Canonical raw synthetic independent equal-commit fixture with exact text bytes.
    objects=repo/".pebble"/"objects"
    def put(kind,payload):
        raw=b"PB2\0"+bytes([kind])+f.u64(len(payload))+payload;digest=hashlib.sha256(raw).digest();(objects/(f"{kind:02x}-"+digest.hex()+".obj")).write_bytes(raw);return bytes([kind])+digest
    def single(data,mode):
        checksum=hashlib.sha256(data).digest()
        if data:
            chunk=put(1,data);page=put(2,f.u32(1)+chunk+f.u64(len(data)));manifest=put(3,f.u64(len(data))+checksum+f.u32(1)+page+f.u64(len(data)))
        else:manifest=put(3,f.u64(0)+checksum+f.u32(0))
        tree=put(4,f.u32(1)+f.string("text")+bytes([mode])+manifest)
        person=f.string("Text fixture")+f.string("fixture@example.invalid")+f.u64(1)+f.u32(0)+b"+0000"+f.string("text")
        commit=put(5,tree+f.u32(0)+person);cid="pv2:commit:sha256:"+commit[1:].hex();tid="pv2:tree:sha256:"+tree[1:].hex()
        s={"manifest":"pv2:manifest:sha256:"+manifest[1:].hex(),"mode":mode,"kind":("regular","executable","symlink","directory-link")[mode],"length":str(len(data)),"sha256":checksum.hex()}
        h={"base":cid,"left":cid,"right":cid,"base_tree":tid,"left_tree":tid,"right_tree":tid,"total":1,"conflicts":0,"namespace_conflicts":0,"unchanged":1,"collision_groups":0}
        entries=[{"path":"text","decision":"unchanged","base":s,"left":s,"right":s,"candidate":s}]
        return n.artifact_from_facts(h,entries,{}),(cid,cid,cid),h,entries
    for name,data in (("CRLF-UTF8","café\r\nsecond\n".encode()),("empty",b""),("exact-64KiB",b"a"*65536)):
        plan,triple,h,e=single(data,0);valid(name,plan,"text",triple,h,e,data)
    for name,data,mode in (("over-cap",b"a"*65537,0),("symlink",b"target",2),("directory-link",b"target",3),("invalid-utf8",b"\xff",0),("control",b"x\x00y",0),("CR-only",b"x\ry",0),("C1","x\u0080y".encode(),0)):
        plan,triple,_,_=single(data,mode);bad(name,plan,"text",triple)
    p=docs/"common.json";link=docs/"plan-symlink";link.symlink_to(p);before=snap(parent);q=cmd("README.md",link);assert q.returncode!=0 and not q.stdout and snap(parent)==before;checks.append({"case":"symlink-plan","refused":True})
    ref=repo/".pebble"/"refs"/(hashlib.sha256(b"heads/main").hexdigest()+".ref");ref.write_bytes(f.string("heads/main")+bytes([5])+bytes.fromhex(r.split(":")[-1]));before=snap(parent);q=cmd("README.md",p);assert q.returncode==0 and snap(parent)==before;checks.append({"case":"exact-ref-advance","repo_unchanged":True})
    # Corruption of a selected object's manifest refuses even an unrelated text
    # path, because the whole exact tip closures are strictly verified first.
    ident=g["entries"][l]["assets/mesh.bin"]["manifest"];obj=objects/("03-"+ident.split(":")[-1]+".obj");old=obj.read_bytes();obj.write_bytes(old[:-1]+bytes([old[-1]^1]));bad("corrupt-manifest",full,"README.md")
    a.read_pinned_file(helper,4*1024*1024,True,a.BUNDLE_EXPECTED[helper.name])
    print(json.dumps({"qualified":True,"count":len(checks),"checks":checks,"scope":"generated synthetic fixture only; no writes/production authority"}))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--execute-native-fixture-only",action="store_true",required=True);p.parse_args();verify()
