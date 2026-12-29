"""Source/grammar/guard unit tests. No native Pebble process or HTTP listener."""
import hashlib,json,os,sys,tempfile,unittest
from email.message import Message
from pathlib import Path
from unittest.mock import patch
import adapter as a
from fixture_data import values,expected_at
import server as s
import review
import reconcile_fixture
from test_conflict import wire_page

REAL_IDS=json.loads((a.HERE/"prior-evidence.json").read_text())["canonical_ids"]
ID0,ID1=REAL_IDS[:2]
class Grammar(unittest.TestCase):
    def test_actual_prior_ids_machine_grammar(self):
        self.assertEqual(a.parse_head(f"heads/main\t{ID0}\n".encode())["commit"],ID0)
        self.assertEqual(a.parse_refs(f"heads/main\t{ID0}\ntags/v1\t{ID1}\n".encode())[1]["object_id"],ID1)
        self.assertEqual(a.parse_history(("\n".join(REAL_IDS)+"\n").encode()),REAL_IDS)
        self.assertEqual(a.parse_resolve((ID0+"\n").encode()),ID0)
    def test_unborn(self):
        self.assertEqual(a.parse_head(b"heads/main\tunborn\n"),{"branch":"heads/main","commit":None,"state":"unborn"})
        self.assertEqual(a.parse_history(b""),[]);self.assertEqual(a.parse_refs(b""),[])
        for v in (b"heads/dev\tunborn\n",b"tags/v1\tunborn\n",b"heads/main\tunborn",b"heads/main\tunborn\r\n"):
            with self.subTest(v=v),self.assertRaises(a.AdapterError):a.parse_head(v)
    def test_strict_rows_ids_and_refs(self):
        for v in (f"heads/main\t{ID0}\n\n",f"heads/main\t{ID0.upper()}\n",f"heads/main\t{ID0}\textra\n",f"heads/../main\t{ID0}\n",f"tags/v1\t{ID0}\n"):
            with self.subTest(v=v),self.assertRaises(a.AdapterError):a.parse_head(v.encode())
        for v in (f"{ID0}\n{ID0}\n",f"{ID0}\n\n",f"{ID0}~1\n",f"{ID0.replace(':commit:',':tree:')}\n"):
            with self.subTest(v=v),self.assertRaises(a.AdapterError):a.parse_history(v.encode())
        with self.assertRaises(a.AdapterError):a.parse_refs(f"tags/v1\t{ID0}\nheads/main\t{ID0}\n".encode())
        with self.assertRaises(a.AdapterError):a.parse_refs(f"heads/Main\t{ID0}\nheads/main\t{ID1}\n".encode())
        with self.assertRaises(a.AdapterError):a.parse_refs(f"heads/main\t{ID0.replace(':commit:',':tree:')}\n".encode())
    def test_opaque_human_no_false_structured_metadata(self):
        raw=f"commit {ID0}\nAuthor: Demo <demo@example.invalid>\nDate:   timestamp\n\n    message\ncommit {ID1}\n\n".encode()
        result=a.opaque_text(raw,"log",ID0)
        self.assertEqual(result["text"].encode(),raw);self.assertNotIn("author",result)
        with self.assertRaises(a.AdapterError):a.opaque_text(raw,"log",ID1)
        self.assertEqual(a.opaque_text(b"","diff")["text"],"")
        patch_bytes=b"diff --pebble src/scene.txt\nold mode regular\nnew mode regular\n-<script>text only</script>\n"
        self.assertEqual(a.opaque_text(patch_bytes,"diff")["text"].encode(),patch_bytes)
        with self.assertRaises(a.AdapterError):a.opaque_text(b"diff --git a/file b/file\n","diff")
        with self.assertRaises(a.AdapterError):a.opaque_text(b"diff --pebble\x00","diff")
    def test_raw_leaf_roundtrip(self):
        for payload in (b"",b"test\n<script>literal</script>\r\n",b"\x00\xff\x80"):
            out=a.raw_leaf(payload)
            self.assertEqual(out["sha256"],hashlib.sha256(payload).hexdigest());self.assertEqual(out["byte_length"],len(payload))
            if out["representation"]=="utf8-text":self.assertEqual(out["text"].encode(),payload)
            else:self.assertEqual(out["prefix_hex"],payload[:32].hex())
    def test_safe_path_exact_allowlist(self):
        self.assertEqual(a.safe_leaf("src/scene.txt"),"src/scene.txt")
        for value in ("..","../foo","src/../README.md","src//scene.txt","/etc/passwd",".git/config","assets/harbor-light.bin\x00","src\\scene.txt","--help","src/scene*","src/SCENE.txt","src/scene.txt/","src/scene.txt;id","https://x"):
            with self.subTest(value=value),self.assertRaises(a.AdapterError):a.safe_leaf(value)

