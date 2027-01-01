#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
for i in $(seq 1 900);do
 if grep -q '^PASS 15 exact same-tree branch switch timings' many-switch-nested.log 2>/dev/null;then break;fi
 if grep -q '^Traceback' many-switch-{flat,nested}.log diff-dir-full-write-{first16,edit16,long1}.log diff-dir-full-{flat,nested,read-long1,read-edit16,add-single,add-all}.log 2>/dev/null;then exit 1;fi
 sleep 3
done
grep -q '^PASS 15 exact same-tree branch switch timings' many-switch-nested.log
./build-switch-dir-lab.sh >switch-dir-build.log 2>&1
for layout in flat nested;do
 taskset -c 2 python3 many_switch_race.py --approved-timing --count 1000 --edit-mode single --pairs 6 --layout "$layout" --base diff-dir-full-bundle/pebble-blood --candidate switch-dir-bundle/pebble-blood --audit-dir labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache --go-reader go-verified-reader --report "switch-dir-$layout.json" >"switch-dir-$layout.log" 2>&1
done
