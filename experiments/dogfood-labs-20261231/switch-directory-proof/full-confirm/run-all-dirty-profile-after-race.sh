#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
for i in $(seq 1 900);do
 if grep -q '^PASS 36 exact many-file DIFF timings' all-dirty-diff-nested.log 2>/dev/null;then break;fi
 if grep -q '^Traceback' all-dirty-diff-{flat,nested}.log 2>/dev/null || grep -q '^FAIL ' switch-dir-full-regressions.log;then exit 1;fi
 sleep 3
done
grep -q '^PASS 36 exact many-file DIFF timings' all-dirty-diff-nested.log
cc -O2 -shared -fPIC all_dirty_diff_profile.c -ldl -o all-dirty-diff-profile.so
for layout in flat nested;do
 taskset -c 2 python3 many_all_dirty_diff_profile.py --approved-timing --count 1000 --edit-mode all --pairs 1 --layout "$layout" --base baseline-bundle/pebble-blood --candidate diff-dir-full-bundle/pebble-blood --audit-dir labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache --go-reader go-verified-reader --interposer all-dirty-diff-profile.so --report "all-dirty-diff-profile-$layout.json" >"all-dirty-diff-profile-$layout.log" 2>&1
done
