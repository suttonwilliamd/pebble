"""Strict native MR01 paginated preview wire parser; never performs merge."""
from structured import Invalid,need,typ,number,path,rows,field,MODE
import review
import re
MAX_PATHS=30000
DECISIONS=("unchanged","same-change","take-target","take-topic","conflict","namespace-conflict")
def semantic_equal(a,b):
    if a is None or b is None:return a is None and b is None
    return (a["mode"],a["length"],a["sha256"])==(b["mode"],b["length"],b["sha256"])
def decision(base,left,right):
    if semantic_equal(left,right):return ("unchanged" if semantic_equal(left,base) else "same-change"),left
    if semantic_equal(left,base):return "take-topic",right
    if semantic_equal(right,base):return "take-target",left
    return "conflict",None
def variant(v):
    if v=="-":return None
    pieces=v.split(",");need(len(pieces)==4)
    ident,kind,sz,h=pieces;need(kind in MODE and re.fullmatch("[0-9a-f]{64}",h))
    return {"manifest":typ(ident,"manifest"),"mode":MODE.index(kind),"kind":kind,"length":str(number(sz,2**63-1)),"sha256":h}
def delta(a,b):
    if a is None and b is None:return "unchanged"
    return review.classify(a,b)
def parse(raw,base,left,right,start,limit):
    need(type(start) is int and type(limit) is int and 0<=start<=MAX_PATHS and 1<=limit<=64)
    rs=rows(raw);need(field(rs,"schema")=="pebble-conflict-page-v1" and field(rs,"strategy")=="path-three-way-v1" and field(rs,"base-policy")=="verified-unique-maximal-common-ancestor")
    b=typ(field(rs,"base"),"commit");l=typ(field(rs,"left"),"commit");r=typ(field(rs,"right"),"commit")
    need((b,l,r)==(typ(base,"commit"),typ(left,"commit"),typ(right,"commit")))
    bt=typ(field(rs,"base-tree"),"tree");lt=typ(field(rs,"left-tree"),"tree");rt=typ(field(rs,"right-tree"),"tree")
    relation=field(rs,"relation")
    need(relation==("equal" if l==r else "fast-forward" if b==l else "already-integrated" if b==r else "divergent"))
    outcome=field(rs,"outcome")
    total=number(field(rs,"total"),MAX_PATHS);conflicts=number(field(rs,"conflicts"),MAX_PATHS);ns=number(field(rs,"namespace-conflicts"),MAX_PATHS);unchanged=number(field(rs,"unchanged"),MAX_PATHS)
    groups=number(field(rs,"collision-groups"),2*MAX_PATHS)
    need(conflicts+ns+unchanged<=total and (ns>0)==(groups>0) and outcome==("conflicts" if conflicts+ns else "path-level-clean"))
    off=number(field(rs,"start"),MAX_PATHS);count=number(field(rs,"count"),64);next_raw=field(rs,"next")
    n=None if next_raw=="none" else number(next_raw,MAX_PATHS)
    need(off==start and off<=total and count==min(limit,total-start) and n==(start+count if start+count<total else None) and len(rs)==count)
    ans=[];prev=None
    for row in rs:
        need(len(row)==7 and row[0]=="path" and row[2] in DECISIONS)
        p=path(row[1]);need(all(32<=ord(c)<=126 for c in p));encoded=p.encode();need(prev is None or prev<encoded);prev=encoded
        disp=row[2];old,a,z,selected=map(variant,row[3:7])
        need(any(x is not None for x in (old,a,z)))
        expected,choice=decision(old,a,z)
        if disp=="namespace-conflict":need(groups>0 and ns>0 and selected is None and (choice is not None or expected=="conflict"))
        else:need(disp==expected and selected==choice)
        ans.append({"path":p,"decision":disp,"base":old,"left":a,"right":z,"candidate":selected,"left_delta":delta(old,a),"right_delta":delta(old,z)})
    need(sum(x["decision"]=="conflict" for x in ans)<=conflicts and sum(x["decision"]=="namespace-conflict" for x in ans)<=ns and sum(x["decision"]=="unchanged" for x in ans)<=unchanged)
    return {"base":base,"left":left,"right":right,"base_tree":bt,"left_tree":lt,"right_tree":rt,"base_policy":"verified-unique-maximal-common-ancestor","strategy":"path-three-way-v1","relation":relation,"outcome":outcome,"total":total,"conflicts":conflicts,"namespace_conflicts":ns,"unchanged":unchanged,"collision_groups":groups,"start":start,"count":count,"next":n,"entries":ans}
