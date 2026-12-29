#!/usr/bin/env python3
"""Independent typed raw envelope comparison to qualified original Go loose fixture.

Noncommit records only: native exact explicit timestamps/identity differ
from stock original Go benchmark generated commit metadata. No reader
execution or mutation; never treat this as Go packed fsck proof.
"""
import argparse,json,pathlib,re
import verify_raw_history as v
P=pathlib.Path
def stock(repo):
    meta=repo/".pebble";objects={}
    for f in sorted((meta/"objects").iterdir()):
        v.require(re.fullmatch(r"0[1-5]-[a-f0-9]{64}\.obj",f.name),"unexpected stock Go object")
        wire=v.exact_file(f,v.MAX_CHUNK+13)
        v.require(len(wire)>=13 and wire[:4]==b"PB2\0" and int.from_bytes(wire[5:13],"big")==len(wire)-13,"stock Go envelope format")
        address=wire[4:5]+v.sha(wire)
        v.require(f.name==f"{address[0]:02x}-{address[1:].hex()}.obj","stock Go object name/address")
        if address[0]!=5:objects[address]=wire[13:]
    return objects
def compare(native_run,stock_run):
    nd=json.load(open(native_run/"report.json"));gd=json.load(open(stock_run/"report.json"))
    v.require(gd["conditions"]["pebble_source_commit"]=="b27e8fbd38d37e4f79c57dc45133321165f36f6e","stock original Go source required")
    v.require(nd["dataset"]["initial_asset_sha256"]==gd["dataset"]["initial_asset_sha256"] and gd["dataset"]["binary_bytes"]==nd["dataset"]["binary_bytes"],"not exact synthetic input seed")
    v.require(gd["dataset"]["localized_edit_bytes"]==nd["dataset"]["localized_edit_bytes"] and gd["dataset"]["revisions_after_initial"]==nd["dataset"]["revisions_after_initial"],"not exact fixture revisions")
    result=[]
    for r in nd["trials"]:
        if r["tool"]!="blood" or not r["history_complete"]:continue
        i=r["trial"];prior=[x for x in gd["samples"] if x["tool"]=="pebble"][i-1]
        v.require(prior["all_revision_bytes_verified"] and prior["restored_bytes_verified"],"stock Go prior verification missing")
        a=stock(stock_run/f"pebble-{i}");native,_,_=v.raw_objects(native_run/f"blood-{i}"/"repo")
        b={k:w for k,w in native.items() if k[0]!=5}
        missing=set(a)-set(b);unexpected=set(b)-set(a);mismatch=sum(a[k]!=b[k] for k in a.keys()&b.keys())
        v.require(not missing and not unexpected and mismatch==0,f"native vs stock Go canonical parity mismatch: missing={len(missing)}, added={len(unexpected)}, mismatched={mismatch}")
        result.append({"trial":i,"original_go_loose_noncommit_records":len(a),"native_packed_noncommit_records":len(b),"actual_typed_ids_and_payload_bytes_equal":True})
    return {"verified":bool(result),"scope":"exact noncommit canonical typed envelope IDs and byte payload comparison against separately original-Go-qualified same-seed five-revision loose fixture; excludes commit metadata and is NOT execution of original Go packed fsck","trials":result}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--native-run",type=P,required=True);p.add_argument("--stock-go-run",type=P,required=True);p.add_argument("--report",type=P)
    a=p.parse_args();r=compare(a.native_run,a.stock_go_run)
    if a.report:a.report.write_text(json.dumps(r,indent=2)+"\n")
    print(json.dumps(r,indent=2))
if __name__=="__main__":main()
