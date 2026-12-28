#!/usr/bin/env python3
"""Compare noncommit canonical records across two synthetic same-policy benchmark runs."""
from pathlib import Path
import argparse, hashlib, json
p=argparse.ArgumentParser()
p.add_argument("--before",type=Path,required=True)
p.add_argument("--after",type=Path,required=True)
p.add_argument("--out",type=Path,required=True)
a=p.parse_args()
repos=[d.name for d in sorted(a.before.glob("pebble-*")) if d.is_dir()]
assert repos and repos==[d.name for d in sorted(a.after.glob("pebble-*")) if d.is_dir()]
def objects(repo):
    return {x.name:hashlib.sha256(x.read_bytes()).hexdigest() for x in (repo/".pebble/objects").glob("*.obj") if x.name[:2] in ("01","02","03","04")}
rows=[]
for name in repos:
    before,after=objects(a.before/name),objects(a.after/name)
    assert before and before==after,(name,len(before),len(after))
    rows.append({"repo":name,"matching_noncommit_canonical_objects":len(before)})
a.out.write_text(json.dumps(rows,indent=2)+"\n")
print(rows)
