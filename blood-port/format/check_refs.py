#!/usr/bin/env python3
"""Verified refs/HEAD/revision/history parity on disposable real Go CLI repos."""
import argparse,hashlib,json,os,pathlib,re,shutil,subprocess,tempfile
from check_graphs import ROOT,KINDS,address,init,put,snapshot,invoke

SHA=lambda b:hashlib.sha256(b).hexdigest()
COMMIT_LINE=re.compile(rb"^commit (pv2:commit:sha256:[0-9a-f]{64})$",re.M)

def reference_file(repo,name):
    return repo/".pebble"/"refs"/(SHA(name.encode())+".ref")

def parse_ref_bytes(repo):
    refs={}
    for p in (repo/".pebble"/"refs").glob("*.ref"):
        data=p.read_bytes();length=int.from_bytes(data[:4],"big");name=data[4:4+length].decode("ascii");link=data[4+length:]
        assert len(link)==33 and p.name==SHA(name.encode())+".ref"
        refs[name]=f"pv2:{KINDS[link[0]]}:sha256:{link[1:].hex()}"
    return refs

def write_ref(repo,name,id):
    _,kind,_,digest=id.split(":");k=next(k for k,v in KINDS.items() if v==kind)
    b=name.encode();reference_file(repo,name).write_bytes(len(b).to_bytes(4,"big")+b+bytes([k])+bytes.fromhex(digest))

def command(binary,cwd,*args,env=None,input=None):
    return subprocess.run([str(binary),*map(str,args)],cwd=cwd,env=env,input=input,capture_output=True,timeout=45)

def must(run):
    if run.returncode:raise AssertionError((run.args,run.returncode,run.stdout,run.stderr))
    return run.stdout