class Routing(unittest.TestCase):
    def test_exact_routes_and_parameter_order(self):
        self.assertEqual(s.parse_route("/"),("/",()))
        self.assertEqual(s.parse_route("/api/repository"),("/api/repository",()))
        self.assertEqual(s.parse_route(f"/api/tree-page?start=0&limit=2&revision={ID0}"),("/api/tree-page",(ID0,"0","2")))
        self.assertEqual(s.parse_route(f"/api/diff?target={ID0}&base={ID1}"),("/api/diff",(ID1,ID0)))
        self.assertEqual(s.parse_route(f"/api/file?path=src%2Fscene.txt&revision={ID0}"),("/api/file",(ID0,"src/scene.txt")))
    def test_bad_routes(self):
        routes=["/api/add","/api/commit","/api/ref","/api/publish","/api/status","/api/write","/../adapter.py","//etc/passwd","http://127.0.0.1/","/index.html","/api/%66ile","/api/file?path=%GG","/api/file?path=%00&revision=x","/api/history?revision=x&revision=y","/api/history","/api/history?revision=x&extra=y","/api/repository?repo=/etc","/api/history?revision=%ff","/api/history?revision=\nx","/app.js?x=1","/api/history#fragment","/api/history?revision=x=1\r"]
        for value in routes:
            with self.subTest(value=value),self.assertRaises(a.AdapterError):s.parse_route(value)
    def test_host_origin_headers(self):
        def hdr(**pairs):
            msg=Message()
            for k,v in pairs.items():msg[k]=str(v)
            return msg
        port=8888;valid=hdr(Host="127.0.0.1:8888")
        s.validate_headers(valid,port)
        s.validate_headers(hdr(Host="127.0.0.1:8888",Origin="http://127.0.0.1:8888",**{"Sec-Fetch-Site":"same-origin"}),port)
        candidates=[hdr(Host="evil.example"),hdr(Host="127.0.0.1:8888",Origin="https://evil.example"),
                    hdr(Host="127.0.0.1:8888",**{"Sec-Fetch-Site":"cross-site"}),hdr(Host="127.0.0.1:8888",**{"Content-Length":"1"}),
                    hdr(Host="127.0.0.1:8888",**{"Transfer-Encoding":"chunked"}),hdr(Host="127.0.0.1:8888",Expect="100-continue")]
        valid["Host"]="127.0.0.1:8888";candidates.append(valid)
        for h in candidates:
            with self.subTest(h=h),self.assertRaises(a.AdapterError):s.validate_headers(h,port)

class ProcessCaps(unittest.TestCase):
    def test_timeout_and_output_bounds_non_pebble_python(self):
        env={"PATH":"/usr/bin:/bin","LC_ALL":"C.UTF-8"}
        py=os.path.realpath(sys.executable)
        cwd=Path(tempfile.gettempdir())
        self.assertEqual(a.bounded_process([py,"-c","print('ok')"],cwd,env),(b"ok\n",b""))
        for script,kwargs,code in (("print('X'*2000)",{"stdout_limit":32},"output_limit"),
                ("import sys;sys.stderr.write('Y'*2000)",{"stderr_limit":32},"output_limit"),
                ("import time;time.sleep(5)",{"timeout":.08},"native_timeout"),
                ("raise SystemExit(3)",{},"native_refused")):
            with self.subTest(code=code),self.assertRaises(a.AdapterError) as cm:a.bounded_process([py,"-c",script],cwd,env,**kwargs)
            self.assertEqual(cm.exception.code,code)

