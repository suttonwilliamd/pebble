import unittest
from structured import *
C="pv2:commit:sha256:"+"1"*64
P="pv2:commit:sha256:"+"2"*64
T="pv2:tree:sha256:"+"3"*64
M="pv2:manifest:sha256:"+"4"*64
def h(t):return t.encode().hex()
def row(p,mode=0,size=2):return f"entry\t{h(p)}\t{mode}\t{M}\t{size}\n"
def page(start,total,entries,next_offset):
    return (f"schema\tpebble-tree-page-v1\nrevision\t{C}\ntree\t{T}\ntotal\t{total}\nstart\t{start}\ncount\t{len(entries)}\nnext\t{next_offset}\n"+"".join(entries)).encode()
def meta():
    return (f"schema\tpebble-commit-meta-v1\nrevision\t{C}\ntree\t{T}\nparents\t1\nparent\t{P}\nauthor-hex\t{h('Málaga')}\nemail-hex\t{h('a@b')}\nseconds-bits\t18446744073709551615\nnanos\t999999999\noffset\t-0000\nmessage-hex\t{h('line 1'+chr(10)+'line 2')}\ncommitter-hex\t\ncommitter-email-hex\t\n").encode()
class Tests(unittest.TestCase):
    def test_exact_meta(self):
        d=commit(meta(),C);self.assertEqual(d["parents"],[P]);self.assertEqual(d["message"],"line 1\nline 2");self.assertEqual(d["seconds_bits"],str(2**64-1));self.assertEqual(d["offset"],"-0000")
    def test_meta_invalid(self):
        for b in (meta().replace(P.encode(),C.encode()),meta().replace(b"999999999",b"1000000000"),meta().replace(b"-0000",b"+2460"),meta()+b"extra\trow\n",meta().replace(b"parents\t1",b"parents\t01"),meta().replace(b"committer-hex\t\n",b"committer-hex\t61\n")):
            with self.assertRaises(Invalid):commit(b,C)
    def test_paths_and_modes(self):
        names=["A/space name", "B/π.txt","C/symlink","D/dirlink"]
        d=tree_page(page(0,4,[row(x,i,2**63-1) for i,x in enumerate(names)],"none"),C,0,4)
        self.assertEqual([e["path"] for e in d["entries"]],names);self.assertEqual([e["kind"] for e in d["entries"]],list(MODE))
    def test_page_bounds(self):
        a=tree_page(page(0,4,[row("a"),row("b")],2),C,0,2)
        b=tree_page(page(2,4,[row("c"),row("d")],"none"),C,2,2)
        self.assertEqual(a["next"],2);self.assertIsNone(b["next"])
        self.assertEqual(tree_page(page(4,4,[],"none"),C,4,2)["entries"],[])
        self.assertEqual(tree_page(page(0,0,[],"none"),C,0,1)["entries"],[])
    def test_malformed(self):
        for entries in ([row("a"),row("a")],[row("b"),row("a")],[row("a"),row("a/b")],[row("../x"),row("b")],[row("A/.PeBbLe/x"),row("b")],[row("a",4),row("b")],[row("a",0,2**63),row("b")]):
            with self.assertRaises(Invalid):tree_page(page(0,2,entries,"none"),C,0,2)
        for raw in (page(0,2,[row("a"),row("b")],1),page(0,2,[row("a")],"none"),page(0,2,[row("a"),row("b")],"none").replace(M.encode(),T.encode())):
            with self.assertRaises(Invalid):tree_page(raw,C,0,2)
if __name__=="__main__":unittest.main()
