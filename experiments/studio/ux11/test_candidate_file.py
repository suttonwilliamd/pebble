"""Strict source boundary tests, no actual native process or HTTP listener."""
import hashlib,re,unittest
import candidate_file as cf,native_resolution as n,structured as st,server,reconcile_fixture
from test_native_review_directory import raw_data
CHOICES={"base":"b","left":"l","right":"r","delete":"d"}
def recipe(choices):return "".join(CHOICES[choices[k]] for k in sorted(choices))
def wire(base,left,right,path,c,s,data):
    return ("schema\tpebble-studio-candidate-file-v1\n"+f"base\t{base}\nleft\t{left}\nright\t{right}\nplan-digest\t{c['plan_digest']}\nfacts-sha256\t{c['facts_sha256']}\ncandidate-tree\t{c['candidate_tree']}\npath-hex\t{path.encode().hex()}\nvariant\t"+",".join([s["manifest"],s["kind"],s["length"],s["sha256"]])+"\nbytes-hex\t"+data.hex()+"\n").encode()
class CandidateFile(unittest.TestCase):
    def setUp(self):
        h,_=n.facts();self.triple=tuple(h[k] for k in ("base","left","right"));self.recipe=recipe(n.COMPLETE);self.path="README.md";self.raw,self.c,self.s=cf.recipe_plan(*self.triple,self.recipe,self.path);self.data=raw_data(reconcile_fixture.graph(),self.s);self.w=wire(*self.triple,self.path,self.c,self.s,self.data)
    def test_exact(self):
        self.assertEqual(self.raw,n.artifact(n.COMPLETE));d=cf.parse(self.w,*self.triple,self.path,self.c,self.s);self.assertEqual(bytes.fromhex(d["bytes_hex"]),self.data);self.assertEqual(d["selected"],self.s)
    def test_strict_recipe(self):
        for choice in ("",self.recipe+"d","xxxxxxx","blrdblx","lldrddD"):
            with self.subTest(choice=choice),self.assertRaises(st.Invalid):cf.recipe_plan(*self.triple,choice,self.path)
        for path in ("../x","deleted.txt","assets","unknown"):
            with self.subTest(path=path),self.assertRaises(st.Invalid):cf.recipe_plan(*self.triple,self.recipe,path)
        for triple in (("HEAD",*self.triple[1:]),(self.triple[0],self.triple[1],self.triple[1]),(self.triple[1],*self.triple[1:])):
            with self.assertRaises(st.Invalid):cf.recipe_plan(*triple,self.recipe,self.path)
    def test_reverse_recipe_exact(self):
        b,l,r=self.triple;choices={p:{"left":"right","right":"left"}.get(v,v) for p,v in n.COMPLETE.items()};raw,c,s=cf.recipe_plan(b,r,l,recipe(choices),self.path)
        self.assertEqual(raw,n.artifact(choices,True));self.assertEqual(s,self.s)
    def test_bad_wire(self):
        for w in (self.w[:-1],self.w+b"extra\tx\n",self.w.replace(b"schema\t",b"bad\t",1),self.w.replace(b"706c616e",b"x",1)+b"\n",self.w.replace(b"bytes-hex\t",b"bytes-hex\t00"),self.w.replace(self.c["candidate_tree"].encode(),b"pv2:tree:sha256:"+b"0"*64),self.w.replace(self.path.encode().hex().encode(),b"2e2e2f61"),self.w.replace(self.c["plan_digest"].encode(),b"0"*64),self.w.replace(self.s["sha256"].encode(),b"0"*64),self.w.replace(b"bytes-hex\t",b"bytes-hex\tGG")):
            with self.assertRaises(st.Invalid):cf.parse(w,*self.triple,self.path,self.c,self.s)
    def test_binary_rejected_independently(self):
        _,c,s=cf.recipe_plan(*self.triple,self.recipe,"assets/mesh.bin");data=raw_data(reconcile_fixture.graph(),s)
        with self.assertRaises(st.Invalid):cf.parse(wire(*self.triple,"assets/mesh.bin",c,s,data),*self.triple,"assets/mesh.bin",c,s)
    def test_get_route_exact(self):
        from urllib.parse import urlencode
        q=dict(zip(("base","left","right"),self.triple));q.update(recipe=self.recipe,path=self.path);url="/api/candidate-file?"+urlencode(q)
        self.assertEqual(server.parse_route(url),("/api/candidate-file",(*self.triple,self.recipe,self.path)))
        for path in (url+"&repo=/etc",url+"&path=x","/api/candidate-file","/api/candidate-file?path=x","/api/native-read"):
            with self.assertRaises(Exception):server.parse_route(path)
if __name__=="__main__":unittest.main()
