#!/usr/bin/env python3
"""Independent experimental offline decoder/renderer. Qualification only.
Never consults the live repository or claims current status. A caller-retained
expected digest binds bytes; a forged digest plus forged data is not authority.
"""
import argparse,hashlib,pathlib,struct,stat,unicodedata
MAX=64<<20;ZERO=bytes(33)
class Invalid(ValueError):pass
def req(v,msg):
    if not v:raise Invalid(msg)
def h(b):return hashlib.sha256(b).digest()
def u32(n):return struct.pack(">I",n)
def u64(n):return struct.pack(">Q",n)
class Read:
    def __init__(self,b):self.b=b;self.p=0
    def take(self,n):
        req(0<=n<=len(self.b)-self.p,"truncated field");a=self.b[self.p:self.p+n];self.p+=n;return a
    def num(self,n):return int.from_bytes(self.take(n),"big")
    def blob(self,limit=MAX):
        n=self.num(4);req(n<=limit,"blob limit");return self.take(n)
    def text(self,limit=4096):
        try:return self.blob(limit).decode("utf-8",errors="strict")
        except UnicodeError:raise Invalid("UTF-8")
    def stamp(self):
        v=struct.unpack(">8Q",self.take(64))
        return dict(zip(("Dev","Ino","InodeHi","Mode","Size","Nlink","MTimeNS","CTimeNS"),v))
    def optional_stamp(self):
        n=self.num(1);req(n in (0,1),"optional stamp");return self.stamp() if n else None
    def link(self,kind,optional=False):
        v=self.take(33);req(v[0]==kind or optional and v==ZERO,"typed id");return v
def typed(kind,payload):return bytes([kind])+h(b"PB2\0"+bytes([kind])+u64(len(payload))+payload)
def idtext(v):return "-" if v==ZERO else "pv2:"+{1:"chunk",2:"manifest-page",3:"manifest",4:"tree",5:"commit",6:"tag"}[v[0]]+":sha256:"+v[1:].hex()
def portable(path):
    req(path and not path.startswith("/") and len(path.encode())<=4096,"path")
    for p in path.split("/"):
        req(p not in ("",".","..") and p.lower() not in (".pebble",".git") and not p.endswith((".", " ")) and not any(c in '\\:<>"|?*' or unicodedata.category(c)=="Cc" for c in p),"portable path")
        base=p.split(".")[0].rstrip().upper()
        req(base not in {"CON","PRN","AUX","NUL","CLOCK$","CONIN$","CONOUT$"} and not (base[:3] in ("COM","LPT") and base[3:] in "123456789¹²³" and len(base)==4),"reserved path")
def paths(rows):
    pp=[x["Path"] for x in rows];req(pp==sorted(set(pp)),"noncanonical paths")
    seen={};leaves={p.lower() for p in pp}
    for p in pp:
        portable(p)
        parts=p.split("/")
        for i in range(1,len(parts)+1):
            k="/".join(parts[:i]);f=k.lower()
            req(f not in seen or seen[f]==k,"case alias")
            seen[f]=k
            if i<len(parts):req(f not in leaves,"prefix collision")
def tree(r,staged):
    n=r.num(4);req(n<=10000,"tree bound");out=[];payload=u32(n)
    for _ in range(n):
        p=r.text();mode=r.num(1);req(mode<=3,"tree mode")
        oid=r.link(3)
        row={"Path":p,"Mode":mode,"Manifest":oid}
        if staged:row.update(Size=r.num(8),SHA=r.take(32))
        out.append(row);pb=p.encode();payload+=u32(len(pb))+pb+bytes([mode])+oid
        req(len(payload)<=1<<20,"tree metadata bound")
    paths(out)
    return out,typed(4,payload)
def index_tree(data,head,base,headtree,marker):
    if data is None:
        req(b"staging-v1" not in marker,"required index missing");return headtree
    if data==b"pebble-index 1\nempty\n":return headtree
    magic=b"pebble-index 1\n";req(b"staging-v1" in marker and data.startswith(magic) and h(data[:-32])==data[-32:],"index checksum/capability")
    r=Read(data[len(magic):-32]);req(r.text()==head,"index HEAD")
    prior=r.link(5,True);tree=r.link(4);nextid=r.link(5,True)
    req(r.p==len(r.b) and (prior==base or nextid!=ZERO and nextid==base),"stale index")
    if nextid!=ZERO and nextid==base:req(tree==headtree,"consumed index")
    return tree
