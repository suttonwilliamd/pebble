#!/usr/bin/env python3
"""EXPLICIT test-only native mutation to construct a fresh disposable repository.
Not imported by server.py. No caller-provided root, filenames, binary or commands.
"""
import argparse, hashlib, json, os, secrets, sys
from pathlib import Path
from adapter import (STRUCTURED_BUNDLE_QUALIFIED,HERE,RUNTIME,BUNDLE_SOURCE,BUNDLE_EXPECTED,SOURCE_REVISION,SCHEMA,
                     FIXTURE_PATHS,parse_head,parse_refs,parse_history,parse_resolve,safe_leaf,
                     read_pinned_file,directory_pin,bounded_process,safe_env,require,AdapterError,
                     raw_leaf,ReadOnlyFixture)

from fixture_data import values,meta
from reconcile_fixture import write_fixture,graph

def construct():
    require(STRUCTURED_BUNDLE_QUALIFIED,"bundle_pin","Build and review exact candidate pins first.")
    os.umask(0o077)
    directory_pin(HERE)
    RUNTIME.mkdir(mode=0o700,exist_ok=True);directory_pin(RUNTIME,True)
    ident=secrets.token_hex(16);base=RUNTIME/("fixture-"+ident)
    base.mkdir(mode=0o700,exist_ok=False)
    repo=base/"repo";binpath=base/"bin";home=base/"home"
    for d in (repo,binpath,home):d.mkdir(mode=0o700)
    # Every executable copied byte-for-byte from the fixed qualified bundle.
    for name,expected in BUNDLE_EXPECTED.items():
        data,_=read_pinned_file(BUNDLE_SOURCE/name,4*1024*1024,True,expected)
        fd=os.open(binpath/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o700)
        with os.fdopen(fd,"wb") as f:f.write(data)
        read_pinned_file(binpath/name,4*1024*1024,True,expected)
    captures=[]
    def p(cmd,*args,init=False):
        # Writes permitted exclusively for this freshly generated fixture.
        require(cmd in ("init","add","commit","head","list-refs","history","resolve","show","diff","log","fsck"),
                "internal_error","Fixture setup command rejected.")
        out,err=bounded_process([str(binpath/"pebble-blood"),cmd,*([] if init else [str(repo)]),*map(str,args)],
                                repo,safe_env(home),timeout=90,stdout_limit=1024*1024,stderr_limit=16*1024)
        captures.append({"command":cmd,"arguments":[str(x).replace(str(base),"<fixture>") for x in args],
                         "stdout_hex":out.hex(),"stderr_utf8":err.decode("utf-8","backslashreplace")})
        return out
    p("init",init=True)
    require(parse_head(p("head"))=={"branch":"heads/main","commit":None,"state":"unborn"},"fixture_setup","Unexpected unborn HEAD.")
    require(parse_refs(p("list-refs"))==[] and parse_history(p("history"))==[],"fixture_setup","Unexpected initial refs/history.")
    ids=[];expected={}
    for revision in range(2):
        contents=values(revision)
        require(set(contents)==set(FIXTURE_PATHS),"internal_error","Fixture path mismatch.")
        for leaf,data in contents.items():
            safe_leaf(leaf);f=repo/leaf;f.parent.mkdir(mode=0o700,parents=True,exist_ok=True);f.write_bytes(data)
        stage=base/f"add-{revision}";commit=base/f"commit-{revision}"
        stage.mkdir(mode=0o700);commit.mkdir(mode=0o700)
        p("add",stage,*[a for leaf in FIXTURE_PATHS for a in ("--file",leaf)])
        p("commit",commit,"Demo Author","demo@example.invalid","Demo Committer","commit@example.invalid",
            str(1700000000+revision),str(revision),"+0000","Synthetic revision "+str(revision))
        cid=parse_resolve(p("resolve","HEAD"))
        require(cid not in ids and parse_head(p("head"))["commit"]==cid,"fixture_setup","Native commit/head disagreement.")
        ids.insert(0,cid);expected[cid]={path:meta(data) for path,data in contents.items()}
    head=parse_head(p("head"));refs=parse_refs(p("list-refs"));history=parse_history(p("history",head["commit"]))
    require(head=={"branch":"heads/main","commit":ids[0],"state":"committed"} and refs==[{"name":"heads/main","object_id":ids[0]}]
            and history==ids,"fixture_setup","Final machine output does not match generated fixture.")
    for index,cid in enumerate(reversed(ids)):
        for leaf,data in values(index).items():
            actual=p("show",cid,"--",leaf)
            require(actual==data,"fixture_setup","Native stored leaf bytes differ from deterministic fixture.")
    p("fsck")
    write_fixture(base)
    manifest={"schema":SCHEMA,"fixture_id":ident,"source_revision":SOURCE_REVISION,"bundle_sha256":BUNDLE_EXPECTED,
              "head":head,"history":history,"paths":list(FIXTURE_PATHS),"expected_leaves":expected}
    (base/"manifest.json").write_text(json.dumps(manifest,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    fixture=ReadOnlyFixture(ident)
    fixture.metadata()
    for cid in history:
        fixture.history(cid);fixture.log(cid);fixture.show_commit(cid)
        for path in FIXTURE_PATHS:fixture.file(cid,path)
    fixture.diff(ids[1],ids[0])
    g=graph()["ids"];fixture.conflict_page(g["base"],g["left"],g["right"],"0","64")
    (base/"setup-captures.json").write_text(json.dumps(captures,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"fixture_id":ident,"history_newest_first":ids,"fixture_generated":True,"actual_native_reads_verified":True,
                      "scope":"generated disposable repository only, no web server started"}))
    return ident

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--execute-native-fixture-only",action="store_true",required=True)
    p.parse_args()
    try:construct()
    except AdapterError as e:
        print(f"{e.code}: {e.message}; any partial fixture retained in private runtime for inspection.",file=sys.stderr);return 1
    return 0

if __name__=="__main__":raise SystemExit(main())
