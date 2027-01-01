#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
for i in $(seq 1 2400);do
 if grep -q '^PASS 18 matched verified end-to-end workflows' dirty-manifest-full-write-long1.log 2>/dev/null;then break;fi
 if grep -q '^FAIL ' dirty-manifest-full-regressions.log 2>/dev/null || grep -q '^Traceback' dirty-manifest-full-{flat,nested,single-flat,single-nested,read-long1,read-edit16,add-single,add-all,write-first16,write-edit16,write-long1}.log 2>/dev/null;then exit 1;fi
 sleep 3
done
grep -q '^PASS 18 matched verified end-to-end workflows' dirty-manifest-full-write-long1.log
for mode in single all;do
 for layout in flat nested;do
  taskset -c 2 python3 real_source_diff_race.py --approved-timing --source labs --source-ref 77068da349306d72fe6d4d7f5c76f50e782b5dec --edit-mode "$mode" --pairs 6 --layout "$layout" --base diff-dir-full-bundle/pebble-blood --candidate dirty-manifest-full-bundle/pebble-blood --audit-dir labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache --go-reader go-verified-reader --report "real-source-diff-$mode-$layout.json" >"real-source-diff-$mode-$layout.log" 2>&1
 done
done
