import unittest
import conflict as c
import reconcile_fixture as f
from structured import Invalid

def wire_variant(x):
    if x is None:return "-"
    return f"{x['manifest']},{x['kind']},{x['length']},{x['sha256']}"
def wire_page(base,left,right,start=0,limit=64):
    g=f.graph();ids=g["ids"];assert base==ids["base"] and {left,right}=={ids["left"],ids["right"]}
    paths=sorted(g["dispositions"],key=lambda p:p.encode());left_is_right=left==ids["right"]
    correct={"take-target":"take-topic","take-topic":"take-target"} if left_is_right else {}
    count=min(limit,len(paths)-start);next_=start+count if start+count<len(paths) else "none"
    out=f"schema\tpebble-conflict-page-v1\nstrategy\tpath-three-way-v1\nbase-policy\tverified-unique-maximal-common-ancestor\nbase\t{base}\nleft\t{left}\nright\t{right}\nbase-tree\t{g['trees'][base]}\nleft-tree\t{g['trees'][left]}\nright-tree\t{g['trees'][right]}\nrelation\tdivergent\noutcome\tconflicts\ntotal\t{len(paths)}\nconflicts\t3\nnamespace-conflicts\t4\nunchanged\t2\ncollision-groups\t2\nstart\t{start}\ncount\t{count}\nnext\t{next_}\n"
    for path in paths[start:start+count]:
        old=g["entries"][base].get(path);a=g["entries"][left].get(path);b=g["entries"][right].get(path)
        kind=g["dispositions"][path];disp=correct.get(kind,kind)
        choice=None if disp in ("conflict","namespace-conflict") else c.decision(old,a,b)[1]
        out+="\t".join(["path",path.encode().hex(),disp,wire_variant(old),wire_variant(a),wire_variant(b),wire_variant(choice)])+"\n"
    return out.encode()
class Conflict(unittest.TestCase):
    def setUp(self):
        self.g=f.graph();self.ids=self.g["ids"];self.b=self.ids["base"];self.l=self.ids["left"];self.r=self.ids["right"]
    def test_all_decisions(self):
        d=c.parse(wire_page(self.b,self.l,self.r),self.b,self.l,self.r,0,64)
        self.assertEqual(dict((e["path"],e["decision"]) for e in d["entries"]),self.g["dispositions"])
        rows={e["path"]:e for e in d["entries"]}
        self.assertEqual(rows["representation.txt"]["left_delta"],"representation");self.assertEqual(rows["representation.txt"]["decision"],"unchanged")
        self.assertEqual(rows["mode.txt"]["left_delta"],"mode");self.assertEqual(rows["mode.txt"]["right_delta"],"content")
        self.assertIsNone(rows["deleted.txt"]["left"]);self.assertIsNone(rows["deleted.txt"]["candidate"])
        self.assertEqual(rows["left-only.txt"]["candidate"],rows["left-only.txt"]["left"])
        self.assertEqual(rows["right-only.txt"]["candidate"],rows["right-only.txt"]["right"])
        self.assertIsNone(rows["collision"]["candidate"]);self.assertIsNone(rows["collision/child"]["candidate"])
    def test_paging_reverse(self):
        d=c.parse(wire_page(self.b,self.l,self.r,0,4),self.b,self.l,self.r,0,4);self.assertEqual(d["next"],4)
        d=c.parse(wire_page(self.b,self.r,self.l,4,4),self.b,self.r,self.l,4,4);self.assertEqual(d["start"],4)
        d=c.parse(wire_page(self.b,self.r,self.l),self.b,self.r,self.l,0,64)
        rows={e["path"]:e for e in d["entries"]};self.assertEqual(rows["left-only.txt"]["decision"],"take-topic")
        self.assertEqual(rows["right-only.txt"]["decision"],"take-target")
    def test_invalid(self):
        good=wire_page(self.b,self.l,self.r)
        for raw in (good.replace(b"conflicts\t3",b"conflicts\t300"),good.replace(b"base-policy\tverified-unique-maximal-common-ancestor",b"base-policy\tguess"),good.replace(b"namespace-conflicts\t4",b"namespace-conflicts\t0"),good.replace(b"\ttake-target\t",b"\ttake-topic\t"),good.replace(b"\tconflict\t",b"\tunchanged\t"),good+b"bad\trow\n",good.replace(b"collision-groups\t2",b"collision-groups\t0"),good.replace(b"start\t0",b"start\t00"),good.replace(b"relation\tdivergent",b"relation\tequal")):
            with self.assertRaises(Invalid):c.parse(raw,self.b,self.l,self.r,0,64)
        with self.assertRaises(Invalid):c.parse(good,self.l,self.b,self.r,0,64)
    def test_empty_eof(self):
        d=c.parse(wire_page(self.b,self.l,self.r,12,4),self.b,self.l,self.r,12,4)
        self.assertEqual(d["entries"],[])
    def test_no_false_manifest_equality(self):
        a=self.g["entries"][self.b]["representation.txt"];b=self.g["entries"][self.l]["representation.txt"]
        self.assertNotEqual(a["manifest"],b["manifest"]);self.assertTrue(c.semantic_equal(a,b));self.assertEqual(c.decision(a,b,a),("unchanged",b))
if __name__=="__main__":unittest.main()
