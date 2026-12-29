"""Source-only tests: fake native runner, disposable metadata and mocked pins.
No server listener, no real Pebble binary execution or user repository.
"""
import email.message,hashlib,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import adapter as a,local_review as lr,server,native_resolution as nr,candidate_oracle as co,structured as st
from test_conflict import wire_page
from test_candidate_file import wire,recipe
from test_native_review_directory import raw_data
import reconcile_fixture

class LocalReviewSource(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix="ux11-source-",dir=Path(__file__).parent);self.addCleanup(self.tmp.cleanup)
        self.parent=Path(self.tmp.name);self.repo=self.parent/"local-project";self.repo.mkdir();self.meta=self.repo/".pebble";self.meta.mkdir();(self.meta/"objects").mkdir();(self.meta/"refs").mkdir();(self.meta/"format").write_text("synthetic only")
        self.bundle=self.parent/"bundle";self.bundle.mkdir();self.helper=self.bundle/"pebble-reconcile-preview";self.helper.write_bytes(b"mock not executable")
        self.h,self.entries=nr.facts();self.triple=tuple(self.h[k] for k in ("base","left","right"));self.calls=[];self.pinpatch=patch.object(a,"read_pinned_file",return_value=(b"mock",(1,2,3)));self.pinpatch.start();self.addCleanup(self.pinpatch.stop)
    def runner(self,argv,cwd,env):
        self.calls.append(argv);self.assertEqual(argv[0],str(self.helper));self.assertEqual(argv[2],str(self.repo));self.assertEqual(tuple(argv[3:6]),self.triple);self.assertEqual(cwd,self.repo);self.assertEqual(env["HOME"],"/nonexistent")
        if argv[1]=="inspect-page":return wire_page(*self.triple,int(argv[6]),int(argv[7])),b""
        self.assertEqual(argv[1],"preview-resolution-file-inline");self.assertEqual(argv[6].encode(),nr.artifact(nr.COMPLETE));p=argv[7];raw,c,s=lr.plan_for(self.h,self.entries,recipe(nr.COMPLETE),p);return wire(*self.triple,p,c,s,raw_data(reconcile_fixture.graph(),s)),b""
    def launch(self):return lr.LocalReview(str(self.repo),*self.triple,self.runner,self.bundle)
    def test_exact_and_nonmutation(self):
        before=(self.meta/"format").read_bytes();x=self.launch();meta=x.metadata();self.assertEqual(meta['mode'],'local-review');self.assertNotIn(str(self.repo),str(meta));self.assertEqual(x.conflict_page(*self.triple,"4","4")["count"],4);d=x.candidate_file(*self.triple,recipe(nr.COMPLETE),"README.md");self.assertEqual(bytes.fromhex(d["bytes_hex"]),b"common\n");self.assertEqual((self.meta/"format").read_bytes(),before)
    def test_no_arbitrary_revision_path_or_verb(self):
        x=self.launch();n=len(self.calls)
        for rev in (("HEAD",*self.triple[1:]),(self.triple[0],self.triple[2],self.triple[1])):
            with self.assertRaises(a.AdapterError):x.conflict_page(*rev,"0","4")
        with self.assertRaises(a.AdapterError):x.run("write", "bad")
        self.assertEqual(len(self.calls),n)
        for p in ("../format",".pebble/format","assets", "anything", "deleted.txt"):
            with self.assertRaises(a.AdapterError):x.candidate_file(*self.triple,recipe(nr.COMPLETE),p)
        self.assertFalse(any(c[1]=="preview-resolution-file-inline" for c in self.calls[n:]))
    def test_root_alias_and_foreign_mode(self):
        for name in ("relative",str(self.repo)+"/",str(self.repo/".."/"local-project"),"/"):
            with self.assertRaises(a.AdapterError):lr.LocalReview(name,*self.triple,self.runner,self.bundle)
        alias=self.parent/"alias";alias.symlink_to(self.repo,target_is_directory=True)
        with self.assertRaises(a.AdapterError):lr.LocalReview(str(alias),*self.triple,self.runner,self.bundle)
        self.repo.chmod(0o777)
        with self.assertRaises(a.AdapterError):self.launch()
        self.repo.chmod(0o700)
    def test_metadata_links_special_file_or_writable(self):
        for kind in ("symlink","hardlink","fifo","writable"):
            p=self.meta/"objects"/"bad"
            if kind=="symlink":p.symlink_to(self.meta/"format")
            elif kind=="hardlink":os.link(self.meta/"format",p)
            elif kind=="fifo":os.mkfifo(p)
            else:p.write_bytes(b"x");p.chmod(0o666)
            try:
                with self.assertRaises(a.AdapterError):self.launch()
            finally:p.unlink()
    def test_change_pin(self):
        x=self.launch();p=self.meta/"objects";p.rename(self.meta/"old");p.mkdir()
        with self.assertRaises(a.AdapterError):x.conflict_page(*self.triple,"0","4")
    def test_recipe_nonfixture_and_zero(self):
        h=dict(self.h);e=[dict(self.entries[0],path="custom/guide.txt",decision="unchanged")];v=e[0]["left"] or e[0]["right"];e[0].update(base=v,left=v,right=v,candidate=v);h.update(total=1,conflicts=0,namespace_conflicts=0,unchanged=1,collision_groups=0)
        raw,c,s=lr.plan_for(h,e,"none","custom/guide.txt");self.assertEqual(raw,nr.artifact_from_facts(h,e,{}));self.assertEqual(c['leaves'],1);self.assertEqual(s,v)
        with self.assertRaises(st.Invalid):lr.plan_for(h,e,"d","custom/guide.txt")
        e[0].update(decision="conflict",candidate=None);h.update(conflicts=1,unchanged=0)
        raw,c,s=lr.plan_for(h,e,"r","custom/guide.txt");self.assertEqual(s,v)
        for code in ("none","rr","R","", "x"):
            with self.assertRaises(st.Invalid):lr.plan_for(h,e,code,"custom/guide.txt")
    def test_session_token(self):
        good="d"*64
        for values in ([],["x"*64],[good,good],["é"*64],["d"*63]):
            headers=email.message.Message()
            for x in values:headers["X-Pebble-Session"]=x
            with self.assertRaises(a.AdapterError):server.validate_session(headers,good)
        headers=email.message.Message();headers["X-Pebble-Session"]=good;server.validate_session(headers,good)
    def test_read_route_boundary(self):
        from urllib.parse import urlencode
        v=dict(zip(("base","left","right"),self.triple));v.update(start="0",limit="4");target="/api/conflict-page?"+urlencode(v);self.assertEqual(server.parse_route(target),("/api/conflict-page",(*self.triple,"0","4")))
        for x in (target+"&repo=/etc",target+"&start=1",target+"&session="+"d"*64):
            with self.assertRaises(a.AdapterError):server.parse_route(x)
if __name__=="__main__":unittest.main()
