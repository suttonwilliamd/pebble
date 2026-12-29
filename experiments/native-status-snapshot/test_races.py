#!/usr/bin/env python3
import argparse,json,os,pathlib,subprocess,tempfile
P=pathlib.Path
def main():
    p=argparse.ArgumentParser();p.add_argument("--binary",type=P,required=True);p.add_argument("--go",type=P,required=True);p.add_argument("--preload",type=P,required=True);p.add_argument("--report",type=P,required=True);a=p.parse_args()
    cases=[]
    with tempfile.TemporaryDirectory(prefix="native-capture-race-")as tmp:
        for leaf in ("race.bin","HEAD"):
            r=P(tmp)/leaf;r.mkdir()
            subprocess.run([a.go.resolve(),"init"],cwd=r,check=True,stdout=subprocess.DEVNULL)
            (r/"race.bin").write_bytes(b"A")
            original=(r/".pebble/HEAD").stat()
            x=subprocess.run([a.binary.resolve(),"capture-status",r],cwd=r,env={**os.environ,"LD_PRELOAD":str(a.preload.resolve()),"PB_SNAPSHOT_TEST_RACE":leaf},stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
            assert b"fixture-race-applied" in x.stderr,(leaf,x.returncode,x.stderr)
            assert x.returncode!=0 and not x.stdout,(leaf,x.returncode,x.stderr)
            if leaf=="race.bin":assert (r/leaf).read_bytes()==b"B"
            else:assert (r/".pebble/HEAD").stat().st_ino!=original.st_ino and (r/".pebble/HEAD").read_text()=="ref: heads/main\n"
            cases.append({"leaf":leaf,"applied":True,"rejected":True,"later_edit_preserved":True,"stderr":x.stderr.decode().strip()})
    a.report.write_text(json.dumps({"pass":len(cases),"cases":cases},indent=2)+"\n")
    print("PASS",len(cases),"native observed-race injected fixtures")
if __name__=="__main__":main()
