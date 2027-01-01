#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
for i in $(seq 1 900);do
 if grep -q '^PASS 18 exact same-tree branch switch timings' switch-dir-nested.log 2>/dev/null;then break;fi
 if grep -q '^Traceback' switch-dir-{flat,nested}.log many-switch-{flat,nested}.log diff-dir-full-write-{first16,edit16,long1}.log 2>/dev/null;then exit 1;fi
 sleep 3
done
grep -q '^PASS 18 exact same-tree branch switch timings' switch-dir-nested.log
for lane in base candidate;do
 if [[ "$lane" == base ]];then b="$r/diff-dir-full-bundle";else b="$r/switch-dir-bundle";fi
 taskset -c 2 python3 switch_dir_large_policy.py --bundle "$b" --interposer diff-dir-mutate.so --report "switch-dir-policy-$lane.json" >"switch-dir-policy-$lane.log" 2>&1
done
