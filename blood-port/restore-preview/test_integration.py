#!/usr/bin/env python3
"""Synthetic checkout/restore preview and external-only reconstruction."""
import argparse,pathlib,subprocess,tempfile,hashlib,os,stat,sys,shutil,struct
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent/"durability"))
from test_integration import run, envelope, link, leaf, identity, txt, FSSTFMT, synthetic_graph
def check(rc,code=0,desc=""):
    assert rc.returncode==code,(desc,rc.returncode,rc.stdout,rc.stderr)
def snap(root):
    result={}
    for p in root.rglob("*"):
        st=p.lstat()
        if stat.S_ISLNK(st.st_mode):val=os.readlink(os.fsencode(p))
        elif stat.S_ISREG(st.st_mode):val=p.read_bytes()
        else:val=None
        result[p.relative_to(root).as_posix()]=(st.st_mode,st.st_ino,st.st_mtime_ns,val)
    return result
def files(root):
    result={}
    for p in root.rglob("*"):
        rel=p.relative_to(root).as_posix()
        if rel==".pebble" or rel.startswith(".pebble/") or rel==".pebbleignore":continue
        st=p.lstat()
        if stat.S_ISLNK(st.st_mode):result[rel]=("link",os.readlink(os.fsencode(p)))
        elif stat.S_ISREG(st.st_mode):result[rel]=("file",bool(st.st_mode&0o111),p.read_bytes())
    return result
def rows(rc):
    return {x.split("\t")[1]:x.split("\t")[0] for x in rc.stdout.decode().splitlines() if "\t" in x}
