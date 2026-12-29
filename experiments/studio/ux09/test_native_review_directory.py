"""Explicit disposable local output qualification. Never called by HTTP service."""
import argparse,hashlib,json,os,secrets,stat,struct,subprocess,tempfile
from pathlib import Path
import adapter as a,reconcile_fixture as f,native_resolution as n,candidate_oracle as c
from qualify_actual import snap

def raw_data(graph,variant):
    wires=graph["wires"]
    def body(id):return wires[f"{int(id[0]):02x}-{id[1:].hex()}.obj"][13:]
    m=body(bytes([3])+bytes.fromhex(variant["manifest"].split(":")[-1]));total=struct.unpack_from(">Q",m)[0];count=struct.unpack_from(">I",m,40)[0];at=44;out=bytearray()
    for _ in range(count):
        page=body(m[at:at+33]);length=struct.unpack_from(">Q",m,at+33)[0];at+=41
        chunks=struct.unpack_from(">I",page)[0];po=4;start=len(out)
        for _ in range(chunks):
            data=body(page[po:po+33]);size=struct.unpack_from(">Q",page,po+33)[0];po+=41
            assert size==len(data);out+=data
        assert len(out)-start==length and po==len(page)
    assert at==len(m) and len(out)==total==int(variant["length"]) and hashlib.sha256(out).hexdigest()==variant["sha256"]
    return bytes(out)
