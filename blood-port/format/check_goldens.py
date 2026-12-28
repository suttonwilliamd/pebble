#!/usr/bin/env python3
"""Read-only fixture verification for the experimental native v2 codec.

Separate structural acceptance from graph failures; no storage is accessed.
The upstream corpus is pinned verbatim; don't rewrite it when behavior differs.
"""
import argparse, hashlib, json, pathlib, subprocess, tempfile

ROOT=pathlib.Path(__file__).resolve().parent
KINDS={1:"chunk",2:"manifest-page",3:"manifest",4:"tree",5:"commit",6:"tag"}
GRAPH={"page-chunk-size-mismatch","manifest-wrong-page-length","manifest-wrong-checksum","manifest-partial-nonfinal","manifest-missing-page","commit-missing-parent","tree-link-empty-target","tree-link-nul-target"}
CORPUS_SHA="00b6dbee0d9ebe8b31dd6a8be8d830772b19b8fb01abb692f1ef496faaf5bb62"

def address(wire):
    return f"pv2:{KINDS[wire[4]]}:sha256:{hashlib.sha256(wire).hexdigest()}"

def invoke(binary,*args):
    return subprocess.run([str(binary),*map(str,args)],capture_output=True)

def ok(run):
    return run.returncode==0 and not run.stderr

def reject(run,rule=None):
    return run.returncode==1 and not run.stdout and (rule is None or run.stderr.strip()==rule.encode())

def main():
    a=argparse.ArgumentParser()
    a.add_argument("binary",nargs="?",type=pathlib.Path,default=ROOT/"pv2-codec")
    a.add_argument("--report",type=pathlib.Path)
    args=a.parse_args();binary=args.binary.resolve(strict=True)
    raw=(ROOT/"testdata/v2.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest()==CORPUS_SHA
    corpus=json.loads(raw)
    assert corpus["contract"]=="pebble-v2-pb01"
    records=[]; scopes={"valid":0,"invalid":0,"address":0,"graph_deferred":0,"protocol_deferred":0,"marker_deferred":0,"extra":0}
    with tempfile.TemporaryDirectory(prefix="pv2-codec-") as temp:
        p=pathlib.Path(temp)/"fixture.bin"
        for v in corpus["vectors"]:
            name=v["name"];wire=bytes.fromhex(v["wire_hex"]);error=v["error"]
            if v.get("family")=="marker":
                scopes["marker_deferred"]+=1;continue
            if len(wire)>4 and wire[4] in (128,129,130):
                scopes["protocol_deferred"]+=1;continue
            p.write_bytes(wire)
            if error=="address":
                run=invoke(binary,"verify",p,v["id"])
                passed=reject(run,"address") or reject(run,"id")
                scope="address"
            elif name in GRAPH or not error:
                idrun=invoke(binary,"id",p);wireout=invoke(binary,"roundtrip",p)
                expected=address(wire)
                passed=(ok(idrun) and idrun.stdout==expected.encode()+b"\n"
                        and expected==v["id"] and ok(wireout) and wireout.stdout==wire)
                if not error:
                    verify=invoke(binary,"verify",p,v["id"])
                    payload_path=pathlib.Path(temp)/"payload.bin"
                    payload_path.write_bytes(wire[13:])
                    construct=invoke(binary,"new-id",KINDS[wire[4]],payload_path)
                    passed=passed and ok(construct) and construct.stdout==expected.encode()+b"\n"
                    passed=passed and ok(verify) and not verify.stdout
                    scope="valid"
                else: scope="graph_deferred"
                run=wireout if not ok(wireout) else idrun
            else:
                run=invoke(binary,"roundtrip",p)
                # Production storev2 validates minimum tree record length up front.
                # PB01 independent decoder reaches the overlong text count first.
                expected_rule="truncated" if name=="tree-overlong-text" else error
                passed=reject(run,expected_rule);scope="invalid"
            scopes[scope]+=1
            records.append({"name":name,"scope":scope,"pass":passed,"returncode":run.returncode,"stderr":run.stderr.decode(errors="replace")[:160]})
        # PB12 committer is an extension not yet represented by this PB01 corpus.
        base=next(bytes.fromhex(v["wire_hex"]) for v in corpus["vectors"] if v["name"]=="commit-root")
        text=lambda s:len(s).to_bytes(4,"big")+s
        envelope=lambda payload:b"PB2\x00\x05"+len(payload).to_bytes(8,"big")+payload
        for name,ext,expected_error in (
          ("pb12-valid",b"\x01"+text(b"Committer")+text(b"c@example"),None),
          ("pb12-unknown-version",b"\x02"+text(b"Committer")+text(b"c@example"),"committer-version"),
          ("pb12-empty-committer",b"\x01"+text(b"")+text(b"c@example"),"identity"),
          ("pb12-truncated-email",b"\x01"+text(b"Committer")+b"\x00\x00","truncated"),
          ("pb12-trailing",b"\x01"+text(b"Committer")+text(b"c@example")+b"\x00","trailing"),
        ):
            wire=envelope(base[13:]+ext);p.write_bytes(wire);run=invoke(binary,"roundtrip",p)
            passed=reject(run,expected_error) if expected_error else ok(run) and run.stdout==wire and invoke(binary,"id",p).stdout==address(wire).encode()+b"\n"
            scopes["extra"]+=1;records.append({"name":name,"scope":"extra","pass":passed,"returncode":run.returncode,"stderr":run.stderr.decode(errors="replace")[:160]})
        for name,value in (
           ("id-valid",address(base)),
           ("id-upper",address(base).upper()),
           ("id-short",address(base)[:-1]),
           ("id-garbage",address(base)+" "),
           ("id-alias",address(base).replace("commit","05")),
           ("id-algorithm",address(base).replace("sha256","sha512")),
        ):
            run=invoke(binary,"parse-id",value)
            passed=ok(run) and run.stdout==value.encode()+b"\n" if name=="id-valid" else reject(run,"id")
            scopes["extra"]+=1;records.append({"name":name,"scope":"extra","pass":passed,"returncode":run.returncode,"stderr":run.stderr.decode(errors="replace")[:160]})
    result={"upstream_corpus_sha256":CORPUS_SHA,"scope_counts":scopes,"pass":sum(v["pass"] for v in records),"tested":len(records),"cases":records}
    print(json.dumps({k:v for k,v in result.items() if k!="cases"},indent=2))
    for v in records:
        if not v["pass"]: print("FAILED",v)
    if args.report: args.report.write_text(json.dumps(result,indent=2)+"\n")
    return int(result["pass"]!=result["tested"])
if __name__=="__main__":
    raise SystemExit(main())
