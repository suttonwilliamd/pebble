#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
for i in $(seq 1 1800);do
 if grep -q '^PASS 18 matched verified end-to-end workflows' switch-dir-full-write-long1.log 2>/dev/null;then break;fi
 if grep -q '^FAIL ' switch-dir-full-regressions.log || grep -q '^Traceback' switch-dir-full-{flat,nested,diff-flat,diff-nested,read-long1,read-edit16,add-single,add-all,write-first16,write-edit16,write-long1}.log 2>/dev/null;then exit 1;fi
 sleep 3
done
grep -q '^PASS 18 matched verified end-to-end workflows' switch-dir-full-write-long1.log
for layout in flat nested;do
 taskset -c 2 python3 many_all_dirty_diff_race.py --approved-timing --count 1000 --edit-mode all --pairs 6 --layout "$layout" --base baseline-bundle/pebble-blood --candidate diff-dir-full-bundle/pebble-blood --audit-dir labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache --go-reader go-verified-reader --report "all-dirty-diff-$layout.json" >"all-dirty-diff-$layout.log" 2>&1
done
