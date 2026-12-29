#!/usr/bin/env python3
"""Same native fixture, read-only stage transport qualification after disposable init."""
import argparse,json,os,pathlib,random,subprocess
import benchmark_native as common
P=pathlib.Path
def main():
    p=argparse.ArgumentParser();p.add_argument("--out",type=P,required=True);p.add_argument("--bundle",type=P,required=True);p.add_argument("--transport",type=P,required=True);a=p.parse_args()
    t=a.out.resolve();t.mkdir();repo=t/"repo";seed=t/"seed.bin";seed.write_bytes(random.Random(common.SEED).randbytes(16<<20));common.prepare_tree(repo,seed)
    public=(a.bundle/"pebble-blood").resolve()
    def run(argv):return subprocess.run(list(map(str,argv)),cwd=repo,env=os.environ,capture_output=True,timeout=180)
    assert run([public,"init"]).returncode==0
    assert run([public,"enable-staging",repo]).returncode==0
    out={}
    for name,paths in [("full",common.select_initial()),("asset_only",["assets/scene.bin"])]:
        rc=run([a.transport.resolve(),repo,*[a for f in paths for a in ("--file",f)]])
        out[name]={"returncode":rc.returncode,"stderr":rc.stderr.decode(errors="replace")[:500]}
        if rc.returncode==0:out[name].update(common.inspect_batch(rc.stdout))
    (t/"report.json").write_text(json.dumps(out,indent=2)+"\n");print(json.dumps(out,indent=2))
if __name__=="__main__":main()