class FixtureBoundary(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix="studio-unit-")
        self.addCleanup(self.temp.cleanup)
        self.here=Path(self.temp.name);self.runtime=self.here/"runtime";self.runtime.mkdir(mode=0o700)
        self.ident="1"*32;self.base=self.runtime/("fixture-"+self.ident);self.base.mkdir(mode=0o700)
        self.repo=self.base/"repo";self.bin=self.base/"bin";self.home=self.base/"home"
        for d in (self.repo,self.bin,self.home,self.repo/".pebble"):d.mkdir(mode=0o700)
        reconcile_fixture.write_fixture(self.base)
        self.expected={name:hashlib.sha256(name.encode()).hexdigest() for name in a.BUNDLE_EXPECTED}
        for name in self.expected:
            f=self.bin/name;f.write_bytes(name.encode());f.chmod(0o700)
        self.head={"branch":"heads/main","commit":ID0,"state":"committed"}
        self.leaf=values(0)["src/scene.txt"]
        self.doc={"schema":a.SCHEMA,"fixture_id":self.ident,"source_revision":a.SOURCE_REVISION,"bundle_sha256":self.expected,
                  "head":self.head,"history":[ID0,ID1],"paths":list(a.FIXTURE_PATHS),
                  "expected_leaves":{ID0:expected_at(1),ID1:expected_at(0)}}
        (self.base/"manifest.json").write_text(json.dumps(self.doc))
        self.calls=[]
        self.patch=patch.multiple(a,HERE=self.here,RUNTIME=self.runtime,BUNDLE_EXPECTED=self.expected,STRUCTURED_BUNDLE_QUALIFIED=True)
        self.patch.start();self.addCleanup(self.patch.stop)
    def runner(self,argv,cwd,env):
        self.calls.append(argv)
        if argv[1]=="inspect-page":
            self.assertEqual(argv[0],str(self.bin/"pebble-reconcile-preview"));self.assertEqual(argv[2],str(self.base/"reconcile-repo"))
            return wire_page(*argv[3:6],*map(int,argv[6:])),b""
        if argv[1]=="head":out=f"heads/main\t{ID0}\n"
        elif argv[1]=="list-refs":out=f"heads/main\t{ID0}\n"
        elif argv[1]=="history":out=f"{ID0}\n{ID1}\n" if argv[3]==ID0 else f"{ID1}\n"
        elif argv[1] in ("log","show") and len(argv)==4:out=f"commit {argv[3]}\n"
        elif argv[1]=="commit-meta":
            rev=argv[3];tree="pv2:tree:sha256:"+hashlib.sha256(rev.encode()).hexdigest();parents=[ID1] if rev==ID0 else []
            ident="author-hex\t61\nemail-hex\t62\nseconds-bits\t0\nnanos\t0\noffset\t+0000\nmessage-hex\t\ncommitter-hex\t\ncommitter-email-hex\t\n"
            out=f"schema\tpebble-commit-meta-v1\nrevision\t{rev}\ntree\t{tree}\nparents\t{len(parents)}\n"+"".join("parent\t"+p+"\n" for p in parents)+ident
        elif argv[1]=="tree-page":
            rev=argv[3];start,limit=map(int,argv[4:]);facts=self.doc["expected_leaves"][rev];paths=sorted(facts)
            c=min(limit,len(paths)-start);next_=start+c if start+c<len(paths) else "none"
            tree="pv2:tree:sha256:"+hashlib.sha256(rev.encode()).hexdigest()
            out=f"schema\tpebble-tree-page-v1\nrevision\t{rev}\ntree\t{tree}\ntotal\t{len(paths)}\nstart\t{start}\ncount\t{c}\nnext\t{next_}\n"
            for p in paths[start:start+c]:
                f=facts[p];out+=f"entry\t{p.encode().hex()}\t0\tpv2:manifest:sha256:{f['sha256']}\t{f['byte_length']}\n"
        elif argv[1]=="review-page":
            base,target=argv[3:5];start,limit=map(int,argv[5:]);aa=self.doc["expected_leaves"][base];bb=self.doc["expected_leaves"][target]
            paths=sorted(p for p in aa if aa[p]!=bb[p]);c=min(limit,len(paths)-start);next_=start+c if start+c<len(paths) else "none"
            at="pv2:tree:sha256:"+hashlib.sha256(base.encode()).hexdigest();bt="pv2:tree:sha256:"+hashlib.sha256(target.encode()).hexdigest()
            out=f"schema\tpebble-review-page-v1\nbase\t{base}\ntarget\t{target}\nbase-tree\t{at}\ntarget-tree\t{bt}\ntotal\t{len(paths)}\nunchanged\t{len(aa)-len(paths)}\nstart\t{start}\ncount\t{c}\nnext\t{next_}\n"
            for p in paths[start:start+c]:
                def fact(x):
                    return f"0\tpv2:manifest:sha256:{x['sha256']}\t{x['byte_length']}\t{x['sha256']}"
                out+=f"change\t{p.encode().hex()}\tcontent\t{fact(aa[p])}\t{fact(bb[p])}\n"
        elif argv[1]=="diff":out='diff --pebble "'+argv[6]+'"\n' if len(argv)==7 else "diff --pebble README.md\n"
        elif argv[1]=="show" and len(argv)==6:return values(1 if argv[3]==ID0 else 0)[argv[5]],b""
        else:raise AssertionError(argv)
        return out.encode(),b""
    def test_read_entry_allowlist(self):
        f=a.ReadOnlyFixture(self.ident,self.runner)
        self.assertEqual(f.metadata()["history_newest_first"],[ID0,ID1])
        self.assertEqual(f.history(ID1)["history_newest_first"],[ID1])
        self.assertEqual(f.log(ID0)["revision"],ID0)
        self.assertEqual(f.show_commit(ID1)["revision"],ID1)
        self.assertEqual(f.diff(ID1,ID0)["base"],ID1)
        self.assertEqual(f.file(ID1,"src/scene.txt")["text"],self.leaf.decode())
        self.assertTrue(self.calls)
        for argv in self.calls:
            self.assertEqual(argv[0],str(self.bin/"pebble-blood"))
            self.assertEqual(argv[2],str(self.repo))
            self.assertIn(argv[1],a.ROUTED)
        count=len(self.calls)
        for fn,args in ((f._command,("add",())),(f._command,("diff",())),(f._command,("show",(ID0,"--","../oops"))),
                        (f.log,(ID0+"~1",)),(f.diff,(REAL_IDS[2],ID0)),(f.file,(ID0,"../secret"))):
            with self.subTest(args=args),self.assertRaises(a.AdapterError):fn(*args)
        self.assertEqual(count,len(self.calls))
    def test_review_exact_read_routes_and_large_refusal(self):
        f=a.ReadOnlyFixture(self.ident,self.runner)
        page=f.review_page(ID1,ID0,"0","2")
        self.assertEqual(page["total"],4);self.assertEqual(page["unchanged"],1);self.assertIsNone(page["same_content_candidates"])
        page2=f.review_page(ID1,ID0,"2","2")
        self.assertEqual(page2["entries"][-1]["preview_policy"],"metadata-only-large")
        self.assertEqual(f.review_patch(ID1,ID0,"assets/harbor-light.bin")["path"],"assets/harbor-light.bin")
        count=sum(x[1]=="diff" for x in self.calls)
        for args in [(ID1,ID0,"z/large-asset.bin"),(ID1,ID0,"README.md"),(ID1,ID0,"../secret"),(ID0,ID0,"src/scene.txt")]:
            with self.assertRaises(a.AdapterError):f.review_patch(*args)
        self.assertEqual(sum(x[1]=="diff" for x in self.calls),count)
        for args in [(ID1,ID0,"00","2"),(ID1,ID0,"0","65"),("HEAD",ID0,"0","2")]:
            with self.assertRaises(a.AdapterError):f.review_page(*args)
        self.assertEqual(s.parse_route(f"/api/review-page?target={ID0}&base={ID1}&start=0&limit=2"),("/api/review-page",(ID1,ID0,"0","2")))
        with self.assertRaises(a.AdapterError):s.parse_route(f"/api/review-page?target={ID0}&base={ID1}&start=0&limit=2&limit=3")
    def test_conflict_fixture_only_read_and_helper_pin(self):
        f=a.ReadOnlyFixture(self.ident,self.runner)
        ids=reconcile_fixture.graph()["ids"];b,l,r=ids["base"],ids["left"],ids["right"]
        d=f.conflict_page(b,l,r,"0","4")
        self.assertEqual(d["conflicts"],3);self.assertEqual(d["namespace_conflicts"],4)
        self.assertTrue(any(e["fixture_binary_example"] for e in d["entries"]))
        count=len(self.calls)
        for args in ((l,l,r,"0","2"),(b,l,l,"0","2"),(b,l,r,"0","65"),(b,l,r,"00","2"),("HEAD",l,r,"0","2")):
            with self.assertRaises(a.AdapterError):f.conflict_page(*args)
        self.assertEqual(len(self.calls),count)
        self.assertEqual(s.parse_route(f"/api/conflict-page?left={l}&right={r}&base={b}&start=0&limit=4"),("/api/conflict-page",(b,l,r,"0","4")))
        with self.assertRaises(a.AdapterError):s.parse_route(f"/api/conflict-page?left={l}&right={r}&base={b}&start=0&limit=4&repo=/etc")
        helper=self.bin/"pebble-reconcile-preview";replacement=self.bin/"replacement";replacement.write_bytes(helper.read_bytes());replacement.chmod(0o700);os.replace(replacement,helper)
        with self.assertRaises(a.AdapterError):f.conflict_page(b,l,r,"0","4")
        self.assertEqual(len(self.calls),count)
    def test_pre_post_pin_replaced_identical_bytes_refused(self):
        f=a.ReadOnlyFixture(self.ident,self.runner)
        exe=self.bin/"pv2-codec";replacement=self.bin/"replacement"
        replacement.write_bytes(exe.read_bytes());replacement.chmod(0o700);os.replace(replacement,exe)
        with self.assertRaises(a.AdapterError):f.current()
        self.assertEqual(self.calls,[])
    def test_root_symlink_refused(self):
        actual=self.repo.with_name("actual");self.repo.rename(actual);self.repo.symlink_to(actual,target_is_directory=True)
        with self.assertRaises(a.AdapterError):a.ReadOnlyFixture(self.ident,self.runner)
    def test_native_bad_output_and_stderr_fail(self):
        f=a.ReadOnlyFixture(self.ident,lambda *args:(b"nonsense\n",b""))
        with self.assertRaises(a.AdapterError):f.current()
        f=a.ReadOnlyFixture(self.ident,lambda *args:(f"heads/main\t{ID0}\n".encode(),b"warning"))
        with self.assertRaises(a.AdapterError):f.current()
    def test_expected_leaf_forgery_refused(self):
        self.doc["expected_leaves"][ID0]["README.md"]["sha256"]="0"*64
        (self.base/"manifest.json").write_text(json.dumps(self.doc))
        with self.assertRaises(a.AdapterError):a.ReadOnlyFixture(self.ident,self.runner)
    def test_fixture_id_cannot_escape(self):
        for identifier in ("../../etc","/tmp/x","fixture-"+self.ident,"f"*31):
            with self.subTest(identifier=identifier),self.assertRaises(a.AdapterError):a.fixture_dir(identifier)

if __name__=="__main__":unittest.main(verbosity=2)
