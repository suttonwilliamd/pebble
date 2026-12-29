"""Canonical machine output parser for UX-02; independent boundary checks."""
import re
ID=re.compile(r"pv2:(commit|tree|manifest):sha256:[0-9a-f]{64}\Z")
NUM=re.compile(r"0|[1-9][0-9]*\Z")
HEXA=re.compile(r"(?:[0-9a-f]{2})*\Z")
MODE=("regular","executable","symlink","directory-link")
MAX_OUTPUT=1048576
class Invalid(ValueError): pass
def need(x,why="invalid structured output"):
    if not x: raise Invalid(why)
def typ(s,kind): 
    need(ID.fullmatch(s) and s.split(":")[1]==kind)
    return s
def number(s,cap):
    need(len(s)<=20 and NUM.fullmatch(s))
    n=int(s);need(n<=cap);return n
def text_hex(s,limit,allow_message=False):
    need(len(s)<=limit*2 and HEXA.fullmatch(s))
    try: t=bytes.fromhex(s).decode("utf-8","strict")
    except UnicodeError: raise Invalid("invalid utf8") from None
    need(all((ord(c)>=32 and not 127<=ord(c)<=159) or (allow_message and c in "\t\n") for c in t))
    return t
def path(s):
    t=text_hex(s,4096)
    need(t and "\\" not in t and ":" not in t and all(p and p not in (".","..") and p.lower() not in (".git",".pebble") for p in t.split("/")))
    return t
def rows(raw):
    need(isinstance(raw,bytes) and len(raw)<=MAX_OUTPUT and raw.endswith(b"\n") and b"\r" not in raw)
    try:return [x.split("\t") for x in raw[:-1].decode("ascii").split("\n")]
    except UnicodeError:raise Invalid("non ascii wire") from None
def field(r,key):
    need(r and len(r[0])==2 and r[0][0]==key);return r.pop(0)[1]
def base(raw,schema,revision):
    r=rows(raw);need(field(r,"schema")==schema)
    exact=typ(field(r,"revision"),"commit");need(exact==typ(revision,"commit"))
    tree=typ(field(r,"tree"),"tree")
    return r,exact,tree
def commit(raw,revision):
    r,rev,tree=base(raw,"pebble-commit-meta-v1",revision)
    n=number(field(r,"parents"),64);parents=[typ(field(r,"parent"),"commit") for _ in range(n)]
    need(len(set(parents))==n and rev not in parents)
    a=text_hex(field(r,"author-hex"),65535);e=text_hex(field(r,"email-hex"),65535)
    seconds=number(field(r,"seconds-bits"),2**64-1);nanos=number(field(r,"nanos"),999999999)
    off=field(r,"offset");need(re.fullmatch(r"[+-][0-9]{4}",off) and int(off[1:3])<=23 and int(off[3:])<=59)
    msg=text_hex(field(r,"message-hex"),65535,True)
    c=text_hex(field(r,"committer-hex"),65535);ce=text_hex(field(r,"committer-email-hex"),65535)
    need(a and e and bool(c)==bool(ce) and not r)
    # Exact bit string, not lossy JS number or normalized timestamp.
    return dict(revision=rev,tree=tree,parents=parents,author=a,email=e,seconds_bits=str(seconds),nanos=nanos,offset=off,message=msg,committer=c,committer_email=ce)
def tree_page(raw,revision,start,limit):
    need(type(start) is int and type(limit) is int and 0<=start<=10000 and 1<=limit<=64)
    r,rev,tree=base(raw,"pebble-tree-page-v1",revision)
    total=number(field(r,"total"),10000);offset=number(field(r,"start"),10000);count=number(field(r,"count"),64)
    need(start==offset and start<=total and count==min(limit,total-start) and len(r)>=1)
    next_raw=field(r,"next");next_page=None if next_raw=="none" else number(next_raw,10000)
    need(next_page==(start+count if start+count<total else None) and len(r)==count)
    ans=[];prev=None;seen=set()
    for row in r:
        need(len(row)==5 and row[0]=="entry")
        p=path(row[1]);mode=number(row[2],3);identity=typ(row[3],"manifest");size=number(row[4],2**63-1)
        encoded=p.encode();need(prev is None or prev<encoded)
        need(all("/".join(p.split("/")[:i]) not in seen for i in range(1,len(p.split("/")))))
        seen.add(p);prev=encoded
        ans.append(dict(path=p,mode=mode,kind=MODE[mode],manifest=identity,length=str(size)))
    return dict(revision=rev,tree=tree,total=total,start=start,count=count,next=next_page,entries=ans)
