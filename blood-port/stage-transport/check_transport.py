#!/usr/bin/env python3
"""Stage transport -> exact Go canonical bytes -> actual Blood pack append -> Go fsck."""
import argparse,hashlib,importlib.util,json,os,pathlib,random,shutil,subprocess,tempfile
ROOT=pathlib.Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("stage_oracle",ROOT.parent/"staging/check_staging.py");stage=importlib.util.module_from_spec(spec);spec.loader.exec_module(stage)
def run(bin,repo,*args,env=None):return subprocess.run([str(bin),*map(str,args)],cwd=repo,env=env,capture_output=True,timeout=120)
must=stage.must
def parse_batch(data):
    assert data[:8]==b"PBBATCH\0" and 12<=len(data)<=64*1024*1024
    n=int.from_bytes(data[8:12],"big");assert 0<n<=4096
    offset=12;entries={};prev=b""
    for _ in range(n):
        key=data[offset:offset+33];size=int.from_bytes(data[offset+33:offset+41],"big");offset+=41
        wire=data[offset:offset+size];offset+=size
        assert len(wire)==size and key>prev and wire[:4]==b"PB2\0" and wire[4]==key[0] and hashlib.sha256(wire).digest()==key[1:] and int.from_bytes(wire[5:13],"big")==size-13
        entries[key]=wire;prev=key
    assert offset==len(data)
    return entries
def parse_sidecar(data,batch):
    lines=data.decode().splitlines();assert lines[0]=="PBSTAGE-PLAN 1"
    rows=[line.split("\t") for line in lines[1:]]
    meta={x[0]:x[1] for x in rows if x[0] not in ("capture","delete")}
    meta["capture-proof"]=[(x[1],int(x[2]),x[3]) for x in rows if x[0]=="capture"]
    meta["delete-proof"]=[x[1] for x in rows if x[0]=="delete"]
    assert int(meta["captures"])==len(meta["capture-proof"]) and int(meta["deletions"])==len(meta["delete-proof"])
    assert meta["capture-proof"]==sorted(meta["capture-proof"]) and meta["delete-proof"]==sorted(meta["delete-proof"])
    assert meta["batch-sha256"]==hashlib.sha256(batch).hexdigest() and int(meta["bytes"])==len(batch)
    assert int(meta["records"])==len(parse_batch(batch))
    return meta
def read_wire(repo,key):
    wire=(repo/".pebble/objects"/f"0{key[0]}-{key[1:].hex()}.obj").read_bytes()
    assert hashlib.sha256(wire).digest()==key[1:];return wire
