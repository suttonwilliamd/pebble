#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
for i in $(seq 1 900);do
 if grep -q '^PASS 18 matched verified end-to-end workflows' diff-dir-full-write-long1.log 2>/dev/null;then break;fi
 if grep -q '^Traceback' diff-dir-full-write-{first16,edit16,long1}.log diff-dir-full-{flat,nested,read-long1,read-edit16,add-single,add-all}.log 2>/dev/null;then exit 1;fi
 sleep 3
done
grep -q '^PASS 18 matched verified end-to-end workflows' diff-dir-full-write-long1.log
for layout in flat nested;do
 taskset -c 2 python3 many_switch_race.py --approved-timing --count 1000 --edit-mode single --pairs 5 --layout "$layout" --base baseline-bundle/pebble-blood --candidate diff-dir-full-bundle/pebble-blood --audit-dir labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache --go-reader go-verified-reader --report "many-switch-$layout.json" >"many-switch-$layout.log" 2>&1
done
