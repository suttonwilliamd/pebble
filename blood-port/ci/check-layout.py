#!/usr/bin/env python3
"""Fail closed if a new executable root would silently disappear from CI."""
import argparse
import re
from pathlib import Path

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--tests",action="store_true")
    parser.add_argument("--count",action="store_true")
    parser.add_argument("--closure", metavar="MEMBER")
    parser.add_argument("--root",type=Path,default=Path(__file__).resolve().parent.parent)
    a=parser.parse_args()
    raw=(a.root/"workspace.blood").read_text()
    match=re.fullmatch(r'\s*Workspace\s*\{\s*members\s*:\s*\[([^\]]+)\]\s*\}\s*',raw,re.S)
    if not match:
        raise SystemExit("workspace descriptor changed: update CI inventory")
    members=re.findall(r'"([a-z0-9-]+)"',match[1])
    if not members or len(set(members))!=len(members):
        raise SystemExit("invalid member list")
    expected=", ".join(f'"{m}"' for m in members)
    if re.sub(r'\s+','',expected)!=re.sub(r'\s+','',match[1]):
        raise SystemExit("unexpected workspace member syntax")
    packages=set()
    roots={}
    deps={}
    tests=[]
    count=0
    for member in members:
        p=a.root/member
        manifest=(p/"package.blood").read_text()
        name=re.search(r'\bname\s*:\s*"([a-zA-Z0-9_]+)"',manifest)
        entry=re.search(r'\bentry\s*:\s*"([a-zA-Z0-9_.]+)"',manifest)
        if not name or name[1] in packages:
            raise SystemExit(f"invalid package name: {member}")
        packages.add(name[1])
        if entry: roots[member]=entry[1]
        deps[member]=re.findall(r'\bpath\s*:\s*"\.\./([a-z0-9-]+)"',manifest)
        if len(deps[member]) != manifest.count(".Path") or any(d not in members for d in deps[member]):
            raise SystemExit(f"unsupported dependency layout: {member}")
        n=sum(len(re.findall(r'^\s*test\s+',f.read_text(),re.M)) for f in p.glob("*.blood"))
        if n:
            tests.append(name[1]);count+=n
    builds={}
    outputs=set()
    for line in (Path(__file__).parent/"builds.tsv").read_text().splitlines():
        if not line or line.startswith("#"): continue
        member,entry,out,mode=line.split("\t")
        if member in builds or out in outputs or mode not in ("workspace","closure-reduced"):
            raise SystemExit(f"duplicate build/mode: {line}")
        if any(member in v for v in deps.values()) != (mode=="closure-reduced"):
            raise SystemExit(f"standalone executable dependency must use reduced closure: {member}")
        if not re.fullmatch(r'[a-z0-9-]+/[a-z0-9-]+',out):
            raise SystemExit("unsafe build output")
        builds[member]=entry;outputs.add(out)
    if builds!=roots:
        raise SystemExit(f"CI executable roots differ from manifest: {set(builds.items()) ^ set(roots.items())}")
    # Deliberate baseline floor; review intentional removals explicitly.
    if count<57:
        raise SystemExit(f"unexpected test count: {count} < 57")
    if a.closure:
        if a.closure not in roots:
            raise SystemExit("not an executable root")
        closure=set(); pending=[a.closure]
        while pending:
            m=pending.pop()
            if m not in closure:
                closure.add(m); pending.extend(deps[m])
        print("\n".join(m for m in members if m in closure))
    elif a.count:
        print(count)
    elif a.tests:
        print("\n".join(tests))
    else:
        print(f"{len(members)} workspace members, {len(roots)} executable roots, {len(tests)} test packages, {count} test definitions")

if __name__=="__main__":
    main()
