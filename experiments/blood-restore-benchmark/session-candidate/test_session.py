#!/usr/bin/env python3
"""Only disposable exact direct-session wire/namespace mutation fixtures."""
import argparse, hashlib, json, os, pathlib, select, shutil, subprocess, tempfile, time, sys
P=pathlib.Path;HERE=P(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument("--source",type=P,required=True);p.add_argument("--fixture",type=P,required=True);p.add_argument("--go",type=P,required=True);p.add_argument("--report",type=P);a=p.parse_args()
sys.path.insert(0,str(a.source/"format"))
from check_packs import publish,write_record,MAGIC,U32,U64,sha
from check_graphs import init,put,address,snapshot
V={x["name"]:x for x in json.load(open(a.source/"format/testdata/v2.json"))["vectors"]}
wire=lambda n:bytes.fromhex(V[n]["wire_hex"])
B=HERE/"bin/pv2-codec";R=HERE/"bin/pebble-nestedrestore";results=[]
def check(name,ok,d=""):results.append({"name":name,"pass":bool(ok),"detail":str(d)})
def pack(root,wires,codec=0):
    records=[write_record(w,codec=codec) for w in sorted(wires,key=lambda w:bytes([w[4]])+sha(w))]
    return publish(root,MAGIC+U32(len(records))+b"".join(records),records)
def fixtures(root,name="manifest-new"):
    init(root);found=[]
    def add(n):
        found.append(wire(n))
        for k in V[n].get("dependencies",[]):add(k)
    add(name);return found,address(found[0])
def command(repo,id,env=None):
    return subprocess.run([B,"materialize-manifest",repo,id],capture_output=True,env=env,timeout=20)
def packed_test(label,kind=0,duplicates=False,loose=False,invalid=False):
    r=t/label;ws,id=fixtures(r)
    pack(r,ws,kind)
    if duplicates:pack(r,ws,1-kind)
    if loose:
        for w in ws:put(r,w)
        if invalid:put(r,ws[-1]).write_bytes(ws[-1][:-1]+b"X")
        # put() generated filename based on original wire; modifying payload retains name.
    before=snapshot(r);resp=command(r,id)
    check(label,(resp.returncode!=0 and not resp.stdout if invalid else resp.returncode==0 and resp.stdout==wire("chunk-binary")[13:]) and before==snapshot(r),resp.stderr)
with tempfile.TemporaryDirectory(prefix="pebble-session-tests-") as tmp:
    t=P(tmp)
    packed_test("raw")
    packed_test("zlib",1)
    packed_test("two pack duplicate",duplicates=True)
    packed_test("valid loose duplicate",loose=True)
    packed_test("corrupt loose duplicate",loose=True,invalid=True)
    root=t/"loose";ws,id=fixtures(root)
    for w in ws:put(root,w)
    before=snapshot(root);r=command(root,id);check("loose exact",r.returncode==0 and r.stdout==wire("chunk-binary")[13:] and before==snapshot(root))
    for name in ("manifest-wrong-checksum","manifest-wrong-page-length","manifest-partial-nonfinal"):
        root=t/name;ws,id=fixtures(root,name);pack(root,ws);r=command(root,id);check(name,r.returncode!=0 and not r.stdout,r.stderr)
    root=t/"empty";ws,id=fixtures(root,"manifest-empty");pack(root,ws);r=command(root,id);check("empty manifest",r.returncode==0 and r.stdout==b"")
    # Same repeated chunk occurs in full first page and final page, exact order.
    def envelope(k,data):return b"PB2\0"+bytes([k])+U64(len(data))+data
    def edge(w,n):return bytes([w[4]])+sha(w)+U64(n)
    c=wire("chunk-a");page1=envelope(2,U32(1024)+edge(c,1)*1024);page2=envelope(2,U32(1)+edge(c,1));data=b"A"*1025
    m=envelope(3,U64(len(data))+sha(data)+U32(2)+edge(page1,1024)+edge(page2,1));root=t/"multi";init(root);pack(root,[c,page1,page2,m]);r=command(root,address(m));check("multi full-page ordered repeated chunk",r.returncode==0 and r.stdout==data,r.stderr)
    for name in ("queried-pack-corruption","unrelated-pack-corruption","new-orphan-index","new-invalid-namespace"):
        root=t/name;ws,id=fixtures(root);mainpack=pack(root,ws);other=pack(root,[wire("chunk-a")])
        action="flip"
        if name=="queried-pack-corruption":target=mainpack
        elif name=="unrelated-pack-corruption":target=other
        elif name=="new-orphan-index":target=root/".pebble"/("pack-"+"f"*64+".idx");action="create"
        else:target=root/".pebble/pack-invalid";action="create"
        witness=t/(name+".witness");env={**os.environ,"LD_PRELOAD":str(HERE/"mutate_between_reads.so"),"PB_TEST_MUTATE_PATH":str(target),"PB_TEST_MUTATE_ACTION":action,"PB_TEST_MUTATE_WITNESS":str(witness)}
        r=command(root,id,env);check(name,witness.read_bytes()==b"ok" and r.returncode!=0 and not r.stdout,r.stderr)
    # Late transactional graph verification after materialization and durable
    # journal publication remains a separate boundary and must reject damage.
    root=t/"late-graph";shutil.copytree(a.fixture,root)
    asset=root/"assets/scene.bin";original=asset.read_bytes();dirty=bytes([original[0]^0xff])+original[1:];asset.write_bytes(dirty)
    proc=subprocess.Popen([R,"restore",root,"HEAD","assets/scene.bin","--pause=journal-published"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        assert select.select([proc.stdout],[],[],30)[0]
        assert b"PAUSED journal-published" in proc.stdout.readline()
        bad=next((root/".pebble").glob("pack-*.pack"));previous=bad.read_bytes();bad.write_bytes(previous[:13]+bytes([previous[13]^0x80])+previous[14:])
        out,err=proc.communicate(b"x",timeout=30)
        check("late pack corruption after durable journal stops transaction",proc.returncode==3 and asset.read_bytes()==dirty and (root/".pebble/worktree-journal").exists(),err)
        bad.write_bytes(previous)
        # Old Go recover on candidate-produced exact journal after re-establishing
        # the original immutable bytes. Keep actual test only in the clone.
        rec=subprocess.run([a.go,"recover"],cwd=root,capture_output=True,timeout=180)
        check("original Go recovery after exact immutable bytes restored",rec.returncode==0 and asset.read_bytes()==original and not (root/".pebble/worktree-journal").exists(),rec.stderr)
    finally:
        if proc.poll() is None:proc.kill();proc.communicate()
n=sum(x["pass"] for x in results)
report={"passed":n,"total":len(results),"results":results}
if a.report:a.report.write_text(json.dumps(report,indent=2)+"\n")
print(f"{n}/{len(results)} verified-session tests")
for x in results:
    if not x["pass"]:print(x)
assert n==len(results)