def expected_batch(repo,tree,selected):
    objects={}
    def visit(key):
        if key in objects:return
        wire=read_wire(repo,key);objects[key]=wire;kind=key[0];data=wire[13:]
        if kind==1:return
        if kind in (2,3):
            offset=44 if kind==3 else 4
            while offset<len(data):visit(data[offset:offset+33]);offset+=41
    objects[tree]=read_wire(repo,tree)
    for path,mode,id in stage.tree_entries(repo,tree):
        if path in selected:visit(stage.fromtext(id))
    return objects
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--binary",type=pathlib.Path,default=ROOT/"pebble-stage-transport")
    p.add_argument("--first",type=pathlib.Path,default=ROOT.parent/"pack-writer/pebble-packwriter")
    p.add_argument("--append",type=pathlib.Path,default=ROOT.parent/"pack-append/pebble-packappend")
    p.add_argument("--reader",type=pathlib.Path,default=ROOT.parent/"format/pv2-codec")
    p.add_argument("--go-pebble",type=pathlib.Path,required=True)
    p.add_argument("--report",type=pathlib.Path)
    a=p.parse_args();binary,first,append,reader,go=[getattr(a,k).resolve(strict=True) for k in ("binary","first","append","reader","go_pebble")];results=[]
    with tempfile.TemporaryDirectory(prefix="pebble-transport-") as tmp:
        tmp=pathlib.Path(tmp);home=tmp/"home";home.mkdir();repo=tmp/"go";repo.mkdir()
        env={**os.environ,"HOME":str(home),"XDG_CONFIG_HOME":str(home),"PEBBLE_AUTHOR":"Fixture","PEBBLE_EMAIL":"fixture@example.invalid"}
        def record(name,ok,detail=""):results.append({"name":name,"pass":bool(ok),"detail":str(detail)})
        def g(cwd,*args):return run(go,cwd,*args,env=env)
        must(g(repo,"init"))
        (repo/"dir").mkdir();(repo/"a").write_bytes(random.Random(19).randbytes(90_000));(repo/"dir/copy").write_bytes((repo/"a").read_bytes())
        (repo/"empty").write_bytes(b"");(repo/"large").write_bytes(b"\0"*(8192*1024+1))
        (repo/"exec").write_bytes(b"#!/bin/sh\n");(repo/"exec").chmod(0o701)
        (repo/"ü.txt").write_bytes(b"\xff\x00\n");(repo/"link").symlink_to("a");(repo/"dangling").symlink_to("nonexistent");(repo/"omitted").write_text("not selected")
        must(g(repo,"enable-filesystem"))
        packed=tmp/"packed";shutil.copytree(repo,packed,symlinks=True)
        def transport(cwd,files=(),deletes=()):
            args=[]
            for x in files:args+=["--file",x]
            for x in deletes:args+=["--delete",x]
            before=stage.snapshot(cwd);rc=run(binary,cwd,cwd,*args)
            assert before==stage.snapshot(cwd),(rc.args,"transport mutated repository")
            raw=must(rc);meta=parse_sidecar(rc.stderr,raw)
            assert bytes.fromhex(meta["marker-wire"])==(cwd/".pebble/format").read_bytes()
            return raw,meta,parse_batch(raw)
        def verify_object_batch(cwd,batch):
            for id,w in batch.items():
                assert must(run(reader,cwd,"copy-object",cwd,stage.tid(id)))==w
        def compare_and_pack(name,files,deletes,writer,command):
            raw,meta,entries=transport(packed,files,deletes)
            # deterministic order independent of caller capture ordering
            again,again_meta,_=transport(packed,list(reversed(files)),list(reversed(deletes)))
            record(name+" deterministic sorted batch/sidecar",again==raw and again_meta==meta)
            must(g(repo,"add","--",*files,*deletes))
            oracle_index=(repo/".pebble/index").read_bytes();oracle_state=stage.parse_index(oracle_index)
            assert meta["capture-proof"]==[e for e in stage.tree_entries(repo,oracle_state[2]) if e[0] in files] and meta["delete-proof"]==sorted(deletes)
            expected=expected_batch(repo,oracle_state[2],files)
            record(name+" exact raw typed object envelopes and canonical index",entries==expected and bytes.fromhex(meta["index-wire"])==oracle_index and meta["tree"]==stage.tid(oracle_state[2]),f"{len(entries)} objects, {len(raw)} bytes")
            batch_file=tmp/f"{name}.batch";batch_file.write_bytes(raw)
            published=run(writer,packed,command,packed,batch_file)
            record(name+" existing pack publisher accepts transport",published.returncode==0,must(published).decode(errors="replace"))
            verify_object_batch(packed,entries)
            assert run(reader,packed,"verify-graph",packed,meta["tree"]).returncode==0
            record(name+" both readers verify stored objects and closure",g(packed,"fsck").returncode==0)
            # Fixture setup ONLY: independently verified Go-produced index bytes
            # and Go marker. Never interpret this as Blood durable index write.
            (packed/".pebble/format").write_bytes((repo/".pebble/format").read_bytes())
            (packed/".pebble/index").write_bytes(oracle_index)
            record(name+" Go fsck accepts staged tree in Blood packed-only store",g(packed,"fsck").returncode==0 and not list((packed/".pebble/objects").iterdir()))
            return raw,meta,entries,batch_file
        files=["a","dir/copy","empty","large","exec","ü.txt","link","dangling"]
        first_raw,first_meta,first_entries,first_batch=compare_and_pack("initial",files,[],first,"pack")
        for dst in (repo,packed):
            (dst/"a").write_bytes(b"new\x00"+(dst/"dir/copy").read_bytes()[:30000]);(dst/"new").write_bytes((dst/"dir/copy").read_bytes());(dst/"empty").unlink()
        raw,meta,entries,batch_file=compare_and_pack("append",["a","new"],["empty"],append,"append")
        retry=run(append,packed,"append",packed,batch_file)
        record("append retries exact batch idempotently",retry.returncode==0 and b"count=0" in retry.stdout,must(retry).decode())
        for dst in (repo,packed):(dst/"ü.txt").unlink()
        compare_and_pack("deletion-only",[],["ü.txt"],append,"append")
        def rejected(name,*args):
            before=stage.snapshot(packed);r=run(binary,packed,packed,*args);record(name,r.returncode!=0 and not r.stdout and before==stage.snapshot(packed),r.stderr.decode(errors="replace").strip())
        rejected("unsafe capture","--file","../home")
        rejected("missing path","--file","absent")
        rejected("existing tracked deletion","--delete","a")
        rejected("duplicate selection","--file","a","--file","a")
        rejected("empty selection")
        old=(packed/".pebble/index").read_bytes();(packed/".pebble/index").write_bytes(old[:-1]+bytes([old[-1]^1]));rejected("corrupt prior index","--file","a");(packed/".pebble/index").write_bytes(old)
        os.mkfifo(packed/"pipe");rejected("FIFO capture","--file","pipe");(packed/"pipe").unlink()
        (packed/"dirlink").symlink_to("dir",target_is_directory=True);rejected("symlink ancestor","--file","dirlink/copy")
        must(g(packed,"fsck"))
    if a.report:a.report.write_text(json.dumps(results,indent=2)+"\n")
    for r in results:print("PASS" if r["pass"] else "FAIL",r["name"],r["detail"])
    print(f"{sum(r['pass'] for r in results)}/{len(results)} passed");return 0 if all(r["pass"] for r in results) else 1
if __name__=="__main__":raise SystemExit(main())
