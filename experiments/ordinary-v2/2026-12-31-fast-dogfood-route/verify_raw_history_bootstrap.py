#!/usr/bin/env python3
"""Bounded independent audit for generated native flat-regular raw history.

Not universal fsck. No compression, merge, links, tags, mixed/loose storage,
remote, malformed hostile repo guarantee or nonfixture file identities.
Validates exact physical pack/index/catalog and every stored typed record,
all reachable and complete orphan graph edges, ordered manifest lengths and
raw digests, all file images in each of the five deterministic commits.
No native/Go reader called; no writes to the fixture.
"""
from __future__ import annotations
import hashlib, pathlib, re, struct, stat, json, argparse
import fixture
P=pathlib.Path
MAX_TOTAL=64<<20
MAX_PACKS=128
MAX_RECORDS=100000
MAX_CHUNK=8388608
MAX_META=1048576
PAGE_ENTRIES=1024
MAX_PAGES=16384
KINDS={1:"chunk",2:"manifest-page",3:"manifest",4:"tree",5:"commit"}
def sha(d):return hashlib.sha256(d).digest()
def require(ok,reason):
    if not ok:raise ValueError(reason)
def exact_file(p,limit):
    st=p.lstat();require(stat.S_ISREG(st.st_mode) and st.st_size<=limit,f"unsafe/oversize file: {p.name}")
    data=p.read_bytes();after=p.lstat()
    require((st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns) and len(data)==st.st_size,"changed file")
    return data
def u32(n):return struct.pack(">I",n)
def u64(n):return struct.pack(">Q",n)
def typed(address):
    require(len(address)==33 and address[0] in KINDS,"type")
    return f"pv2:{KINDS[address[0]]}:sha256:{address[1:].hex()}"
class Reader:
    def __init__(self,data):self.data=data;self.pos=0
    def take(self,n):
        require(0<=n<=len(self.data)-self.pos,"truncated canonical payload")
        result=self.data[self.pos:self.pos+n];self.pos+=n;return result
    def n32(self):return struct.unpack(">I",self.take(4))[0]
    def n64(self):return struct.unpack(">Q",self.take(8))[0]
    def text(self,maxn=65535):
        n=self.n32();require(n<=maxn,"text limit");raw=self.take(n)
        s=raw.decode("utf-8",errors="strict");require("\0" not in s,"NUL text")
        return s
    def link(self,kind):
        x=self.take(33);require(x[0]==kind,"link kind");return x
    def end(self):require(self.pos==len(self.data),"extra canonical payload")
def raw_objects(repo):
    meta=repo/".pebble";require(stat.S_ISDIR(meta.lstat().st_mode),"metadata not ordinary directory")
    objsdir=meta/"objects";require(stat.S_ISDIR(objsdir.lstat().st_mode) and not list(objsdir.iterdir()),"not raw-packed-only")
    physical={p.name:p for p in meta.iterdir() if p.name.startswith("pack-")}
    require(all(x=="pack-catalog" or re.fullmatch(r"pack-[a-f0-9]{64}\.(pack|idx)",x) for x in physical),"ambiguous pack namespace")
    packs=sorted(x for x in physical if x.endswith(".pack"));indexes=sorted(x for x in physical if x.endswith(".idx"))
    require(0<len(packs)<=MAX_PACKS and [x[:-5] for x in packs]==[x[:-4] for x in indexes],"index/pack names")
    objects={};names=[];total=0;pack_counts=[]
    for name in packs:
        raw=exact_file(physical[name],MAX_TOTAL);total+=len(raw)
        require(total<=MAX_TOTAL and len(raw)>=45 and raw[:8]==b"PBPACK\0\1" and sha(raw[:-32])==raw[-32:],"physical pack checksum/frame")
        digest=raw[-32:];require(name==f"pack-{digest.hex()}.pack","physical filename");names.append(digest)
        count=struct.unpack_from(">I",raw,8)[0];require(0<count<=8192,"physical record count")
        r=Reader(raw[12:-32]);prior=b"";ix=[]
        for _ in range(count):
            header=r.take(50);address=header[:33];codec=header[33];size,stored=struct.unpack_from(">QQ",header,34)
            require(address[0] in KINDS and address>prior and codec==0 and stored==size,"type/order/codec")
            cap=MAX_CHUNK if address[0]==1 else MAX_META
            require(13<=size<=cap+13,"wire size limit")
            offset=12+r.pos
            wire=r.take(size)
            require(wire[:4]==b"PB2\0" and wire[4:5]+sha(wire)==address and int.from_bytes(wire[5:13],"big")==len(wire)-13,"typed envelope sha/header/length")
            require(address not in objects and len(objects)<MAX_RECORDS,"duplicate or record limit")
            objects[address]=wire[13:];prior=address
            ix.append(header+u64(offset))
        r.end()
        expected=b"PBINDX\0\1"+u32(count)+digest+b"".join(ix)
        require(exact_file(physical[name[:-5]+".idx"],MAX_TOTAL)==expected+sha(expected),"derived index mismatch")
        pack_counts.append(count)
    catalog=b"PBCATL\0\1"+u32(len(names))+b"".join(sorted(names))
    require(exact_file(physical["pack-catalog"],MAX_TOTAL)==catalog+sha(catalog),"derived catalog mismatch")
    return objects,pack_counts,total
