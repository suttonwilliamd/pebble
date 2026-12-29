#!/usr/bin/env python3
"""Actual native capture vs original Go CLI and Go WG-02 reference."""
import argparse,base64,hashlib,json,os,pathlib,shutil,stat,subprocess,tempfile
from reference_decode import decode,render,idtext,Invalid
P=pathlib.Path
def sha(x):return hashlib.sha256(x).hexdigest()
def metadata(repo):
    m=repo/".pebble";out={}
    for p in sorted(m.rglob("*")):
        s=p.lstat();out[str(p.relative_to(m))]=(s.st_ino,s.st_mode,s.st_mtime_ns,s.st_ctime_ns,sha(p.read_bytes()) if stat.S_ISREG(s.st_mode) else None)
    return out
def compare_capture(n,g):
    req=lambda x,label: x or (_ for _ in ()).throw(AssertionError(label))
    req(n["Head"]==g["Head"] and idtext(n["Base"])==g["Base"] and idtext(n["HeadTree"])==g["HeadTree"] and idtext(n["IndexTree"])==g["IndexTree"],"typed root identity")
    req(n["HeadCommitWire"]==base64.b64decode(g["HeadCommitWire"] or ""),"commit wire")
    def stamp(n,g):
        req(all(n[k]==g[k] for k in ("Dev","Ino","Mode","Size","MTimeNS","CTimeNS")),"observed identity")
    for a,b in zip(n["Dirs"],(g["Root"],g["Meta"],g["Refs"])):stamp(a,b)
    req((n["Guard"] is not None)==g["GuardExists"],"guard presence")
    if n["Guard"]:stamp(n["Guard"],g["Guard"])
    for (path,s,data),p in zip(n["Pins"],g["Pins"]):
        req(path==p["Name"] and bool(s)==p["Exists"] and data==base64.b64decode(p["Bytes"] or ""),"raw metadata pin")
        if s:stamp(s,p["Stat"])
    def mode(x):return 3 if x["DirectoryLink"] else 2 if x["Symlink"] else 1 if x["Executable"] else 0
    for key in ("HeadEntries","IndexEntries"):
        aa,bb=n[key],g[key];req(len(aa)==len(bb),key+" count")
        for x,y in zip(aa,bb):
            req((x["Path"],x["Mode"],idtext(x["Manifest"]))==(y["Path"],mode(y),y["Manifest"]),key+" exact typed entry")
            if key=="IndexEntries":req(x["Size"]==y["Size"] and x["SHA"]==bytes(y["SHA"]),key+" hash and size")
    req(len(n["Working"])==len(g["Working"]),"working count")
    for x,y in zip(n["Working"],g["Working"]):
        ym=mode(y);req(x["Path"]==y["Path"] and (x["Mode"]==ym or x["Mode"]==2 and ym==3) and x["Size"]==y["Size"] and x["SHA"]==bytes(y["SHA"]),"working content and mode")
        stamp(x["Stat"],y["Stat"])
