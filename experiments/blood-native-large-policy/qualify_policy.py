#!/usr/bin/env python3
"""Untimed native large-policy correctness; all working repos disposable."""
import argparse,hashlib,json,os,pathlib,random,re,shutil,struct,subprocess,tempfile,sys
P=pathlib.Path
def sha(b):return hashlib.sha256(b).digest()
def loose(repo):
    out={}
    for p in (repo/".pebble/objects").glob("*.obj"):
        w=p.read_bytes();a=w[4:5]+sha(w)
        assert w[:4]==b"PB2\0" and len(w)==13+int.from_bytes(w[5:13],"big") and p.name==f"{a[0]:02x}-{a[1:].hex()}.obj"
        out[a]=w[13:]
    return out
def batch_objects(path):
    b=path.read_bytes();assert b[:8]==b"PBADD\0\0\1" and sha(b[:-32])==b[-32:]
    side,n=struct.unpack_from(">QQ",b,40);raw=b[56+side:-32];assert n==len(raw) and sha(raw).hex().encode() in b[56:56+side]
    assert raw[:8]==b"PBBATCH\0";count=struct.unpack_from(">I",raw,8)[0];pos=12;prior=b"";out={}
    for _ in range(count):
        a=raw[pos:pos+33];size=struct.unpack_from(">Q",raw,pos+33)[0];pos+=41;w=raw[pos:pos+size];pos+=size
        assert a>prior and w[:4]==b"PB2\0" and a==w[4:5]+sha(w);out[a]=w[13:];prior=a
    assert pos==len(raw);return out
def index_tree(repo):
    raw=(repo/".pebble/index").read_bytes();assert sha(raw[:-32])==raw[-32:]
    pos=len(b"pebble-index 1\n");n=struct.unpack_from(">I",raw,pos)[0];pos+=4+n+33
    return raw[pos:pos+33]
def tree_entries(objects,t):
    d=objects[t];n=struct.unpack_from(">I",d)[0];pos=4;out={}
    for _ in range(n):
        m=struct.unpack_from(">I",d,pos)[0];pos+=4;name=d[pos:pos+m].decode();pos+=m
        mode=d[pos];a=d[pos+1:pos+34];pos+=34;out[name]=(mode,a)
    assert pos==len(d);return out
def manifest(objects,t):
    d=objects[t];total=struct.unpack_from(">Q",d)[0];checksum=d[8:40];n=struct.unpack_from(">I",d,40)[0];assert len(d)==44+n*41
    h=hashlib.sha256();out=[];size=0
    for pos in range(44,len(d),41):
        p=d[pos:pos+33];nbytes=struct.unpack_from(">Q",d,pos+33)[0];page=objects[p];assert len(page)==4+struct.unpack_from(">I",page)[0]*41
        sub=0
        for i in range(4,len(page),41):
            c=page[i:i+33];length=struct.unpack_from(">Q",page,i+33)[0];chunk=objects[c]
            assert len(chunk)==length
            out.append((size,length,sha(chunk).hex()));size+=length;sub+=length;h.update(chunk)
        assert sub==nbytes
    assert size==total and h.digest()==checksum
    return out
