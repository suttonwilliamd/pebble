#!/usr/bin/env python3
"""Disposable, read-only commit-intent verification against pinned Go constructor."""
import argparse,pathlib,subprocess,tempfile,hashlib,struct,os,stat,sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent/"durability"))
from test_integration import run, id_of, link, leaf, envelope, FSSTFMT, synthetic_graph, txt, identity

def check(rc,code=0,desc=""):
    assert rc.returncode==code,(desc,rc.returncode,rc.stdout,rc.stderr)
def snap(root):
    result={}
    for p in root.rglob("*"):
        st=p.lstat()
        if stat.S_ISREG(st.st_mode): val=p.read_bytes()
        elif stat.S_ISLNK(st.st_mode):val=os.readlink(p)
        else:val=None
        result[p.relative_to(root).as_posix()]=(st.st_mode,st.st_ino,st.st_mtime_ns,val)
    return result
def parse_index(raw):
    magic=b"pebble-index 1\n"
    assert raw.startswith(magic)
    n=struct.unpack(">I",raw[len(magic):len(magic)+4])[0]
    at=len(magic)+4
    name=raw[at:at+n].decode();at+=n
    ids=[raw[at+33*i:at+33*(i+1)] for i in range(3)]
    assert hashlib.sha256(raw[:-32]).digest()==raw[-32:]
    return name,ids
NAMES=["","chunk","manifest-page","manifest","tree","commit","tag"]
def idtext(raw):
    if raw==b"\0"*33:return "-"
    return f"pv2:{NAMES[raw[0]]}:sha256:{raw[1:].hex()}"
def index_bytes(head,base,tree,nxt):
    b=b"pebble-index 1\n"+txt(head)+base+tree+nxt
    return b+hashlib.sha256(b).digest()
def ref_path(repo,head):return repo/".pebble"/"refs"/(hashlib.sha256(head.encode()).hexdigest()+".ref")
def set_ref(repo,head,wire):
    ref_path(repo,head).write_bytes(txt(head)+link(wire))