def verify():
    assert a.STRUCTURED_BUNDLE_QUALIFIED
    helper=a.BUNDLE_SOURCE/"pebble-reconcile-preview";a.read_pinned_file(helper,4*1024*1024,True,a.BUNDLE_EXPECTED[helper.name])
    root=a.HERE/"conflict-fixtures"/("fixture-"+secrets.token_hex(16));root.mkdir(mode=0o700,parents=True,exist_ok=False)
    home=root/"home";home.mkdir(mode=0o700);repo=f.write_fixture(root);external=Path(tempfile.mkdtemp(prefix="pebble-review-output-test-",dir=a.HERE/"conflict-fixtures"));parent=external/"reviews";parent.mkdir(mode=0o700);docs=root/"plans";docs.mkdir(mode=0o700)
    g=f.graph();ids=tuple(g["ids"][k] for k in ("base","left","right"));b,l,r=ids;checks=[]
    def cmd(plan,leaf,dest=parent,triple=ids,umask=0o077):
        return subprocess.run([str(helper),"materialize-review",str(repo),*triple,str(plan),str(dest),leaf],cwd=repo,env=a.safe_env(home),stdin=subprocess.DEVNULL,capture_output=True,timeout=90,umask=umask)
    def artifact(name,raw):p=docs/(name+".json");p.write_bytes(raw);return p
    def inspect_directory(path,raw,header=None,entries=None):
        candidate,wire=c.candidate(raw,header,entries);expected={x["path"]:x["chosen"] for x in candidate["entries"] if x["chosen"] is not None}
        actual_files={};actual_dirs=set();assert stat.S_IMODE(path.lstat().st_mode)==0o700 and path.lstat().st_uid==os.geteuid()
        for p in sorted(path.rglob("*")):
            st=p.lstat();rel=p.relative_to(path).as_posix();assert not p.is_symlink() and st.st_uid==os.geteuid()
            if stat.S_ISDIR(st.st_mode):assert stat.S_IMODE(st.st_mode)==0o700;actual_dirs.add(rel)
            else:
                assert stat.S_ISREG(st.st_mode) and st.st_nlink==1 and rel in expected;v=expected[rel]
                assert stat.S_IMODE(st.st_mode)==(0o700 if v["mode"]==1 else 0o600) and p.read_bytes()==raw_data(g,v);actual_files[rel]=v
        prefixes={str(Path(p).parent) for p in expected}
        wanted_dirs=set()
        for p in prefixes:
            while p!=".":wanted_dirs.add(p);p=str(Path(p).parent)
        assert set(actual_files)==set(expected) and actual_dirs==wanted_dirs
        return candidate
    def valid(name,raw,triple=ids,header=None,entries=None):
        p=artifact(name,raw);before=snap(repo);out=cmd(p,name,triple=triple);assert snap(repo)==before and p.read_bytes()==raw
        assert out.returncode==0 and not out.stderr,(name,out)
        cand=inspect_directory(parent/name,raw,header,entries)
        expected=("schema\tpebble-studio-review-directory-v1\nstatus\tcreated-review-copy-only\n"
                  f"candidate-tree\t{cand['candidate_tree']}\nplan-digest\t{cand['plan_digest']}\nfiles\t{cand['leaves']}\n"
                  f"bytes\t{sum(int(e['chosen']['length']) for e in cand['entries'] if e['chosen'])}\n").encode()
        assert out.stdout==expected
        checks.append({"case":name,"tree":cand["candidate_tree"],"files":cand["leaves"],"repo_unchanged":True})
        return p
    full=n.artifact(n.COMPLETE);full_file=valid("complete",full)
    ex=n.artifact({**n.COMPLETE,"mode.txt":"left"});valid("executable",ex)
    delete=n.artifact({p:"delete" for p in n.COMPLETE});valid("manual-deletions",delete)
    rev={p:{"left":"right","right":"left"}.get(v,v) for p,v in n.COMPLETE.items()};h,e=n.facts(True);valid("reverse",n.artifact(rev,True),(b,r,l),h,e)
    def refused(name,raw=full,dest=parent,triple=ids,leaf=None):
        p=artifact("reject-"+name,raw);before=snap(repo);before_out=snap(parent);q=cmd(p,leaf or name,dest,triple);assert q.returncode!=0 and not q.stdout and snap(repo)==before and snap(parent)==before_out,(name,q)
        checks.append({"case":name,"refused":True,"no_draft_created":True,"repo_unchanged":True})
    refused("existing-target",leaf="complete");existing=(parent/"another");existing.write_bytes(b"preserve");refused("existing-file",leaf=existing.name)
    (parent/"symlink-target").symlink_to(parent/"complete");refused("existing-symlink",leaf="symlink-target")
    link=external/"parent-symlink";link.symlink_to(parent,target_is_directory=True);refused("symlink-parent",dest=link)
    unsafe=external/"unsafe-parent";unsafe.mkdir(mode=0o755);unsafe.chmod(0o755);refused("nonprivate-parent",dest=unsafe)
    inside=repo/"outside-name";inside.mkdir(mode=0o700);refused("inside-source",dest=inside)
    other=external/"other-repo";other.mkdir(mode=0o700);(other/".git").write_text("gitdir: forbidden");sub=other/"sub";sub.mkdir(mode=0o700);refused("other-repository",dest=sub)
    normal=external/"other-git-dir";normal.mkdir(mode=0o700);(normal/".git").mkdir();(normal/".git"/"HEAD").write_text("ref: refs/heads/main");refused("nonempty-git-metadata",dest=normal)
    bare=external/"bare";bare.mkdir(mode=0o700);(bare/"HEAD").write_text("ref: refs/heads/main");(bare/"objects").mkdir();(bare/"refs").mkdir();refused("bare-repository",dest=bare)
    other_pebble=external/"other-pebble";other_pebble.mkdir(mode=0o700);(other_pebble/".pebble").mkdir();refused("other-pebble-ancestor",dest=other_pebble)
    gitlink=external/"git-link";gitlink.mkdir(mode=0o700);(gitlink/".git").symlink_to(normal/".git",target_is_directory=True);refused("git-symlink-marker",dest=gitlink)
    # Explicit inert marker positive test, exact empty directory, no changes.
    inert=external/"inert";inert.mkdir(mode=0o700);(inert/".git").mkdir()
    marker=snap(inert/".git");before=snap(repo);q=cmd(full_file,"copy",dest=inert)
    assert q.returncode==0 and not q.stderr and snap(repo)==before and snap(inert/".git")==marker
    inspect_directory(inert/"copy",full);checks.append({"case":"inert-empty-git-marker","repo_unchanged":True,"marker_unchanged":True})


    refused("traversal",leaf="../escape");refused("dot-git",leaf=".git");refused("partial",n.artifact({"assets/mesh.bin":"left"}));refused("stale",triple=(b,r,l));refused("collision",n.artifact({**n.COMPLETE,"collision":"left"}))
    wrong=json.loads(full);wrong["selections"][0]["selected"]["sha256"]="0"*64;refused("rehashed-tamper",n.resign(wrong))
    # Independent canonical raw zero-conflict commits with unsupported modes or
    # path bounds: strict plan may be valid, materialization must refuse before draft.
    objects=repo/".pebble"/"objects"
    def put(kind,payload):
        wire=b"PB2\0"+bytes([kind])+f.u64(len(payload))+payload;digest=hashlib.sha256(wire).digest()
        (objects/(f"{kind:02x}-"+digest.hex()+".obj")).write_bytes(wire)
        return bytes([kind])+digest
    def one(path,mode):
        e=dict(g["entries"][b]["README.md"]);e["mode"]=mode;e["kind"]=("regular","executable","symlink","directory-link")[mode]
        v={k:e[k] for k in ("manifest","mode","kind","length","sha256")}
        tree=put(4,f.u32(1)+f.string(path)+bytes([mode,3])+bytes.fromhex(v["manifest"].split(":")[-1]))
        ident=f.string("Review fixture")+f.string("fixture@example.invalid")+f.u64(1)+f.u32(0)+b"+0000"+f.string(path)
        commit=put(5,tree+f.u32(0)+ident);cid="pv2:commit:sha256:"+commit[1:].hex();tid="pv2:tree:sha256:"+tree[1:].hex()
        h={"base":cid,"left":cid,"right":cid,"base_tree":tid,"left_tree":tid,"right_tree":tid,"total":1,"conflicts":0,"namespace_conflicts":0,"unchanged":1,"collision_groups":0}
        entries=[{"path":path,"decision":"unchanged","base":v,"left":v,"right":v,"candidate":v}]
        return n.artifact_from_facts(h,entries,{}),(cid,cid,cid)
    for label,path,mode in (("symlink-mode","link",2),("directory-link-mode","link",3),("component-limit","x"*256,0),("depth-limit","/".join(["a"]*33),0)):
        art,triple=one(path,mode);refused(label,art,triple=triple)
    # Unique raw chunk is 1 MiB; repeated canonical chunk references make
    # bounded file/aggregate logical sizes, without a large physical fixture.
    chunk=b"z"*1048576;chunk_id=put(1,chunk)
    def long_variant(nchunks):
        page=put(2,f.u32(nchunks)+b"".join(chunk_id+f.u64(len(chunk)) for _ in range(nchunks)))
        digest=hashlib.sha256()
        for _ in range(nchunks):digest.update(chunk)
        size=nchunks*len(chunk);m=put(3,f.u64(size)+digest.digest()+f.u32(1)+page+f.u64(size))
        return {"manifest":"pv2:manifest:sha256:"+m[1:].hex(),"mode":0,"kind":"regular","length":str(size),"sha256":digest.hexdigest()}
    def equal_plan(entries):
        tree=put(4,f.u32(len(entries))+b"".join(f.string(path)+bytes([v["mode"],3])+bytes.fromhex(v["manifest"].split(":")[-1]) for path,v in sorted(entries.items())))
        person=f.string("Bound fixture")+f.string("fixture@example.invalid")+f.u64(1)+f.u32(0)+b"+0000"+f.string("logical limit")
        commit=put(5,tree+f.u32(0)+person);cid="pv2:commit:sha256:"+commit[1:].hex();tid="pv2:tree:sha256:"+tree[1:].hex()
        h={"base":cid,"left":cid,"right":cid,"base_tree":tid,"left_tree":tid,"right_tree":tid,"total":len(entries),"conflicts":0,"namespace_conflicts":0,"unchanged":len(entries),"collision_groups":0}
        facts=[{"path":path,"decision":"unchanged","base":v,"left":v,"right":v,"candidate":v} for path,v in sorted(entries.items())]
        return n.artifact_from_facts(h,facts,{}),(cid,cid,cid),h,facts
    art,triple,_,_=equal_plan({"too-large":long_variant(17)});refused("file-limit",art,triple=triple)
    v=long_variant(16);art,triple,_,_=equal_plan({f"asset-{i}":v for i in range(5)});refused("aggregate-limit",art,triple=triple)
    art,triple,h,facts=equal_plan({});valid("empty-tree",art,triple,h,facts)
    # Moving a named ref elsewhere does not change exact historical plan inputs.
    ref=repo/".pebble"/"refs"/(hashlib.sha256(b"heads/main").hexdigest()+".ref");ref.write_bytes(f.string("heads/main")+bytes([5])+bytes.fromhex(r.split(":")[-1]))
    valid("ref-moved",full)
    # Corrupt one manifest, verify strict refusal, then restore only synthetic input.
    ident=g["entries"][l]["assets/mesh.bin"]["manifest"];obj=objects/("03-"+ident.split(":")[-1]+".obj");old=obj.read_bytes();obj.write_bytes(old[:-1]+bytes([old[-1]^1]));refused("corrupt-manifest");obj.write_bytes(old)
    # Stage creation followed by failure: no target, exactly one private draft
    # retained, no destructive cleanup and no source mutation. Restrictive umask
    # causes newly created draft mode 000; this deterministic test-only process.
    before=snap(repo);names={x.name for x in parent.iterdir()};q=cmd(full_file,"failed-draft",umask=0o777)
    new={x.name for x in parent.iterdir()}-names
    assert q.returncode!=0 and not q.stdout and snap(repo)==before and not (parent/"failed-draft").exists() and len(new)==1
    name=next(iter(new));assert name.startswith(".pebble-review-draft-") and stat.S_IMODE((parent/name).lstat().st_mode)==0
    checks.append({"case":"safe-failed-draft","refused":True,"private_draft_retained":True,"repo_unchanged":True})
    a.read_pinned_file(helper,4*1024*1024,True,a.BUNDLE_EXPECTED[helper.name])
    print(json.dumps({"qualified":True,"count":len(checks),"checks":checks,"scope":"synthetic explicit new isolated output; no repo changes or execution"}))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--execute-native-fixture-only",action="store_true",required=True);p.parse_args();verify()