def main():
    a=argparse.ArgumentParser();a.add_argument("--blood",type=pathlib.Path,required=True);a.add_argument("--go",type=pathlib.Path,required=True);a.add_argument("--pack",type=pathlib.Path,required=True)
    a=a.parse_args();blood=a.blood.resolve();go=a.go.resolve();pack=a.pack.resolve()
    count=0
    env={**os.environ,"PEBBLE_AUTHOR":"Synthetic","PEBBLE_EMAIL":"fixture@example.invalid"}
    with tempfile.TemporaryDirectory(prefix="pebble-restorepreview-") as t:
        base=pathlib.Path(t);repo=base/"repo";repo.mkdir();check(run(go,"init",cwd=repo))
        check(run(go,"enable-filesystem",cwd=repo))
        outside=base/"outside";outside.write_bytes(b"untouched")
        (repo/"changed").write_bytes(b"old\0\xff\n")
        (repo/"removed").write_bytes(b"old only")
        (repo/"keep").write_bytes(b"unchanged")
        (repo/"nested").mkdir();(repo/"nested"/"exec").write_bytes(b"#!/bin/sh\n")
        (repo/"nested"/"exec").chmod(0o755)
        (repo/"nested"/"empty").write_bytes(b"")
        os.symlink(os.fsencode(outside),os.fsencode(repo/"absolute-link"))
        os.symlink(b"../\xff-dangling",os.fsencode(repo/"raw-link"))
        check(run(go,"add",".",cwd=repo))
        check(subprocess.run([go,"commit","-m","old"],cwd=repo,env=env,capture_output=True))
        check(run(go,"branch","old",cwd=repo))
        old_files=files(repo)
        (repo/"changed").write_bytes(b"new\0\xff")
        (repo/"removed").unlink();(repo/"created").write_bytes(b"new only")
        (repo/"nested"/"exec").chmod(0o644)
        check(run(go,"add",".",cwd=repo))
        check(subprocess.run([go,"commit","-m","new"],cwd=repo,env=env,capture_output=True))
        current_files=files(repo)
        def call(r,*args,code=0):
            nonlocal count
            count+=1;before=snap(r)
            rc=run(blood,args[0],r,*args[1:],timeout=20)
            check(rc,code,args)
            assert snap(r)==before,("source mutated",args)
            assert outside.read_bytes()==b"untouched"
            return rc
        def copy(label):
            r=base/label;shutil.copytree(repo,r,symlinks=True);return r
        def output(label):r=base/label;r.mkdir();return r
        # Actual checkout path set, mode-only and unchanged exclusion.
        rc=call(repo,"checkout-plan","old")
        assert rows(rc)=={"changed":"replace","created":"delete","nested/exec":"replace","removed":"create"},rows(rc)
        old_checkout=copy("go-checkout")
        check(run(go,"checkout","old",cwd=old_checkout))
        assert files(old_checkout)==old_files
        out=output("external-old")
        rc=call(repo,"reconstruct","old",".",out)
        assert files(out)==old_files,(files(out),old_files)
        assert (out/"nested"/"exec").stat().st_mode&0o111
        assert os.readlink(os.fsencode(out/"raw-link"))==b"../\xff-dangling"
        assert (out/"outside").exists()==False
        out2=output("external-current")
        call(repo,"reconstruct","HEAD",".",out2);assert files(out2)==current_files
        out3=output("selection")
        call(repo,"reconstruct","old","nested",out3)
        assert files(out3)=={k:v for k,v in old_files.items() if k.startswith("nested/")}
        out4=output("single")
        call(repo,"reconstruct","old","absolute-link",out4)
        assert files(out4)=={"absolute-link":old_files["absolute-link"]}
        # Unrelated dirty file ignored by checkout; changed dirty file blocks.
        r=copy("dirty")
        (r/"keep").write_bytes(b"dirty unaffected")
        assert "keep" not in rows(call(r,"checkout-plan","old"))
        (r/"changed").write_bytes(b"dirty tracked")
        assert rows(call(r,"checkout-plan","old"))["changed"]=="blocked"
        assert rows(call(r,"restore-plan","old","changed"))=={"changed":"replace"}
        check(run(go,"restore","--source","old","--","changed",cwd=r))
        assert (r/"changed").read_bytes()==old_files["changed"][2] and (r/"keep").read_bytes()==b"dirty unaffected"
        # Tracked deleted changed file and target-only untracked different.
        r=copy("deleted");(r/"changed").unlink()
        assert rows(call(r,"checkout-plan","old"))["changed"]=="blocked"
        assert rows(call(r,"restore-plan","old","changed"))=={"changed":"create"}
        (r/"removed").write_bytes(b"foreign")
        assert rows(call(r,"restore-plan","old","removed"))=={"removed":"blocked"}
        (r/"removed").write_bytes(b"old only")
        assert rows(call(r,"restore-plan","old","removed"))=={"removed":"unchanged"}
        assert rows(call(r,"restore-plan","old","created"))=={"created":"delete"}
        # Selection includes current active staging entries (source absent).
        r=copy("staged");(r/"staged-only").write_bytes(b"selected")
        check(run(go,"add","staged-only",cwd=r))
        call(r,"checkout-plan","old",code=1)
        assert rows(call(r,"restore-plan","old","staged-only"))=={"staged-only":"delete"}
        # Directory, unsafe ancestor, alias, FIFO, and symlink as leaf.
        r=copy("blocked-directory");(r/"changed").unlink();(r/"changed").mkdir()
        assert rows(call(r,"restore-plan","old","changed"))=={"changed":"blocked"}
        r=copy("blocked-ancestor");shutil.rmtree(r/"nested");os.symlink(outside,r/"nested")
        assert rows(call(r,"restore-plan","old","nested/exec"))=={"nested/exec":"blocked"}
        r=copy("alias");(r/"changed").rename(r/"Changed")
        assert rows(call(r,"restore-plan","old","changed"))=={"changed":"blocked"}
        r=copy("fifo");(r/"changed").unlink();os.mkfifo(r/"changed")
        assert rows(call(r,"restore-plan","old","changed"))=={"changed":"blocked"}
        # Explicit external output refusal: existing content untouched, symlink
        # root, source descendant, source ancestor, another repo descendant.
        nonempty=output("not-empty");(nonempty/"sentinel").write_bytes(b"foreign")
        before=snap(nonempty);call(repo,"reconstruct","old",".",nonempty,code=1);assert snap(nonempty)==before
        alias=base/"output-alias";alias.symlink_to(nonempty)
        call(repo,"reconstruct","old",".",alias,code=1);assert snap(nonempty)==before
        inner=repo/"empty-dir";inner.mkdir()
        call(repo,"reconstruct","old",".",inner,code=1);assert list(inner.iterdir())==[]
        call(repo,"reconstruct","old",".",base,code=1)
        other=base/"other";other.mkdir();check(run(go,"init",cwd=other));child=other/"child";child.mkdir()
        call(repo,"reconstruct","old",".",child,code=1);assert list(child.iterdir())==[]
        for selection in ["../outside","/etc/passwd","nested/../changed",".git","AUX.txt","missing"]:
            out=output(f"bad-{count}")
            call(repo,"reconstruct","old",selection,out,code=1);assert not list(out.iterdir())
        # Source tree with valid logical codec but unsafe portable path.
        for label,path in [("reserved","AUX.txt"),("collision","unsafe.")]:
            r=base/label;r.mkdir();check(run(go,"init",cwd=r))
            (r/".pebble"/"format").write_bytes(FSSTFMT);(r/".pebble"/"index").write_bytes(b"pebble-index 1\nempty\n")
            ws=synthetic_graph();tree=envelope(4,struct.pack(">I",1)+txt(path)+b"\0"+link(ws[2]))
            commit=envelope(5,link(tree)+struct.pack(">I",0)+identity())
            for w in ws[:3]+[tree,commit]:(r/".pebble"/"objects"/leaf(w)).write_bytes(w)
            name="heads/main";(r/".pebble"/"refs"/(hashlib.sha256(name.encode()).hexdigest()+".ref")).write_bytes(txt(name)+link(commit))
            out=output(f"unsafe-{count}");call(r,"reconstruct","HEAD",".",out,code=1);assert not list(out.iterdir())
        # Literal directory-link mode 3 is a real Go tree flag; on POSIX the
        # reconstructed object is a raw symlink, never a followed directory.
        r=base/"directory-link-fixture";r.mkdir();check(run(go,"init",cwd=r))
        (r/".pebble"/"format").write_bytes(FSSTFMT);(r/".pebble"/"index").write_bytes(b"pebble-index 1\nempty\n")
        target=b"../directory\xff"
        chunk=envelope(1,target)
        page=envelope(2,struct.pack(">I",1)+link(chunk)+struct.pack(">Q",len(target)))
        manifest=envelope(3,struct.pack(">Q",len(target))+hashlib.sha256(target).digest()+struct.pack(">I",1)+link(page)+struct.pack(">Q",len(target)))
        tree=envelope(4,struct.pack(">I",1)+txt("dirlink")+b"\x03"+link(manifest))
        commit=envelope(5,link(tree)+struct.pack(">I",0)+identity())
        for w in [chunk,page,manifest,tree,commit]:(r/".pebble"/"objects"/leaf(w)).write_bytes(w)
        name="heads/main";(r/".pebble"/"refs"/(hashlib.sha256(name.encode()).hexdigest()+".ref")).write_bytes(txt(name)+link(commit))
        check(run(go,"fsck",cwd=r))
        out=output("directory-link-output")
        call(r,"reconstruct","HEAD",".",out)
        assert os.readlink(os.fsencode(out/"dirlink"))==target
        # Independently pack the actual Go fixture's complete loose graph;
        # these are disposable copies only, never delete original sources.
        r=copy("raw-packed");objects=r/".pebble"/"objects"
        records=sorted((link(p.read_bytes()),p.read_bytes()) for p in objects.iterdir())
        packed_input=base/"raw-pack-batch"
        packed_input.write_bytes(b"PBBATCH\0"+struct.pack(">I",len(records))+b"".join(k+struct.pack(">Q",len(w))+w for k,w in records))
        for p in objects.iterdir():p.unlink()
        check(run(pack,"pack",r,packed_input));check(run(go,"fsck",cwd=r))
        assert rows(call(r,"checkout-plan","old"))=={"changed":"replace","created":"delete","nested/exec":"replace","removed":"create"}
        out=output("packed-output");call(r,"reconstruct","old",".",out);assert files(out)==old_files
        # Corrupt source chunk cannot produce even the first output file.
        r=copy("corrupt")
        chunks=sorted((r/".pebble"/"objects").glob("01-*.obj"))
        # Locate old changed file's single exact chunk.
        for p in chunks:
            if p.read_bytes()[13:]==old_files["changed"][2]:p.write_bytes(b"corrupt");break
        else:raise AssertionError("expected loose chunk")
        out=output("corrupt-output");call(r,"reconstruct","old",".",out,code=1);assert not list(out.iterdir())
    print(f"PASS: {count} read-only preview/reconstruction calls; Go exact bytes/modes/raw links and fail-closed unsafe paths")
if __name__=="__main__":main()
