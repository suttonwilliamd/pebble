#!/usr/bin/env python3
"""Read-only manifest/flat tree planner vs pinned actual Go add on disposable inputs."""
import argparse,hashlib,json,os,pathlib,random,struct,subprocess,tempfile
ROOT=pathlib.Path(__file__).resolve().parent
KINDS={1:"chunk",2:"manifest-page",3:"manifest",4:"tree"}
def tid(b): return f"pv2:{KINDS[b[0]]}:sha256:{b[1:].hex()}"
def run(binary,repo,*args,env=None): return subprocess.run([str(binary),*map(str,args)],cwd=repo,env=env,capture_output=True,timeout=180)
def must(r):
    if r.returncode:raise AssertionError((r.args,r.stdout,r.stderr))
    return r.stdout
def snap(repo):
    out={}
    for p in repo.rglob("*"):
        k=str(p.relative_to(repo))
        if p.is_symlink():out[k]=("link",os.readlink(p))
        elif p.is_file():out[k]=(p.stat().st_mode,hashlib.sha256(p.read_bytes()).hexdigest())
        elif p.is_dir():out[k]=("dir",p.stat().st_mode)
    return out
def upstream(repo):
    raw=(repo/".pebble/index").read_bytes()
    assert hashlib.sha256(raw[:-32]).digest()==raw[-32:]
    magic=b"pebble-index 1\n"; assert raw.startswith(magic)
    pos=len(magic);n=int.from_bytes(raw[pos:pos+4],"big");pos+=4+n+33
    tree=tid(raw[pos:pos+33])
    _,_,_,digest=tree.split(":")
    objects={}
    for p in (repo/".pebble/objects").glob("*.obj"):
        wire=p.read_bytes();kind=wire[4]
        if kind not in KINDS:continue
        digest=hashlib.sha256(wire).digest()
        assert wire[:4]==b"PB2\0" and int.from_bytes(wire[5:13],"big")==len(wire)-13
        objects[tid(bytes([kind])+digest)]=wire
    # restrict to reachable (Go may have other trees after staged updates)
    reachable=set(); entries=[]
    def visit(id):
        if id in reachable:return
        reachable.add(id);w=objects[id];k=w[4];data=w[13:]
        if k==1:return
        if k in (2,3):
            offset=44 if k==3 else 4
            for i in range(offset,len(data),41):visit(tid(data[i:i+33]))
        if k==4:
            n=int.from_bytes(data[:4],"big");i=4
            for _ in range(n):
                length=int.from_bytes(data[i:i+4],"big");i+=4
                name=data[i:i+length].decode();i+=length
                mode=data[i];i+=1
                id=tid(data[i:i+33]);i+=33
                entries.append((name,mode,id));visit(id)
            assert i==len(data)
    visit(tree)
    return tree,entries,{id:len(objects[id]) for id in reachable}
def parse(out):
    rows=[r.split("\t") for r in out.decode().splitlines()]
    tree=rows[0][1];entries=[];objects={}
    for r in rows[1:]:
        if r[0]=="file":entries.append((r[3],int(r[1]),r[2]))
        else:
            assert r[0]=="object" and r[1] not in objects
            objects[r[1]]=int(r[2])
    return tree,entries,objects