def fixture_expected(seed,revisions=4):
    base={f"src/file{i:03}.py":fixture.sha(fixture.source_bytes(i)) for i in range(fixture.SOURCE_COUNT)}
    base[".pebbleignore"]=fixture.sha(fixture.IGNORE_BYTES)
    return [{**base,**d} for d in fixture.expected_history(seed,revisions)]
def loose_objects(repo):
    meta=repo/".pebble";objects_dir=meta/"objects"
    require(stat.S_ISDIR(objects_dir.lstat().st_mode) and not list(meta.glob("pack-*")),"not loose-only")
    objects={};total=0
    for path in sorted(objects_dir.iterdir()):
        require(re.fullmatch(r"0[1-5]-[a-f0-9]{64}\.obj",path.name) is not None,"unexpected loose object name")
        wire=exact_file(path,MAX_CHUNK+13);total+=len(wire);require(total<=MAX_TOTAL,"loose total bound")
        address=wire[4:5]+sha(wire)
        require(len(wire)>=13 and wire[:4]==b"PB2\0" and address[0] in KINDS and int.from_bytes(wire[5:13],"big")==len(wire)-13 and path.name==f"{address[0]:02x}-{address[1:].hex()}.obj","loose typed envelope/address")
        require(address not in objects and len(objects)<MAX_RECORDS,"duplicate or record limit")
        objects[address]=wire[13:]
    return objects,[],total

