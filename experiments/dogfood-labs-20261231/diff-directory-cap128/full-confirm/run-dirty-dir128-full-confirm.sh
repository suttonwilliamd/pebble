#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
bash build-dirty-dir128-full.sh >dirty-dir128-full-build.log 2>&1
bash run-dirty-dir128-full-regressions.sh >dirty-dir128-full-regressions.log 2>&1
grep -q '^DONE full dirty-dir128 regression runner' dirty-dir128-full-regressions.log
! grep -q '^FAIL ' dirty-dir128-full-regressions.log
common=(--approved-timing --source labs --source-ref 77068da349306d72fe6d4d7f5c76f50e782b5dec --base diff-dir-full-bundle/pebble-blood --candidate dirty-dir128-full-bundle/pebble-blood --audit-dir labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache --go-reader go-verified-reader)
for mode in single all;do
 for layout in nested flat;do
  taskset -c 2 python3 real_source_diff_race.py "${common[@]}" --edit-mode "$mode" --pairs 6 --layout "$layout" --report "dirty-dir128-full-real-$mode-$layout.json" >"dirty-dir128-full-real-$mode-$layout.log" 2>&1
 done
done
# Selected read controls are a potential full-build regression.
for spec in '1 20 long1' '16 5 edit16';do read -r size rev name <<< "$spec"; taskset -c 2 python3 switch_dir_read_control.py --mib "$size" --revisions "$rev" --pairs 6 --report "dirty-dir128-full-read-$name.json" --base diff-dir-full-bundle/pebble-blood --candidate dirty-dir128-full-bundle/pebble-blood --audit-dir labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache --go-reader go-verified-reader --bootstrap-audit-dir labs/experiments/ordinary-v2/2026-12-31-fast-dogfood-route >"dirty-dir128-full-read-$name.log" 2>&1;done