def main():
    p=argparse.ArgumentParser();p.add_argument("--binary",type=P,required=True);p.add_argument("--go",type=P,required=True);p.add_argument("--go-capture",type=P,required=True);p.add_argument("--report",type=P,required=True);p.add_argument("--packed-fixture",type=P,help="Optional verified compound synthetic fixture directory with repo + fixture.json");a=p.parse_args()
    b,go,gs=(v.resolve() for v in (a.binary,a.go,a.go_capture));out=[]
    with tempfile.TemporaryDirectory(prefix="native-historical-snapshot-")as temp:
        root=P(temp);repo=root/"repo";repo.mkdir();home=root/"home";home.mkdir()
        env={**os.environ,"HOME":str(home),"XDG_CONFIG_HOME":str(home),"PEBBLE_AUTHOR":"Snapshot Fixture","PEBBLE_EMAIL":"fixture@example.invalid"}
        def run(bin,*args,cwd=repo,ok=True,extra=None):
            x=subprocess.run([str(bin),*map(str,args)],cwd=cwd,env={**env,**(extra or {})},stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=60)
            if ok and x.returncode:raise AssertionError((args,x.returncode,x.stderr.decode()))
            if not ok and not x.returncode:raise AssertionError(("unexpected success",args,x.stdout[:512]))
            return x
        def g(*args,**kw):return run(go,*args,**kw)
        def capture(label,where=repo):
            before=metadata(where)
            raw=run(b,"capture-status",where,cwd=where).stdout;reqid=raw[-32:].hex();n=decode(raw,reqid)
            doc=json.loads(run(gs,"capture",where,cwd=where).stdout)
            assert metadata(where)==before,(label,"capture mutated metadata")
            compare_capture(n,doc["Capture"])
            gp=root/(str(len(out))+"-go.json");gp.write_text(json.dumps(doc,separators=(",",":")))
            for fl in ("","--staged","--unstaged"):
                expected=g("status",*([fl] if fl else []),cwd=where).stdout.decode()
                actual=render(n,fl)
                current=run(b,"status",where,*([fl] if fl else []),cwd=where).stdout.decode()
                historical=run(gs,"show",gp,doc["ID"],*([fl] if fl else []),cwd=root).stdout.decode().split("\n",1)[1]
                assert actual==current==expected==historical,(label,fl,actual,current,expected,historical)
            out.append({"case":label,"parity":True,"exact_pin_tree_working_comparison":True,"filters":3,"readonly_capture":True})
            return raw,n
        g("init")
        assert not (repo/".pebble/worktree.guard").exists()
        capture("unborn with absent guard")
        (repo/"a").write_bytes(b"A");capture("untracked")
        g("add",".");capture("staged addition")
        g("commit","-m","base");raw,base=capture("clean committed")
        old=(repo/"a").stat();(repo/"a").write_bytes(b"B");os.utime(repo/"a",ns=(old.st_atime_ns,old.st_mtime_ns))
        _,edit=capture("same-size same-mtime edit")
        assert "Working tree clean" in render(decode(raw,base["ID"])) and render(edit)!="Working tree clean"
        out.append({"case":"historical capture remains historical after live edit","pass":True})
        g("add","a");(repo/"a").write_bytes(b"C");capture("staged then modified")
        g("commit","-m","staged B");capture("postcommit still modified")
        g("restore","--source","HEAD","--","a");capture("restore clean")
        (repo/"a").unlink();g("add","a");(repo/"a").write_bytes(b"X");capture("staged delete then untracked recreation")
        g("commit","-m","staged delete");capture("untracked after delete commit")
        (repo/".gitignore").write_text("skip*\n");(repo/".pebbleignore").write_text("!skip_keep\n")
        (repo/"skip_drop").write_bytes(b"drop");(repo/"skip_keep").write_bytes(b"keep");capture("ignore precedence and untracked")
        g("add","a");g("commit","-m","new a");(repo/"a").chmod(0o755);capture("executable mode edit")
        (repo/"a").unlink();(repo/"a").symlink_to("skip_keep");capture("regular to literal symlink")
        raw,n=capture("known valid historical envelope")
        def invalid(name,raw,expected):
            try:decode(raw,expected)
            except Invalid:out.append({"case":name,"rejected":True});return
            raise AssertionError("accepted "+name)
        invalid("wrong caller-retained digest",raw,"0"*64)
        invalid("tampered body",raw[:17]+bytes([raw[17]^1])+raw[18:],n["ID"])
        invalid("truncated envelope",raw[:-1],n["ID"])
        invalid("trailing envelope",raw+b"X",n["ID"])
        body=b"BADMAGIC"+raw[8:-32];dig=hashlib.sha256(body).digest();invalid("bad version with rehash",body+dig,dig.hex())
        body=raw[:-32]+b"X";dig=hashlib.sha256(body).digest();invalid("trailing field with rehash",body+dig,dig.hex())
        body=raw[:-32].replace(n["HeadCommitWire"],b"X"*len(n["HeadCommitWire"]),1);dig=hashlib.sha256(body).digest();invalid("forged commit wire with rehash",body+dig,dig.hex())
        def reject(name,mutate,oracle=True):
            other=root/("reject-"+str(len(out)));shutil.copytree(repo,other,symlinks=True);mutate(other);before=metadata(other)
            err=run(b,"capture-status",other,cwd=other,ok=False);assert not err.stdout and metadata(other)==before
            if oracle:g("status",cwd=other,ok=False)
            out.append({"case":name,"capture_rejected":True,"ordinary_oracle_rejected":oracle,"readonly_capture":True})
        reject("case collision",lambda r:(r/"A").write_bytes(b"case"))
        reject("reserved path",lambda r:(r/"CON").write_bytes(b"nonportable"))
        reject("prefix alias",lambda r:((r/"Dir").mkdir(),(r/"dir").mkdir(),(r/"Dir/x").write_bytes(b"x"),(r/"dir/y").write_bytes(b"y")))
        reject("corrupt index",lambda r:(r/".pebble/index").write_bytes(b"broken"))
        reject("corrupt HEAD",lambda r:(r/".pebble/HEAD").write_bytes(b"garbage"))
        reject("corrupt marker",lambda r:(r/".pebble/format").write_bytes(b"garbage"))
        reject("corrupt current ref",lambda r:next((r/".pebble/refs").glob("*.ref")).write_bytes(b"corrupt"))
        reject("pending recovery",lambda r:(r/".pebble/worktree-journal").write_bytes(b"pending"))
        reject("legacy lock",lambda r:(r/".pebble/worktree.lock").write_bytes(b"legacy"))
        def symlink_guard(r):
            guard=r/".pebble/worktree.guard";guard.unlink();guard.symlink_to("../skip_keep")
        reject("symlink guard",symlink_guard,oracle=False)
        reject("corrupt commit object",lambda r:next((r/".pebble/objects").glob("05-*.obj")).write_bytes(b"corrupt"))
        import fcntl
        guard=repo/".pebble/worktree.guard"
        with guard.open("rb")as fd:
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            x=run(b,"capture-status",repo,ok=False);assert not x.stdout
        out.append({"case":"held guard","rejected":True})
        if a.packed_fixture:
            fixture=a.packed_fixture.resolve();doc=json.loads((fixture/"fixture.json").read_text())
            packed=root/"packed-native";shutil.copytree(fixture/"compound",packed,symlinks=True)
            assert list((packed/".pebble").glob("pack-*.pack"))
            capture("actual native packed closure clean",packed)
            # Fixture-only direct placement of exact ordinary prepared index.
            # Both native and original Go readers must accept exact known state.
            prepared=base64.b64decode(doc["prepared_index"])
            m=packed/".pebble";(m/"index").write_bytes(prepared)
            capture("actual packed consumed Next historical capture",packed)
            ref=next(k for k in doc["base"] if k.startswith("refs/") and doc["base"][k]!=doc["final"][k])
            (m/ref).write_bytes(base64.b64decode(doc["base"][ref]))
            capture("actual packed prepared Next historical capture",packed)
            corrupted=root/"packed-corrupt";shutil.copytree(packed,corrupted,symlinks=True)
            f=next((corrupted/".pebble").glob("pack-*.pack"));data=f.read_bytes();f.write_bytes(data[:-1]+bytes([data[-1]^1]))
            before=metadata(corrupted);err=run(b,"capture-status",corrupted,cwd=corrupted,ok=False)
            assert not err.stdout and metadata(corrupted)==before
            g("status",cwd=corrupted,ok=False)
            out.append({"case":"actual corrupt packed physical checks","capture_rejected":True,"ordinary_oracle_rejected":True,"readonly_capture":True})
    a.report.write_text(json.dumps({"pass":len(out),"cases":out,"native_actual_capture":True,"reference_decoder_only":True},indent=2)+"\n")
    print("PASS",len(out),"actual native cross-language snapshot cases")
if __name__=="__main__":main()
