#!/usr/bin/env python3
"""Actual public native bounded multi-file checkout, exact Go v5 interop and safe interruption."""
import argparse,hashlib,json,os,pathlib,select,shutil,subprocess,sys,tempfile
ROOT=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/"public-cli"))
from test_integration import run,must,META
P=pathlib.Path
OLD={"a.bin":(b"\x00\xff old a\n",0o755),"b":(b"",0o644),"c":(b"old c\n",0o644)}
NEW={"a.bin":(b"new a\x00",0o644),"b":(b"new b\xff",0o755),"c":(b"",0o755)}
LEAVES=sorted(OLD)
DIRTY=b"unrelated later tracked";UNTRACKED=b"untracked precious";FOREIGN=b"foreign file after interruption"
NEUTRAL=b"pebble-index 1\nempty\n"
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--go",type=P,required=True);ap.add_argument("--go-multifile-helper",type=P,required=True);ap.add_argument("--report",type=P);a=ap.parse_args()
    go=a.go.resolve(strict=True);helper=a.go_multifile_helper.resolve(strict=True);results=[]
    with tempfile.TemporaryDirectory(prefix="pebble-multifile-checkout-") as td:
        t=P(td);bundle=t/"bundle";must(run("/bin/sh",t,ROOT.parent/"public-cli/install-bundle.sh",bundle));bin=bundle/"pebble-blood"
        home=t/"home";home.mkdir();env={**os.environ,"HOME":str(home),"XDG_CONFIG_HOME":str(home),"PEBBLE_AUTHOR":"Old Go","PEBBLE_EMAIL":"go@example.invalid"}
        def p(repo,cmd,*args):return run(bin,repo,cmd,*([] if cmd=="init" else [repo]),*args,env=env)
        def g(repo,*args):return run(go,repo,*args,env=env)
        def req(name,ok,detail=""):
            results.append({"name":name,"pass":bool(ok),"detail":"" if ok else str(detail)})
            if not ok:raise AssertionError((name,detail))
        def meta(r):return r/".pebble"
        def journal(r):return meta(r)/"worktree-journal"
        def head(r):return (meta(r)/"HEAD").read_bytes()
        def index(r):return (meta(r)/"index").read_bytes()
        def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
        def imm(r):
            return {str(f.relative_to(meta(r))):(f.stat().st_ino,digest(f)) for f in meta(r).rglob("*") if f.is_file() and (f.parent.name in ("objects","refs") or f.name.startswith("pack-") or f.name=="format")}
        def work(r):
            return {str(f.relative_to(r)):(f.lstat().st_ino,f.lstat().st_mode,os.readlink(f) if f.is_symlink() else f.read_bytes())
                    for f in r.rglob("*") if ".pebble" not in f.relative_to(r).parts and (f.is_file() or f.is_symlink())}
        def same_other(r,before,leaves=LEAVES):
            return {k:v for k,v in work(r).items() if k not in leaves}=={k:v for k,v in before.items() if k not in leaves}
        def unchanged(r,before,objects,h,idx):
            return work(r)==before and imm(r)==objects and head(r)==h and index(r)==idx and not journal(r).exists()
        def stage(r,label,paths):
            d=t/("add-"+label);d.mkdir();must(p(r,"add",d,*[x for name in paths for x in ("--file",name)]))
        def commit(r,label):
            d=t/("commit-"+label);d.mkdir();m=META[:];m[-1]=label;must(p(r,"commit",d,*m))
            return must(p(r,"resolve","HEAD")).strip().decode()
        def put(r,files):
            for name,(data,mode) in files.items():
                f=r/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(data);f.chmod(mode)
        def make(label,old,new):
            r=t/label;r.mkdir();must(p(r,"init"));put(r,old)
            (r/"keep").write_bytes(b"clean unrelated");(r/"sub").mkdir();(r/"sub/leaf").write_bytes(b"nested old")
            stage(r,label+"-base",sorted(old)+["keep","sub/leaf"]);oldid=commit(r,label+"-old")
            must(p(r,"ref","heads/old","-",oldid))
            put(r,new);stage(r,label+"-tip",sorted(new));tip=commit(r,label+"-new");must(p(r,"ref","heads/same","-",tip))
            (r/"keep").write_bytes(DIRTY);(r/"untracked").write_bytes(UNTRACKED)
            return r
        template=make("native-multi",OLD,NEW)
        req("native raw-packed three changed leaves and verified history",not list((meta(template)/"objects").iterdir()) and g(template,"fsck").returncode==0 and index(template)==NEUTRAL)
        def fresh(label,source=template):
            r=t/label;shutil.copytree(source,r,symlinks=True);return r
        def file_eq(path,expected):
            data,mode=expected
            return path.is_file() and not path.is_symlink() and path.read_bytes()==data and (path.stat().st_mode&0o777)==mode
        def good(r,before,objects,old=OLD):
            return all(file_eq(r/f,w) for f,w in old.items()) and same_other(r,before,old) and head(r)==b"ref: heads/old\n" and index(r)==NEUTRAL and imm(r)==objects and not journal(r).exists() and g(r,"fsck").returncode==0
        def active(r,old=OLD,new=NEW):
            """Verify exact Go record bytes, image digests, staged/retained progress and tickets."""
            J=journal(r);raw=(J/"intent.json").read_bytes();e=json.loads(raw);intent=e["Intent"]
            compact=json.dumps(intent,separators=(",",":"),ensure_ascii=False).encode()
            assert e["Version"]==5 and e["SHA256"]==hashlib.sha256(compact).hexdigest()
            assert intent["Kind"]=="checkout" and intent["RestorePath"]=="" and intent["Directories"] is None
            assert [f["Path"] for f in intent["Files"]]==sorted(old)
            states=[]
            for i,f in enumerate(intent["Files"]):
                name=f["Path"];o,om=old[name];n,nm=new[name]
                assert f["Original"]["Size"]==len(n) and bytes(f["Original"]["Sum"])==hashlib.sha256(n).digest() and f["Original"]["Executable"]==bool(nm&0o111)
                assert f["Target"]["Size"]==len(o) and bytes(f["Target"]["Sum"])==hashlib.sha256(o).digest() and f["Target"]["Executable"]==bool(om&0o111)
                assert not f["Keep"] and (J/f"before-{i:06}").read_bytes()==n
                assert (J/f"before-{i:06}").stat().st_mode&0o777==nm
                assert bytes(f["Backup"]["Sum"])==hashlib.sha256(n).digest()
                ret=J/f"old-{i:06}";newslot=J/f"new-{i:06}";live=r/name;ticket=J/f"move-install-{i:06}.json"
                if ret.exists():
                    assert file_eq(ret,(n,nm))
                    if newslot.exists():
                        assert file_eq(newslot,(o,om)) and not live.exists();state=1
                    else:
                        assert file_eq(live,(o,om)) and ticket.exists();state=2
                else:
                    assert file_eq(live,(n,nm)) and file_eq(newslot,(o,om)) and not ticket.exists();state=0
                if ticket.exists():
                    x=json.loads(ticket.read_bytes());assert x["Version"]==3
                    assert x["Intent"]["IntentSHA256"]==e["SHA256"] and x["Intent"]["Stage"]=="install" and x["Intent"]["Index"]==i and x["Intent"]["Identity"]==f["Target"]["Identity"]
                    assert x["SHA256"]==hashlib.sha256(json.dumps(x["Intent"],separators=(",",":")).encode()).hexdigest()
                states.append(state)
            assert not (0 in states and 2 in states)
            if 0 in states:assert states==sorted(states,reverse=True)
            else:assert states==sorted(states,reverse=True)
            return states
        def go_interrupt(r,stage_name,occurrence=0,branch="old"):
            he={**env,"PEBBLE_TEST_MULTI_ROOT":str(r),"PEBBLE_TEST_MULTI_STAGE":stage_name,"PEBBLE_TEST_MULTI_OCCURRENCE":str(occurrence),"PEBBLE_TEST_MULTI_BRANCH":branch}
            return run(helper,r,"-test.run=^TestBloodMultiCheckoutProcessHelper$","-test.v",env=he)
        r=fresh("regular-all");before=work(r);objects=imm(r);rc=p(r,"checkout","old")
        req("all three clean root regular replacements, exact modes and bytes",rc.returncode==0 and good(r,before,objects),rc.stderr)
        # All selected originals preflight before publication or index change.
        for name,change in [("dirty-last",lambda r:(r/"c").write_bytes(FOREIGN)),("missing-middle",lambda r:(r/"b").unlink()),
                            ("link-last",lambda r:((r/"c").unlink(),(r/"c").symlink_to("untracked"))),
                            ("directory-middle",lambda r:((r/"b").unlink(),(r/"b").mkdir()))]:
            r=fresh(name);change(r);before=work(r);objects=imm(r);h=head(r);idx=index(r);rc=p(r,"checkout","old")
            req("preflight refuses unsafe selected leaf "+name,rc.returncode==1 and unchanged(r,before,objects,h,idx),rc.stderr)
        r=fresh("substantive-stage");stage(r,"substantive-stage",["keep"]);before=work(r);objects=imm(r);h=head(r);idx=index(r)
        rc=p(r,"checkout","old");req("substantive staged difference blocks multi path",rc.returncode==1 and unchanged(r,before,objects,h,idx),rc.stderr)
        r=fresh("mixed-nested");(r/"sub/leaf").write_bytes(b"nested changed");stage(r,"mixed-nested",["sub/leaf"]);commit(r,"mixed-nested")
        before=work(r);objects=imm(r);h=head(r);idx=index(r);rc=p(r,"checkout","old")
        req("unsafe root-plus-nested change set refused as a whole",rc.returncode==1 and unchanged(r,before,objects,h,idx),rc.stderr)
        r=fresh("mixed-add-delete");(r/"extra").write_bytes(b"added");stage(r,"mixed-add-delete",["extra"]);commit(r,"mixed-add-delete")
        before=work(r);objects=imm(r);h=head(r);idx=index(r);rc=p(r,"checkout","old")
        req("root replacements plus deletion transition refused",rc.returncode==1 and unchanged(r,before,objects,h,idx),rc.stderr)
        # Hardlink outside the selected changed paths remains intact.
        r=fresh("untracked-hardlink");os.link(r/"a.bin",r/"untracked-hardlink");before=work(r);objects=imm(r);rc=p(r,"checkout","old")
        req("untracked hardlink retains original inode/bytes",rc.returncode==0 and good(r,before,objects) and file_eq(r/"untracked-hardlink",NEW["a.bin"]),rc.stderr)
        # Every indexed prepublication hook leaves original live paths intact.
        for i in range(3):
            r=fresh(f"pre-{i}");before=work(r);objects=imm(r);h=head(r);idx=index(r)
            rc=p(r,"checkout","old",f"--fail=prepare-file-{i:06}")
            req(f"prepublish preparation file {i} failure leaves originals",rc.returncode==1 and unchanged(r,before,objects,h,idx),rc.stderr)
        # All per-file retain/install/ticket failure seams, including every
        # second/third slot. Resume exactly, never recapture working data.
        events=("retain","retain-renamed","retain-published","install","ticket-write","ticket-sync","ticket-close","install-ticket","install-renamed","install-published")
        for event in events:
            for i in range(3):
                label=f"{event}-{i:06}";r=fresh("fault-"+label);before=work(r);objects=imm(r)
                rc=p(r,"checkout","old","--fail="+label)
                req("native indexed durable failure "+label,rc.returncode==3 and journal(r).exists() and head(r)==b"ref: heads/main\n" and same_other(r,before) and imm(r)==objects,(rc.returncode,rc.stderr))
                states=active(r)
                if event.startswith("retain"):assert not 2 in states
                if event.startswith(("install","ticket")):assert not 0 in states
                rc=p(r,"recover-checkout")
                req("exact native indexed retry "+label,rc.returncode==0 and good(r,before,objects),rc.stderr)
        # Go/native reciprocal actual v5 interoperability at each retain and
        # install occurrence, plus journal and HEAD boundaries.
        for event,occurs in (("journal-published",[0]),("retain-published",range(3)),("install-published",range(3)),("head-published",[0])):
            for i in occurs:
                label=event+(f"-{i:06}" if event in ("retain-published","install-published") else "")
                r=fresh("go-resume-"+label);before=work(r);objects=imm(r);rc=p(r,"checkout","old","--fail="+label)
                req("public native v5 for original Go "+label,rc.returncode==3 and journal(r).exists(),rc.stderr);active(r)
                rc=g(r,"recover");req("pinned original Go resumes exact native v5 "+label,rc.returncode==0 and good(r,before,objects),rc.stderr)
                r=fresh("native-resume-go-"+label);before=work(r);objects=imm(r);rc=go_interrupt(r,event,i)
                req("pinned actual Go fault occurrence "+label,rc.returncode==73 and journal(r).exists(),(rc.stdout,rc.stderr));active(r)
                rc=p(r,"recover-checkout");req("public native resumes actual Go v5 "+label,rc.returncode==0 and good(r,before,objects),rc.stderr)
        # Kill the actual exec-routed process during middle retain, middle
        # install or final issued move ticket, then recover through public CLI.
        for seam in ("retain-renamed-000001","install-renamed-000001","install-ticket-000002"):
            r=fresh("kill-"+seam);before=work(r);objects=imm(r)
            child=subprocess.Popen([bin,"checkout",r,"old","--pause="+seam],cwd=r,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            try:
                assert select.select([child.stdout],[],[],20)[0] and ("PAUSED "+seam).encode() in child.stdout.readline()
                child.kill();child.communicate(timeout=10);req("indexed SIGKILL "+seam,child.returncode==-9 and journal(r).exists());active(r)
                rc=p(r,"recover-checkout");req("indexed SIGKILL recovery "+seam,rc.returncode==0 and good(r,before,objects),rc.stderr)
            finally:
                if child.poll() is None:child.kill();child.communicate()
        # All-file revalidation before a later rename: edit already-installed
        # earlier file, and add a foreign would-be destination in second slot.
        for seam,name in (("install-000001","a.bin"),("install-ticket-000001","b"),("retain-000001","c")):
            r=fresh("external-"+seam);before=work(r);objects=imm(r)
            child=subprocess.Popen([bin,"checkout",r,"old","--pause="+seam],cwd=r,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            try:
                assert select.select([child.stdout],[],[],20)[0] and ("PAUSED "+seam).encode() in child.stdout.readline()
                (r/name).write_bytes(FOREIGN);J=journal(r);intent=(J/"intent.json").read_bytes();backups={f:(J/f"before-{i:06}").read_bytes() for i,f in enumerate(LEAVES)}
                stdout,stderr=child.communicate(b"x",timeout=15)
                req("foreign changed other/target slot stops subsequent move "+seam,child.returncode==3 and (r/name).read_bytes()==FOREIGN and journal(r).exists() and head(r)==b"ref: heads/main\n" and imm(r)==objects and same_other(r,before),(stdout,stderr))
                after=work(r);rc=p(r,"recover-checkout")
                req("refusal preserves foreign file, all preimages and exact journal "+seam,rc.returncode==3 and after==work(r) and (J/"intent.json").read_bytes()==intent and all((J/f"before-{i:06}").read_bytes()==backups[f] for i,f in enumerate(LEAVES)),rc.stderr)
                if seam=="install-000001":
                    # Explicit original Go reconciliation may archive and abort
                    # rather than resume. Never assert native reconciliation.
                    rc=g(r,"recover")
                    arc=meta(r)/"recovery"/"archives";archives=list(arc.iterdir()) if arc.exists() else []
                    req("original Go performs safe rollback/abort and archives multi-file sources",rc.returncode==0 and b"Aborted checkout" in rc.stdout and b"NOT completed" in rc.stdout and not journal(r).exists() and head(r)==b"ref: heads/main\n" and (r/name).read_bytes()==FOREIGN and file_eq(r/"b",NEW["b"]) and file_eq(r/"c",NEW["c"]) and same_other(r,before) and bool(archives) and any((a/"before-000000").is_file() and (a/"before-000000").read_bytes()==NEW["a.bin"][0] for a in archives),(rc.stdout,rc.stderr))
            finally:
                if child.poll() is None:child.kill();child.communicate()
        r=fresh("competition");before=work(r);objects=imm(r)
        child=subprocess.Popen([bin,"checkout",r,"old","--pause=install-000001"],cwd=r,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            assert select.select([child.stdout],[],[],20)[0] and b"PAUSED install-000001" in child.stdout.readline()
            req("both guards block competing Go/public checkout and add",p(r,"checkout","same").returncode!=0 and p(r,"recover-checkout").returncode!=0 and g(r,"checkout","same").returncode!=0 and g(r,"add","keep").returncode!=0)
            child.communicate(b"x",timeout=20);req("owned multi-file operation completes after competitor refusal",child.returncode==0 and good(r,before,objects))
        finally:
            if child.poll() is None:child.kill();child.communicate()
        for label in ("tamper-backup","extra-slot","swapped-paths","ticket-index"):
            r=fresh(label);before=work(r);objects=imm(r)
            seam="install-ticket-000001" if label=="ticket-index" else "journal-published"
            rc=p(r,"checkout","old","--fail="+seam);assert rc.returncode==3;J=journal(r)
            if label=="tamper-backup":(J/"before-000001").write_bytes(b"foreign backup")
            elif label=="extra-slot":(J/"new-000099").write_bytes(b"foreign slot")
            elif label=="swapped-paths":
                e=json.loads((J/"intent.json").read_bytes());e["Intent"]["Files"].reverse();e["SHA256"]=hashlib.sha256(json.dumps(e["Intent"],separators=(",",":")).encode()).hexdigest();(J/"intent.json").write_text(json.dumps(e,separators=(",",":")))
            else:
                f=J/"move-install-000001.json";e=json.loads(f.read_bytes());e["Intent"]["Index"]=0;e["SHA256"]=hashlib.sha256(json.dumps(e["Intent"],separators=(",",":")).encode()).hexdigest();f.write_text(json.dumps(e,separators=(",",":")))
            after=work(r);rc=p(r,"recover-checkout")
            req("corrupt/foreign/misindexed journal refused without further moves "+label,rc.returncode==3 and work(r)==after and imm(r)==objects and head(r)==b"ref: heads/main\n" and journal(r).exists(),rc.stderr)
        # Canonically distinct manifest for a.bin with exactly the current
        # bytes/mode, plus two actual replacements. Constructed using the
        # real original Go store constructors on a disposable mixed store.
        for lane in ("native","go-to-native","native-to-go"):
            r=fresh("keep-case-"+lane)
            he={**env,"PEBBLE_TEST_MULTI_KEEP_ROOT":str(r)}
            rc=run(helper,r,"-test.run=^TestBloodMultiCheckoutKeepFixture$","-test.v",env=he)
            require=rc.returncode==0 and g(r,"fsck").returncode==0
            req("original Go distinct same-content Keep fixture "+lane,require,(rc.stdout,rc.stderr))
            before=work(r);objects=imm(r)
            if lane=="go-to-native":
                rc=go_interrupt(r,"install-published",0,branch="keep-mixed")
                req("original Go emits mixed Keep journal",rc.returncode==73 and journal(r).exists(),rc.stderr)
            else:
                seam="journal-published" if lane=="native" else "install-published-000001"
                rc=p(r,"checkout","keep-mixed","--fail="+seam)
                req("native emits mixed Keep journal "+lane,rc.returncode==3 and journal(r).exists(),rc.stderr)
            J=journal(r);j=json.loads((J/"intent.json").read_bytes());fs=j["Intent"]["Files"]
            req("Keep exact v5 same inode and no move slots "+lane,[f["Path"] for f in fs]==LEAVES and fs[0]["Keep"] and fs[0]["Original"]==fs[0]["Target"] and "Backup" not in fs[0] and
                not any((J/f"{k}-000000").exists() for k in ("before","old","new")) and not (J/"move-install-000000.json").exists() and work(r)["a.bin"]==before["a.bin"])
            rc=g(r,"recover") if lane=="native-to-go" else p(r,"recover-checkout")
            req("mixed Keep and real replacements bilateral recovery "+lane,rc.returncode==0 and head(r)==b"ref: heads/keep-mixed\n" and index(r)==NEUTRAL and work(r)["a.bin"]==before["a.bin"] and file_eq(r/"b",OLD["b"]) and file_eq(r/"c",OLD["c"]) and same_other(r,before,["b","c"]) and imm(r)==objects and not journal(r).exists() and g(r,"fsck").returncode==0,rc.stderr)
        # Exact upper path count and one beyond. Small payloads maintain the
        # test's bounded memory/IO while exercising the real selected-path cap.
        for n in (32,33):
            old={f"file{i:02}":(f"old{i}".encode(),0o644) for i in range(n)};new={f"file{i:02}":(f"new{i}".encode(),0o755 if i%2 else 0o644) for i in range(n)}
            r=make(f"bound-{n}",old,new);before=work(r);objects=imm(r);h=head(r);idx=index(r)
            rc=p(r,"checkout","old")
            req("max changed file count "+str(n),(rc.returncode==0 and good(r,before,objects,old)) if n==32 else (rc.returncode==1 and unchanged(r,before,objects,h,idx)),rc.stderr)
    n=sum(x["pass"] for x in results);report={"passed":n,"total":len(results),"results":results}
    if a.report:a.report.write_text(json.dumps(report,indent=2)+"\n")
    print(f"{n}/{len(results)} bounded multi-file checkout checks");assert n==len(results)
if __name__=="__main__":main()
