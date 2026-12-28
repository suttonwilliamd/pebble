#!/usr/bin/env python3
"""Exact TSV boundary+digest parity and interleaved timing of two native CLI adapters."""
import argparse,json,hashlib,platform,random,statistics,subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from generate_fixtures import generate
ROOT=Path(__file__).resolve().parent
BENCHMARKS=("random-8m.bin","text-8m.bin","mixed-8m.bin","zeros-4m.bin")

def summarize(runs):
    return {k:{"median":statistics.median(x[k] for x in runs),"min":min(x[k] for x in runs),"max":max(x[k] for x in runs)} for k in runs[0]}

def validate_tsv(output,data,params):
    pos=0; count=0
    minimum,maximum,_=params
    for line in output.splitlines(keepends=True):
        if not line.endswith(b"\n"): return False,count,"unterminated row"
        try: off,n,digest=line[:-1].split(b"\t"); off,n=int(off),int(n)
        except ValueError: return False,count,"malformed row"
        if off!=pos or not 0<n<=maximum or off+n>len(data): return False,count,"invalid coverage"
        if off+n<len(data) and n<minimum: return False,count,"premature minimum boundary"
        if digest!=hashlib.sha256(data[off:off+n]).hexdigest().encode(): return False,count,"wrong SHA256"
        pos+=n; count+=1
    return (pos==len(data)),count,("ok" if pos==len(data) else "incomplete coverage")

def invoke(binary,args):
    return subprocess.run([str(binary),*map(str,args)],stdout=subprocess.PIPE,stderr=subprocess.PIPE)

def status(r,fixtures):
    return {"returncode":r.returncode,"stdout_bytes":len(r.stdout),"stderr_excerpt":r.stderr.replace(str(fixtures).encode(),b"fixtures")[:160].decode("utf-8","replace")}

def checked_cases(go,blood,fixtures):
    valid=[(x,()) for x in sorted(fixtures.glob("*.bin"))]
    # Exercise independent parameter regimes; default upstream masks remain unchanged.
    for name in ("lookahead.bin","noise-65536.bin","zeros-8193.bin","revision-base.bin"):
        for params in ((4,12,2),(64,1024,16),(48,48,48),(1,1,1),(4096,4096,16),(1024,4096,1024)):
            # Tiny chunk settings on large data are correct but would emit huge outputs unnecessarily.
            if name!="lookahead.bin" and params in ((4,12,2),(1,1,1)): continue
            valid.append((fixtures/name,params))
    result=[]
    for path,params in valid:
        args=[path,*params]; data=path.read_bytes()
        ga,ba=invoke(go,args),invoke(blood,args)
        gvalid,gcount,gdetail=validate_tsv(ga.stdout,data,params or (512,8192,48))
        bvalid,bcount,bdetail=validate_tsv(ba.stdout,data,params or (512,8192,48))
        same=ga.stdout==ba.stdout
        result.append({"file":path.name,"params":list(params) or "default","input_bytes":len(data),"go":{"valid":gvalid,"chunks":gcount,"detail":gdetail,**status(ga,fixtures)},"blood":{"valid":bvalid,"chunks":bcount,"detail":bdetail,**status(ba,fixtures)},"exact_parity":same,"pass":same and gvalid and bvalid and ga.returncode==ba.returncode==0 and not ga.stderr and not ba.stderr})
    bad=[("no-args",[]),("missing-file",[fixtures/"does-not-exist.bin"]),("zero-min",[fixtures/"lookahead.bin",0,8192,48]),("max-below-min",[fixtures/"lookahead.bin",512,511,48]),("window-zero",[fixtures/"lookahead.bin",512,8192,0]),("window-above-min",[fixtures/"lookahead.bin",512,8192,513]),("non-numeric",[fixtures/"lookahead.bin","x",8192,48]),("negative-min",[fixtures/"lookahead.bin",-1,8192,48]),("wrong-arity",[fixtures/"lookahead.bin",512])]
    for name,args in bad:
        ga,ba=invoke(go,args),invoke(blood,args)
        result.append({"error_case":name,"go":status(ga,fixtures),"blood":status(ba,fixtures),"pass":ga.returncode!=0 and ba.returncode!=0 and not ga.stdout and not ba.stdout})
    return result

def measure(helper,binary,args):
    return json.loads(subprocess.check_output([str(helper),str(binary),*map(str,args)],text=True))

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--go",type=Path,required=True); p.add_argument("--blood",type=Path,required=True)
    p.add_argument("--fixtures",type=Path,default=ROOT/"fixtures")
    p.add_argument("--out",type=Path,default=ROOT/"comparison.json")
    p.add_argument("--runs",type=int,default=7)
    p.add_argument("--go-label",default="original Go ROCK")
    p.add_argument("--blood-label",default="Blood ROCK")
    a=p.parse_args()
    if a.runs<2: p.error("--runs must be >=2")
    fixtures=a.fixtures.resolve(); generate(fixtures)
    bins={name:getattr(a,name).resolve(strict=True) for name in ("go","blood")}
    cases=checked_cases(bins["go"],bins["blood"],fixtures)
    report={"platform":platform.platform(),"method":"Exact stdout TSV and independently verified SHA256/coverage before timing. One warmup per binary/file, randomized interleaved repetitions, warm filesystem cache, native fork/exec/wait4, stdout/stderr discarded for timing. End-to-end read+actual CDC+SHA256+TSV formatting; no VCS/database work.","runs_per_workload":a.runs,"labels":{"go":a.go_label,"blood":a.blood_label},"correctness":cases,"results":{name:{"binary_bytes":b.stat().st_size,"benchmarks":{}} for name,b in bins.items()}}
    rng=random.Random(20261228)
    failure=any(not c["pass"] for c in cases)
    with TemporaryDirectory() as d:
        helper=Path(d)/"measure";subprocess.run(["gcc","-O2",str(ROOT/"measure.c"),"-o",str(helper)],check=True)
        for workload in BENCHMARKS:
            path=fixtures/workload; nbytes=path.stat().st_size
            case=next(c for c in cases if c.get("file")==workload and c["params"]=="default")
            if not case["pass"]:
                for name in bins: report["results"][name]["benchmarks"][workload]={"input_bytes":nbytes,"skipped":"correctness failed"}
                continue
            for b in bins.values(): measure(helper,b,[path])
            raw={name:[] for name in bins}
            for i in range(a.runs):
                order=list(bins);rng.shuffle(order)
                for name in order: raw[name].append(measure(helper,bins[name],[path]))
            for name,runs in raw.items():
                for x in runs:x["mib_per_s"]=nbytes/(1<<20)/x["wall_s"]
                report["results"][name]["benchmarks"][workload]={"input_bytes":nbytes,"runs":runs,"summary":summarize(runs)}
    a.out.write_text(json.dumps(report,indent=2)+"\n")
    print(f"{sum(c['pass'] for c in cases)}/{len(cases)} correctness cases")
    for name,value in report["results"].items():
        print(name,value["binary_bytes"],"bytes")
        for workload,b in value["benchmarks"].items():
            print(workload,b.get("summary",b))
    return 1 if failure else 0
if __name__=="__main__": raise SystemExit(main())
