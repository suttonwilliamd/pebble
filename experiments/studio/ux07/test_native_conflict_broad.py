"""Exclusive actual MR01 reconciliation read-only fixture and refusal gate."""
import argparse,json,hashlib,secrets,subprocess,os
import adapter as a
import reconcile_fixture as f
import conflict
from qualify_actual import snap
def verify():
    assert a.STRUCTURED_BUNDLE_QUALIFIED
    helper=a.BUNDLE_SOURCE/"pebble-reconcile-preview"
    a.read_pinned_file(helper,4*1024*1024,True,a.BUNDLE_EXPECTED[helper.name])
    parent=a.HERE/"conflict-fixtures"/("fixture-"+secrets.token_hex(16));parent.mkdir(mode=0o700,parents=True,exist_ok=False)
    home=parent/"home";home.mkdir(mode=0o700);repo=f.write_fixture(parent);meta=repo/".pebble";objects=meta/"objects";refs=meta/"refs"
    g=f.graph();ids=g["ids"];b,l,r=ids["base"],ids["left"],ids["right"]
    def cmd(verb,*args):
        return subprocess.run([str(helper),verb,str(repo),*args],cwd=repo,env=a.safe_env(home),stdin=subprocess.DEVNULL,capture_output=True,timeout=90)
    def page(base,left,right,start,limit):
        q=cmd("inspect-page",base,left,right,str(start),str(limit));assert q.returncode==0 and not q.stderr,(q.returncode,q.stderr)
        return conflict.parse(q.stdout,base,left,right,start,limit),q.stdout
    def refused(*args,diagnostic=None):
        q=cmd("inspect-page",*args);assert q.returncode!=0 and not q.stdout,(q.returncode,q.stderr)
        if diagnostic:assert q.stderr.strip()==diagnostic.encode(),q.stderr
    def collect(b,l,r):
        data=[];raws=[]
        for start in (0,4,8,12):
            d,o=page(b,l,r,start,4);data+=d["entries"];raws.append(o)
        return data,raws
    before=snap(parent)
    entries,raw=collect(b,l,r)
    assert {e["path"]:e["decision"] for e in entries}==g["dispositions"]
    for row in entries:
        p=row["path"];assert all(row[x]==g["entries"][rev].get(p) for x,rev in (("base",b),("left",l),("right",r)))
    old=cmd("preview",l,r);assert old.returncode==0 and not old.stderr
    orig=[x.split("\t") for x in old.stdout.decode().splitlines() if x.startswith("path\t")]
    assert [(e["path"],e["decision"],e["base"],e["left"],e["right"],e["candidate"]) for e in entries]==[(x[1],x[2],*(conflict.variant(v) for v in x[3:7])) for x in orig]
    reverse,_=collect(b,r,l)
    assert [e["path"] for e in entries]==[e["path"] for e in reverse]
    assert all(x["left"]==y["right"] and x["right"]==y["left"] for x,y in zip(entries,reverse))
    assert page(l,l,l,0,64)[0]["conflicts"]==0
    assert page(b,b,l,0,64)[0]["relation"]=="fast-forward"
    assert page(b,l,b,0,64)[0]["relation"]=="already-integrated"
    for args in (("HEAD",l,r,"0","4"),(l,l,r,"0","4"),(b,l,r,"00","4"),(b,l,r,"0","65"),(b,l,r,"13","1"),(b,l+"~1",r,"0","4")):refused(*args)
    assert snap(parent)==before
    name="heads/main";(refs/(hashlib.sha256(name.encode()).hexdigest()+".ref")).write_bytes(f.string(name)+bytes([5])+bytes.fromhex(r.split(":")[-1]))
    post_ref=snap(parent);assert collect(b,l,r)[1]==raw and snap(parent)==post_ref
    # Generate independent canonical raw commits over a known tree. No native
    # write command, real repo or prior fixture touched.
    def put(kind,payload):
        wire=b"PB2\0"+bytes([kind])+f.u64(len(payload))+payload;h=hashlib.sha256(wire).hexdigest()
        (objects/(f"{kind:02x}-{h}.obj")).write_bytes(wire)
        return f"pv2:{f.KINDS[kind]}:sha256:{h}"
    def commit(tree,parents,message):
        t=bytes([4])+bytes.fromhex(tree.split(":")[-1]);ps=b"".join(bytes([5])+bytes.fromhex(p.split(":")[-1]) for p in parents)
        ident=f.string("Fixture")+f.string("fixture@example.invalid")+f.u64(1)+f.u32(0)+b"+0000"+f.string(message)
        return put(5,t+f.u32(len(parents))+ps+ident)
    unrelated=commit(g["trees"][b],[],"unrelated")
    x=commit(g["trees"][l],[l,r],"crisscross x");y=commit(g["trees"][r],[r,l],"crisscross y")
    badstate=snap(parent)
    refused(b,l,unrelated,"0","4",diagnostic="conflict-base-not-unique")
    refused(b,x,y,"0","4",diagnostic="conflict-base-not-unique")
    refused(l,l,r,"0","4",diagnostic="conflict-base-mismatch")
    assert snap(parent)==badstate
    # Corrupt one immutable manifest reachable from right; both native plans
    # must reject, with no repair/partial output or read-side writes.
    m=g["entries"][r]["assets/mesh.bin"]["manifest"].split(":")[-1]
    p=objects/("03-"+m+".obj");data=p.read_bytes();p.write_bytes(data[:-1]+bytes([data[-1]^1]))
    bad=snap(parent);refused(b,l,r,"0","4");q=cmd("preview",l,r);assert q.returncode!=0 and not q.stdout and snap(parent)==bad
    report={"qualified":True,"scope":"private disposable synthetic canonical raw divergent graph, no worktree","path_count":12,"native_preview_parity":True,"all_variants_and_decisions":True,"reversed_tips":True,"equal_and_ancestor_relations":True,"invalid_params_refused":True,"wrong_unrelated_multiple_base_refused":True,"ref_move_stable":True,"corrupt_manifest_refused_without_mutation":True}
    print(json.dumps(report))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--execute-native-fixture-only",action="store_true",required=True);p.parse_args();verify()
