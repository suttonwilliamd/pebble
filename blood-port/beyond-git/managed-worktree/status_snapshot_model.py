#!/usr/bin/env python3
"""Pure read-only three-root status snapshot model; no real FS or trust claim."""
import argparse,hashlib,json,pathlib
def ser(x):return json.dumps(x,sort_keys=True,separators=(",",":")).encode()
def sha(x):return hashlib.sha256(x).hexdigest()
def leaf(content,mode="regular"):return (mode,sha(content))
def validate(paths):
    folded=set()
    for path,(mode,addr) in paths.items():
        parts=path.split("/")
        assert parts and all(p not in ("",".","..") and "\\" not in p and "\0" not in p for p in parts)
        f=path.casefold();assert f not in folded;folded.add(f)
        assert mode in ("regular","executable","symlink","dirlink") and len(addr)==64
    for p in folded:
        assert not any("/".join(p.split("/")[:i]) in folded for i in range(1,len(p.split("/"))))
def capture(head,index,work,*,generation,authority=True):
    # Actual authority/immutable capture not implemented; explicit trusted
    # test input model. Ordinary real repository must do full strict capture.
    for paths in (head,index,work):validate(paths)
    body=ser({"schema":1,"generation":generation,"head":head,"index":index,"working":work,"authority":authority})
    return {"id":sha(body),"payload":body}
def status(snapshot,*,expected_id,expected_generation=None,live_authority=False):
    if expected_id!=snapshot["id"] or sha(snapshot["payload"])!=snapshot["id"]:raise ValueError("snapshot binding")
    d=json.loads(snapshot["payload"])
    # Historical snapshot is explicit; never label current without verified
    # authority and exact generation token.
    if expected_generation is not None and (not live_authority or not d["authority"] or expected_generation!=d["generation"]):raise ValueError("not current; strict capture required")
    h,i,w=(d[k] for k in ("head","index","working"))
    for m in (h,i,w):validate(m)
    rows=[]
    for path in sorted(set(h)|set(i)|set(w)):
        a,b,c=(m.get(path) for m in (h,i,w))
        x="A" if a is None and b is not None else "D" if a is not None and b is None else "M" if a!=b else " "
        if b is None and c is not None:
            if x!=" ":rows.append((x+" ",path))
            rows.append(("??",path));continue
        y="D" if b is not None and c is None else "M" if b!=c else " "
        if x+y!="  ":rows.append((x+y,path))
    return rows
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--report",type=pathlib.Path,required=True);a=ap.parse_args();cases=[]
    A=leaf(b"a");B=leaf(b"b");E=leaf(b"a","executable")
    for name,h,i,w,expected in [
        ("clean",{"a":A},{"a":A},{"a":A},[]),
        ("same-size edit",{"a":A},{"a":A},{"a":B},[(" M","a")]),
        ("stage then edit",{"a":A},{"a":B},{"a":A},[("MM","a")]),
        ("staged delete then recreate",{"a":A},{},{"a":A},[("D ","a"),("??","a")]),
        ("untracked",{}, {},{"a":A},[("??","a")]),
        ("staged add",{}, {"a":A},{"a":A},[("A ","a")]),
        ("working delete",{"a":A},{"a":A},{},[(" D","a")]),
        ("mode change",{"a":A},{"a":A},{"a":E},[(" M","a")]),
        ("type change",{"a":A},{"a":A},{"a":leaf(b"a","symlink")},[(" M","a")]),
        ("multi-path rename semantics",{"a":A},{"a":A},{"b":A},[(" D","a"),("??","b")]),
    ]:
        snap=capture(h,i,w,generation=1);assert status(snap,expected_id=snap["id"],expected_generation=1,live_authority=True)==expected
        assert status(snap,expected_id=snap["id"])==expected
        cases.append(name)
    s=capture({"a":A},{"a":A},{"a":A},generation=1)
    for name,snap,kwargs in [
        ("tampered bytes",{**s,"payload":s["payload"]+b" "},{"expected_id":s["id"]}),
        ("wrong snapshot id",s,{"expected_id":"bad"}),
        ("stale generation",s,{"expected_id":s["id"],"expected_generation":2,"live_authority":True}),
        ("watcher gap invalidates authority",s,{"expected_id":s["id"],"expected_generation":1,"live_authority":False}),
        ("external bypass invalidates authority",s,{"expected_id":s["id"],"expected_generation":1,"live_authority":False}),
        ("ordinary capture is historical only",capture({"a":A},{"a":A},{"a":A},generation=1,authority=False),{"expected_generation":1,"live_authority":True}),
    ]:
        kw={"expected_id":snap["id"],**kwargs}
        try:status(snap,**kw)
        except ValueError:cases.append(name)
        else:raise AssertionError(name)
    for name,paths in [("case collision",{"a":A,"A":A}),("file-directory alias",{"a":A,"a/b":A}),("parent traversal",{"../a":A}),("reserved empty path",{"a//b":A})]:
        try:capture(paths,{}, {},generation=1)
        except AssertionError:cases.append(name)
        else:raise AssertionError(name)
    a.report.write_text(json.dumps({"passed":len(cases),"cases":cases,"scope":"in-memory exact three-root snapshot model with asserted authority; never decides actual filesystem authority, notifications, locks or trust; no timing/no production claim"},indent=2)+"\n")
    print("PASS",len(cases),"snapshot model scenarios")
if __name__=="__main__":main()
