#!/usr/bin/env python3
"""Actual original Go v2 CLI status oracle in disposable repositories only."""
import argparse,hashlib,json,os,pathlib,shutil,stat,subprocess,tempfile
P=pathlib.Path
def sha(x):return hashlib.sha256(x).hexdigest()
def metadata(repo):
    m=repo/".pebble";out={}
    for p in sorted(m.rglob("*")):
        st=p.lstat()
        out[str(p.relative_to(m))]=(st.st_ino,st.st_mode,st.st_mtime_ns,st.st_ctime_ns,sha(p.read_bytes()) if stat.S_ISREG(st.st_mode) else None)
    return out
def main():
    p=argparse.ArgumentParser();p.add_argument("--binary",type=P,required=True);p.add_argument("--go",type=P,required=True);p.add_argument("--report",type=P,required=True);a=p.parse_args()
    tool,go=a.binary.resolve(),a.go.resolve();results=[]
    with tempfile.TemporaryDirectory(prefix="status-snapshot-test-")as temp:
        root=P(temp);repo=root/"repo";repo.mkdir();home=root/"home";home.mkdir()
        env={**os.environ,"HOME":str(home),"XDG_CONFIG_HOME":str(home),"PEBBLE_AUTHOR":"Snapshot Fixture","PEBBLE_EMAIL":"fixture@example.invalid"}
        def run(bin,*args,cwd=repo,ok=True):
            x=subprocess.run([str(bin),*map(str,args)],cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=60)
            if ok and x.returncode:raise AssertionError((args,x.returncode,x.stderr.decode()))
            if not ok and not x.returncode:raise AssertionError(("unexpected success",args,x.stdout[:512]))
            return x
        def g(*args,**kw):return run(go,*args,**kw)
        def capture(label,where=repo):
            before=metadata(where)
            cap=run(tool,"capture",where,cwd=where).stdout
            assert metadata(where)==before,(label,"capture mutated metadata")
            doc=json.loads(cap);path=root/(str(len(results))+"-snapshot.json");path.write_bytes(cap)
            assert doc["Capture"]["Freshness"]=="historical-observation-not-current"
            for fl in ("","--staged","--unstaged"):
                z=run(tool,"show",path,doc["ID"],*([fl] if fl else []),cwd=root).stdout.decode()
                first,tail=z.split("\n",1)
                assert first.startswith("Historical snapshot ") and "not current" in first
                oracle=g("status",*([fl] if fl else []),cwd=where).stdout.decode()
                assert tail==oracle,(label,fl,tail,oracle)
            results.append({"case":label,"parity":True,"filters":3,"readonly_capture":True})
            return path,doc
        g("init")
        assert not (repo/".pebble/worktree.guard").exists()
        capture("unborn clean absent guard")
        (repo/"a").write_bytes(b"A");capture("untracked")
        g("add",".");capture("staged addition")
        g("commit","-m","base");path,initial=capture("clean committed")
        old=(repo/"a").stat();(repo/"a").write_bytes(b"B");os.utime(repo/"a",ns=(old.st_atime_ns,old.st_mtime_ns))
        path2,edit=capture("same-size same-mtime edit")
        shown=run(tool,"show",path,initial["ID"],cwd=root).stdout.decode()
        assert "not current" in shown and "Working tree clean" in shown
        assert edit["ID"]!=initial["ID"]
        results.append({"case":"stale historical query explicitly labeled; fresh capture differs","pass":True})
        g("add","a");(repo/"a").write_bytes(b"C");capture("staged then modified")
        g("commit","-m","staged B");capture("postcommit still modified")
        g("restore","--source","HEAD","--","a");capture("restore clean")
        (repo/"a").unlink();g("add","a");(repo/"a").write_bytes(b"X");capture("staged delete then untracked recreation")
        g("commit","-m","staged delete");capture("untracked after delete commit")
        (repo/".gitignore").write_text("skip*\n");(repo/".pebbleignore").write_text("!skip_keep\n")
        (repo/"skip_drop").write_bytes(b"drop");(repo/"skip_keep").write_bytes(b"keep")
        capture("ignore precedence and untracked")
        g("add","a");g("commit","-m","new a");(repo/"a").chmod(0o755);capture("executable mode edit")
        (repo/"a").unlink();(repo/"a").symlink_to("skip_keep");capture("regular to literal symlink")
        # Malformed historical envelopes, expected ID mismatch and stale live label.
        path,doc=capture("known valid historical envelope")
        for name,change in [
            ("payload tamper",lambda v:v["Capture"].__setitem__("Head","heads/forged")),
            ("forged current claim",lambda v:v["Capture"].__setitem__("Freshness","current")),
            ("unknown field",lambda v:v.__setitem__("Unexpected",1)),
        ]:
            d=json.loads(path.read_bytes());change(d);bad=root/"bad.json";bad.write_text(json.dumps(d,separators=(",",":")))
            run(tool,"show",bad,doc["ID"],cwd=root,ok=False);results.append({"case":name,"rejected":True})
        run(tool,"show",path,"0"*64,cwd=root,ok=False);results.append({"case":"wrong independent ID","rejected":True})
        bad=root/"bad.json";bad.write_bytes(path.read_bytes().rstrip()+b"{}");run(tool,"show",bad,doc["ID"],cwd=root,ok=False);results.append({"case":"trailing envelope","rejected":True})
        # Rehash fabricated structural-invalid data to distinguish semantic
        # rejection from mere expected-ID mismatch (not authentication proof).
        for name,modify in [("unsafe path",lambda v:v["Capture"]["Working"][0].__setitem__("Path","../outside")),
                            ("forged freshness even with rehash",lambda v:v["Capture"].__setitem__("Freshness","current")),
                            ("forged staged tree id",lambda v:v["Capture"].__setitem__("IndexTree","pv2:tree:sha256:"+"0"*64)),
                            ("changed head entry manifest",lambda v:v["Capture"]["HeadEntries"][0].__setitem__("Manifest","pv2:manifest:sha256:"+"0"*64)),
                            ("forged commit wire",lambda v:v["Capture"].__setitem__("HeadCommitWire","AAAA"))]:
            v=json.loads(path.read_bytes());modify(v);v["ID"]=sha(json.dumps(v["Capture"],separators=(",",":")).encode());bad.write_text(json.dumps(v,separators=(",",":")))
            run(tool,"show",bad,v["ID"],cwd=root,ok=False);results.append({"case":name,"rejected":True})
        def reject(name,mutate,oracle=True):
            other=root/("reject-"+str(len(results)));shutil.copytree(repo,other,symlinks=True);mutate(other);before=metadata(other)
            run(tool,"capture",other,cwd=other,ok=False);assert metadata(other)==before
            if oracle:g("status",cwd=other,ok=False)
            results.append({"case":name,"capture_rejected":True,"ordinary_oracle_rejected":oracle,"readonly_capture":True})
        reject("case collision",lambda r:(r/"A").write_bytes(b"case"))
        reject("unsafe reserved path",lambda r:(r/"CON").write_bytes(b"nonportable"))
        reject("prefix normalization collision",lambda r:((r/"Dir").mkdir(),(r/"dir").mkdir(),(r/"Dir/x").write_bytes(b"x"),(r/"dir/y").write_bytes(b"y")))
        reject("corrupt index",lambda r:(r/".pebble/index").write_bytes(b"broken"))
        reject("corrupt HEAD",lambda r:(r/".pebble/HEAD").write_bytes(b"garbage"))
        reject("corrupt format",lambda r:(r/".pebble/format").write_bytes(b"garbage"))
        reject("corrupt current ref",lambda r:next((r/".pebble/refs").glob("*.ref")).write_bytes(b"corrupt"))
        reject("pending recovery journal",lambda r:(r/".pebble/worktree-journal").write_bytes(b"pending"))
        reject("legacy worktree lock",lambda r:(r/".pebble/worktree.lock").write_bytes(b"legacy"))
        def symlink_guard(r):
            guard=r/".pebble/worktree.guard";guard.unlink();guard.symlink_to("../skip_keep")
        reject("symlink guard",symlink_guard,oracle=False)
        def remove_object(r):
            obj=next((r/".pebble/objects").glob("05-*.obj"));obj.write_bytes(b"corrupt")
        reject("corrupt commit object",remove_object)
    a.report.write_text(json.dumps({"pass":len(results),"cases":results,"actual_original_go_oracle":True},indent=2)+"\n")
    print("PASS",len(results),"actual fixture/parity/rejection cases")
if __name__=="__main__":main()
