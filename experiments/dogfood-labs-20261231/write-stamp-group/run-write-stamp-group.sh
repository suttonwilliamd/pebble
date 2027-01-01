#!/usr/bin/env bash
set -euo pipefail
r=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd);cd "$r"
grep -q '^PASS 14 actual grouped parent stamp policy cases' write-stamp-group-policy.log
common=(--approved-timing --source labs --source-ref 77068da349306d72fe6d4d7f5c76f50e782b5dec --base diff-dir-full-bundle/pebble-blood --candidate write-stamp-group-bundle/pebble-blood --audit-dir labs/experiments/ordinary-v2/2026-12-30-add-catalogue-cache --go-reader go-verified-reader)
for layout in nested flat;do
 for mode in first all single;do
  taskset -c 2 python3 real_source_write_race.py "${common[@]}" --edit-mode "$mode" --pairs 6 --layout "$layout" --report "write-stamp-group-real-$mode-$layout.json" >"write-stamp-group-real-$mode-$layout.log" 2>&1
 done
done
for layout in nested flat;do
 taskset -c 2 python3 real_source_write_race.py "${common[@]}" --edit-mode all --pairs 1 --layout "$layout" --interposer all-dirty-diff-profile.so --report "write-stamp-group-metadata-all-$layout.json" >"write-stamp-group-metadata-all-$layout.log" 2>&1
done
