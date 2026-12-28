#!/usr/bin/env python3
"""Pinned actual Go index wire and effective tree oracle; disposable repos only."""
import argparse,hashlib,json,os,pathlib,shutil,subprocess,tempfile
ROOT=pathlib.Path(__file__).resolve().parent
MAGIC=b"pebble-index 1\n";NEUTRAL=MAGIC+b"empty\n";ZERO=bytes(33)
K={1:"chunk",2:"manifest-page",3:"manifest",4:"tree",5:"commit",6:"tag"}
def tid(b):return "none" if b==ZERO else f"pv2:{K[b[0]]}:sha256:{b[1:].hex()}"
def fromtext(s):
    if s=="none":return ZERO
    _,kind,_,digest=s.split(":");return bytes([next(k for k,v in K.items() if v==kind)])+bytes.fromhex(digest)
def index_bytes(head,base,tree,next=ZERO):
    name=head.encode();body=MAGIC+len(name).to_bytes(4,"big")+name+base+tree+next
    return body+hashlib.sha256(body).digest()
def parse_index(raw):
    if raw==NEUTRAL:return None
    assert raw.startswith(MAGIC) and hashlib.sha256(raw[:-32]).digest()==raw[-32:]
    pos=len(MAGIC);n=int.from_bytes(raw[pos:pos+4],"big");pos+=4
    head=raw[pos:pos+n].decode();pos+=n
    assert len(raw)==pos+99+32
    return head,raw[pos:pos+33],raw[pos+33:pos+66],raw[pos+66:pos+99]
def snapshot(repo):
    out={}
    for p in repo.rglob("*"):
        name=str(p.relative_to(repo))
        if p.is_symlink():out[name]=("link",os.readlink(p))
        elif p.is_file():out[name]=(p.stat().st_mode,hashlib.sha256(p.read_bytes()).hexdigest())
        elif p.is_dir():out[name]=("dir",p.stat().st_mode)
        else:out[name]=("other",p.lstat().st_mode)
    return out
def invoke(bin,repo,*args,env=None):
    return subprocess.run([str(bin),*map(str,args)],cwd=repo,env=env,capture_output=True,timeout=60)
def must(r):
    if r.returncode:raise AssertionError((r.args,r.returncode,r.stdout,r.stderr))
    return r.stdout
def parse(r):
    lines=[s.split("\t") for s in must(r).decode().splitlines()]
    return {x[0]:x[1] for x in lines if len(x)==2},[(x[3],int(x[1]),x[2]) for x in lines if x[0]=="file"],{x[1]:int(x[2]) for x in lines if x[0]=="object"}
def ref_path(repo,name):return repo/".pebble/refs"/(hashlib.sha256(name.encode()).hexdigest()+".ref")
def ref_id(repo,name="heads/main"):
    raw=ref_path(repo,name).read_bytes();n=int.from_bytes(raw[:4],"big")
    assert raw[4:4+n].decode()==name;return raw[4+n:]
def tree_entries(repo,id):
    path=repo/".pebble/objects"/(f"0{id[0]}-{id[1:].hex()}.obj");wire=path.read_bytes()
    assert hashlib.sha256(wire).digest()==id[1:] and wire[:5]==b"PB2\0\4"
    data=wire[13:];n=int.from_bytes(data[:4],"big");i=4;entries=[]
    for _ in range(n):
        ln=int.from_bytes(data[i:i+4],"big");i+=4;name=data[i:i+ln].decode();i+=ln;mode=data[i];i+=1;entries.append((name,mode,tid(data[i:i+33])));i+=33
    assert i==len(data);return entries
