#!/usr/bin/env python3
"""Future exclusive-slot release gate. Generates only its own disposable fixture."""
import argparse, hashlib, http.client, json, os, re, selectors, subprocess, sys, time
from pathlib import Path
from urllib.parse import urlencode
import adapter as a
import structured
import review
import conflict
import reconcile_fixture
from make_fixture import construct
from fixture_data import values

def snap(root):
    out={}
    for p in [root,*sorted(root.rglob("*"))]:
        st=p.lstat();rel=str(p.relative_to(root))
        kind="dir" if p.is_dir() and not p.is_symlink() else "symlink" if p.is_symlink() else "file"
        digest=os.readlink(p) if kind=="symlink" else hashlib.sha256(p.read_bytes()).hexdigest() if kind=="file" else None
        out[rel]={"kind":kind,"inode":st.st_ino,"dev":st.st_dev,"mode":st.st_mode,"size":st.st_size,"mtime_ns":st.st_mtime_ns,"ctime_ns":st.st_ctime_ns,"nlink":st.st_nlink,"content":digest}
    return out

def qualify(with_browser=False):
    fid=construct();base=a.fixture_dir(fid);fixture=a.ReadOnlyFixture(fid)
    before=snap(base)
    p=subprocess.Popen([sys.executable,"-B",str(a.HERE/"server.py"),"--fixture-id",fid,"--i-understand-local-fixture-only"],
                       cwd=a.HERE,env=a.safe_env(fixture.home),stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                       start_new_session=True)
    checks=[];evidence={}
    def check(name,condition):
        if not condition:raise AssertionError(name)
        checks.append(name)
    try:
        # The server emits precisely one startup line only after native metadata qualification.
        with selectors.DefaultSelector() as sel:
            sel.register(p.stdout,selectors.EVENT_READ)
            if not sel.select(90):raise RuntimeError("HTTP adapter did not report ready")
        line=p.stdout.readline().decode("utf-8","strict")
        m=re.fullmatch(r"READ-ONLY SYNTHETIC FIXTURE: http://127\.0\.0\.1:(\d+)/ \(no auth; do not expose remotely\)\n",line)
        if not m:raise RuntimeError("Unexpected startup response")
        port=int(m.group(1));assert 0<port<=65535
        def request(path,query=None,method="GET",headers=None):
            target=path+("?"+urlencode(query) if query is not None else "")
            conn=http.client.HTTPConnection("127.0.0.1",port,timeout=90)
            try:
                conn.request(method,target,headers=headers or {})
                r=conn.getresponse();body=r.read(4*1024*1024);status=r.status;rh=dict(r.getheaders())
                check("no-store and safe headers for "+path,rh.get("Cache-Control")=="no-store" and "frame-ancestors 'none'" in rh.get("Content-Security-Policy","") and rh.get("X-Content-Type-Options")=="nosniff")
                return status,body
            finally:conn.close()
        def ok(path,query=None):
            status,body=request(path,query)
            check(path+" successful actual read",status==200)
            d=json.loads(body);check(path+" versioned response",d["schema"]=="pebble-studio-read-v1");return d["data"]
        def direct(verb,*args):
            # Independent direct public launcher invocation, same exact pinned fixture.
            out,err=a.bounded_process([str(fixture.bin/"pebble-blood"),verb,str(fixture.repo),*args],fixture.repo,a.safe_env(fixture.home))
            check("direct "+verb+" silent stderr",err==b"")
            evidence.setdefault("direct_reads",[]).append({"verb":verb,"args":list(args),"stdout_sha256":hashlib.sha256(out).hexdigest(),"stdout_bytes":len(out)})
            return out
        status,body=request("/notes.js")
        check("exact static notes script",status==200 and body==(a.HERE/"web"/"notes.js").read_bytes())
        check("no notes read API",request("/api/notes")[0]==404)
        check("no notes write API",request("/api/notes",method="POST")[0]==405)
        status,body=request("/plan.js")
        check("exact local plan script bytes",status==200 and body==(a.HERE/"web"/"plan.js").read_bytes())
        check("no plan mutation route",request("/api/plan",method="POST")[0]==405)
        check("no plan read or server artifact storage route",request("/api/plan")[0]==404)
        ids=fixture.manifest["history"]
        metadata=ok("/api/repository")
        check("actual HEAD parser parity",metadata["head"]==a.parse_head(direct("head")))
        check("actual refs parser parity",metadata["refs"]==a.parse_refs(direct("list-refs")))
        check("actual history parser parity",metadata["history_newest_first"]==a.parse_history(direct("history",ids[0]))==ids)
        for idx,rev in enumerate(reversed(ids)):
            cm=ok("/api/commit-meta",{"revision":rev})
            check("structured commit direct parity",cm==structured.commit(direct("commit-meta",rev),rev))
            check("exact independently known identity",cm["author"]=="Demo Author" and cm["email"]=="demo@example.invalid" and cm["committer"]=="Demo Committer" and cm["committer_email"]=="commit@example.invalid" and cm["seconds_bits"]==str(1700000000+idx) and cm["nanos"]==idx and cm["message"]=="Synthetic revision "+str(idx) and cm["offset"]=="+0000")
            check("exact known parent order",cm["parents"]==([] if idx==0 else [ids[1]]))
            pages=[]
            for start in (0,2,4):
                tp=ok("/api/tree-page",{"revision":rev,"start":str(start),"limit":"2"})
                check("structured tree direct parity",tp==structured.tree_page(direct("tree-page",rev,str(start),"2"),rev,start,2))
                check("tree bound to commit",tp["tree"]==cm["tree"])
                pages+=tp["entries"]
            check("full native tree paging order and fixture lengths",[(e["path"],e["kind"],int(e["length"])) for e in pages]==[(k,"regular",len(v)) for k,v in sorted(values(idx).items())])
            check("actual exact revision resolves",a.parse_resolve(direct("resolve",rev))==rev)
            check("actual ordered history",ok("/api/history",{"revision":rev})["history_newest_first"]==a.parse_history(direct("history",rev)))
            for path,verb in (("/api/log","log"),("/api/show","show")):
                out=ok(path,{"revision":rev});raw=direct(verb,rev)
                check("actual opaque native "+verb+" unchanged",out["text"].encode()==raw and out["sha256"]==hashlib.sha256(raw).hexdigest())
            for leaf,data in values(idx).items():
                out=ok("/api/file",{"revision":rev,"path":leaf});raw=direct("show",rev,"--",leaf)
                check("actual historical bytes and native output "+leaf,raw==data and out["sha256"]==hashlib.sha256(data).hexdigest() and out["byte_length"]==len(data))
                if out["representation"]=="utf8-text":check("exact display text",out["text"].encode()==raw)
                else:check("binary prefix actual",out["prefix_hex"]==raw[:32].hex())
        for aa,bb in ((ids[1],ids[0]),(ids[0],ids[1]),(ids[0],ids[0])):
            aidx=1 if aa==ids[0] else 0;bidx=1 if bb==ids[0] else 0
            before_values=values(aidx);after_values=values(bidx)
            exp=sorted(k for k in before_values if before_values[k]!=after_values[k])
            got=[]
            for start in range(0,len(exp)+1,2):
                q={"base":aa,"target":bb,"start":str(start),"limit":"2"}
                data=ok("/api/review-page",q)
                parsed=review.parse(direct("review-page",aa,bb,str(start),"2"),aa,bb,start,2)
                check("actual structured review direct parity",all(data[k]==v for k,v in parsed.items()))
                got+=data["entries"]
            check("exact independently known changed paths",[(x["path"],x["change"]) for x in got]==[(p,"content") for p in exp])
            for row in got:
                leaf=row["path"]
                for k,source in (("old",before_values),("new",after_values)):
                    check("exact review stored hash and length",row[k]["sha256"]==hashlib.sha256(source[leaf]).hexdigest() and row[k]["length"]==str(len(source[leaf])))
                if row["preview_policy"]=="bounded-native-patch":
                    patch_data=ok("/api/review-patch",{"base":aa,"target":bb,"path":leaf})
                    check("selected bounded native patch direct parity",patch_data["text"].encode()==direct("diff",aa,bb,"--",leaf))
                else:check("metadata-only large patch refused",request("/api/review-patch",{"base":aa,"target":bb,"path":leaf})[0]==400)
            check("unchanged path patch refused",request("/api/review-patch",{"base":aa,"target":bb,"path":"README.md"})[0]==400)
            out=ok("/api/diff",{"base":aa,"target":bb});raw=direct("diff",aa,bb)
            check("actual immutable diff byte parity",out["text"].encode()==raw)
        graph=reconcile_fixture.graph();g=graph["ids"]
        def direct_conflict(verb,*args):
            out,err=a.bounded_process([str(fixture.bin/"pebble-reconcile-preview"),verb,str(fixture.reconcile_repo),*args],
                                      fixture.reconcile_repo,a.safe_env(fixture.home))
            check("actual reconciliation helper stderr empty",not err)
            evidence.setdefault("reconciliation_reads",[]).append({"verb":verb,"args":list(args),"stdout_sha256":hashlib.sha256(out).hexdigest(),"stdout_bytes":len(out)})
            return out
        for left,right in ((g["left"],g["right"]),(g["right"],g["left"])):
            got=[]
            for start in (0,4,8,12):
                params={"base":g["base"],"left":left,"right":right,"start":str(start),"limit":"4"}
                d=ok("/api/conflict-page",params)
                parsed_conflict=conflict.parse(direct_conflict("inspect-page",g["base"],left,right,str(start),"4"),g["base"],left,right,start,4)
                check("native reconciliation direct structured page parity",all(d[k]==v for k,v in parsed_conflict.items() if k!="entries") and [{k:v for k,v in e.items() if k!="fixture_binary_example"} for e in d["entries"]]==parsed_conflict["entries"])
                got+=d["entries"]
            raw=direct_conflict("preview",left,right).decode("ascii")
            orig=[x.split("\t") for x in raw.splitlines() if x.startswith("path\t")]
            check("existing qualified MR01 preview exact path decisions and side identities",[(e["path"],e["decision"],e["base"],e["left"],e["right"],e["candidate"]) for e in got]==[(x[1],x[2],*(conflict.variant(v) for v in x[3:7])) for x in orig])
            check("raw fixture independent dispositions and exact tips",len(got)==12 and all(e["base"]==graph["entries"][g["base"]].get(e["path"]) and e["left"]==graph["entries"][left].get(e["path"]) and e["right"]==graph["entries"][right].get(e["path"]) for e in got))
            check("manual conflict cannot supply selected resolution",all(e["candidate"] is None for e in got if e["decision"] in ("conflict","namespace-conflict")))
        import candidate_file as candidate_text
        from test_candidate_file import wire as candidate_wire,recipe as candidate_recipe
        import native_resolution as native_oracle
        from test_native_review_directory import raw_data
        text_recipe=candidate_recipe(native_oracle.COMPLETE)
        text_params={"base":g["base"],"left":g["left"],"right":g["right"],"recipe":text_recipe,"path":"README.md"}
        plan,expected_tree,selected=candidate_text.recipe_plan(g["base"],g["left"],g["right"],text_recipe,"README.md")
        expected_raw=raw_data(graph,selected)
        text_out=ok("/api/candidate-file",text_params)
        direct_text=direct_conflict("preview-resolution-file-inline",g["base"],g["left"],g["right"],plan.decode("ascii"),"README.md")
        check("actual native candidate file exact independent bytes and wire",direct_text==candidate_wire(g["base"],g["left"],g["right"],"README.md",expected_tree,selected,expected_raw))
        check("actual fixture candidate file direct parity and exact raw bytes",text_out==candidate_text.parse(direct_text,g["base"],g["left"],g["right"],"README.md",expected_tree,selected) and bytes.fromhex(text_out["bytes_hex"])==expected_raw)
        for params,status in (({**text_params,"path":"assets/mesh.bin"},422),({**text_params,"path":"deleted.txt"},400),({**text_params,"path":"../README.md"},400),({**text_params,"path":"unknown"},400),({**text_params,"recipe":"bad"},400),({**text_params,"base":"HEAD"},400)):
            check("candidate file strict refusal "+params["path"],request("/api/candidate-file",params)[0]==status)
        check("candidate file no write route",request("/api/candidate-file",text_params,"POST")[0]==405)
        evidence["actual_candidate_text"]={"path":"README.md","candidate_tree":expected_tree["candidate_tree"],"sha256":hashlib.sha256(expected_raw).hexdigest(),"bytes":len(expected_raw),"direct_output_sha256":hashlib.sha256(direct_text).hexdigest()}
        for path in ("/","/styles.css","/app.js","/favicon.svg"):
            check("static asset "+path,request(path)[0]==200)
        for path,query,method,headers,status in (
            ("/api/repository",None,"POST",None,405),
            ("/api/conflict-page",{"base":"HEAD","left":g["left"],"right":g["right"],"start":"0","limit":"4"},"GET",None,400),
            ("/api/conflict-page",{"base":g["left"],"left":g["left"],"right":g["right"],"start":"0","limit":"4"},"GET",None,400),
            ("/api/conflict-page",{"base":g["base"],"left":g["left"],"right":g["left"],"start":"0","limit":"4"},"GET",None,400),
            ("/api/conflict-page",{"base":g["base"],"left":g["left"],"right":g["right"],"start":"0","limit":"65"},"GET",None,400),
            ("/api/conflict-page",{"base":g["base"],"left":g["left"],"right":g["right"],"start":"0","limit":"4"},"POST",None,405),
            ("/api/review-page",{"base":"HEAD","target":ids[0],"start":"0","limit":"2"},"GET",None,400),
            ("/api/review-page",{"base":ids[1],"target":ids[0],"start":"00","limit":"2"},"GET",None,400),
            ("/api/review-page",{"base":ids[1],"target":ids[0],"start":"0","limit":"65"},"GET",None,400),
            ("/api/review-patch",{"base":ids[1],"target":ids[0],"path":"../secret"},"GET",None,400),
            ("/api/review-page",{"base":ids[1],"target":ids[0],"start":"0","limit":"2"},"POST",None,405),
            ("/api/tree-page",{"revision":ids[0],"start":"0","limit":"65"},"GET",None,400),
            ("/api/tree-page",{"revision":ids[0],"start":"00","limit":"2"},"GET",None,400),
            ("/api/tree-page",{"revision":"HEAD","start":"0","limit":"2"},"GET",None,400),
            ("/api/commit-meta",{"revision":ids[0]},"POST",None,405),("/api/add",None,"GET",None,404),("/adapter.py",None,"GET",None,404),
            ("/api/file",{"revision":ids[0],"path":"../secret"},"GET",None,400),
            ("/api/file",{"revision":ids[0],"path":"assets/other.bin"},"GET",None,400),
            ("/api/log",{"revision":"HEAD~1"},"GET",None,400),
            ("/api/log",{"revision":"pv2:commit:sha256:"+"0"*64},"GET",None,404),
            ("/api/diff",{"base":ids[0]},"GET",None,400),
            ("/api/repository",{"repo":"/etc"},"GET",None,400),
            ("/api/repository",None,"GET",{"Host":"evil.example"},403),
            ("/api/repository",None,"GET",{"Origin":"http://evil.example"},403),
            ("/api/repository",None,"GET",{"Sec-Fetch-Site":"cross-site"},403)):
            check("blocked "+method+" "+path+" "+str(query or headers or ""),request(path,query,method,headers)[0]==status)
        if with_browser:
            env={"PATH":os.environ.get("PATH","/usr/bin:/bin"),"HOME":os.environ.get("HOME","/tmp"),"CHROMIUM_PATH":os.environ.get("CHROMIUM_PATH","/tmp/chromium")}
            # Outside the fixture container, under ignored synthetic test output.
            # This is harness-only: the web service has no upload/write/verify route.
            artifact_dir=a.HERE/"qualification"/("ux06-browser-"+fid);artifact_dir.mkdir(mode=0o700,parents=True,exist_ok=False)
            env["UX06_PLAN_TEST_OUTPUT"]=str(artifact_dir)
            # Browser test runs only inside this explicit release gate.
            r=subprocess.run(["node",str(a.HERE/"test_browser.cjs"),f"http://127.0.0.1:{port}/"],cwd=a.HERE,env={**env, "NODE_PATH":os.environ.get("NODE_PATH","")},capture_output=True,timeout=360)
            print(r.stdout.decode("utf-8","replace"),flush=True);print(r.stderr.decode("utf-8","replace"),file=sys.stderr,flush=True)
            check("desktop and mobile actual browser interactions",r.returncode==0)
            evidence["browser_stdout"]=r.stdout.decode("utf-8","replace")
            import native_resolution as oracle
            evidence["browser_native_plan_verification"]=[]
            triple=oracle.facts()[0]
            for width in (1440,390):
                for status,choices in (("partial",{}),("complete",oracle.COMPLETE)):
                    path=artifact_dir/("browser-"+str(width)+"-"+status+".json");raw=path.read_bytes()
                    check("browser exact artifact independent Python canonical parity",raw==oracle.artifact(choices))
                    native=direct_conflict("verify-resolution",triple["base"],triple["left"],triple["right"],str(path))
                    check("browser exported actual native verification parity",native==oracle.report(raw))
                    evidence["browser_native_plan_verification"].append({"width":width,"status":status,"artifact_sha256":hashlib.sha256(raw).hexdigest(),"native_summary":native.decode("ascii")})
                    if status=="complete":
                        import candidate_oracle as candidate
                        expected,wire=candidate.native_preview(raw)
                        observed=direct_conflict("preview-resolution",triple["base"],triple["left"],triple["right"],str(path))
                        c,_=candidate.candidate(raw);ui=json.loads((artifact_dir/("browser-"+str(width)+"-candidate.json")).read_bytes())
                        check("actual native candidate exact independently encoded canonical tree",observed==expected)
                        check("browser candidate identity and counts match native and Python oracle",ui["candidate_tree"]==c["candidate_tree"] and ui["counts"]==f"{c['leaves']} selected leaves · {c['paths']} union paths · {c['left_changed']} exact changes vs left · {c['right_changed']} exact changes vs right · {c['wire_bytes']} canonical bytes")
                        evidence.setdefault("browser_candidate_native_parity",[]).append({"width":width,"candidate_tree":c["candidate_tree"],"native_report_sha256":hashlib.sha256(observed).hexdigest(),"wire_sha256":hashlib.sha256(wire).hexdigest(),"ui":ui})
                        # Independent Python oracle checks local-only browser notes.
                        # Native candidate digest/tree were separately verified above;
                        # this is not a native review-note verifier or auth signature.
                        from test_native_review_directory import raw_data
                        notes_path=artifact_dir/("browser-"+str(width)+"-review-notes.json")
                        note_raw=notes_path.read_bytes();notes=json.loads(note_raw)
                        digest=notes.pop("digest_sha256")
                        canonical=lambda x:json.dumps(x,ensure_ascii=False,separators=(",",":")).encode("utf-8")
                        check("review notes exact candidate identity and canonical digest",notes["plan_digest"]==c["plan_digest"] and notes["facts_sha256"]==c["facts_sha256"] and notes["candidate_tree"]==c["candidate_tree"] and hashlib.sha256(canonical(notes)).hexdigest()==digest and canonical({**notes,"digest_sha256":digest})+b"\n"==note_raw)
                        expected={e["path"]:e["chosen"] for e in c["entries"] if e["chosen"] is not None}
                        check("two exact review notes",len(notes["notes"])==2 and {n["path"] for n in notes["notes"]}=={"README.md","assets/mesh.bin"})
                        for n in notes["notes"]:
                            check("review note exact candidate manifest/content anchor",n["selected"]==expected[n["path"]])
                            if n["path"]=="README.md":
                                data=raw_data(graph,n["selected"]);check("verified exact local line bytes",n["lines"]=={"start":1,"end":1,"sha256":hashlib.sha256(data).hexdigest()} and n["text"]=="Check <script>this line</script>.")
                            else:check("binary whole-file anchor",n["lines"] is None and n["text"]=="Please inspect the binary asset.")
                        evidence.setdefault("browser_review_notes_oracle",[]).append({"width":width,"notes_sha256":hashlib.sha256(note_raw).hexdigest(),"candidate_tree":notes["candidate_tree"],"notes":2,"native_candidate_only":True,"note_oracle":"independent Python canonical artifact and raw byte verification"})

                        # Explicit synthetic qualification only: browser never
                        # requests this action. Output is a new private test
                        # directory outside checkout and source fixture.
                        import tempfile,stat
                        from test_native_review_directory import raw_data
                        with tempfile.TemporaryDirectory(prefix="pebble-review-qualification-",dir=a.HERE/"qualification") as output:
                            dest=Path(output)/"review"
                            mat=direct_conflict("materialize-review",triple["base"],triple["left"],triple["right"],str(path),output,"review")
                            want={e["path"]:e["chosen"] for e in c["entries"] if e["chosen"] is not None}
                            got={p.relative_to(dest).as_posix():p for p in dest.rglob("*") if p.is_file()}
                            check("native review materialization exact browser artifact files",set(got)==set(want) and all(not p.is_symlink() and p.read_bytes()==raw_data(graph,want[name]) and stat.S_IMODE(p.lstat().st_mode)==(0o700 if want[name]["mode"]==1 else 0o600) for name,p in got.items()))
                            check("native review materialization candidate and plan identity",b"candidate-tree\t"+c["candidate_tree"].encode()+b"\n" in mat and b"plan-digest\t"+c["plan_digest"].encode()+b"\n" in mat)
                            evidence.setdefault("browser_artifact_native_review_copy",[]).append({"width":width,"candidate_tree":c["candidate_tree"],"files":len(got),"summary":mat.decode("ascii"),"explicit_harness_only":True})



    finally:
        if p.poll() is None:p.terminate()
        try:p.communicate(timeout=5)
        except subprocess.TimeoutExpired:p.kill();p.communicate()
    after=snap(base)
    check("fixture repository and container files/dirs unchanged by service and direct reads (excluding atime)",before==after)
    evidence.update({"fixture_id":fid,"source_revision":a.SOURCE_REVISION,"actual_native_and_http_verified":True,
                     "history":fixture.manifest["history"],"checks":checks,"browser_requested":with_browser,
                     "scope":"fresh disposable synthetic fixture, actual public native reads; not general untrusted repository/auth/production"})
    outdir=a.HERE/"qualification";outdir.mkdir(mode=0o700,exist_ok=True)
    out=outdir/(fid+".json");out.write_text(json.dumps(evidence,indent=2)+"\n")
    print(json.dumps({"qualified":True,"fixture_id":fid,"checks":len(checks),"report":str(out),"sha256":hashlib.sha256(out.read_bytes()).hexdigest()}))
    return evidence

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--execute-native-fixture-only",action="store_true",required=True)
    p.add_argument("--browser",action="store_true",help="Also run Chromium desktop/mobile when slot reserved.")
    args=p.parse_args();qualify(args.browser)
if __name__=="__main__":main()