def main():
    p=argparse.ArgumentParser();p.add_argument("--out",type=P,required=True);p.add_argument("--candidate",type=P,required=True);p.add_argument("--native-bundle",type=P,required=True);p.add_argument("--original-native-bundle",type=P,help="Optional separate old-policy native bundle for mixed history");p.add_argument("--original-go",type=P,required=True);p.add_argument("--large-go",type=P,required=True);p.add_argument("--go-chunker",type=P,required=True);p.add_argument("--benchmark",type=P,required=True);p.add_argument("--known-run",type=P,required=True);p.add_argument("--full-history",action="store_true");x=p.parse_args()
    sys.path.insert(0,str(x.benchmark.resolve()));import fixture,verify_raw_history as audit
    root=x.out.resolve();root.mkdir(parents=True,exist_ok=False);env=fixture.environment(root/"home",root/"tmp")
    C=x.candidate.resolve();N=x.native_bundle.resolve();old=x.original_go.resolve();go=x.large_go.resolve();oracle=x.go_chunker.resolve()
    nb=C/"pebble-native-add";origadd=(x.original_native_bundle.resolve() if x.original_native_bundle else N)/"pebble-native-add";init=N/"pebble-repo";commit=N/"pebble-native-commit";reader=N/"pv2-codec"
    results={}
    def run(repo,*args,ok=True,timeout=180):
        r=subprocess.run([str(z) for z in args],cwd=repo,env=env,capture_output=True,timeout=timeout)
        assert (r.returncode==0)==ok,(args,r.returncode,r.stderr[-1000:])
        return r
    def add(repo,external,files,exe=nb,extra=(),ok=True):
        external.mkdir();return run(repo,exe,"add",repo,external,*[z for f in files for z in ("--file",f)],*extra,ok=ok)
    def log(repo,external,rev,msg):
        external.mkdir();return run(repo,commit,"commit",repo,external,*fixture.identity(rev,msg))
    # Threshold and exact order oracle. Go creates filesystem-enabled empty
    # repo, then actual native candidate stages raw packs; no live data.
    g=root/"threshold-go";b=root/"threshold-blood";g.mkdir();b.mkdir()
    for repo in (g,b):run(repo,go,"init");run(repo,go,"enable-filesystem")
    files={"below":random.Random(10).randbytes((1<<20)-1),"at":random.Random(11).randbytes(1<<20),
           "above":random.Random(12).randbytes((1<<20)+1),"zeros":b"\0"*((1<<20)+17),"small":b"x\0y","empty":b""}
    for repo in (g,b):
        for k,v in files.items():(repo/k).write_bytes(v)
        (repo/"small").chmod(0o755);(repo/"link").symlink_to("at")
    names=list(files)+["link"];run(g,go,"add","--",*names)
    ext=root/"threshold-intent";add(b,ext,names)
    assert (b/".pebble/index").read_bytes()==(g/".pebble/index").read_bytes()
    packed,counts,physical=audit.raw_objects(b);expected=loose(g);assert packed==expected and batch_objects(ext/"intent.bin")==expected
    tree=tree_entries(packed,index_tree(b))
    rows=[]
    for name,data in files.items():
        chunks=manifest(packed,tree[name][1]);policy=(65536,262144,48)if len(data)>=1<<20 else (512,8192,48)
        txt=run(b,oracle,b/name,*policy).stdout.decode()
        expected_chunks=[(int(r[0]),int(r[1]),r[2]) for r in (line.split("\t")for line in txt.splitlines())]
        assert chunks==expected_chunks,(name,chunks[:3],expected_chunks[:3])
        rows.append({"path":name,"bytes":len(data),"policy":policy,"chunks":len(chunks),"ordered_boundaries_and_raw_hash_exact":True})
    linkdata=b"at";chunks=manifest(packed,tree["link"][1]);assert tree["link"][0]==2 and chunks==[(0,2,sha(linkdata).hex())]
    rows.append({"path":"link","bytes":2,"policy":[512,8192,48],"literal_target_and_mode_exact":True})
    results["threshold"]={"pass":True,"exact_index_and_all_typed_payloads":True,"records":len(packed),"pack_counts":counts,"cases":rows}
    # Existing old-policy history preserved; low unique count ensures real
    # original Go packed reader can finish within bounded untimed budget.
    m=root/"mixed";m.mkdir();run(m,init,"init");(m/"asset").write_bytes(b"\0"*(1<<20));old_hash=fixture.digest(m/"asset")
    add(m,root/"old-intent",["asset"],exe=origadd);log(m,root/"old-commit",0,"old small chunks")
    old_objects,old_counts,_=audit.raw_objects(m);old_packs={p.name:fixture.digest(p)for p in(m/".pebble").glob("pack-*.pack")}
    q=m/"asset";v=bytearray(q.read_bytes());v[524288:528384]=b"Q"*4096;q.write_bytes(v);new_hash=fixture.digest(q)
    # Exact cross-policy outstanding intent mismatch, before pack publication.
    r=root/"resume";r.mkdir();run(r,init,"init");(r/"asset").write_bytes(b"\0"*(1<<20))
    idir=root/"interrupted-old";add(r,idir,["asset"],exe=origadd,extra=("--fail=after-bundle",),ok=False)
    prior=(r/".pebble/index").read_bytes();bundle=(idir/"intent.bin").read_bytes()
    bad=run(r,nb,"resume",r,idir,ok=False)
    assert b"working-selection-or-expected-state-changed" in bad.stderr and (r/".pebble/index").read_bytes()==prior and (idir/"intent.bin").read_bytes()==bundle and not list((r/".pebble").glob("pack-*.pack"))
    run(r,origadd,"resume",r,idir)
    idir2=root/"interrupted-large";add(m,idir2,["asset"],extra=("--fail=after-bundle",),ok=False)
    prior2=(m/".pebble/index").read_bytes();bundle2=(idir2/"intent.bin").read_bytes()
    rejects=run(m,origadd,"resume",m,idir2,ok=False)
    assert b"working-selection-or-expected-state-changed" in rejects.stderr and (m/".pebble/index").read_bytes()==prior2 and (idir2/"intent.bin").read_bytes()==bundle2
    run(m,nb,"resume",m,idir2);log(m,root/"large-commit",1,"new large chunks")
    mixed,mc,_=audit.raw_objects(m)
    assert all(mixed[k]==v for k,v in old_objects.items())
    assert all(fixture.digest(m/".pebble"/k)==v for k,v in old_packs.items())
    for rev,want in [("HEAD~1",old_hash),("HEAD",new_hash)]:
        out=run(m,old,"show",rev,"--","asset").stdout;assert fixture.sha(out)==want
    run(m,old,"fsck")
    restore=N/"pebble-singlerestore"
    run(m,restore,"restore",m,"HEAD~1","asset");assert fixture.digest(q)==old_hash
    run(m,restore,"restore",m,"HEAD","asset");assert fixture.digest(q)==new_hash
    results["mixed_history"]={"pass":True,"old_objects_preserved":len(old_objects),"new_total":len(mixed),"old_physical_pack_bytes_preserved":True,"cross_policy_interrupted_intents_refused_both_directions":True,"same_policy_resume_both":True,"old_go_history_reads":2,"old_go_fsck":True,"native_restore_both":True}
    (root/"results.json").write_text(json.dumps(results,indent=2)+"\n")
    print("threshold and mixed history passed",flush=True)
    if x.full_history:
        # Exact previously measured control fixture and seed. All required
        # native actions actual; no timing output, no performance claim.
        seed=x.known_run.resolve()/"seed.bin";expected_repo=x.known_run.resolve()/"go-1/repo"
        r=root/"full";fixture.prepare_tree(r,seed);run(r,init,"init")
        outids=[]
        for rev in range(5):
            if rev:fixture.change(r,rev,16<<20)
            files=fixture.select_initial() if not rev else ["assets/scene.bin","src/file000.py"]
            d=root/f"full-add-{rev}";add(r,d,files)
            msg="initial" if not rev else f"edit {rev}"
            c=log(r,root/f"full-commit-{rev}",rev,msg)
            match=re.search(rb"\bcommit=(pv2:commit:sha256:[0-9a-f]{64})\b",c.stdout);assert match;outids.append(match.group(1).decode())
            print("native exact fixture committed revision",rev,flush=True)
        verify=audit.verify(r,seed,4,ack_ids=outids)
        objs,pc,physical=audit.raw_objects(r);expected=loose(expected_repo)
        assert {k:v for k,v in objs.items()if k[0]!=5}=={k:v for k,v in expected.items()if k[0]!=5}
        assert len(objs)==len(expected)==437
        results["matched_16MiB"]={"pass":True,"native_records":len(objs),"go_control_records":len(expected),"noncommit_exact_payloads":sum(k[0]!=5 for k in objs),"pack_counts":pc,"physical_pack_bytes":physical,"independent_raw_history":verify,"stock_go_full_large_reader_not_claimed":True}
        (root/"results.json").write_text(json.dumps(results,indent=2)+"\n")
        # Native nested restore and native head closure independently checked
        # in initial run after the canonical audit; include as reproducible step.
        asset=r/"assets/scene.bin";want=fixture.expected_history(seed,4)[-1]["assets/scene.bin"]
        with asset.open("r+b")as f:v=f.read(1);f.seek(0);f.write(bytes([v[0]^255]))
        assert fixture.digest(asset)!=want
        run(r,N/"pebble-nestedrestore","restore",r,"HEAD","assets/scene.bin");assert fixture.digest(asset)==want
        run(r,reader,"verify-graph",r,outids[-1])
        raw=audit.verify(r,seed,4,ack_ids=outids);assert raw["typed_records"]==437 and raw["historical_file_hash_checks"]==330
        results["matched_16MiB"].update(native_restore_exact=True,native_head_graph_verified=True,independent_post_restore_raw_history=raw)
        (root/"results.json").write_text(json.dumps(results,indent=2)+"\n")
        print("matched 16MiB all revisions exact:",len(objs),"records; native restore and head graph verified")
if __name__=="__main__":main()