def main():
    p=argparse.ArgumentParser();p.add_argument("--go-pebble",required=True,type=pathlib.Path);p.add_argument("--binary",default=ROOT/"pebble-stageplan",type=pathlib.Path);p.add_argument("--report",type=pathlib.Path);a=p.parse_args()
    binary=a.binary.resolve(strict=True);go=a.go_pebble.resolve(strict=True);results=[]
    with tempfile.TemporaryDirectory(prefix="pebble-stageplan-") as tmp:
        tmp=pathlib.Path(tmp);home=tmp/"home";home.mkdir();repo=tmp/"repo";repo.mkdir()
        env={**os.environ,"HOME":str(home),"XDG_CONFIG_HOME":str(home),"PEBBLE_AUTHOR":"Fixture","PEBBLE_EMAIL":"fixture@example.invalid"}
        index=repo/".pebble/index"
        def g(*args):return invoke(go,repo,*args,env=env)
        def b(*args):return invoke(binary,repo,args[0],repo,*args[1:])
        def record(name,passed,detail=""):results.append({"name":name,"pass":bool(passed),"detail":str(detail)})
        def inspect(name,wanted,current=None,entries=None):
            snap=snapshot(repo);r=b("inspect")
            try:
                info,got,_=parse(r);ok=info["state"]==wanted and (current is None or info["current"]==tid(current)) and (entries is None or got==entries) and snap==snapshot(repo)
                record(name,ok,info)
            except Exception as e:record(name,False,e)
        def compare_stage(name,files=(),deletes=()):
            args=[]
            for f in files:args+=["--file",f]
            for f in deletes:args+=["--delete",f]
            snap=snapshot(repo);r=b("plan",*args)
            try:
                info,entries,objects=parse(r);nochange=snap==snapshot(repo)
                must(g("add","--",*files,*deletes));actual=index.read_bytes();state=parse_index(actual)
                record(name,bytes.fromhex(info["wire"])==actual and entries==tree_entries(repo,state[2]) and nochange,{"tree":info["tree"],"entries":len(entries),"objects":len(objects)})
            except Exception as e:record(name,False,e)
        def reject(name,*args):
            snap=snapshot(repo);r=b(*args)
            record(name,r.returncode!=0 and not r.stdout and snapshot(repo)==snap,r.stderr.decode(errors="replace").strip())
        must(g("init"));inspect("unborn neutral/missing index","neutral",ZERO,[])
        (repo/"a").write_bytes(b"A\x00\n");(repo/"b").write_bytes(b"B\xff");(repo/"untracked").write_text("not selected")
        compare_stage("first add exact wire, untracked omitted",["a","b"])
        staged=parse_index(index.read_bytes());inspect("unborn staged state","staged",ZERO,tree_entries(repo,staged[2]))
        (repo/"a").write_bytes(b"changed");(repo/"new").write_text("new")
        compare_stage("select change/add, preserve unselected staged b",["new","a"])
        (repo/"b").unlink();compare_stage("selected tracked deletion",[],["b"])
        reject("untracked deletion denied","plan","--delete","never")
        reject("existing selected deletion denied","plan","--delete","a")
        reject("unsafe capture denied","plan","--file","../home")
        reject("duplicate operation denied","plan","--file","a","--delete","a")
        must(g("commit","-m","first"));first=ref_id(repo)
        inspect("committed neutral uses HEAD tree","neutral",first)
        (repo/"new").unlink();(repo/"new").mkdir();(repo/"new/child").write_bytes(b"child")
        compare_stage("replace prior file ancestor with selected child",["new/child"])
        (repo/"new/child").unlink();(repo/"new").rmdir();(repo/"new").write_text("file again")
        compare_stage("replace prior staged descendants with file",["new"])
        (repo/"script").write_text("#!/bin/sh\n");(repo/"script").chmod(0o711)
        compare_stage("executable mode",["script"])
        (repo/"link").symlink_to("a");(repo/".pebble/format").write_bytes(b"pebble-format 2\nrequires staging-v1\n");reject("filesystem capability gate","plan","--file","link")
        must(g("enable-filesystem"));compare_stage("filesystem enabled link",["link"])
        oldref=ref_path(repo,"heads/main").read_bytes();oldindex=parse_index(index.read_bytes())
        must(g("commit","-m","second"));second=ref_id(repo)
        prepared=index_bytes(*oldindex[:3],second)
        index.write_bytes(prepared)
        inspect("prepared commit consumed by exact HEAD","consumed",second,tree_entries(repo,oldindex[2]))
        # Revert only fixture's HEAD ref to simulate crash just before ref publication.
        newer_ref=ref_path(repo,"heads/main").read_bytes();ref_path(repo,"heads/main").write_bytes(oldref)
        inspect("prepared commit pending at exact Base","prepared",first,tree_entries(repo,oldindex[2]))
        pending=tmp/"pending";shutil.copytree(repo,pending,symlinks=True);(pending/"pending-new").write_text("new")
        before_pending=snapshot(pending);r=invoke(binary,pending,"plan",pending,"--file","pending-new");pi,pe,_=parse(r);unchanged=before_pending==snapshot(pending)
        must(invoke(go,pending,"add","pending-new",env=env));actual=(pending/".pebble/index").read_bytes()
        record("pending prepared index replacement resets Next exactly like Go add",unchanged and bytes.fromhex(pi["wire"])==actual and pe==tree_entries(pending,parse_index(actual)[2]))
        ref_path(repo,"heads/main").write_bytes(newer_ref)
        (repo/"fresh").write_text("third")
        compare_stage("consumed prepared index becomes neutral prior state then stages new bytes",["fresh"])
        real=index.read_bytes();state=parse_index(real)
        # Actual Go validator rejects stale/wrong prepared pointers; no mutation by Blood.
        index.write_bytes(index_bytes("heads/else",state[1],state[2]));reject("stale HEAD name","inspect")
        index.write_bytes(index_bytes(state[0],first,state[2]));reject("stale base commit","inspect")
        index.write_bytes(index_bytes(state[0],state[1],state[2],first));reject("invalid prepared commit parents/tree","inspect")
        index.write_bytes(index_bytes(state[0],state[1],bytes([4])+bytes(32)));reject("missing staged tree","inspect")
        index.write_bytes(index_bytes("tags/not-head",state[1],state[2]));reject("index branch namespace","inspect")
        index.write_bytes(index_bytes(state[0],b"\x00"+b"\x01"*32,state[2]));reject("nonzero zero-kind base","inspect")
        index.write_bytes(index_bytes(state[0],state[1],state[1]));reject("tree wrong kind","inspect")
        index.write_bytes(real[:-1]+bytes([real[-1]^1]));reject("checksum corruption","inspect")
        index.write_bytes(real+b"x");reject("extra trailing byte","inspect")
        index.write_bytes(b"pebble-index 1\nempty");reject("noncanonical neutral","inspect")
        index.write_bytes(b"x"*8193);reject("oversized index","inspect")
        index.unlink();reject("missing index with staging capability","inspect")
        index.symlink_to("../a");reject("index symlink","inspect");index.unlink()
        os.mkfifo(index);reject("index FIFO","inspect");index.unlink()
        index.write_bytes(real)
        marker=repo/".pebble/format";oldmarker=marker.read_bytes();marker.write_bytes(b"pebble-format 2\nrequires filesystem-v1\n");reject("unadvertised non-neutral index","inspect");marker.write_bytes(oldmarker)
        journal=repo/".pebble/worktree-journal";journal.mkdir();reject("pending worktree recovery","plan","--file","fresh");journal.rmdir()
        lock=repo/".pebble/worktree.lock";lock.write_text("legacy");reject("legacy worktree lock","inspect");lock.unlink()
        inspect("restored valid staged index","staged",second)
        must(g("fsck"))
    if a.report:a.report.write_text(json.dumps(results,indent=2)+"\n")
    for r in results:print("PASS" if r["pass"] else "FAIL",r["name"],r["detail"])
    print(f"{sum(r['pass'] for r in results)}/{len(results)} passed")
    return 0 if all(r["pass"] for r in results) else 1
if __name__=="__main__":raise SystemExit(main())
