import unittest
from review import *
C="pv2:commit:sha256:"+"1"*64
P="pv2:commit:sha256:"+"2"*64
T="pv2:tree:sha256:"+"3"*64
U="pv2:tree:sha256:"+"4"*64
M="pv2:manifest:sha256:"+"5"*64
N="pv2:manifest:sha256:"+"6"*64
A="a"*64;B="b"*64
def sidewire(mode,id,length,sha):return f"{mode}\t{id}\t{length}\t{sha}"
ABS="-\t-\t-\t-"
def row(path,kind,a,b):return f"change\t{path.encode().hex()}\t{kind}\t{a}\t{b}\n"
def page(entries,start=0,total=None,unchanged=1,next_="none",base=C,target=P,old_tree=T,new_tree=U):
    if total is None:total=len(entries)
    return (f"schema\tpebble-review-page-v1\nbase\t{base}\ntarget\t{target}\nbase-tree\t{old_tree}\ntarget-tree\t{new_tree}\ntotal\t{total}\nunchanged\t{unchanged}\nstart\t{start}\ncount\t{len(entries)}\nnext\t{next_}\n"+"".join(entries)).encode()
class Review(unittest.TestCase):
    def test_all_classes(self):
        old=sidewire(0,M,10,A);new=sidewire(0,N,11,B);same=sidewire(0,N,10,A);mode=sidewire(1,M,10,A)
        pairs=[("a","added",ABS,new),("b","removed",old,ABS),("c","content",old,new),("d","content+mode",old,sidewire(1,N,11,B)),("e","mode",old,mode),("f","representation",old,same),("g/π space","representation+mode",old,sidewire(1,N,10,A))]
        d=parse(page([row(*x) for x in pairs]),C,P,0,7)
        self.assertEqual([e["change"] for e in d["entries"]],[x[1] for x in pairs])
    def test_page_bounds_and_empty(self):
        x=row("a","added",ABS,sidewire(0,M,2,A))
        d=parse(page([x],total=2,next_=1),C,P,0,1);self.assertEqual(d["next"],1)
        self.assertEqual(parse(page([],start=2,total=2),C,P,2,1)["entries"],[])
        self.assertEqual(parse(page([],base=C,target=C,new_tree=T),C,C,0,2)["total"],0)
        with self.assertRaises(Invalid):parse(page([],start=3,total=2),C,P,3,1)
        with self.assertRaises(Invalid):parse(page([x],next_=1),C,P,0,1)
    def test_policy_and_exact_large_values(self):
        a=sidewire(0,M,65536,A);b=sidewire(0,N,65537,B);c=sidewire(2,M,65536,A)
        d=parse(page([row("a","content",a,b),row("b","mode",a,c),row("c","added",ABS,a),row("d","added",ABS,sidewire(0,N,2**63-1,B))]),C,P,0,4)
        self.assertEqual([e["preview_policy"] for e in d["entries"]],["metadata-only-large","metadata-only-link","bounded-native-patch","metadata-only-large"])
        self.assertEqual(d["entries"][-1]["new"]["length"],str(2**63-1))
    def test_matching_is_not_rename(self):
        x=sidewire(0,M,2,A);y=sidewire(0,N,2,A)
        d=parse(page([row("a","removed",x,ABS),row("b","added",ABS,y),row("c","added",ABS,y)]),C,P,0,3)
        self.assertEqual(same_content_candidates(d["entries"]),[{"removed":["a"],"added":["b","c"],"ambiguous":True}])
        d=parse(page([row("a","removed",x,ABS),row("b","added",ABS,y)]),C,P,0,2)
        self.assertFalse(same_content_candidates(d["entries"])[0]["ambiguous"])
    def test_fail_closed(self):
        a=sidewire(0,M,2,A);b=sidewire(0,N,2,B)
        for rows_ in ([row("a","added",a,b)],[row("a","unchanged",a,a)],[row("a","content",a,sidewire(0,M,2,B))],[row("b","added",ABS,b),row("a","removed",a,ABS)],[row("a","added",ABS,b),row("a","removed",a,ABS)],[row("../x","added",ABS,b)],[row("a","content",ABS,ABS)],[row("a","added",ABS,sidewire(4,M,2,A))],[row("a","added",ABS,sidewire(0,M,2,"B"*64))]):
            with self.assertRaises(Invalid):parse(page(rows_),C,P,0,len(rows_))
        for raw in (page([row("a","added",ABS,a)],old_tree=T,new_tree=T),page([row("a","added",ABS,a)],base=P),page([row("a","added",ABS,a)])+b"extra\trow\n",page([row("a","added",ABS,a)],total=20000,unchanged=1,next_=1)):
            with self.assertRaises(Invalid):parse(raw,C,P,0,1)
    def test_file_directory_transition_distinct_paths(self):
        a=sidewire(0,M,2,A);d=parse(page([row("a","removed",a,ABS),row("a/b","added",ABS,a)]),C,P,0,2)
        self.assertEqual([e["path"] for e in d["entries"]],["a","a/b"])
if __name__=="__main__":unittest.main()
