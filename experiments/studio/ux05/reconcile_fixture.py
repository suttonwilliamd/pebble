"""Independent deterministic synthetic PB2 wire graph. Build only at fixture creation."""
import hashlib,struct,os,stat
KINDS={1:"chunk",2:"manifest-page",3:"manifest",4:"tree",5:"commit"}
def u32(n):return struct.pack(">I",n)
def u64(n):return struct.pack(">Q",n)
def string(t):b=t.encode();return u32(len(b))+b
def graph():
    wires={}
    def put(kind,payload):
        wire=b"PB2\0"+bytes([kind])+u64(len(payload))+payload
        digest=hashlib.sha256(wire).digest();wires[f"{kind:02x}-{digest.hex()}.obj"]=wire
        return f"pv2:{KINDS[kind]}:sha256:{digest.hex()}",bytes([kind])+digest
    def entry(parts,mode=0):
        raw=b"".join(parts);chunks=[(put(1,x),len(x)) for x in parts]
        page=put(2,u32(len(chunks))+b"".join(x[1]+u64(n) for x,n in chunks))
        m=put(3,u64(len(raw))+hashlib.sha256(raw).digest()+u32(1)+page[1]+u64(len(raw)))
        return {"manifest":m[0],"mode":mode,"kind":("regular","executable","symlink","directory-link")[mode],"length":str(len(raw)),"sha256":hashlib.sha256(raw).hexdigest()}
    def tree(entries):
        body=u32(len(entries))
        for p,e in sorted(entries.items(),key=lambda x:x[0].encode()):
            body+=string(p)+bytes([e["mode"],3])+bytes.fromhex(e["manifest"].split(":")[-1])
        return put(4,body)
    def commit(t,parents,message):
        ident=string("Studio Fixture")+string("fixture@example.invalid")+u64(1)+u32(0)+b"+0000"+string(message)
        return put(5,t[1]+u32(len(parents))+b"".join(p[1] for p in parents)+ident)
    common=entry([b"common\n"]);version=entry([b"AB"]);same=entry([b"shared revision"]);then=entry([b"edited"]);
    mesh=entry([b"\0\xffasset base"]);left_mesh=entry([b"\0\xffasset left"]);right_mesh=entry([b"\0\xffasset right"])
    original={"README.md":common,"assets/mesh.bin":mesh,"deleted.txt":version,"left-only.txt":version,"mode.txt":version,"representation.txt":version,"right-only.txt":version,"same.txt":version}
    l=dict(original);r=dict(original)
    l.update({"assets/mesh.bin":left_mesh,"left-only.txt":then,"mode.txt":entry([b"AB"],1),"same.txt":same,"Folder/left.txt":version,"collision":version,"representation.txt":entry([b"A",b"B"])})
    r.update({"assets/mesh.bin":right_mesh,"right-only.txt":then,"mode.txt":then,"same.txt":same,"folder/right.txt":version,"collision/child":version,"deleted.txt":then})
    del l["deleted.txt"]
    bt=tree(original);lt=tree(l);rt=tree(r);b=commit(bt,[],"common base");left=commit(lt,[b],"left");right=commit(rt,[b],"right")
    # Independently known dispositions including portable namespace collisions.
    dispositions={"README.md":"unchanged","assets/mesh.bin":"conflict","deleted.txt":"conflict","left-only.txt":"take-target","mode.txt":"conflict","representation.txt":"unchanged","right-only.txt":"take-topic","same.txt":"same-change","Folder/left.txt":"namespace-conflict","folder/right.txt":"namespace-conflict","collision":"namespace-conflict","collision/child":"namespace-conflict"}
    ids={"base":b[0],"left":left[0],"right":right[0]};trees={b[0]:bt[0],left[0]:lt[0],right[0]:rt[0]}
    return {"wires":wires,"ids":ids,"trees":trees,"entries":{b[0]:original,left[0]:l,right[0]:r},"dispositions":dispositions}
def write_fixture(parent):
    """No caller-provided destination from HTTP; only fixture generator calls."""
    assert parent.is_dir() and not parent.is_symlink() and stat.S_IMODE(parent.stat().st_mode)==0o700 and parent.stat().st_uid==os.getuid() and parent.name.startswith("fixture-")
    root=parent/"reconcile-repo";root.mkdir(mode=0o700,exist_ok=False)
    meta=root/".pebble";meta.mkdir(mode=0o700);objects=meta/"objects";objects.mkdir(mode=0o700);refs=meta/"refs";refs.mkdir(mode=0o700)
    g=graph()
    (meta/"format").write_bytes(b"pebble-format 2\nrequires filesystem-v1\nrequires staging-v1\n")
    (meta/"HEAD").write_bytes(b"ref: heads/main\n")
    ref="heads/main";key=bytes.fromhex(g["ids"]["left"].split(":")[-1])
    (refs/(hashlib.sha256(ref.encode()).hexdigest()+".ref")).write_bytes(string(ref)+bytes([5])+key)
    for name,data in g["wires"].items():(objects/name).write_bytes(data)
    return root
