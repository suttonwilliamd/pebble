#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
for i in $(seq 1 900);do
 if grep -qE '^[0-9a-f]{64}  pv2-codec$' write-header-window-build.log 2>/dev/null;then break;fi
 if grep -q '^error:\|\[check\] rejected' write-header-window-build.log 2>/dev/null;then exit 1;fi
 sleep 2
done
grep -qE '^[0-9a-f]{64}  pv2-codec$' write-header-window-build.log
taskset -c 2 python3 write_header_window_policy.py --base diff-dir-full-bundle/pebble-blood --candidate write-header-window-bundle/pebble-blood --audit-dir labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache --interposer dirty-nested-fallback-mutate.so --report write-header-window-policy.json >write-header-window-policy.log 2>&1
common=(--approved-timing --source labs --source-ref 77068da349306d72fe6d4d7f5c76f50e782b5dec --base diff-dir-full-bundle/pebble-blood --candidate write-header-window-bundle/pebble-blood --audit-dir labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache --go-reader go-verified-reader)
for layout in nested flat;do
 for mode in single first all;do
  taskset -c 2 python3 real_source_write_race.py "${common[@]}" --edit-mode "$mode" --pairs 6 --layout "$layout" --report "write-header-window-real-$mode-$layout.json" >"write-header-window-real-$mode-$layout.log" 2>&1
 done
done
for mode in single all;do
 for type in metadata pack;do
  so=all-dirty-diff-profile.so; if test "$type" = pack;then so=real-source-stage-commit-profile.so;fi
  taskset -c 2 python3 real_source_write_race.py "${common[@]}" --edit-mode "$mode" --pairs 1 --layout nested --interposer "$so" --report "write-header-window-$type-$mode-nested.json" >"write-header-window-$type-$mode-nested.log" 2>&1
 done
done
