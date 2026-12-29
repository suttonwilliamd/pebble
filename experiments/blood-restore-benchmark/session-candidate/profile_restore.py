#!/usr/bin/env python3
"""Instrumented-only I/O diagnostic on disposable identical restore clones."""
import argparse,json,os,pathlib,shutil,subprocess,time,resource,hashlib
P=pathlib.Path
def main():
    p=argparse.ArgumentParser();p.add_argument("--out",type=P,required=True);p.add_argument("--source-repo",type=P,required=True);p.add_argument("--source-bundle",type=P,required=True);p.add_argument("--candidate-helper",type=P);p.add_argument("--io-profiler",type=P,required=True);a=p.parse_args()
    t=a.out.resolve();t.mkdir();bundle=t/"bundle";shutil.copytree(a.source_bundle,bundle)
    if a.candidate_helper:shutil.copy2(a.candidate_helper,bundle/"pebble-nestedrestore")
    repo=t/"repo";shutil.copytree(a.source_repo,repo);asset=repo/"assets/scene.bin";expected=hashlib.sha256(asset.read_bytes()).hexdigest()
    with asset.open("r+b") as f:b=f.read(1);f.seek(0);f.write(bytes([b[0]^255]))
    env={**os.environ,"LD_PRELOAD":str(a.io_profiler.resolve()),"PEBBLE_IO_PROFILE":str(t/"profile.json")}
    u0=resource.getrusage(resource.RUSAGE_CHILDREN);start=time.perf_counter_ns()
    rc=subprocess.run([bundle/"pebble-blood","restore",repo,"HEAD","assets/scene.bin"],cwd=repo,env=env,capture_output=True,timeout=180)
    wall=(time.perf_counter_ns()-start)/1e9;u=resource.getrusage(resource.RUSAGE_CHILDREN)
    assert rc.returncode==0,(rc.returncode,rc.stderr)
    assert hashlib.sha256(asset.read_bytes()).hexdigest()==expected
    d={"instrumented_only":True,"wall_s":wall,"user_cpu_s":u.ru_utime-u0.ru_utime,"system_cpu_s":u.ru_stime-u0.ru_stime,"hash_ok":True,"profile":json.load(open(t/"profile.json"))}
    (t/"summary.json").write_text(json.dumps(d,indent=2)+"\n")
if __name__=="__main__":main()
