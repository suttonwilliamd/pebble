"""Explicit synthetic native preview gate. No object publication or worktree operations."""
import argparse,hashlib,json,os,secrets,subprocess
import adapter as a,reconcile_fixture as f,native_resolution as n,candidate_oracle as c
from qualify_actual import snap
def verify():
    assert a.STRUCTURED_BUNDLE_QUALIFIED
    helper=a.BUNDLE_SOURCE/"pebble-reconcile-preview";codec=a.BUNDLE_SOURCE/"pv2-codec"
    for p in (helper,codec):a.read_pinned_file(p,4*1024*1024,True,a.BUNDLE_EXPECTED[p.name])
    parent=a.HERE/"conflict-fixtures"/("fixture-"+secrets.token_hex(16));parent.mkdir(mode=0o700,parents=True,exist_ok=False)
    home=parent/"home";home.mkdir(mode=0o700);repo=f.write_fixture(parent);docs=parent/"plans";docs.mkdir(mode=0o700)
    g=f.graph();b,l,r=(g["ids"][k] for k in ("base","left","right"));ids=(b,l,r);checks=[]
    def cmd(path,triple=ids,verb="preview-resolution"):
        return subprocess.run([str(helper),verb,str(repo),*triple,str(path)],cwd=repo,env=a.safe_env(home),stdin=subprocess.DEVNULL,capture_output=True,timeout=30)
    def valid(name,raw,triple=ids,h=None,entries=None,expect_existing=False):
        path=docs/(name+".json");path.write_bytes(raw);expected,wire=c.native_preview(raw,h,entries);p=docs/(name+".tree-wire");p.write_bytes(wire)
        tree="pv2:tree:sha256:"+hashlib.sha256(wire).hexdigest();obj=repo/".pebble"/"objects"/("04-"+tree.split(":")[-1]+".obj")
        assert obj.exists()==expect_existing,(name,tree)
        before=snap(parent);q=cmd(path,triple);assert q.returncode==0 and not q.stderr and q.stdout==expected,(name,q.returncode,q.stderr);assert snap(parent)==before
        z=subprocess.run([str(codec),"id",str(p)],cwd=repo,env=a.safe_env(home),stdin=subprocess.DEVNULL,capture_output=True,timeout=30)
        assert z.returncode==0 and not z.stderr and z.stdout==(tree+"\n").encode() and snap(parent)==before
        checks.append({"case":name,"candidate_tree":tree,"wire_bytes":len(wire),"canonical_oracle_and_native_codec":True,"repository_unchanged":True,"previously_existing_object":expect_existing})
    def bad(name,raw,triple=ids):
        p=docs/(name+".json");p.write_bytes(raw);before=snap(parent);q=cmd(p,triple)
        assert q.returncode!=0 and not q.stdout and q.stderr and snap(parent)==before,(name,q)
        checks.append({"case":name,"refused":True,"repository_unchanged":True})
    full=n.artifact(n.COMPLETE);valid("complete",full)
    for choice in ("base","right","delete"):
        x={**n.COMPLETE,"assets/mesh.bin":choice};valid("asset-"+choice,n.artifact(x))
    x={p:"delete" for p in n.COMPLETE};valid("all-manual-deleted",n.artifact(x))
    # Reversed tips need reversed left/right choices; independently rebuild exact facts.
    rev={p:{"left":"right","right":"left"}.get(v,v) for p,v in n.COMPLETE.items()};h,e=n.facts(True);valid("reversed",n.artifact(rev,True),(b,r,l),h,e)
    base_entries=g["entries"][b];bt=g["trees"][b]
    h={"base":b,"left":b,"right":b,"base_tree":bt,"left_tree":bt,"right_tree":bt,"total":len(base_entries),"conflicts":0,"namespace_conflicts":0,"unchanged":len(base_entries),"collision_groups":0}
    e=[]
    for p,v in sorted(base_entries.items()):
        s={k:v[k] for k in ("manifest","mode","kind","length","sha256")};e.append({"path":p,"decision":"unchanged","base":s,"left":s,"right":s,"candidate":s})
    valid("unchanged-known-tree",n.artifact_from_facts(h,e,{}),(b,b,b),h,e,True)
    # Empty tree has a real canonical v2 ID, not a sentinel or omitted preview.
    objects=repo/".pebble"/"objects"
    def put(kind,payload):
        wire=b"PB2\0"+bytes([kind])+f.u64(len(payload))+payload;digest=hashlib.sha256(wire).digest()
        (objects/(f"{kind:02x}-"+digest.hex()+".obj")).write_bytes(wire);return bytes([kind])+digest
    tree=put(4,f.u32(0));person=f.string("Empty fixture")+f.string("fixture@example.invalid")+f.u64(1)+f.u32(0)+b"+0000"+f.string("Empty")
    commit=put(5,tree+f.u32(0)+person);empty="pv2:commit:sha256:"+commit[1:].hex();tree_id="pv2:tree:sha256:"+tree[1:].hex()
    h={"base":empty,"left":empty,"right":empty,"base_tree":tree_id,"left_tree":tree_id,"right_tree":tree_id,"total":0,"conflicts":0,"namespace_conflicts":0,"unchanged":0,"collision_groups":0}
    valid("empty-known-tree",n.artifact_from_facts(h,[],{}),(empty,empty,empty),h,[],True)

    bad("partial",n.artifact({"assets/mesh.bin":"left"}));bad("empty-partial",n.artifact({}));bad("stale",full,(b,r,l));bad("mutable-ref",full,("HEAD",l,r));bad("bad-base",full,(l,l,r));bad("malformed",full[:-1]);bad("over-limit",b"x"*(8*1024*1024+1))
    for name,edit in (("tampered-manifest",lambda p:p["selections"][0]["selected"].update(sha256="0"*64)),("duplicate",lambda p:p["selections"].append(p["selections"][0])),("unknown-path",lambda p:p["selections"][0].update(path="unknown.txt")),("false-complete",lambda p:p.update(remaining=1))):
        o=json.loads(full);edit(o);bad(name,n.resign(o))
    bad("case-collision",n.artifact({**n.COMPLETE,"folder/right.txt":"right"}));bad("file-directory-collision",n.artifact({**n.COMPLETE,"collision":"left"}))
    link=docs/"link.json";link.symlink_to(docs/"complete.json");before=snap(parent);q=cmd(link);assert q.returncode!=0 and not q.stdout and snap(parent)==before;checks.append({"case":"symlink","refused":True})
    # Advance a named ref; explicit immutable IDs must yield identical preview bytes.
    ref=repo/".pebble"/"refs"/(hashlib.sha256(b"heads/main").hexdigest()+".ref");ref.write_bytes(f.string("heads/main")+bytes([5])+bytes.fromhex(r.split(":")[-1]))
    before=snap(parent);q=cmd(docs/"complete.json");assert q.returncode==0 and q.stdout==c.native_preview(full)[0] and snap(parent)==before;checks.append({"case":"ref-move-stable","repository_unchanged":True})
    ident=g["entries"][l]["assets/mesh.bin"]["manifest"];obj=repo/".pebble"/"objects"/("03-"+ident.split(":")[-1]+".obj");old=obj.read_bytes();obj.write_bytes(old[:-1]+bytes([old[-1]^1]));before=snap(parent);q=cmd(docs/"complete.json");assert q.returncode!=0 and not q.stdout and snap(parent)==before;checks.append({"case":"corrupt-manifest","refused":True})
    print(json.dumps({"qualified":True,"count":len(checks),"checks":checks,"scope":"disposable synthetic raw graph; no object publication, commit, worktree or execution"}))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--execute-native-fixture-only",action="store_true",required=True);p.parse_args();verify()