def decode(raw,expected):
    req(isinstance(expected,str) and len(expected)==64 and all(c in "0123456789abcdef" for c in expected) and len(raw)<=MAX+32 and len(raw)>=40,"expected id or size")
    body,digest=raw[:-32],raw[-32:]
    req(h(body)==digest and digest.hex()==expected,"expected digest")
    r=Read(body);req(r.take(8)==b"PBSNAPB1","magic")
    start,end,wall=r.num(8),r.num(8),r.num(8);req(end>=start,"historical interval")
    dirs=[r.stamp() for _ in range(3)];guard=r.optional_stamp()
    req(all(stat.S_ISDIR(s["Mode"]) for s in dirs) and (guard is None or stat.S_ISREG(guard["Mode"])),"directory/guard mode")
    req(r.num(4)==4,"pins")
    pins=[]
    for limit in (128,4102,8192,4133):
        name=r.text();stamp=r.optional_stamp();data=r.blob(limit)
        req(stamp is None and not data or stamp is not None and stat.S_ISREG(stamp["Mode"]) and stamp["Size"]==len(data),"pin identity")
        pins.append((name,stamp,data))
    head=r.text();base=r.link(5,True);headtree=r.link(4,True);idxtree=r.link(4,True);wire=r.blob((1<<20)+13)
    req(head.startswith("heads/") and len(head)>6,"HEAD branch")
    req([p[0] for p in pins]==["format","HEAD","index","refs/"+h(head.encode()).hex()+".ref"],"pin names")
    marker=pins[0][2]
    req(pins[0][1] is not None and marker in (b"pebble-format 2\n",b"pebble-format 2\nrequires staging-v1\n",b"pebble-format 2\nrequires filesystem-v1\n",b"pebble-format 2\nrequires filesystem-v1\nrequires staging-v1\n"),"format")
    req(pins[1][1] is not None and pins[1][2]==b"ref: "+head.encode()+b"\n","HEAD pin")
    if base==ZERO:req(head=="heads/main" and pins[3][1] is None and headtree==ZERO and not wire,"unborn")
    else:
        hb=head.encode();req(pins[3][1] is not None and pins[3][2]==u32(len(hb))+hb+base,"ref pin")
        req(len(wire)>=46 and wire[:5]==b"PB2\0\5" and int.from_bytes(wire[5:13],"big")==len(wire)-13 and bytes([5])+h(wire)==base and wire[13:46]==headtree,"commit wire/tree")
    heads,hid=tree(r,False);staged,sid=tree(r,True)
    req(hid==headtree or headtree==ZERO and not heads,"HEAD tree")
    req(sid==idxtree or idxtree==ZERO and not staged,"index tree")
    req(index_tree(pins[2][2] if pins[2][1] is not None else None,head,base,headtree,marker)==idxtree,"index pin")
    live=[];n=r.num(4);req(n<=10000,"worktree bound")
    for _ in range(n):
        p=r.text();mode=r.num(1);size=r.num(8);digest=r.take(32);stamp=r.stamp()
        req(mode in (0,1,2) and size==stamp["Size"] and (stat.S_ISLNK(stamp["Mode"]) if mode==2 else stat.S_ISREG(stamp["Mode"]) and bool(stamp["Mode"]&0o111)==(mode==1)),"working metadata")
        live.append({"Path":p,"Mode":mode,"Size":size,"SHA":digest,"Stat":stamp})
    paths(live);req(r.p==len(body),"trailing capture fields")
    return dict(ID=expected,Freshness="historical-observation-not-current",StartedMonotonicNS=start,FinishedMonotonicNS=end,WallStartedNS=wall,Dirs=dirs,Guard=guard,Pins=pins,Head=head,Base=base,HeadTree=headtree,IndexTree=idxtree,HeadCommitWire=wire,HeadEntries=heads,IndexEntries=staged,Working=live)
def changes(c):
    h,i,w=({o["Path"]:o for o in c[k]} for k in ("HeadEntries","IndexEntries","Working"));out=[]
    for path in sorted(set(h)|set(i)|set(w)):
        a,b,d=h.get(path),i.get(path),w.get(path)
        x="A" if a is None and b is not None else "D" if a is not None and b is None else "M" if a and b and (a["Manifest"],a["Mode"])!=(b["Manifest"],b["Mode"]) else " "
        if b is None and d is not None:
            if x!=" ":out.append((x+" ",path))
            out.append(("??",path));continue
        y="D" if b is not None and d is None else " "
        if b and d:
            mode=b["Mode"] if d["Mode"]>=2 and b["Mode"]>=2 else d["Mode"]
            if (mode,d["Size"],d["SHA"])!=(b["Mode"],b["Size"],b["SHA"]):y="M"
        if x+y!="  ":out.append((x+y,path))
    return out
def render(c,filter=""):
    req(filter in ("","--staged","--unstaged"),"filter")
    out="On branch "+c["Head"][6:]+"\n";rows=changes(c)
    if not rows:out+="Working tree clean\n"
    for code,path in rows:
        if filter=="--staged" and (code[0]==" " or code=="??") or filter=="--unstaged" and code[1]==" ":continue
        out+=code+" "+path+"\n"
    return out
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("file",type=pathlib.Path);p.add_argument("expected");p.add_argument("--staged",action="store_true");p.add_argument("--unstaged",action="store_true");a=p.parse_args()
    if a.staged and a.unstaged:raise SystemExit("choose at most one filter")
    try:
        with a.file.open("rb")as f:c=decode(f.read(MAX+33),a.expected)
        print("Historical native snapshot "+c["ID"]+" (not current; capture again for current status)")
        print(render(c,"--staged" if a.staged else "--unstaged" if a.unstaged else ""),end="")
    except (Invalid,OSError) as ex:raise SystemExit(str(ex))
