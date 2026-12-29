"""Strict parser for native versioned exact-pair review rows."""
from structured import Invalid,need,typ,number,path,base as _base,rows,field,MODE
import re
CHECKSUM=re.compile(r"[0-9a-f]{64}\Z")
MAX_PATHS=20000
PREVIEW_LIMIT=65536
def side(values):
    need(len(values)==4)
    if values==["-","-","-","-"]:return None
    mode=number(values[0],3);manifest=typ(values[1],"manifest");length=number(values[2],2**63-1)
    checksum=values[3];need(CHECKSUM.fullmatch(checksum))
    return {"mode":mode,"kind":MODE[mode],"manifest":manifest,"length":str(length),"sha256":checksum}
def classify(a,b):
    need(a is not None or b is not None)
    if a is None:return "added"
    if b is None:return "removed"
    same_bytes=(a["length"],a["sha256"])==(b["length"],b["sha256"])
    changed_mode=a["mode"]!=b["mode"]
    same_id=a["manifest"]==b["manifest"]
    need(not same_id or same_bytes,"same manifest ID has inconsistent facts")
    kind="content" if not same_bytes else "representation" if not same_id else ""
    return (kind+"+mode" if kind else "mode") if changed_mode else (kind or "unchanged")
def preview_policy(a,b):
    present=[x for x in (a,b) if x is not None]
    if any(x["mode"]>=2 for x in present):return "metadata-only-link"
    if any(int(x["length"])>PREVIEW_LIMIT for x in present):return "metadata-only-large"
    return "bounded-native-patch" # format text/binary not inferred until actual materialized patch
def parse(raw,base,target,start,limit):
    need(type(start) is int and type(limit) is int and 0<=start<=MAX_PATHS and 1<=limit<=64)
    r=rows(raw);need(field(r,"schema")=="pebble-review-page-v1")
    old=typ(field(r,"base"),"commit");new=typ(field(r,"target"),"commit")
    need(old==typ(base,"commit") and new==typ(target,"commit"))
    at=typ(field(r,"base-tree"),"tree");bt=typ(field(r,"target-tree"),"tree")
    total=number(field(r,"total"),MAX_PATHS);unchanged=number(field(r,"unchanged"),MAX_PATHS)
    need(total+unchanged<=MAX_PATHS)
    offset=number(field(r,"start"),MAX_PATHS);count=number(field(r,"count"),64)
    next_raw=field(r,"next");n=None if next_raw=="none" else number(next_raw,MAX_PATHS)
    need(start==offset and start<=total and count==min(limit,total-start) and n==(start+count if start+count<total else None) and len(r)==count)
    need(old!=new or (at==bt and total==0))
    need(at!=bt or total==0)
    ans=[];prev=None
    for row in r:
        need(len(row)==11 and row[0]=="change")
        p=path(row[1]);kind=row[2];a=side(row[3:7]);b=side(row[7:11])
        need(kind!="unchanged" and kind==classify(a,b))
        encoded=p.encode();need(prev is None or prev<encoded)
        prev=encoded
        ans.append({"path":p,"change":kind,"old":a,"new":b,"preview_policy":preview_policy(a,b)})
    return {"base":base,"target":target,"base_tree":at,"target_tree":bt,"total":total,"unchanged":unchanged,"start":start,"count":count,"next":n,"entries":ans}
def same_content_candidates(changes):
    """Only exact removed/added content matches, not proof of a rename or move.
    Call only on complete compared summary, never across a partial page."""
    removed={};added={}
    for e in changes:
        if e["change"]=="removed":side=e["old"];removed.setdefault((side["length"],side["sha256"],side["mode"]),[]).append(e["path"])
        if e["change"]=="added":side=e["new"];added.setdefault((side["length"],side["sha256"],side["mode"]),[]).append(e["path"])
    return [{"removed":removed[k],"added":added[k],"ambiguous":len(removed[k])!=1 or len(added[k])!=1} for k in sorted(removed.keys()&added.keys())]