def verify(repo,seed,revisions=4,ack_ids=None,allow_partial=False,check_worktree=True,representation="packed"):
    require(representation in ("packed","loose"),"representation")
    objects,pack_counts,total=raw_objects(repo) if representation=="packed" else loose_objects(repo)
    meta=repo/".pebble";marker=exact_file(meta/"format",128)
    require(marker==b"pebble-format 2\nrequires filesystem-v1\nrequires staging-v1\n","unexpected marker")
    index=exact_file(meta/"index",8192);idxstate=None
    if index!=fixture.NEUTRAL_INDEX:
        require(allow_partial and index.startswith(b"pebble-index 1\n") and sha(index[:-32])==index[-32:],"invalid nonneutral index")
        r=Reader(index[len(b"pebble-index 1\n"):-32]);require(r.take(r.n32())==b"heads/main","index head")
        base=r.take(33);tree=r.link(4);next_id=r.take(33);r.end()
        require(base==bytes(33) or (base[0]==5 and base in objects),"index base")
        require(next_id==bytes(33) or (next_id[0]==5 and next_id in objects),"index Next")
        require(tree in objects,"index tree")
        idxstate=(base,tree,next_id)
    require(exact_file(meta/"HEAD",4096)==b"ref: heads/main\n","unexpected HEAD")
    active_journal=(meta/"worktree-journal").exists()
    require(allow_partial or not active_journal,"active worktree journal")
    refs=meta/"refs";require(stat.S_ISDIR(refs.lstat().st_mode),"refs directory")
    refname=b"heads/main";f=refs/(sha(refname).hex()+".ref")
    tip=None
    if list(refs.iterdir()):
        require(list(refs.iterdir())==[f],"unexpected refs")
        r=Reader(exact_file(f,8192));require(r.take(r.n32())==refname,"ref name");tip=r.link(5);r.end()
    else:require(allow_partial,"unborn unexpected full benchmark")
    if idxstate:
        base,tree,next_id=idxstate
        require((tip or bytes(33)) in (base,next_id),"stale partial index")
    parsed={};deps={}
    def get(a,k):
        require(len(a)==33 and a[0]==k and a in objects,"missing/wrong linked typed object")
        return objects[a]
    # Independent complete physical object validation in topological type
    # order. Every ordered chunk occurrence is hashed (not sorted/deduped).
    for a in sorted(objects):
        kind=a[0];data=objects[a]
        if kind==1:
            require(0<len(data)<=MAX_CHUNK,"chunk size");parsed[a]=len(data);deps[a]=[]
        elif kind==2:
            r=Reader(data);n=r.n32();require(0<n<=PAGE_ENTRIES,"page size")
            links=[]
            for _ in range(n):
                q=r.link(1);length=r.n64();require(length>0 and len(get(q,1))==length,"chunk ref length");links.append((q,length))
            r.end();parsed[a]=links;deps[a]=[q for q,_ in links]
        elif kind==3:
            r=Reader(data);wanted=r.n64();checksum=r.take(32);n=r.n32();require(n<=MAX_PAGES and ((wanted==0)==(n==0)),"manifest count")
            length=0;digest=hashlib.sha256();pages=[]
            for i in range(n):
                q=r.link(2);page_length=r.n64();get(q,2);assert q in parsed
                links=parsed[q];require(i==n-1 or len(links)==PAGE_ENTRIES,"nonfinal page partition")
                subtotal=0
                for c,l in links:
                    chunk=get(c,1);require(len(chunk)==l,"chunk size")
                    digest.update(chunk);subtotal+=l
                require(subtotal==page_length and page_length>0,"page raw length")
                pages.append(q);length+=subtotal
            r.end();require(length==wanted and digest.digest()==checksum,"manifest raw length/digest")
            parsed[a]=(length,checksum.hex());deps[a]=pages
        elif kind==4:
            r=Reader(data);n=r.n32();require(n<=10000,"tree limit")
            rows={};prev=""
            for _ in range(n):
                path=r.text(4096);mode=r.take(1);q=r.link(3);get(q,3)
                require(mode==b"\0" and path>prev and path not in rows and not path.startswith("/") and all(s not in ("",".","..",".pebble") for s in path.split("/")),"unsupported/noncanonical tree entry")
                rows[path]=q;prev=path
            r.end()
            require(len({p.casefold() for p in rows})==len(rows),"tree case alias")
            for path in rows:
                parts=path.split("/")
                require(all("/".join(parts[:i]) not in rows for i in range(1,len(parts))),"tree collision")
            parsed[a]=rows;deps[a]=list(rows.values())
        elif kind==5:
            r=Reader(data);tree=r.link(4);get(tree,4);n=r.n32();require(n<=1,"nonlinear history")
            parents=[r.link(5) for _ in range(n)]
            for parent in parents:get(parent,5)
            author=r.text();email=r.text();seconds=struct.unpack(">q",r.take(8))[0];nanos=r.n32()
            offset=r.take(5).decode("ascii");message=r.text()
            require(nanos<1000000000 and re.fullmatch(r"[+-][0-9]{4}",offset) and int(offset[1:3])<=23 and int(offset[3:])<=59,"commit time")
            require(r.take(1)==b"\1","explicit deterministic committer required")
            committer=r.text();committer_email=r.text();r.end()
            require(author==committer==fixture.AUTHOR and email==committer_email==fixture.EMAIL,"unexpected fixture identity")
            parsed[a]=(tree,parents,seconds,nanos,offset,message);deps[a]=[tree]+parents
    reachable=set();visiting=set()
    def walk(root):
        # Typed dependencies form a DAG except commit parent links. Explicit
        # stack avoids recursion; every physical record receives validation.
        todo=[(root,False)]
        while todo:
            a,exit=todo.pop()
            if exit:
                visiting.remove(a);reachable.add(a);continue
            if a in reachable:continue
            require(a in deps and a not in visiting,"cycle")
            visiting.add(a);todo.append((a,True))
            for child in reversed(deps[a]):todo.append((child,False))
    if tip:walk(tip)
    ref_reachable=len(reachable)
    if idxstate:
        base,tree,next_id=idxstate
        if next_id!=bytes(33):
            next_tree,parents,*_=parsed[next_id]
            require(next_tree==tree and parents==([] if base==bytes(33) else [base]),"partial prepared commit mismatch")
            walk(next_id)
        walk(tree)
        if base!=bytes(33):walk(base)
    reachable_from_refs_index=len(reachable)
    orphan=len(objects)-reachable_from_refs_index
    for a in objects:walk(a)
    require(reachable==set(objects),"unverified physical record")
    require(allow_partial or orphan==0,f"unexpected complete orphan objects ({orphan})")
    exp=fixture_expected(seed,revisions)
    sizes={f"src/file{i:03}.py":len(fixture.source_bytes(i)) for i in range(fixture.SOURCE_COUNT)}
    sizes[".pebbleignore"]=len(fixture.IGNORE_BYTES);sizes["assets/scene.bin"]=seed.stat().st_size
    def tree_check(tree,revision):
        want=exp[revision];rows=parsed[tree]
        require(set(rows)==set(want),"history path set")
        for path,m in rows.items():
            size,digest=parsed[m];expected_size=sizes[path]
            if path=="src/file000.py":expected_size+=sum(len(f"# revision {i}\n".encode()) for i in range(1,revision+1))
            require(size==expected_size and digest==want[path],"historical reconstructed size/hash mismatch "+path)
        return len(rows)
    ids=[];cur=tip
    while cur is not None:
        require(cur in parsed and cur[0]==5 and cur not in ids and len(ids)<revisions+1,"missing/loop commit/too much history")
        ids.append(cur);_,parents,*_=parsed[cur];cur=parents[0] if parents else None
    require(allow_partial or len(ids)==revisions+1,"missing full history")
    steps=[];file_checks=0
    for revision,cur in enumerate(reversed(ids)):
        tree,parents,seconds,nanos,offset,message=parsed[cur]
        require((representation=="loose" or (seconds==fixture.BLOOD_EPOCH+revision and nanos==0)) and offset=="+0000" and message==("initial" if revision==0 else f"edit {revision}"),"history metadata mismatch")
        file_checks+=tree_check(tree,revision)
        steps.append({"revision":revision,"commit":typed(cur),"historical_files":len(parsed[tree]),"asset_sha256":parsed[parsed[tree]["assets/scene.bin"]][1]})
        require(len(parents)==(0 if revision==0 else 1),"parent count")
    tids=[typed(a) for a in ids]
    if ack_ids is not None:
        expected_acks=list(ack_ids)
        require(list(reversed(tids))[:len(expected_acks)]==expected_acks and (allow_partial or len(tids)==len(expected_acks)),"commit acknowledgement mismatch")
    staged_checks=0
    if idxstate:
        base,tree,next_id=idxstate
        i=len(ids)-1 if tip==next_id else len(ids)
        require(0<=i<=revisions,"partial stage revision bounds")
        staged_checks=tree_check(tree,i)
    if check_worktree:
        require(len(ids)==revisions+1 and not active_journal and idxstate is None,"cannot assert complete final worktree")
        for path,want in exp[-1].items():require(fixture.digest(repo/path)==want,"final worktree mismatch: "+path)
    return {"verified":True,"scope":f"synthetic {representation} fixture only; independent physical/typed graph/ordered historical file reconstruction, not a general fsck",
            "partial_state_audit":allow_partial,"active_journal":active_journal,"index_neutral":idxstate is None,"final_worktree_verified":check_worktree,
            "typed_records":len(objects),"ref_reachable":ref_reachable,"ref_and_index_reachable":reachable_from_refs_index,"verified_orphans":orphan,"physical_packs":len(pack_counts),"records_per_pack":pack_counts,"physical_pack_bytes":total if representation=="packed" else 0,"physical_loose_bytes":total if representation=="loose" else 0,
            "historical_file_hash_checks":file_checks,"staged_file_hash_checks":staged_checks,"native_commit_ids_newest_first":tids,"history_oldest_first":steps}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--repo",type=P,required=True);p.add_argument("--seed",type=P,required=True);p.add_argument("--revisions",type=int,default=4);p.add_argument("--report",type=P);p.add_argument("--allow-partial",action="store_true");p.add_argument("--skip-final-worktree",action="store_true")
    a=p.parse_args();result=verify(a.repo,a.seed,a.revisions,allow_partial=a.allow_partial,check_worktree=not a.skip_final_worktree)
    if a.report:a.report.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