def main():
    p=argparse.ArgumentParser()
    for k in ("blood","go","oracle"):p.add_argument("--"+k,type=pathlib.Path,required=True)
    a=p.parse_args();blood,go,oracle=[getattr(a,k).resolve() for k in ("blood","go","oracle")]
    count=0
    intent=["  Aüthor  ","author@example.invalid","Committer","commit@example.invalid","-1","999999999","-0000","  fixed message ☃\nline 2  "]
    with tempfile.TemporaryDirectory(prefix="pebble-commit-intent-") as t:
        base=pathlib.Path(t)
        wires=synthetic_graph()
        zero=b"\0"*33
        def fresh(label,with_parent=False,empty=False):
            nonlocal count
            count+=1;r=base/f"{count:02d}-{label}";r.mkdir()
            check(run(go,"init",cwd=r))
            (r/".pebble"/"format").write_bytes(FSSTFMT)
            for w in wires:(r/".pebble"/"objects"/leaf(w)).write_bytes(w)
            tree=wires[3]
            parent=zero
            if empty:
                tree=envelope(4,b"\0"*4);(r/".pebble"/"objects"/leaf(tree)).write_bytes(tree)
            if with_parent:
                # Real verified parent has same tree as wires[3], stage an empty
                # tree for deletion unless explicitly supplied otherwise.
                parent=link(wires[4])
                set_ref(r,"heads/main",wires[4])
                tree=envelope(4,b"\0"*4);(r/".pebble"/"objects"/leaf(tree)).write_bytes(tree)
            raw=index_bytes("heads/main",parent,link(tree),zero)
            (r/".pebble"/"index").write_bytes(raw)
            return r
        def call(r,verb,*arg,code=0):
            before=snap(r)
            rc=run(blood,verb,r,*arg)
            check(rc,code,verb)
            assert snap(r)==before,("planner mutated repo",verb)
            return rc
        def full(r,fields=intent):
            raw=(r/".pebble"/"index").read_bytes()
            name,ids=parse_index(raw)
            expected=call(r,"wire",*fields).stdout
            summary=dict(line.split("=",1) for line in call(r,"plan",*fields).stdout.decode().splitlines())
            assert summary=={"mode":"new","head":name,"base":idtext(ids[0]),"tree":idtext(ids[1]),"next":id_of(expected),"prior_fingerprint":hashlib.sha256(raw).hexdigest()}
            prepare=call(r,"prepared",*fields).stdout
            assert prepare==index_bytes(name,ids[0],ids[1],link(expected))
            # Actual Go constructor stores same object in disposable fixture.
            rc=run(oracle,r,idtext(ids[1]),idtext(ids[0]),*fields)
            check(rc);assert rc.stdout==expected,(rc.stdout,expected)
            assert rc.stderr.strip().decode()==id_of(expected)
            return expected,prepare
        for label,parent,empty,fields in [
            ("unborn",False,False,intent),
            ("parent-delete",True,False,intent),
            ("initial-empty",False,True,intent),
            ("minimum-time",False,False,[*intent[:4],str(-(1<<63)),"0","+0000","minimum"]),
            ("maximum-time",True,False,[*intent[:4],str((1<<63)-1),"123456789","+0530","maximum"]),
            ("minus-zone",False,False,[*intent[:4],"0","1","-1230","é\n\tend"]),
        ]:
            r=fresh(label,parent,empty);wire,prepared=full(r,fields)
            # Exact prepared state recognized and wire/index serialization
            # identical; divergent intent explicitly refused.
            (r/".pebble"/"index").write_bytes(prepared)
            assert call(r,"resume-wire").stdout==wire
            assert call(r,"resume-prepared").stdout==prepared
            assert call(r,"resume").stdout.startswith(b"mode=resume\n")
            assert call(r,"plan",*fields).stdout.startswith(b"mode=resume\n")
            divergent=list(fields);divergent[-1]+=" changed"
            call(r,"plan",*divergent,code=1)
            divergetime=list(fields);divergetime[5]="2"
            if divergetime!=fields:call(r,"wire",*divergetime,code=1)
            # Simulate exact Go consumed state. Read-only recovery reports
            # consumed but refuses new/duplicate commit payload.
            set_ref(r,"heads/main",wire)
            assert call(r,"resume").stdout.startswith(b"mode=consumed\n")
            call(r,"resume-wire",code=1)
            call(r,"resume-prepared",code=1)
            call(r,"plan",*fields,code=1)
            check(run(go,"fsck",cwd=r))
        r=fresh("no-stage")
        (r/".pebble"/"index").write_bytes(b"pebble-index 1\nempty\n")
        call(r,"plan",*intent,code=1);call(r,"resume",code=1)
        r=fresh("same-tree",True)
        parent=link(wires[4]);(r/".pebble"/"index").write_bytes(index_bytes("heads/main",parent,link(wires[3]),zero))
        call(r,"plan",*intent,code=1)
        r=fresh("staged-no-resume")
        call(r,"resume",code=1)
        r=fresh("stale-head")
        (r/".pebble"/"HEAD").write_bytes(b"ref: heads/other\n")
        set_ref(r,"heads/other",wires[4]);call(r,"plan",*intent,code=1)
        r=fresh("stale-base");set_ref(r,"heads/main",wires[4]);call(r,"plan",*intent,code=1)
        r=fresh("missing-next")
        head,ids=parse_index((r/".pebble"/"index").read_bytes())
        (r/".pebble"/"index").write_bytes(index_bytes(head,ids[0],ids[1],b"\x05"+b"\x01"*32))
        call(r,"resume",code=1)
        r=fresh("wrong-next-parent",True)
        head,ids=parse_index((r/".pebble"/"index").read_bytes())
        wrong=run(oracle,r,idtext(ids[1]),"-",*intent);check(wrong)
        (r/".pebble"/"index").write_bytes(index_bytes(head,ids[0],ids[1],link(wrong.stdout)))
        call(r,"resume",code=1)
        r=fresh("wrong-next-tree",True)
        head,ids=parse_index((r/".pebble"/"index").read_bytes())
        wrong=run(oracle,r,id_of(wires[3]),idtext(ids[0]),*intent);check(wrong)
        (r/".pebble"/"index").write_bytes(index_bytes(head,ids[0],ids[1],link(wrong.stdout)))
        call(r,"resume",code=1)
        r=fresh("bad-index");(r/".pebble"/"index").write_bytes(b"bad");call(r,"plan",*intent,code=1)
        r=fresh("missing-index");(r/".pebble"/"index").unlink();call(r,"plan",*intent,code=1)
        r=fresh("recovery-journal");(r/".pebble"/"worktree-journal").mkdir();call(r,"plan",*intent,code=1)
        r=fresh("invalid-intents")
        for at,val in [(0,"  "), (1,""),(2," "), (3,""),(4,"9223372036854775808"),(4,"-9223372036854775809"),(5,"1000000000"),(5,"-1"),(6,"+9999"),(7,"\t\n")]:
            bad=list(intent);bad[at]=val;call(r,"plan",*bad,code=1)
    print(f"PASS: {count} disposable commit-intent repositories; exact Go constructor envelope and prepared bytes, no planner mutation")
if __name__=="__main__":main()