def main():
    p=argparse.ArgumentParser()
    p.add_argument("binary",nargs="?",type=pathlib.Path,default=ROOT/"pv2-codec")
    p.add_argument("--go-pebble",type=pathlib.Path,required=True,help="Pinned unmodified Go CLI executable")
    p.add_argument("--go-pack-fixture",type=pathlib.Path,default=ROOT/"go-pack-fixture")
    p.add_argument("--report",type=pathlib.Path)
    a=p.parse_args();binary=a.binary.resolve(strict=True);go=a.go_pebble.resolve(strict=True);packer=a.go_pack_fixture.resolve(strict=True);git=shutil.which("git")
    assert git,"Stock git required for imported merge fixture"
    goldens={v["name"]:v for v in json.loads((ROOT/"testdata/v2.json").read_bytes())["vectors"]}
    results=[]
    with tempfile.TemporaryDirectory(prefix="pv2-refs-") as tmp:
        tmp=pathlib.Path(tmp);home=tmp/"home";home.mkdir()
        env={**os.environ,"HOME":str(home),"XDG_CONFIG_HOME":str(home),"GIT_CONFIG_NOSYSTEM":"1","GIT_AUTHOR_NAME":"Fixture","GIT_AUTHOR_EMAIL":"fixture@example.invalid","GIT_COMMITTER_NAME":"Fixture","GIT_COMMITTER_EMAIL":"fixture@example.invalid","PEBBLE_AUTHOR":"Fixture","PEBBLE_EMAIL":"fixture@example.invalid"}
        def g(cwd,*args):return must(command(git,cwd,*args,env=env))
        def peb(cwd,*args):return command(go,cwd,*args,env=env)
        def record(name,passed,run=None):
            results.append({"name":name,"pass":bool(passed),"returncode":None if run is None else run.returncode,"stderr":"" if run is None else run.stderr.decode(errors="replace")[:160]})
        def blood(repo,*args):return invoke(binary,args[0],repo,*args[1:])
        def exactly(name,repo,expected,*args):
            before=snapshot(repo);run=blood(repo,*args)
            record(name,run.returncode==0 and not run.stderr and run.stdout==expected and before==snapshot(repo),run)
        def rejected(name,repo,*args,rule=None):
            before=snapshot(repo);run=blood(repo,*args)
            record(name,run.returncode!=0 and not run.stdout and (rule is None or run.stderr.strip()==rule.encode()) and before==snapshot(repo),run)
        def compare_log(repo,rev,name=None):
            before=snapshot(repo)
            go_run=peb(repo,"log",*([rev] if rev is not None else []))
            run=blood(repo,"history",*([rev] if rev is not None else []))
            expected=COMMIT_LINE.findall(go_run.stdout)
            wanted=b"".join(x+b"\n" for x in expected)
            good=(go_run.returncode==0 and run.returncode==0 and run.stdout==wanted and not run.stderr) or (go_run.returncode!=0 and run.returncode!=0 and not run.stdout)
            record(name or f"Go log parity {rev}",good and before==snapshot(repo),run)
            return expected
        def compare_resolve(repo,rev):
            go_run=peb(repo,"log",rev);expected=COMMIT_LINE.findall(go_run.stdout)
            before=snapshot(repo);run=blood(repo,"resolve",rev)
            good=(go_run.returncode==0 and expected and run.returncode==0 and run.stdout==expected[0]+b"\n" and not run.stderr) or (go_run.returncode!=0 and run.returncode!=0 and not run.stdout)
            record("Go resolve parity "+rev,good and before==snapshot(repo),run)
        empty=tmp/"empty";empty.mkdir();must(peb(empty,"init"))
        exactly("Go unborn symbolic HEAD",empty,b"heads/main\tunborn\n","head")
        exactly("Go unborn ref catalog",empty,b"","list-refs")
        compare_log(empty,None,"Go unborn default history empty")
        compare_log(empty,"HEAD")
        # Direct Go CLI staged commits create authentic PB12 metadata/ref bytes.
        native=tmp/"native";native.mkdir();must(peb(native,"init"))
        (native/"native.txt").write_text("one\n");must(peb(native,"add","native.txt"));must(peb(native,"commit","-m","native one"));must(peb(native,"branch","side"))
        (native/"native.txt").write_text("two\n");must(peb(native,"add","native.txt"));must(peb(native,"commit","-m","native two"))
        refs=parse_ref_bytes(native)
        exactly("Go CLI native exact ref bytes",native,b"".join(f"{n}\t{i}\n".encode() for n,i in sorted(refs.items())),"list-refs")
        exactly("Go CLI native HEAD binding",native,f"heads/main\t{refs['heads/main']}\n".encode(),"head")
        for rev in ("HEAD","HEAD~1","side","heads/main"):compare_log(native,rev)
        # Real Git packed + loose source with a merge, supported unsigned data,
        # multiple branches/tags and ambiguous short ref names. Actual Go
        # native importer creates Pebble objects/refs; Blood only reads result.
        src=tmp/"git-source";src.mkdir();g(src,"init","-q","-b","main")
        def commit(msg,i):
            env["GIT_AUTHOR_DATE"]=f"{1767020000+i} +0130"
            env["GIT_COMMITTER_DATE"]=env["GIT_AUTHOR_DATE"]
            g(src,"add","-A");g(src,"commit","-q","-m",msg)
        (src/"main.txt").write_text("base\n");(src/"bin").mkdir();(src/"bin"/"data.bin").write_bytes(bytes(range(256))*64)
        (src/"ünïcode.txt").write_text("utf8\n")
        (src/"run.sh").write_text("#!/bin/sh\necho fixture\n");(src/"run.sh").chmod(0o755)
        (src/"link-to-main").symlink_to("main.txt")
        commit("base",1);g(src,"tag","v1")
        g(src,"checkout","-q","-b","feature")
        (src/"bin"/"data.bin").write_bytes(bytes(range(255,-1,-1))*64);commit("feature",2);g(src,"tag","feature")
        g(src,"checkout","-q","main");(src/"main.txt").write_text("main change\n");commit("main",3)
        env["GIT_AUTHOR_DATE"]="1767020004 +0130";env["GIT_COMMITTER_DATE"]=env["GIT_AUTHOR_DATE"]
        g(src,"merge","-q","--no-ff","-m","merge feature","feature");g(src,"tag","release")
        g(src,"tag","-a","-m","annotation Go importer deliberately drops","annotated");g(src,"gc","-q")
        (src/"after-gc.txt").write_text("loose source after pack\n");commit("post pack",5)
        imported=tmp/"imported"
        summary=must(peb(tmp,"git","import",src,imported))
        assert b"5 commits" in summary and b"2 branches" in summary
        must(peb(imported,"fsck"))
        refs=parse_ref_bytes(imported);head=(imported/".pebble"/"HEAD").read_bytes()
        assert head==b"ref: heads/main\n"
        expected=b"".join(f"{n}\t{i}\n".encode() for n,i in sorted(refs.items()))
        exactly("Go import exact verified catalog",imported,expected,"list-refs")
        exactly("Go import exact verified HEAD",imported,f"heads/main\t{refs['heads/main']}\n".encode(),"head")
        for name,id in refs.items():exactly("Go imported exact ref "+name,imported,id.encode()+b"\n","get-ref",name)
        good=("HEAD","heads/main","tags/v1","v1","heads/feature","tags/feature","release","annotated","HEAD~1","HEAD~1^2","HEAD~1^1","HEAD~1^2~1","HEAD~01","HEAD~0","HEAD^0","HEAD~1^^",refs["heads/main"])
        bad=("feature","HEAD^2","HEAD^99","HEAD~100001","HEAD^4294967296","HEAD^x","^1","abcd","heads/missing","release^99","HEAD..main","HEAD@{1}")
        for rev in good+bad:compare_resolve(imported,rev);compare_log(imported,rev)
        hist=compare_log(imported,None,"Go imported full ordered history")
        record("merge history contains 5 unique commits once",len(hist)==5 and len(set(hist))==5)
        # Test identical committed history while all loose envelopes have moved
        # to a synthetic valid physical pack (no writer exercised).
        packed=tmp/"packed";shutil.copytree(imported,packed,symlinks=True)
        subprocess.run([str(packer),str(packed)],check=True,capture_output=True)
        for f in (packed/".pebble"/"objects").glob("*.obj"):f.unlink()
        exactly("packed ref catalog",packed,expected,"list-refs");compare_log(packed,None,"Go packed full ordered history")
        compare_resolve(packed,"HEAD~1^2")
        def copied(label):
            repo=tmp/label;shutil.copytree(imported,repo,symlinks=True);return repo
        main_id=refs["heads/main"]
        chunk_path=next((imported/".pebble"/"objects").glob("01-*.obj"));chunk_id=address(chunk_path.read_bytes())
        # Ref catalog strict bytes/path, collisions, unsafe filesystem leaves.
        for mode in ("wrong-filename","truncated","trailing","oversize","uppercase","wrong-target","case-collision","prefix-collision","symlink","fifo","non-utf8","linked-temp","missing-object"):
            r=copied("bad-ref-"+mode);f=reference_file(r,"heads/main")
            if mode=="wrong-filename":f.rename(f.parent/("0"*64+".ref"))
            elif mode=="truncated":f.write_bytes(f.read_bytes()[:-1])
            elif mode=="trailing":f.write_bytes(f.read_bytes()+b"\0")
            elif mode=="oversize":f.write_bytes(bytes(4134))
            elif mode=="uppercase":f.rename(f.parent/f.name.upper())
            elif mode=="wrong-target":write_ref(r,"heads/main",chunk_id)
            elif mode=="case-collision":write_ref(r,"heads/MAIN",main_id)
            elif mode=="prefix-collision":write_ref(r,"heads/main/child",main_id)
            elif mode in ("symlink","linked-temp"):
                outside=tmp/("outside-"+mode);outside.write_bytes(f.read_bytes())
                if mode=="symlink":f.unlink();f.symlink_to(outside)
                else:(f.parent/".pebble-tmp-link").symlink_to(outside)
            elif mode=="fifo":f.unlink();os.mkfifo(f)
            elif mode=="non-utf8":
                fd=os.open(os.fsencode(f.parent)+b"/ref-\xff",os.O_CREAT|os.O_WRONLY,0o600);os.close(fd)
            elif mode=="missing-object":
                digest=main_id.split(":")[-1];(r/".pebble"/"objects"/("05-"+digest+".obj")).unlink()
            rejected("reject ref catalog "+mode,r,"list-refs")
        r=copied("unrelated-bad-ref");bad=reference_file(r,"tags/v1");bad.write_bytes(bad.read_bytes()[:-1])
        exactly("exact GetRef ignores unrelated corrupt catalog as Go",r,main_id.encode()+b"\n","get-ref","heads/main")
        rejected("exact revision selection validates catalog as Go",r,"resolve","heads/main")
        r=copied("linked-ref-directory");directory=r/".pebble"/"refs";outside=tmp/"outside-refs";directory.rename(outside);directory.symlink_to(outside,target_is_directory=True)
        rejected("reject linked ref directory",r,"list-refs")
        r=copied("regular-temp");(r/".pebble"/"refs"/".pebble-tmp-test").write_bytes(b"partial")
        exactly("ignore ordinary staged temporary ref",r,expected,"list-refs")
        for mode,value in (("detached",b"pv2:commit:sha256:"),("tag-head",b"ref: tags/v1\n"),("no-lf",b"ref: heads/main"),("extra-lf",b"ref: heads/main\n\n"),("bad-path",b"ref: heads/../bad\n"),("missing-target",b"ref: heads/absent\n"),("crlf",b"ref: heads/main\r\n")):
            r=copied("bad-head-"+mode);(r/".pebble"/"HEAD").write_bytes(value)
            rejected("reject HEAD "+mode,r,"head")
        r=copied("missing-head-file");(r/".pebble"/"HEAD").unlink();rejected("missing symbolic HEAD file",r,"head",rule="missing-head")
        r=copied("missing-main");reference_file(r,"heads/main").unlink();rejected("nonempty catalog is not unborn",r,"head",rule="missing-head-target")
        r=copied("head-symlink");path=r/".pebble"/"HEAD";outside=tmp/"outside-head";path.rename(outside);path.symlink_to(outside)
        rejected("reject linked HEAD",r,"head")
        # Pinned native annotated-tag objects are not flattened or implicitly
        # peeled (the Go Git import above intentionally imports plain tags).
        r=tmp/"native-tag";init(r);(r/".pebble"/"HEAD").write_bytes(b"ref: heads/main\n")
        seen=set()
        def add(n):
            if n in seen:return
            seen.add(n);v=goldens[n];put(r,bytes.fromhex(v["wire_hex"]))
            for d in v.get("dependencies",[]):add(d)
        add("tag-annotated");add("chunk-a")
        tag=goldens["tag-annotated"];w=bytes.fromhex(tag["wire_hex"]);n=int.from_bytes(w[13:17],"big");name=w[17:17+n].decode();tref="tags/"+name
        write_ref(r,tref,tag["id"])
        exactly("native annotated binding",r,tag["id"].encode()+b"\n","get-ref",tref)
        rejected("native annotated revision not implicitly peeled",r,"resolve",tref,rule="not-commit-revision")
        write_ref(r,"tags/raw",goldens["chunk-a"]["id"])
        exactly("native noncommit lightweight tag",r,goldens["chunk-a"]["id"].encode()+b"\n","get-ref","tags/raw")
        rejected("noncommit tag not revision",r,"resolve","tags/raw",rule="not-commit-revision")
        write_ref(r,"tags/wrong-name",tag["id"])
        rejected("annotated tag name binding mismatch",r,"list-refs",rule="tag-name")
        rejected("annotated name mismatch exact lookup",r,"get-ref","tags/wrong-name",rule="tag-name")
    result={"go_cli":str(go),"pass":sum(v["pass"] for v in results),"tested":len(results),"cases":results}
    print(json.dumps({k:v for k,v in result.items() if k!="cases"},indent=2))
    for v in results:
        if not v["pass"]:print("FAILED",v)
    if a.report:a.report.write_text(json.dumps(result,indent=2)+"\n")
    return int(result["pass"]!=result["tested"])
if __name__=="__main__":raise SystemExit(main())