def main():
    p=argparse.ArgumentParser();p.add_argument("--go-pebble",required=True,type=pathlib.Path);p.add_argument("--binary",type=pathlib.Path,default=ROOT/"pebble-ingest-plan");p.add_argument("--report",type=pathlib.Path);a=p.parse_args()
    go=a.go_pebble.resolve();blood=a.binary.resolve();results=[]
    with tempfile.TemporaryDirectory(prefix="pebble-ingest-") as tmp:
        t=pathlib.Path(tmp);home=t/"home";home.mkdir();repo=t/"repo";repo.mkdir()
        env={**os.environ,"HOME":str(home),"XDG_CONFIG_HOME":str(home),"PEBBLE_AUTHOR":"Fixture","PEBBLE_EMAIL":"fixture@example.invalid"}
        def g(*args):return run(go,repo,*args,env=env)
        def b(*args):return run(blood,repo,repo,*args)
        def result(name,ok,detail=""):
            results.append({"name":name,"pass":bool(ok),"detail":detail})
        def exact(name,paths):
            before=snap(repo);r=b(*paths)
            try:got=parse(must(r));expected=upstream(repo);good=got==expected and before==snap(repo);detail=f"{len(got[1])} leaves; {len(got[2])} objects; tree {got[0]}"
            except Exception as e:good=False;detail=str(e)
            result(name,good,detail)
        def reject(name,*paths):
            before=snap(repo);r=b(*paths);result(name,r.returncode!=0 and not r.stdout and before==snap(repo),r.stderr.decode(errors="replace").strip())
        must(g("init"));must(g("enable-filesystem"))
        (repo/"dir").mkdir();(repo/"empty").write_bytes(b"");(repo/"a.bin").write_bytes(random.Random(42).randbytes(120_000));(repo/"dir/copy.bin").write_bytes((repo/"a.bin").read_bytes())
        (repo/"run").write_bytes(b"#!/bin/sh\necho hi\r\n");(repo/"run").chmod(0o701)
        (repo/"üñî.txt").write_bytes(b"\xff\x00\n");(repo/"link").symlink_to("a.bin");(repo/"dangling").symlink_to("missing");(repo/"dir-link").symlink_to("dir",target_is_directory=True)
        (repo/"zeros").write_bytes(b"\x00"*(8192*1024+17))
        (repo/"ignored.tmp").write_text("omit me");(repo/"untracked").write_text("omit me too");(repo/".pebbleignore").write_text("*.tmp\n")
        paths=["empty","a.bin","dir/copy.bin","run","üñî.txt","link","dangling","dir-link","zeros"]
        must(g("add","--",*paths));exact("Go exact tree/manifest/objects including page rollover, duplicate blobs, mode, links, binary",paths[::-1])
        result("Go refuses ignored path",g("add","--","ignored.tmp").returncode!=0)
        # Existing path is an input to this low-level planner; ignore belongs to selection stage.
        r=b("ignored.tmp");result("explicit selected ignored path can be planned; no ignore decision claimed",r.returncode==0 and b"ignored.tmp" in r.stdout)
        result("selected paths omit untracked and ignored files",b"untracked" not in must(b(*paths)) and b"ignored.tmp" not in must(b(*paths)))
        for name,pth in [("parent traversal","../home"),("absolute","/etc/passwd"),("reserved metadata",".pebble/HEAD"),("reserved git",".GiT/config"),("directory","dir"),("symlink ancestor","dir-link/copy.bin"),("missing","absent"),("duplicate","a.bin")]:
            reject(name,pth,*([pth] if name=="duplicate" else []))
        reject("file/dir collision","dir","dir/copy.bin")
        (repo/"A.BIN").write_text("collision");reject("case alias","a.bin");(repo/"A.BIN").unlink()
        (repo/"CON.txt").write_text("reserved");reject("nonportable Windows path","CON.txt")
        (repo/"x.").write_text("reserved");reject("trailing dot","x.")
        (repo/"badlink").symlink_to("C:foo");reject("ambiguous link target drive","badlink")
        (repo/"badlink2").symlink_to("a\\b");reject("ambiguous link target backslash","badlink2")
        os.mkfifo(repo/"pipe");reject("FIFO fails before opening","pipe");(repo/"pipe").unlink()
        alias=t/"alias";alias.symlink_to(repo,target_is_directory=True);r=run(blood,t,alias,"a.bin");result("root symlink rejected",r.returncode!=0 and not r.stdout)
        # Empty tree (no input paths) compared with actual Go staging empty tree in fresh repo after staged deletion.
        empty=t/"empty-repo";empty.mkdir();must(run(go,empty,"init",env=env));(empty/"one").write_bytes(b"x");must(run(go,empty,"add","one",env=env));(empty/"one").unlink();must(run(go,empty,"add","one",env=env))
        result("Go empty tree exact after deletion",parse(must(run(blood,empty,empty)))==upstream(empty))
    if a.report:a.report.write_text(json.dumps(results,indent=2)+"\n")
    for r in results: print(("PASS" if r["pass"] else "FAIL"),r["name"],r["detail"])
    print(f"{sum(r['pass'] for r in results)}/{len(results)} passed")
    return 0 if all(r["pass"] for r in results) else 1
if __name__=="__main__":raise SystemExit(main())
