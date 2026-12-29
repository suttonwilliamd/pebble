"""Explicit native verifier gate. Synthetic fixture only; never run from server."""
import argparse,hashlib,json,os,secrets,subprocess
from pathlib import Path
import adapter as a,reconcile_fixture as fixture,native_resolution as oracle
from qualify_actual import snap

def verify():
    assert a.STRUCTURED_BUNDLE_QUALIFIED
    helper=a.BUNDLE_SOURCE/"pebble-reconcile-preview"
    a.read_pinned_file(helper,4*1024*1024,True,a.BUNDLE_EXPECTED[helper.name])
    parent=a.HERE/"conflict-fixtures"/("fixture-"+secrets.token_hex(16));parent.mkdir(mode=0o700,parents=True,exist_ok=False)
    home=parent/"home";home.mkdir(mode=0o700);repo=fixture.write_fixture(parent)
    docs=parent/"plans";docs.mkdir(mode=0o700)
    g=fixture.graph();b,l,r=(g["ids"][k] for k in ("base","left","right"));triple=(b,l,r);checks=[]
    def cmd(path,ids=triple):
        out=subprocess.run([str(helper),"verify-resolution",str(repo),*ids,str(path)],cwd=repo,env=a.safe_env(home),stdin=subprocess.DEVNULL,capture_output=True,timeout=30)
        assert len(out.stdout)<=1024 and len(out.stderr)<=1024
        return out
    def trial(name,raw,expected=None,ids=triple):
        p=docs/(name+".json");p.write_bytes(raw)
        before=snap(parent);out=cmd(p,ids);assert snap(parent)==before,name
        if expected is not None:assert out.returncode==0 and out.stdout==expected and not out.stderr,(name,out)
        else:assert out.returncode!=0 and not out.stdout and out.stderr,(name,out)
        checks.append(name);return p
    empty=oracle.artifact({});partial=oracle.artifact({"assets/mesh.bin":"left"});full=oracle.artifact(oracle.COMPLETE)
    for name,raw in (("empty",empty),("partial",partial),("complete",full)):trial(name,raw,oracle.report(raw))
    reverse=oracle.artifact({},True);trial("reverse",reverse,oracle.report(reverse),(b,r,l))
    base_entries=g["entries"][b];base_tree=g["trees"][b]
    h={"base":b,"left":b,"right":b,"base_tree":base_tree,"left_tree":base_tree,"right_tree":base_tree,"total":len(base_entries),"conflicts":0,"namespace_conflicts":0,"unchanged":len(base_entries),"collision_groups":0}
    facts=[]
    for name,value in sorted(base_entries.items()):
        v={k:value[k] for k in ("manifest","mode","kind","length","sha256")}
        facts.append({"path":name,"decision":"unchanged","base":v,"left":v,"right":v,"candidate":v})
    clean=oracle.artifact_from_facts(h,facts,{})
    trial("zero-conflicts",clean,oracle.report(clean),(b,b,b))

    # Every variant choice, including executable/regular and explicit deletion.
    for e in oracle.facts()[1]:
        if e["decision"] not in ("conflict","namespace-conflict"):continue
        for choice in ("base","left","right","delete"):
            if choice!="delete" and e[choice] is None:continue
            raw=oracle.artifact({e["path"]:choice});trial("variant-"+str(len(checks)),raw,oracle.report(raw))
    trial("stale-reverse",full,ids=(b,r,l));trial("wrong-base",full,ids=(l,l,r));trial("mutable-ref",full,ids=("HEAD",l,r))
    trial("oversized",b"x"*(8*1024*1024+1));trial("not-json",b"not json");trial("truncated",full[:-2]);trial("trailing",full+b"x")
    trial("duplicate-key",full.replace(b'{"schema":',b'{"schema":"extra","schema":'));trial("duplicate-selection-marker",full+b'"selections":[')
    trial("bom",b"\xef\xbb\xbf"+full);trial("invalid-utf8",b"\xff");trial("whitespace",b" "+full)
    def attack(name,edit):
        obj=json.loads(full);edit(obj);trial(name,oracle.resign(obj))
    for name,edit in (("changed-manifest",lambda o:o["selections"][0]["selected"].update(manifest=g["entries"][b]["assets/mesh.bin"]["manifest"])),
                      ("changed-mode",lambda o:o["selections"][0]["selected"].update(mode=3)),
                      ("changed-size",lambda o:o["selections"][0]["selected"].update(length="99")),
                      ("changed-content",lambda o:o["selections"][0]["selected"].update(sha256="0"*64)),
                      ("duplicate-selection",lambda o:o["selections"].append(o["selections"][0])),
                      ("unknown-path",lambda o:o["selections"][0].update(path="unknown")),
                      ("escape-path",lambda o:o["selections"][0].update(path="../escape")),
                      ("unknown-choice",lambda o:o["selections"][0].update(choice="replace")),
                      ("locked-path",lambda o:o["selections"][0].update(path="README.md")),
                      ("false-remaining",lambda o:o.update(remaining=2)),
                      ("false-status",lambda o:o.update(status="partial")),
                      ("false-facts",lambda o:o.update(facts_sha256="0"*64)),
                      ("unknown-field",lambda o:o.update(extra="no")),
                      ("wrong-order",lambda o:o["selections"].reverse())):
        attack(name,edit)
    bad=json.loads(full);bad["digest_sha256"]="0"*64;trial("digest",oracle.canonical(bad)+b"\n")
    trial("case-collision",oracle.artifact({"Folder/left.txt":"left","folder/right.txt":"right"}))
    trial("file-directory-collision",oracle.artifact({"collision":"left","collision/child":"right"}))
    # Directory/symlink artifact refused; no source repo changes.
    link=docs/"link.json";link.symlink_to(docs/"complete.json")
    before=snap(parent);assert cmd(link).returncode!=0 and cmd(docs).returncode!=0;assert snap(parent)==before;checks+=["symlink-artifact","directory-artifact"]

    # Independently extend only this synthetic repository with a 1,025-path
    # commit, verifying the explicit 1,024 path cap; no actual worktree.
    objects=repo/".pebble"/"objects"
    def put(kind,payload):
        wire=b"PB2\0"+bytes([kind])+fixture.u64(len(payload))+payload
        ident=hashlib.sha256(wire).digest();(objects/(f"{kind:02x}-"+ident.hex()+".obj")).write_bytes(wire)
        return bytes([kind])+ident
    value=g["entries"][b]["README.md"];manifest=bytes([3])+bytes.fromhex(value["manifest"].split(":")[-1])
    payload=fixture.u32(1025)+b"".join(fixture.string(f"path-{i:04d}")+bytes([value["mode"]])+manifest for i in range(1025))
    tre=put(4,payload);person=fixture.string("Plan fixture")+fixture.string("fixture@example.invalid")+fixture.u64(1)+fixture.u32(0)+b"+0000"+fixture.string("Bound test")
    commit=put(5,tre+fixture.u32(0)+person);too_many="pv2:commit:sha256:"+commit[1:].hex()
    trial("path-cap",empty,ids=(too_many,too_many,too_many))
    # Exact commit triple must remain valid across unrelated named-ref movement.
    ref=repo/".pebble"/"refs"/(hashlib.sha256(b"heads/main").hexdigest()+".ref")
    ref.write_bytes(fixture.string("heads/main")+bytes([5])+bytes.fromhex(r.split(":")[-1]))
    before=snap(parent);assert cmd(docs/"complete.json").stdout==oracle.report(full) and snap(parent)==before;checks.append("ref-move-stable")
    # Corrupt a manifest in disposable fixture; strict physical graph gate refuses.
    ident=g["entries"][l]["assets/mesh.bin"]["manifest"];obj=repo/".pebble"/"objects"/("03-"+ident.split(":")[-1]+".obj")
    old=obj.read_bytes();obj.write_bytes(old[:-1]+bytes([old[-1]^1]));before=snap(parent)
    out=cmd(docs/"complete.json");assert out.returncode!=0 and not out.stdout and snap(parent)==before;checks.append("corrupt-manifest")
    a.read_pinned_file(helper,4*1024*1024,True,a.BUNDLE_EXPECTED[helper.name])
    print(json.dumps({"qualified":True,"checks":checks,"count":len(checks),"scope":"synthetic fixture only; no execution or authority"}))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--execute-native-fixture-only",action="store_true",required=True);p.parse_args();verify()
